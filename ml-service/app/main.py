"""FastAPI microservice that serves the trained Random Forest model.

Endpoints
  GET  /health   service status and model metadata
  POST /predict  classify one batch of stored produce

Run locally:  uvicorn app.main:app --port 8000
"""
import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import joblib
import pandas as pd
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app.features import (CATEGORICAL_FEATURES, NUMERIC_FEATURES, add_engineered_features,
                          time_consistent_predict)

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = Path(os.getenv("MODEL_PATH", ROOT / "model" / "spoilage_rf.joblib"))
METRICS_PATH = ROOT / "reports" / "metrics.json"
# Optional shared secret so only the Node backend can call this service.
SERVICE_KEY = os.getenv("ML_SERVICE_KEY", "")

state = {}

ADVICE = {
    "Low": "Storage conditions are acceptable. Continue routine monitoring.",
    "Medium": "Spoilage risk is building. Inspect the batch, improve ventilation or cooling, and plan to sell or process soon.",
    "High": "Spoilage is likely. Sort the batch, remove damaged produce, and sell, process or move it to cooler storage immediately.",
}


def load_model():
    """Load the trained pipeline once per process; every request reuses it."""
    t0 = time.perf_counter()
    state["model"] = joblib.load(MODEL_PATH)
    state["meta"] = json.loads(METRICS_PATH.read_text()) if METRICS_PATH.exists() else {}
    state["loaded_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    state["load_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    print(f"[ml-service] Model loaded once from {MODEL_PATH.name} in {state['load_ms']} ms "
          f"(trained {state['meta'].get('trained_at', 'unknown')}); reused for every request", flush=True)


def ensure_model():
    # Serverless hosts (Vercel) may not run start-up events, so load on first use.
    if "model" not in state:
        load_model()


@asynccontextmanager
async def lifespan(_app):
    # Load once at start-up so each request only pays for inference.
    load_model()
    yield
    state.clear()


app = FastAPI(title="Spoilage Risk ML Service", version="1.0.0", lifespan=lifespan)


class PredictRequest(BaseModel):
    produce_type: Literal["tomato", "pepper", "yam", "onion", "potato"]
    temperature: float = Field(..., ge=-5, le=50, description="Ambient temperature in deg C")
    humidity: float = Field(..., ge=0, le=100, description="Relative humidity in %")
    storage_days: int = Field(..., ge=0, le=365, description="Days in storage so far")


class PredictResponse(BaseModel):
    risk_level: Literal["Low", "Medium", "High"]
    confidence: float
    time_rule_applied: bool = False
    probabilities: dict
    hmi: float
    temporal_decay: float
    advice: str
    model_version: str
    inference_ms: float


@app.get("/health")
def health():
    ensure_model()
    meta = state.get("meta", {})
    return {
        "status": "ok" if "model" in state else "model_not_loaded",
        "model": "RandomForestClassifier",
        "trained_at": meta.get("trained_at"),
        "test_accuracy": meta.get("test_metrics", {}).get("accuracy"),
        "model_loaded_at": state.get("loaded_at"),
        "model_load_ms": state.get("load_ms"),
    }


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest, x_service_key: str | None = Header(default=None)):
    if SERVICE_KEY and x_service_key != SERVICE_KEY:
        raise HTTPException(status_code=401, detail="Invalid service key")
    ensure_model()
    t0 = time.perf_counter()
    row = add_engineered_features(pd.DataFrame([req.model_dump()]))
    risk, confidence, probs, rule_applied = time_consistent_predict(state["model"], req.model_dump())
    return PredictResponse(
        risk_level=risk,
        confidence=confidence,
        time_rule_applied=rule_applied,
        probabilities=probs,
        hmi=round(float(row["hmi"].iloc[0]), 2),
        temporal_decay=round(float(row["temporal_decay"].iloc[0]), 2),
        advice=ADVICE[risk],
        model_version=state.get("meta", {}).get("trained_at", "unknown"),
        inference_ms=round((time.perf_counter() - t0) * 1000, 2),
    )
