"""Biochemical constraint analysis for synthetic DNA oligo pools.

Evaluates GC content, homopolymer runs, Shannon entropy, restriction-enzyme motifs,
and net information density (bits/nt).
"""
from __future__ import annotations

import math
from collections import Counter

BASES = ("A", "C", "G", "T")
RESTRICTION_MOTIFS = {
    "EcoRI": "GAATTC",
    "BamHI": "GGATCC",
    "HindIII": "AAGCTT",
    "NotI": "GCGGCCGC",
}


def gc_content(seq: str) -> float:
    if not seq:
        return 0.0
    gc = sum(1 for ch in seq if ch in ("G", "C"))
    return gc / len(seq)


def max_homopolymer(seq: str) -> int:
    if not seq:
        return 0
    best = cur = 1
    prev = seq[0]
    for ch in seq[1:]:
        if ch == prev:
            cur += 1
            if cur > best:
                best = cur
        else:
            prev = ch
            cur = 1
    return best


def shannon_entropy(seq: str) -> float:
    if not seq:
        return 0.0
    n = len(seq)
    counts = Counter(seq)
    return -sum((c / n) * math.log2(c / n) for c in counts.values() if c > 0)


def find_motifs(seq: str) -> dict[str, int]:
    return {name: seq.count(motif) for name, motif in RESTRICTION_MOTIFS.items() if motif in seq}


def screen_oligo(
    seq: str,
    gc_min: float = 0.45,
    gc_max: float = 0.55,
    max_run: int = 3,
    avoid_motifs: bool = True,
) -> bool:
    gc = gc_content(seq)
    if gc < gc_min or gc > gc_max:
        return False
    if max_homopolymer(seq) > max_run:
        return False
    if avoid_motifs and any(m in seq for m in RESTRICTION_MOTIFS.values()):
        return False
    return True


def analyze_pool(
    oligos: list[str],
    payload_bytes: int,
    gc_min: float = 0.45,
    gc_max: float = 0.55,
    max_run: int = 3,
) -> dict:
    if not oligos:
        return {
            "oligo_count": 0,
            "total_nt": 0,
            "mean_oligo_len": 0.0,
            "net_density_bits_per_nt": 0.0,
            "gc_mean": 0.0,
            "gc_min": 0.0,
            "gc_max": 0.0,
            "gc_pass_rate": 0.0,
            "max_homopolymer": 0,
            "homopolymer_pass_rate": 0.0,
            "overall_pass_rate": 0.0,
            "shannon_entropy": 0.0,
            "base_composition": {b: 0.0 for b in BASES},
            "motif_hits": {},
            "gc_histogram": [],
        }

    gcs = [gc_content(s) for s in oligos]
    runs = [max_homopolymer(s) for s in oligos]
    total_nt = sum(len(s) for s in oligos)
    concat = "".join(oligos)
    counts = Counter(concat)
    motif_hits = Counter()
    for s in oligos:
        for name, cnt in find_motifs(s).items():
            motif_hits[name] += cnt

    gc_pass = sum(1 for g in gcs if gc_min <= g <= gc_max)
    run_pass = sum(1 for r in runs if r <= max_run)
    both_pass = sum(
        1 for g, r in zip(gcs, runs) if (gc_min <= g <= gc_max) and r <= max_run
    )

    bins = [0] * 10
    for g in gcs:
        idx = min(9, int(g * 10))
        bins[idx] += 1
    gc_histogram = [{"range": f"{i*10}-{(i+1)*10}%", "count": bins[i]} for i in range(10)]

    return {
        "oligo_count": len(oligos),
        "total_nt": total_nt,
        "mean_oligo_len": round(total_nt / len(oligos), 2),
        "net_density_bits_per_nt": round((payload_bytes * 8) / total_nt, 4) if total_nt else 0.0,
        "gc_mean": round(sum(gcs) / len(gcs), 4),
        "gc_min": round(min(gcs), 4),
        "gc_max": round(max(gcs), 4),
        "gc_pass_rate": round(gc_pass / len(oligos), 4),
        "max_homopolymer": max(runs),
        "homopolymer_pass_rate": round(run_pass / len(oligos), 4),
        "overall_pass_rate": round(both_pass / len(oligos), 4),
        "shannon_entropy": round(shannon_entropy(concat), 4),
        "base_composition": {b: round(counts.get(b, 0) / total_nt, 4) for b in BASES},
        "motif_hits": dict(motif_hits),
        "gc_histogram": gc_histogram,
    }
