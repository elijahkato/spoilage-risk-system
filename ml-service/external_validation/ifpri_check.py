"""Consistency check against Salaudeen et al. (2026), IFPRI Discussion Paper 2411 (report Section 4.5.2).

Observed tomato mass loss after 24 days: room 85.45 %, evaporative cooler 63.79 %, solar cold room 42.66 %.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import joblib
from app.features import time_consistent_predict

m = joblib.load(Path(__file__).resolve().parents[1] / "model" / "spoilage_rf.joblib")
m = m["pipeline"] if isinstance(m, dict) else m
conditions = {"Room temperature": (29.19, 69.84, "85.45 %"), "Evaporative cooler": (17.24, 83.91, "63.79 %"),
              "Solar cold room": (10.45, 86.0, "42.66 %")}
print(f"{'Condition':20s} {'Observed loss':>13s}  First Medium  First High   Day-by-day (L/M/H, days 0-24)")
for name, (t, h, loss) in conditions.items():
    seq = [time_consistent_predict(m, dict(produce_type="tomato", temperature=t, humidity=h, storage_days=d))[0] for d in range(25)]
    fm = next((d for d, r in enumerate(seq) if r != "Low"), None)
    fh = next((d for d, r in enumerate(seq) if r == "High"), None)
    print(f"{name:20s} {loss:>13s}  {str(fm):>12s}  {str(fh):>10s}   {''.join(r[0] for r in seq)}")
