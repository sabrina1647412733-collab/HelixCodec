"""Reproducible multi-scheme benchmark runner for DNA information storage codecs."""
from __future__ import annotations

import hashlib
import time

from .channel import simulate_channel
from .codecs import decode_oligos, encode_payload

SCHEMES = [
    {"id": "naive_2bit", "label": "2-bit 基线编码", "rs_nsym": 0, "redundancy": 1.0},
    {"id": "goldman_ternary", "label": "Goldman 无均聚物三进制", "rs_nsym": 4, "redundancy": 1.0},
    {"id": "fountain_rs", "label": "DNA Fountain + RS(255)", "rs_nsym": 4, "redundancy": 1.65},
]


def run_benchmark(
    payload: bytes | None = None,
    chunk_size: int = 32,
    trials: int = 12,
    sub_rates: list[float] | None = None,
    dropout_rates: list[float] | None = None,
    seed: int = 202612,
) -> dict:
    if payload is None:
        # Deterministic 1,024-byte realistic scientific payload (mixed text + structured JSON)
        payload = (
            "HelixCodec DNA Storage Benchmark Payload — Fuzhou University Bio-Computing 2026. "
            "ATCG synthesis & sequencing channel evaluation with Reed-Solomon GF(256) and Luby Fountain codes. "
        ).encode("utf-8") * 6
        payload = payload[:1024]

    sub_rates = sub_rates or [0.0, 0.002, 0.005, 0.01, 0.015, 0.02]
    dropout_rates = dropout_rates or [0.0, 0.05, 0.10, 0.15, 0.20, 0.25]

    summary = []
    sub_sweep = []
    drop_sweep = []

    encoded_cache = {}
    for cfg in SCHEMES:
        t0 = time.perf_counter()
        enc = encode_payload(
            payload,
            scheme=cfg["id"],
            chunk_size=chunk_size,
            rs_nsym=cfg["rs_nsym"],
            redundancy=cfg["redundancy"],
            seed=seed,
        )
        enc_ms = (time.perf_counter() - t0) * 1000.0
        encoded_cache[cfg["id"]] = enc
        summary.append({
            "scheme": cfg["id"],
            "label": cfg["label"],
            "rs_nsym": cfg["rs_nsym"],
            "redundancy": cfg["redundancy"],
            "encode_ms": round(enc_ms, 2),
            "oligo_count": enc.analysis["oligo_count"],
            "total_nt": enc.analysis["total_nt"],
            "net_density_bits_per_nt": enc.analysis["net_density_bits_per_nt"],
            "gc_mean": enc.analysis["gc_mean"],
            "gc_pass_rate": enc.analysis["gc_pass_rate"],
            "max_homopolymer": enc.analysis["max_homopolymer"],
            "homopolymer_pass_rate": enc.analysis["homopolymer_pass_rate"],
            "overall_pass_rate": enc.analysis["overall_pass_rate"],
            "shannon_entropy": enc.analysis["shannon_entropy"],
            "motif_hits": sum(enc.analysis["motif_hits"].values()),
        })

    for sr in sub_rates:
        row = {"sub_rate": sr}
        for cfg in SCHEMES:
            enc = encoded_cache[cfg["id"]]
            wins = 0
            for t in range(trials):
                ch = simulate_channel(enc.oligos, sub_rate=sr, indel_rate=0.0, dropout_rate=0.0, seed=seed + t * 97 + int(sr * 10000))
                dec = decode_oligos(ch.noisy_oligos, enc.metadata)
                if dec.success and dec.sha256_match:
                    wins += 1
            row[cfg["id"]] = round(wins / trials, 4)
        sub_sweep.append(row)

    for dr in dropout_rates:
        row = {"dropout_rate": dr}
        for cfg in SCHEMES:
            enc = encoded_cache[cfg["id"]]
            wins = 0
            for t in range(trials):
                ch = simulate_channel(enc.oligos, sub_rate=0.0, indel_rate=0.0, dropout_rate=dr, seed=seed + 5000 + t * 97 + int(dr * 10000))
                dec = decode_oligos(ch.noisy_oligos, enc.metadata)
                if dec.success and dec.sha256_match:
                    wins += 1
            row[cfg["id"]] = round(wins / trials, 4)
        drop_sweep.append(row)

    return {
        "payload_bytes": len(payload),
        "payload_sha256": hashlib.sha256(payload).hexdigest(),
        "chunk_size": chunk_size,
        "trials_per_point": trials,
        "seed": seed,
        "summary": summary,
        "substitution_sweep": sub_sweep,
        "dropout_sweep": drop_sweep,
    }
