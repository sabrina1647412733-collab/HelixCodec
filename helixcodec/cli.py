"""Command-line interface for HelixCodec."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .benchmark import run_benchmark
from .channel import simulate_channel
from .codecs import decode_oligos, encode_payload, oligos_to_fasta


def parse_fasta(text: str) -> list[str]:
    oligos: list[str] = []
    cur: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith(">"):
            if cur:
                oligos.append("".join(cur))
                cur = []
        else:
            cur.append(line.upper())
    if cur:
        oligos.append("".join(cur))
    return oligos


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="helixcodec", description="HelixCodec DNA Information Storage CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    enc = sub.add_parser("encode", help="Encode a file into a DNA oligo pool (FASTA + metadata JSON)")
    enc.add_argument("input", type=Path)
    enc.add_argument("-o", "--output", type=Path, required=True, help="Output FASTA file path")
    enc.add_argument("--scheme", choices=["naive_2bit", "goldman_ternary", "fountain_rs"], default="fountain_rs")
    enc.add_argument("--chunk-size", type=int, default=32)
    enc.add_argument("--rs-nsym", type=int, default=4)
    enc.add_argument("--redundancy", type=float, default=1.6)

    dec = sub.add_parser("decode", help="Decode a DNA FASTA pool back to the original file")
    dec.add_argument("fasta", type=Path)
    dec.add_argument("--meta", type=Path, required=True, help="Metadata JSON produced by encode")
    dec.add_argument("-o", "--output", type=Path, required=True)

    sim = sub.add_parser("simulate", help="Simulate synthesis/sequencing noise on a FASTA pool and attempt decoding")
    sim.add_argument("fasta", type=Path)
    sim.add_argument("--meta", type=Path, required=True)
    sim.add_argument("--sub-rate", type=float, default=0.005)
    sim.add_argument("--dropout-rate", type=float, default=0.08)
    sim.add_argument("--seed", type=int, default=2026)

    bm = sub.add_parser("benchmark", help="Run comparative benchmarks across all 3 DNA codecs")
    bm.add_argument("--trials", type=int, default=12)
    bm.add_argument("-o", "--output", type=Path, help="Optional JSON output path")

    args = parser.parse_args(argv)

    if args.cmd == "encode":
        res = encode_payload(
            args.input.read_bytes(),
            scheme=args.scheme,
            chunk_size=args.chunk_size,
            rs_nsym=args.rs_nsym,
            redundancy=args.redundancy,
        )
        args.output.write_text(oligos_to_fasta(res.oligos), encoding="utf-8")
        meta_path = args.output.with_suffix(args.output.suffix + ".meta.json")
        meta_path.write_text(json.dumps(res.metadata, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({"fasta": str(args.output), "meta": str(meta_path), "analysis": res.analysis}, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "decode":
        oligos = parse_fasta(args.fasta.read_text(encoding="utf-8"))
        meta = json.loads(args.meta.read_text(encoding="utf-8"))
        res = decode_oligos(oligos, meta)
        if not res.success or res.payload is None:
            print(json.dumps({"success": False, "message": res.message}, ensure_ascii=False))
            return 1
        args.output.write_bytes(res.payload)
        print(json.dumps({"success": True, "sha256_match": res.sha256_match, "rs_corrected_bytes": res.rs_corrected_bytes, "output": str(args.output)}, ensure_ascii=False))
        return 0

    if args.cmd == "simulate":
        oligos = parse_fasta(args.fasta.read_text(encoding="utf-8"))
        meta = json.loads(args.meta.read_text(encoding="utf-8"))
        ch = simulate_channel(oligos, sub_rate=args.sub_rate, dropout_rate=args.dropout_rate, seed=args.seed)
        res = decode_oligos(ch.noisy_oligos, meta)
        print(json.dumps({
            "dropped_oligos": ch.dropped_oligos,
            "substitutions": ch.substitutions,
            "success": res.success,
            "sha256_match": res.sha256_match,
            "rs_corrected_bytes": res.rs_corrected_bytes,
            "message": res.message,
        }, indent=2, ensure_ascii=False))
        return 0 if res.success else 1

    if args.cmd == "benchmark":
        report = run_benchmark(trials=args.trials)
        text = json.dumps(report, indent=2, ensure_ascii=False)
        if args.output:
            args.output.write_text(text, encoding="utf-8")
        print(text)
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
