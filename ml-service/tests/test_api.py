import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.features import add_engineered_features
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_engineered_features():
    df = add_engineered_features(pd.DataFrame([{"temperature": 30.0, "humidity": 80.0, "storage_days": 10}]))
    assert df["hmi"].iloc[0] == 2400.0
    assert df["temporal_decay"].iloc[0] == 24.0


def test_predict_returns_valid_class(client):
    r = client.post("/predict", json={"produce_type": "tomato", "temperature": 25, "humidity": 80, "storage_days": 3})
    assert r.status_code == 200
    body = r.json()
    assert body["risk_level"] in {"Low", "Medium", "High"}
    assert abs(sum(body["probabilities"].values()) - 1) < 1e-3


def test_fresh_tomato_in_cold_store_is_low_risk(client):
    r = client.post("/predict", json={"produce_type": "tomato", "temperature": 13, "humidity": 92, "storage_days": 1})
    assert r.json()["risk_level"] == "Low"


def test_old_tomato_in_hot_humid_store_is_high_risk(client):
    r = client.post("/predict", json={"produce_type": "tomato", "temperature": 34, "humidity": 90, "storage_days": 12})
    assert r.json()["risk_level"] == "High"


@pytest.mark.parametrize("payload", [
    {"produce_type": "banana", "temperature": 25, "humidity": 80, "storage_days": 3},
    {"produce_type": "yam", "temperature": 90, "humidity": 80, "storage_days": 3},
    {"produce_type": "yam", "temperature": 25, "humidity": 120, "storage_days": 3},
    {"produce_type": "yam", "temperature": 25, "humidity": 80, "storage_days": -1},
    {"produce_type": "yam", "temperature": 25, "humidity": 80},
])
def test_invalid_input_rejected(client, payload):
    assert client.post("/predict", json=payload).status_code == 422


def test_latency_under_two_seconds(client):
    r = client.post("/predict", json={"produce_type": "yam", "temperature": 28, "humidity": 75, "storage_days": 40})
    assert r.json()["inference_ms"] < 2000


def test_risk_never_falls_as_storage_time_grows(client):
    """Spoilage is irreversible: more days under the same conditions cannot lower the risk."""
    order = {"Low": 0, "Medium": 1, "High": 2}
    for crop, t, h in [("tomato", 29.2, 70), ("yam", 8, 90), ("pepper", 8, 70), ("onion", 25, 60)]:
        last = -1
        for d in [0, 3, 7, 14, 30, 60, 120, 200, 365]:
            r = client.post("/predict", json={"produce_type": crop, "temperature": t, "humidity": h, "storage_days": d})
            assert r.status_code == 200
            lvl = order[r.json()["risk_level"]]
            assert lvl >= last, (crop, t, h, d)
            last = lvl
