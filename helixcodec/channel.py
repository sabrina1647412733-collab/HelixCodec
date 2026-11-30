"""Biochemical DNA synthesis & sequencing noise channel simulator.

Simulates:
- Oligo dropout (PCR amplification / synthesis dropout)
- Base substitutions (transitions / transversions)
- Base insertions & deletions (indels)
"""
from __future__ import annotations

import random
from dataclasses import dataclass

BASES = ("A", "C", "G", "T")
ALT_BASES = {b: tuple(x for x in BASES if x != b) for b in BASES}


@dataclass
class ChannelReport:
    noisy_oligos: list[str]
    input_oligos: int
    surviving_oligos: int
    dropped_oligos: int
    substitutions: int
    insertions: int
    deletions: int
    mutated_oligos: int
    sample_diffs: list[dict]


def simulate_channel(
    oligos: list[str],
    sub_rate: float = 0.005,
    indel_rate: float = 0.0,
    dropout_rate: float = 0.05,
    seed: int = 2026,
) -> ChannelReport:
    rng = random.Random(seed)
    noisy: list[str] = []
    dropped = 0
    subs = 0
    ins = 0
    dels = 0
    mutated = 0
    diffs: list[dict] = []

    for idx, seq in enumerate(oligos):
        if dropout_rate > 0 and rng.random() < dropout_rate:
            dropped += 1
            if len(diffs) < 12:
                diffs.append({"index": idx + 1, "status": "dropped", "original": seq, "mutated": ""})
            continue

        out_chars: list[str] = []
        oligo_changed = False
        positions: list[int] = []
        for pos, ch in enumerate(seq):
            if indel_rate > 0 and rng.random() < indel_rate / 2:
                dels += 1
                oligo_changed = True
                positions.append(pos)
                continue
            if sub_rate > 0 and rng.random() < sub_rate:
                ch = rng.choice(ALT_BASES.get(ch, BASES))
                subs += 1
                oligo_changed = True
                positions.append(pos)
            out_chars.append(ch)
            if indel_rate > 0 and rng.random() < indel_rate / 2:
                out_chars.append(rng.choice(BASES))
                ins += 1
                oligo_changed = True
                positions.append(pos)

        mut_seq = "".join(out_chars)
        noisy.append(mut_seq)
        if oligo_changed:
            mutated += 1
            if len(diffs) < 12:
                diffs.append({
                    "index": idx + 1,
                    "status": "mutated",
                    "original": seq,
                    "mutated": mut_seq,
                    "positions": positions[:20],
                })

    return ChannelReport(
        noisy_oligos=noisy,
        input_oligos=len(oligos),
        surviving_oligos=len(noisy),
        dropped_oligos=dropped,
        substitutions=subs,
        insertions=ins,
        deletions=dels,
        mutated_oligos=mutated,
        sample_diffs=diffs,
    )
