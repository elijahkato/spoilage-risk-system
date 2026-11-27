"""Vercel entry point for the FastAPI ML service.

Vercel serves this file at /api/ml. Requests arrive as /api/ml/predict or
/api/ml/health; the prefix is stripped and the unchanged FastAPI app from
ml-service/app/main.py handles them. The model is loaded once per instance
and reused for every request.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ml-service"))

from app.main import app as ml_app  # noqa: E402

PREFIX = "/api/ml"


async def app(scope, receive, send):
    if scope["type"] in ("http", "websocket"):
        path = scope.get("path", "")
        if path.startswith(PREFIX):
            scope = dict(scope, path=path[len(PREFIX):] or "/", raw_path=None)
    await ml_app(scope, receive, send)
