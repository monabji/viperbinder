"""ViperBinder API.

Serves the ranked atlas and a small shortlist store. The same module runs
under uvicorn locally and under AWS Lambda through Mangum.

Environment
  DATA_DIR          directory containing candidates.json (default ../data)
  SHORTLIST_TABLE   DynamoDB table name; if unset, an in-process store is used
  ALLOWED_ORIGINS   comma-separated CORS origins (default *)
  AWS_REGION        used by boto3 (default ap-south-1)
"""

from __future__ import annotations

import json
import os
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from functools import lru_cache
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
from mangum import Mangum

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT.parent / "data"))
TABLE = os.environ.get("SHORTLIST_TABLE", "")
MAX_SHORTLIST = 10

app = FastAPI(
    title="ViperBinder API",
    version="1.0.0",
    description=(
        "A ranked atlas of computational binder candidates against toxins in Indian viper venoms. "
        "Research tool only: no therapeutic, dose or clinical claim."
    ),
)

origins = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


def load_json(name: str) -> dict:
    path = DATA_DIR / name
    if not path.exists():
        raise RuntimeError(f"missing data file: {path}")
    return json.loads(path.read_text())


@lru_cache(maxsize=1)
def atlas() -> dict:
    # the export is immutable for the life of a container; cache it
    return load_json("candidates.json")


@lru_cache(maxsize=1)
def matrix() -> dict:
    return load_json("cross_reactivity.json")


_MEMORY_STORE: dict[str, dict] = {}
_DDB = None


def ddb_table():
    global _DDB
    if not TABLE:
        return None
    if _DDB is None:
        import boto3

        _DDB = boto3.resource("dynamodb", region_name=os.environ.get("AWS_REGION", "ap-south-1")).Table(TABLE)
    return _DDB


class ShortlistIn(BaseModel):
    candidate_ids: list[str] = Field(min_length=0, max_length=MAX_SHORTLIST)

    @field_validator("candidate_ids")
    @classmethod
    def clean(cls, ids: list[str]) -> list[str]:
        seen, out = set(), []
        for cid in ids:
            cid = cid.strip()
            if cid and cid not in seen:
                seen.add(cid)
                out.append(cid)
        return out


class ShortlistOut(BaseModel):
    id: str
    candidate_ids: list[str]
    created_at: str
    expires_at: int | None = None
    storage: Literal["dynamodb", "memory"]


@app.get("/health", tags=["meta"])
def health() -> dict:
    data = atlas()
    return {
        "status": "ok",
        "generated_utc": data.get("generated_utc"),
        "candidates": len(data.get("candidates", [])),
        "storage": "dynamodb" if TABLE else "memory",
    }


@app.get("/meta", tags=["meta"])
def meta() -> dict:
    data = atlas()
    return {
        "schema_version": data.get("schema_version"),
        "generated_utc": data.get("generated_utc"),
        "weights": data.get("weights"),
        "thresholds": data.get("thresholds"),
        "counts": data.get("counts"),
        "model": data.get("model"),
        "caveat": (
            "Computational candidates only. No therapeutic, dose, treatment plan or clinical "
            "recommendation. No neutralisation or efficacy is claimed. Laboratory validation is required."
        ),
    }


@app.get("/targets", tags=["atlas"])
def targets() -> dict:
    data = atlas()
    counts: dict[str, int] = {}
    for c in data["candidates"]:
        counts[c["target_id"]] = counts.get(c["target_id"], 0) + 1
    return {
        "species": data["species"],
        "targets": [{**t, "n_candidates": counts.get(t["id"], 0)} for t in data["targets"]],
    }


@app.get("/candidates", tags=["atlas"])
def candidates(
    target: str | None = Query(default=None, description="target id, e.g. daboia_pla2"),
    sort: Literal["final", "binding", "stability", "coverage", "plddt", "area", "length"] = "final",
    min_binding: float | None = Query(default=None, ge=0, le=1),
    max_length: int | None = Query(default=None, ge=10, le=300),
    max_cysteines: int | None = Query(default=None, ge=0, le=20),
    min_coverage: float | None = Query(default=None, ge=0, le=1),
    limit: int = Query(default=100, ge=1, le=200),
) -> dict:
    data = atlas()
    if target is not None and not any(t["id"] == target for t in data["targets"]):
        raise HTTPException(status_code=404, detail=f"unknown target '{target}'")
    rows = []
    for c in data["candidates"]:
        if target and c["target_id"] != target:
            continue
        if min_binding is not None and c["component_scores"]["binding"] < min_binding:
            continue
        if max_length is not None and c["length"] > max_length:
            continue
        if max_cysteines is not None and c["metrics"]["cysteines"] > max_cysteines:
            continue
        if min_coverage is not None and c["component_scores"]["coverage"] < min_coverage:
            continue
        rows.append(c)

    keys = {
        "final": lambda c: c["final_score"],
        "binding": lambda c: c["component_scores"]["binding"],
        "stability": lambda c: c["component_scores"]["stability"],
        "coverage": lambda c: c["component_scores"]["coverage"],
        "plddt": lambda c: c["metrics"]["plddt"] or -1,
        "area": lambda c: c["metrics"]["interface_area"] or -1,
        "length": lambda c: c["length"],
    }
    rows.sort(key=keys[sort], reverse=True)
    return {
        "count": len(rows),
        "weights": data["weights"],
        "thresholds": data["thresholds"],
        "sort": sort,
        "candidates": rows[:limit],
    }


@app.get("/candidate/{candidate_id}", tags=["atlas"])
def candidate(candidate_id: str) -> dict:
    data = atlas()
    for c in data["candidates"]:
        if c["id"].upper() == candidate_id.upper():
            row = next((r for r in matrix()["rows"] if r["candidate_id"] == c["id"]), None)
            return {"candidate": c, "cross_reactivity": row}
    raise HTTPException(status_code=404, detail=f"unknown candidate '{candidate_id}'")


@app.get("/cross_reactivity", tags=["atlas"])
def cross_reactivity() -> dict:
    return matrix()


@app.post("/shortlist", response_model=ShortlistOut, status_code=201, tags=["shortlist"])
def create_shortlist(payload: ShortlistIn) -> ShortlistOut:
    data = atlas()
    known = {c["id"] for c in data["candidates"]}
    unknown = [cid for cid in payload.candidate_ids if cid not in known]
    if unknown:
        raise HTTPException(status_code=422, detail=f"unknown candidate ids: {unknown}")
    sid = secrets.token_urlsafe(8)
    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    expires = int(time.time()) + 30 * 86400  # DynamoDB TTL: 30 days
    record = {"id": sid, "candidate_ids": payload.candidate_ids, "created_at": created,
              "expires_at": expires}
    table = ddb_table()
    if table is not None:
        table.put_item(Item=record)
        return ShortlistOut(**record, storage="dynamodb")
    _MEMORY_STORE[sid] = record
    if len(_MEMORY_STORE) > 500:
        _MEMORY_STORE.pop(next(iter(_MEMORY_STORE)))
    return ShortlistOut(**record, storage="memory")


@app.get("/shortlist/{shortlist_id}", response_model=ShortlistOut, tags=["shortlist"])
def get_shortlist(shortlist_id: str) -> ShortlistOut:
    table = ddb_table()
    if table is not None:
        item = table.get_item(Key={"id": shortlist_id}).get("Item")
        if not item:
            raise HTTPException(status_code=404, detail="shortlist not found")
        return ShortlistOut(**item, storage="dynamodb")
    record = _MEMORY_STORE.get(shortlist_id)
    if not record:
        raise HTTPException(status_code=404, detail="shortlist not found")
    return ShortlistOut(**record, storage="memory")


@app.exception_handler(RuntimeError)
async def data_error(_request: Request, exc: RuntimeError):
    from fastapi.responses import JSONResponse

    return JSONResponse(status_code=500, content={"detail": str(exc)})


handler = Mangum(app, lifespan="off")
