from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.responses import Response

from atlas.analytics.kpis import compare_segments, get_snapshot
from atlas.api.schemas import InvestigationRequest
from atlas.data.load import load_order_facts
from atlas.orchestration.investigator import AtlasInvestigator

app = FastAPI(
    title="Atlas Olist GenAI Engineering API", version="0.2.0",
    description="Evidence-grounded multi-agent analytics over the original Olist e-commerce dataset.",
)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"],
)
investigator = AtlasInvestigator()


@app.get("/health")
def health():
    return {"status": "ok", "service": "atlas-olist-api"}


@app.get("/api/kpis")
def kpis(window_days: int = 30, dimension: str = "customer_state"):
    if not 7 <= window_days <= 90:
        raise HTTPException(status_code=400, detail="window_days must be between 7 and 90")
    try:
        return get_snapshot(load_order_facts(), window_days, dimension)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/segments")
def segments(dimension: str = "customer_state", window_days: int = 30, limit: int = 15):
    try:
        return compare_segments(load_order_facts(), window_days, dimension, limit)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/investigate")
def investigate(request: InvestigationRequest):
    try:
        return investigator.investigate(request.question, request.window_days)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Investigation failed: {type(exc).__name__}: {exc}") from exc


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
