"""Shared feature definitions used by both training and the live API.

Keeping this in one module guarantees the model sees exactly the same
features at prediction time as it saw during training.
"""
import pandas as pd

PRODUCE_TYPES = ["tomato", "pepper", "yam", "onion", "potato"]

# Plausibility limits used for data cleaning and API input validation.
TEMP_MIN, TEMP_MAX = -5.0, 50.0      # deg C
HUMIDITY_MIN, HUMIDITY_MAX = 0.0, 100.0  # % RH
DAYS_MIN, DAYS_MAX = 0, 365

RAW_FEATURES = ["produce_type", "temperature", "humidity", "storage_days"]
NUMERIC_FEATURES = ["temperature", "humidity", "storage_days", "hmi", "temporal_decay"]
CATEGORICAL_FEATURES = ["produce_type"]
RISK_LABELS = ["Low", "Medium", "High"]


def add_engineered_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add the two engineered features described in Chapter 3.6.

    hmi            Heat-Moisture Index = temperature x relative humidity.
    temporal_decay Cumulative exposure = storage_days x HMI / 1000, so that
                   long storage under moderate conditions and short storage
                   under harsh conditions can both register as risky.
    """
    out = df.copy()
    out["hmi"] = out["temperature"] * out["humidity"]
    out["temporal_decay"] = out["storage_days"] * out["hmi"] / 1000.0
    return out


RISK_ORDER = ["Low", "Medium", "High"]


def time_consistent_predict(model, request: dict):
    """Predict risk for one batch, enforcing that risk never falls as storage time grows.

    Spoilage is irreversible: under the same temperature and humidity, a batch
    cannot be less at risk after more days in store. A Random Forest has no
    built-in notion of this, so the model is asked about every day from 0 up to
    the requested day and the highest risk level reached so far is returned.
    Returns (risk, confidence, probabilities_for_requested_day, rule_applied).
    """
    days = int(request["storage_days"])
    grid = pd.DataFrame([{**request, "storage_days": d} for d in range(days + 1)])
    grid = add_engineered_features(grid)
    proba = model.predict_proba(grid[NUMERIC_FEATURES + CATEGORICAL_FEATURES])
    classes = list(model.classes_)
    order = [classes.index(c) for c in RISK_ORDER]
    levels = proba[:, order].argmax(axis=1)            # 0 = Low, 1 = Medium, 2 = High
    today = int(levels[-1])
    worst_day = int(levels.argmax())                     # first day the highest level was reached
    worst = int(levels[worst_day])
    probs = {c: round(float(p), 4) for c, p in zip(classes, proba[-1])}
    if worst > today:
        risk = RISK_ORDER[worst]
        confidence = round(float(proba[worst_day, order[worst]]), 4)
        return risk, confidence, probs, True
    risk = RISK_ORDER[today]
    return risk, probs[risk], probs, False
