"""Three DNA information storage codecs for reproducible comparative bio-computing research:

1. `naive_2bit`: Direct 2-bit-per-base mapping (00->A, 01->C, 10->G, 11->T).
2. `goldman_ternary`: Rotating base-3 (trit) mapping inspired by Goldman et al. (Nature 2013),
   mathematically guaranteeing zero homopolymers (max_run = 1) with optional RS parity.
3. `fountain_rs`: DNA Fountain (Luby Transform + Robust Soliton + GF(256) Reed-Solomon inner parity +
   biological GC/homopolymer/motif screening + belief-propagation peeling decoder), inspired by
   Erlich & Zielinski (Science 2017).
"""
from __future__ import annotations

import hashlib
import math
import random
import struct
from dataclasses import dataclass

from .constraints import analyze_pool, screen_oligo
from .rs import rs_decode, rs_encode

BIT_TO_BASE = {"00": "A", "01": "C", "10": "G", "11": "T"}
BASE_TO_BIT = {v: k for k, v in BIT_TO_BASE.items()}

ROTATE_ENCODE = {
    "A": ("C", "G", "T"),
    "C": ("G", "T", "A"),
    "G": ("T", "A", "C"),
    "T": ("A", "C", "G"),
}
ROTATE_DECODE = {
    prev: {b: idx for idx, b in enumerate(choices)} for prev, choices in ROTATE_ENCODE.items()
}


def bytes_to_dna_2bit(data: bytes) -> str:
    out = []
    for byte in data:
        out.append(BIT_TO_BASE[f"{(byte >> 6) & 3:02b}"])
        out.append(BIT_TO_BASE[f"{(byte >> 4) & 3:02b}"])
        out.append(BIT_TO_BASE[f"{(byte >> 2) & 3:02b}"])
        out.append(BIT_TO_BASE[f"{byte & 3:02b}"])
    return "".join(out)


def dna_2bit_to_bytes(seq: str) -> bytes:
    if len(seq) % 4 != 0:
        raise ValueError("2-bit DNA sequence length must be a multiple of 4")
    out = bytearray()
    for i in range(0, len(seq), 4):
        b = 0
        for j in range(4):
            ch = seq[i + j]
            if ch not in BASE_TO_BIT:
                raise ValueError(f"Invalid nucleotide: {ch}")
            b = (b << 2) | int(BASE_TO_BIT[ch], 2)
        out.append(b)
    return bytes(out)


def bytes_to_trits(data: bytes) -> list[int]:
    trits: list[int] = []
    for byte in data:
        v = byte
        chunk = [0] * 6
        for k in range(5, -1, -1):
            chunk[k] = v % 3
            v //= 3
        trits.extend(chunk)
    return trits


def trits_to_bytes(trits: list[int]) -> bytes:
    if len(trits) % 6 != 0:
        raise ValueError("Trit length must be a multiple of 6")
    out = bytearray()
    for i in range(0, len(trits), 6):
        v = 0
        for t in trits[i:i + 6]:
            v = v * 3 + t
        if v > 255:
            raise ValueError("Corrupted ternary byte value (>255)")
        out.append(v)
    return bytes(out)


def bytes_to_dna_ternary(data: bytes, start_base: str = "A") -> str:
    trits = bytes_to_trits(data)
    prev = start_base
    out = []
    for t in trits:
        nxt = ROTATE_ENCODE[prev][t]
        out.append(nxt)
        prev = nxt
    return "".join(out)


def dna_ternary_to_bytes(seq: str, start_base: str = "A") -> bytes:
    prev = start_base
    trits = []
    for ch in seq:
        if ch not in ROTATE_DECODE.get(prev, {}):
            raise ValueError(f"Homopolymer or invalid base transition: {prev}->{ch}")
        trits.append(ROTATE_DECODE[prev][ch])
        prev = ch
    return trits_to_bytes(trits)


def _robust_soliton_cdf(k: int, c: float = 0.1, delta: float = 0.05) -> list[float]:
    if k <= 1:
        return [1.0]
    rho = [0.0] * (k + 1)
    rho[1] = 1.0 / k
    for d in range(2, k + 1):
        rho[d] = 1.0 / (d * (d - 1))
    r = c * math.log(k / delta) * math.sqrt(k)
    r = max(1.0, min(r, k / 2.0))
    pivot = max(1, min(k, int(round(k / r))))
    tau = [0.0] * (k + 1)
    for d in range(1, pivot):
        tau[d] = r / (d * k)
    tau[pivot] = r * math.log(r / delta) / k
    z = sum(rho[d] + tau[d] for d in range(1, k + 1))
    cdf = []
    acc = 0.0
    for d in range(1, k + 1):
        acc += (rho[d] + tau[d]) / z
        cdf.append(acc)
    cdf[-1] = 1.0
    return cdf


def _droplet_indices(seed: int, k: int, cdf: list[float]) -> list[int]:
    rng = random.Random(seed)
    u = rng.random()
    deg = 1
    for i, threshold in enumerate(cdf):
        if u <= threshold:
            deg = i + 1
            break
    deg = min(deg, k)
    return sorted(rng.sample(range(k), deg))


def _xor_bytes(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


def _whiten_mask(seed: int, length: int) -> bytes:
    """Deterministic PRNG whitening mask to balance GC and suppress homopolymers."""
    rng = random.Random(seed ^ 0x5A3C96E1)
    return bytes(rng.getrandbits(8) for _ in range(length))


@dataclass
class EncodeResult:
    scheme: str
    oligos: list[str]
    metadata: dict
    analysis: dict


@dataclass
class DecodeResult:
    success: bool
    payload: bytes | None
    sha256_match: bool
    recovered_chunks: int
    total_chunks: int
    rs_corrected_bytes: int
    dropped_or_corrupt_oligos: int
    message: str


def encode_payload(
    payload: bytes,
    scheme: str = "fountain_rs",
    chunk_size: int = 32,
    rs_nsym: int = 4,
    redundancy: float = 1.5,
    gc_min: float = 0.45,
    gc_max: float = 0.55,
    max_run: int = 3,
    avoid_motifs: bool = True,
    seed: int = 42,
) -> EncodeResult:
    if not payload:
        raise ValueError("Payload cannot be empty")
    if chunk_size < 4 or chunk_size > 128:
        raise ValueError("chunk_size must be between 4 and 128 bytes")
    if rs_nsym < 0 or rs_nsym > 32 or rs_nsym % 2 != 0:
        raise ValueError("rs_nsym must be an even integer between 0 and 32")

    orig_len = len(payload)
    sha256 = hashlib.sha256(payload).hexdigest()
    pad_len = (-orig_len) % chunk_size
    padded = payload + b"\x00" * pad_len
    chunks = [padded[i:i + chunk_size] for i in range(0, len(padded), chunk_size)]
    k = len(chunks)

    oligos: list[str] = []
    screened_rejected = 0

    if scheme == "naive_2bit":
        for idx, ch in enumerate(chunks):
            frame = struct.pack(">H", idx) + ch
            if rs_nsym > 0:
                frame = rs_encode(frame, rs_nsym)
            oligos.append(bytes_to_dna_2bit(frame))
    elif scheme == "goldman_ternary":
        for idx, ch in enumerate(chunks):
            frame = struct.pack(">H", idx) + ch
            if rs_nsym > 0:
                frame = rs_encode(frame, rs_nsym)
            oligos.append(bytes_to_dna_ternary(frame))
    elif scheme == "fountain_rs":
        target_droplets = max(k + 6, int(math.ceil(k * redundancy)))
        cdf = _robust_soliton_cdf(k)
        # Use a full 32-bit mixed seed space so wire header bytes never start with 0x00 (AAAA)
        cur_seed = ((seed * 2654435761) ^ 0x9E3779B9) & 0xFFFFFFFF
        max_attempts = target_droplets * 80 + 2000
        attempts = 0
        while len(oligos) < target_droplets and attempts < max_attempts:
            attempts += 1
            cur_seed = (cur_seed + 0x6D2B79F5) & 0xFFFFFFFF
            indices = _droplet_indices(cur_seed, k, cdf)
            data = bytes(chunk_size)
            for idx in indices:
                data = _xor_bytes(data, chunks[idx])
            whitened = _xor_bytes(data, _whiten_mask(cur_seed, chunk_size))
            frame = struct.pack(">I", cur_seed) + whitened
            codeword = rs_encode(frame, rs_nsym) if rs_nsym > 0 else frame
            seq = bytes_to_dna_2bit(codeword)
            if screen_oligo(seq, gc_min=gc_min, gc_max=gc_max, max_run=max_run, avoid_motifs=avoid_motifs):
                oligos.append(seq)
            else:
                screened_rejected += 1
        if len(oligos) < k:
            raise ValueError("Biological screening constraints too strict to generate enough droplets")
    else:
        raise ValueError(f"Unknown encoding scheme: {scheme}")

    metadata = {
        "scheme": scheme,
        "original_length": orig_len,
        "chunk_size": chunk_size,
        "total_chunks": k,
        "rs_nsym": rs_nsym,
        "redundancy": redundancy if scheme == "fountain_rs" else 1.0,
        "gc_min": gc_min,
        "gc_max": gc_max,
        "max_run": max_run,
        "avoid_motifs": avoid_motifs,
        "screened_rejected": screened_rejected,
        "sha256": sha256,
    }
    analysis = analyze_pool(oligos, orig_len, gc_min=gc_min, gc_max=gc_max, max_run=max_run)
    return EncodeResult(scheme=scheme, oligos=oligos, metadata=metadata, analysis=analysis)


def decode_oligos(oligos: list[str], metadata: dict) -> DecodeResult:
    scheme = metadata["scheme"]
    k = int(metadata["total_chunks"])
    chunk_size = int(metadata["chunk_size"])
    orig_len = int(metadata["original_length"])
    rs_nsym = int(metadata.get("rs_nsym", 0))
    expected_sha = metadata.get("sha256", "")

    corrected_total = 0
    corrupt_count = 0

    if scheme in ("naive_2bit", "goldman_ternary"):
        recovered: dict[int, bytes] = {}
        expected_frame_len = 2 + chunk_size + rs_nsym
        for seq in oligos:
            try:
                raw = dna_2bit_to_bytes(seq) if scheme == "naive_2bit" else dna_ternary_to_bytes(seq)
                if len(raw) != expected_frame_len:
                    corrupt_count += 1
                    continue
                payload_frame, ncorr = rs_decode(raw, rs_nsym)
                corrected_total += ncorr
                idx = struct.unpack(">H", payload_frame[:2])[0]
                if 0 <= idx < k:
                    recovered[idx] = payload_frame[2:2 + chunk_size]
            except Exception:
                corrupt_count += 1
        if len(recovered) < k:
            return DecodeResult(
                success=False, payload=None, sha256_match=False,
                recovered_chunks=len(recovered), total_chunks=k,
                rs_corrected_bytes=corrected_total, dropped_or_corrupt_oligos=corrupt_count,
                message=f"仅恢复 {len(recovered)}/{k} 个数据块，缺失块无法重构原始文件。",
            )
        joined = b"".join(recovered[i] for i in range(k))[:orig_len]
        match = hashlib.sha256(joined).hexdigest() == expected_sha if expected_sha else True
        return DecodeResult(
            success=match, payload=joined if match else None, sha256_match=match,
            recovered_chunks=k, total_chunks=k,
            rs_corrected_bytes=corrected_total, dropped_or_corrupt_oligos=corrupt_count,
            message="比特级精确恢复成功（SHA-256 一致）。" if match else "解码完成但 SHA-256 校验不匹配。",
        )

    if scheme == "fountain_rs":
        cdf = _robust_soliton_cdf(k)
        expected_frame_len = 4 + chunk_size + rs_nsym
        droplets: list[tuple[set[int], bytes]] = []
        for seq in oligos:
            try:
                raw = dna_2bit_to_bytes(seq)
                if len(raw) != expected_frame_len:
                    corrupt_count += 1
                    continue
                payload_frame, ncorr = rs_decode(raw, rs_nsym)
                corrected_total += ncorr
                seed_val = struct.unpack(">I", payload_frame[:4])[0]
                data = _xor_bytes(payload_frame[4:4 + chunk_size], _whiten_mask(seed_val, chunk_size))
                indices = set(_droplet_indices(seed_val, k, cdf))
                droplets.append((indices, data))
            except Exception:
                corrupt_count += 1

        solved: dict[int, bytes] = {}
        changed = True
        while changed and len(solved) < k:
            changed = False
            next_droplets: list[tuple[set[int], bytes]] = []
            for idx_set, data in droplets:
                rem = set()
                cur_data = data
                for idx in idx_set:
                    if idx in solved:
                        cur_data = _xor_bytes(cur_data, solved[idx])
                    else:
                        rem.add(idx)
                if len(rem) == 1:
                    only = next(iter(rem))
                    if only not in solved:
                        solved[only] = cur_data
                        changed = True
                elif len(rem) > 1:
                    next_droplets.append((rem, cur_data))
            droplets = next_droplets

        # Fallback: GF(2) Gaussian elimination (inactivation decoding) for remaining 2-core cycles
        if len(solved) < k and droplets:
            unknowns = sorted(set(range(k)) - set(solved.keys()))
            u_map = {orig_idx: col for col, orig_idx in enumerate(unknowns)}
            m_unk = len(unknowns)
            rows_eq: list[tuple[int, bytes]] = []
            for idx_set, data in droplets:
                mask = 0
                for orig_idx in idx_set:
                    if orig_idx in u_map:
                        mask |= 1 << u_map[orig_idx]
                if mask:
                    rows_eq.append((mask, data))
            # Forward elimination over GF(2)
            pivots: dict[int, tuple[int, bytes]] = {}
            for mask, data in rows_eq:
                while mask:
                    bit = mask.bit_length() - 1
                    if bit in pivots:
                        pmask, pdata = pivots[bit]
                        mask ^= pmask
                        data = _xor_bytes(data, pdata)
                    else:
                        pivots[bit] = (mask, data)
                        break
            if len(pivots) == m_unk:
                # Back substitution
                vals: dict[int, bytes] = {}
                for bit in range(m_unk):
                    mask, data = pivots[bit]
                    other = mask ^ (1 << bit)
                    while other:
                        lsb = other & -other
                        col = lsb.bit_length() - 1
                        data = _xor_bytes(data, vals[col])
                        other ^= lsb
                    vals[bit] = data
                for col, orig_idx in enumerate(unknowns):
                    solved[orig_idx] = vals[col]

        if len(solved) < k:
            return DecodeResult(
                success=False, payload=None, sha256_match=False,
                recovered_chunks=len(solved), total_chunks=k,
                rs_corrected_bytes=corrected_total, dropped_or_corrupt_oligos=corrupt_count,
                message=f"喷泉码剥离译码恢复了 {len(solved)}/{k} 个数据块（建议提高冗余度或 RS 校验字节）。",
            )
        joined = b"".join(solved[i] for i in range(k))[:orig_len]
        match = hashlib.sha256(joined).hexdigest() == expected_sha if expected_sha else True
        return DecodeResult(
            success=match, payload=joined if match else None, sha256_match=match,
            recovered_chunks=k, total_chunks=k,
            rs_corrected_bytes=corrected_total, dropped_or_corrupt_oligos=corrupt_count,
            message="DNA 喷泉码 + Reed-Solomon 比特级精确恢复成功（SHA-256 一致）。" if match else "解码完成但 SHA-256 校验不一致。",
        )

    raise ValueError(f"Unknown scheme: {scheme}")


def oligos_to_fasta(oligos: list[str], prefix: str = "helix_oligo") -> str:
    lines = []
    for i, seq in enumerate(oligos, 1):
        lines.append(f">{prefix}_{i:05d} len={len(seq)}")
        lines.append(seq)
    return "\n".join(lines) + "\n"
