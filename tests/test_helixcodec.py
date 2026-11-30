"""Comprehensive unit and API tests for HelixCodec."""
from __future__ import annotations

import hashlib
from fastapi.testclient import TestClient

from helixcodec.api import app
from helixcodec.benchmark import run_benchmark
from helixcodec.channel import simulate_channel
from helixcodec.codecs import decode_oligos, encode_payload
from helixcodec.constraints import gc_content, max_homopolymer
from helixcodec.rs import rs_decode, rs_encode


def test_rs_roundtrip_and_error_correction():
    msg = b"Fuzhou University Bio-Computing 2026 DNA Storage Test"
    cw = bytearray(rs_encode(msg, nsym=6))
    # Inject 3 byte errors (max correctable for nsym=6 is 3)
    cw[0] ^= 0x5A
    cw[17] ^= 0xA5
    cw[-1] ^= 0x3C
    decoded, ncorr = rs_decode(bytes(cw), nsym=6)
    assert decoded == msg
    assert ncorr == 3


def test_naive_2bit_roundtrip():
    payload = b"Hello DNA Storage! " * 10
    enc = encode_payload(payload, scheme="naive_2bit", chunk_size=16, rs_nsym=4)
    dec = decode_oligos(enc.oligos, enc.metadata)
    assert dec.success and dec.sha256_match and dec.payload == payload


def test_goldman_ternary_zero_homopolymer_guarantee():
    # Even all-zero or all-FF bytes must produce ZERO homopolymers (max_run == 1)
    payload = b"\x00" * 32 + b"\xff" * 32 + b"Goldman Nature 2013"
    enc = encode_payload(payload, scheme="goldman_ternary", chunk_size=16, rs_nsym=4)
    assert all(max_homopolymer(seq) == 1 for seq in enc.oligos)
    dec = decode_oligos(enc.oligos, enc.metadata)
    assert dec.success and dec.sha256_match and dec.payload == payload


def test_fountain_rs_biological_screening_and_noise_resilience():
    payload = ("DNA Fountain + Reed-Solomon Bio-Computing Benchmark " * 12).encode("utf-8")
    enc = encode_payload(
        payload,
        scheme="fountain_rs",
        chunk_size=24,
        rs_nsym=4,
        redundancy=1.7,
        gc_min=0.45,
        gc_max=0.55,
        max_run=3,
        avoid_motifs=True,
        seed=42,
    )
    # Every screened oligo satisfies GC in [45%, 55%] and max_homopolymer <= 3
    assert all(0.45 <= gc_content(s) <= 0.55 for s in enc.oligos)
    assert all(max_homopolymer(s) <= 3 for s in enc.oligos)

    # Survives simultaneous 10% oligo dropout AND 0.4% base substitution errors!
    ch = simulate_channel(enc.oligos, sub_rate=0.004, dropout_rate=0.10, seed=2026)
    dec = decode_oligos(ch.noisy_oligos, enc.metadata)
    assert dec.success and dec.sha256_match
    assert hashlib.sha256(dec.payload).hexdigest() == enc.metadata["sha256"]


def test_benchmark_runner():
    report = run_benchmark(chunk_size=32, trials=4, sub_rates=[0.0, 0.005], dropout_rates=[0.0, 0.1])
    assert len(report["summary"]) == 3
    by_scheme = {r["scheme"]: r for r in report["summary"]}
    assert by_scheme["goldman_ternary"]["max_homopolymer"] == 1
    assert by_scheme["fountain_rs"]["overall_pass_rate"] == 1.0


def test_fastapi_endpoints():
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    presets = client.get("/api/presets").json()["presets"]
    assert len(presets) >= 3

    enc = client.post("/api/encode", json={"text": presets[0]["text"], "scheme": "fountain_rs", "redundancy": 1.65}).json()
    assert enc["roundtrip"]["success"] is True
    assert enc["analysis"]["overall_pass_rate"] == 1.0

    sim = client.post("/api/simulate", json={
        "oligos": enc["oligos"],
        "metadata": enc["metadata"],
        "sub_rate": 0.003,
        "dropout_rate": 0.08,
        "seed": 2026,
    }).json()
    assert sim["decode"]["success"] is True
    assert sim["decode"]["recovered_text"] == presets[0]["text"]
