"""FastAPI service for HelixCodec Web Workbench and REST API."""
from __future__ import annotations

import base64
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .benchmark import run_benchmark
from .channel import simulate_channel
from .codecs import decode_oligos, encode_payload, oligos_to_fasta

app = FastAPI(title="HelixCodec API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

PRESETS = [
    {
        "id": "fzu_manifesto",
        "title": "福州大学生物计算宣言（中文文本）",
        "text": "DNA分子信息存储利用脱氧核糖核酸的四种碱基（A、T、C、G）承载数字比特流，理论存储密度高达每克约215 PB，保存寿命可达数千年。HelixCodec 结合 Luby 喷泉码、GF(256) Reed-Solomon 纠错码与生化约束筛选，实现高密度、抗测序噪声的比特级精确存储。",
    },
    {
        "id": "watson_crick",
        "title": "Watson & Crick 1953 经典摘要（英文）",
        "text": "We wish to suggest a structure for the salt of deoxyribose nucleic acid (D.N.A.). This structure has novel features which are of considerable biological interest. It has not escaped our notice that the specific pairing we have postulated immediately suggests a possible copying mechanism for the genetic material.",
    },
    {
        "id": "json_record",
        "title": "实验元数据 JSON 载荷（结构化数据）",
        "text": '{"project":"HelixCodec","institution":"Fuzhou University","course":"Bio-Computing","year":2026,"constraints":{"gc":[0.45,0.55],"max_homopolymer":3},"codecs":["naive_2bit","goldman_ternary","fountain_rs"],"integrity":"SHA-256"}',
    },
]


class EncodeRequest(BaseModel):
    text: str | None = None
    payload_b64: str | None = None
    scheme: Literal["naive_2bit", "goldman_ternary", "fountain_rs"] = "fountain_rs"
    chunk_size: int = Field(24, ge=4, le=128)
    rs_nsym: int = Field(4, ge=0, le=32)
    redundancy: float = Field(1.6, ge=1.0, le=3.0)
    gc_min: float = Field(0.45, ge=0.2, le=0.5)
    gc_max: float = Field(0.55, ge=0.5, le=0.8)
    max_run: int = Field(3, ge=1, le=8)
    avoid_motifs: bool = True
    seed: int = 42


class SimulateRequest(BaseModel):
    oligos: list[str]
    metadata: dict
    sub_rate: float = Field(0.005, ge=0.0, le=0.1)
    indel_rate: float = Field(0.0, ge=0.0, le=0.05)
    dropout_rate: float = Field(0.08, ge=0.0, le=0.5)
    seed: int = 2026


class BenchmarkRequest(BaseModel):
    chunk_size: int = Field(32, ge=8, le=64)
    trials: int = Field(10, ge=4, le=30)
    seed: int = 202612


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "HelixCodec", "version": "1.0.0"}


@app.get("/api/presets")
def presets():
    return {"presets": PRESETS}


@app.post("/api/encode")
def api_encode(req: EncodeRequest):
    if req.payload_b64:
        try:
            raw = base64.b64decode(req.payload_b64)
        except Exception as exc:
            raise HTTPException(422, f"Invalid base64 payload: {exc}")
    elif req.text is not None:
        raw = req.text.encode("utf-8")
    else:
        raise HTTPException(422, "Provide either text or payload_b64")
    if len(raw) > 65536:
        raise HTTPException(413, "Web demo payload limit is 64 KiB; use CLI for larger files")
    try:
        res = encode_payload(
            raw,
            scheme=req.scheme,
            chunk_size=req.chunk_size,
            rs_nsym=req.rs_nsym,
            redundancy=req.redundancy,
            gc_min=req.gc_min,
            gc_max=req.gc_max,
            max_run=req.max_run,
            avoid_motifs=req.avoid_motifs,
            seed=req.seed,
        )
        # Immediate noiseless round-trip check
        rt = decode_oligos(res.oligos, res.metadata)
        return {
            "scheme": res.scheme,
            "metadata": res.metadata,
            "analysis": res.analysis,
            "oligos": res.oligos,
            "fasta": oligos_to_fasta(res.oligos),
            "roundtrip": {
                "success": rt.success,
                "sha256_match": rt.sha256_match,
                "message": rt.message,
            },
        }
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.post("/api/simulate")
def api_simulate(req: SimulateRequest):
    try:
        ch = simulate_channel(
            req.oligos,
            sub_rate=req.sub_rate,
            indel_rate=req.indel_rate,
            dropout_rate=req.dropout_rate,
            seed=req.seed,
        )
        dec = decode_oligos(ch.noisy_oligos, req.metadata)
        recovered_text = None
        if dec.payload is not None:
            try:
                recovered_text = dec.payload.decode("utf-8")
            except UnicodeDecodeError:
                recovered_text = None
        return {
            "channel": {
                "input_oligos": ch.input_oligos,
                "surviving_oligos": ch.surviving_oligos,
                "dropped_oligos": ch.dropped_oligos,
                "substitutions": ch.substitutions,
                "insertions": ch.insertions,
                "deletions": ch.deletions,
                "mutated_oligos": ch.mutated_oligos,
                "sample_diffs": ch.sample_diffs,
            },
            "decode": {
                "success": dec.success,
                "sha256_match": dec.sha256_match,
                "recovered_chunks": dec.recovered_chunks,
                "total_chunks": dec.total_chunks,
                "rs_corrected_bytes": dec.rs_corrected_bytes,
                "dropped_or_corrupt_oligos": dec.dropped_or_corrupt_oligos,
                "message": dec.message,
                "recovered_text": recovered_text,
            },
        }
    except Exception as exc:
        raise HTTPException(422, str(exc))


@app.post("/api/benchmark")
def api_benchmark(req: BenchmarkRequest):
    return run_benchmark(chunk_size=req.chunk_size, trials=req.trials, seed=req.seed)


# Serve built React frontend if present
WEB_DIST = Path(__file__).resolve().parents[1] / "web" / "dist"
if WEB_DIST.is_dir():
    assets = WEB_DIST / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        candidate = WEB_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(WEB_DIST / "index.html")
