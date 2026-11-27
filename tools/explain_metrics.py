"""Show, step by step, how every reported metric is computed from the confusion matrix.

Reads ml-service/reports/metrics.json written by train.py, so the numbers always match the run you show.
"""
import json
from pathlib import Path

m = json.loads((Path(__file__).resolve().parents[1] / "ml-service" / "reports" / "metrics.json").read_text())
labels, M = m["confusion_matrix"]["labels"], m["confusion_matrix"]["matrix"]
n = sum(map(sum, M))

print("CONFUSION MATRIX (rows = actual, columns = predicted)")
print(f"{'':>8}" + "".join(f"{l:>9}" for l in labels))
for l, row in zip(labels, M):
    print(f"{l:>8}" + "".join(f"{v:>9}" for v in row))
print(f"Total test records: {n}\n")

correct = sum(M[i][i] for i in range(3))
print("1. ACCURACY = correct predictions / all predictions")
print(f"   = ({' + '.join(str(M[i][i]) for i in range(3))}) / {n} = {correct} / {n} = {correct / n:.4f}  ->  {correct / n:.1%}\n")

print("2. PER-CLASS PRECISION, RECALL AND F1")
f1s, sup = [], []
for i, l in enumerate(labels):
    tp = M[i][i]
    pred = sum(M[r][i] for r in range(3))      # column total
    act = sum(M[i])                             # row total
    p, r = tp / pred, tp / act
    f1 = 2 * p * r / (p + r)
    f1s.append(f1); sup.append(act)
    print(f"   {l}:")
    print(f"     Precision = correct {l} / all predicted {l} = {tp} / {pred} = {p:.3f}"
          f"   (when the model says {l}, how often it is right)")
    print(f"     Recall    = correct {l} / all actual {l}    = {tp} / {act} = {r:.3f}"
          f"   (of the real {l} batches, how many it caught)")
    print(f"     F1        = 2 x P x R / (P + R) = 2 x {p:.3f} x {r:.3f} / ({p:.3f} + {r:.3f}) = {f1:.3f}")
print()
wf1 = sum(f * s for f, s in zip(f1s, sup)) / n
print("3. WEIGHTED F1 = sum(F1 of class x number of records in class) / total")
print("   = (" + " + ".join(f"{f:.3f} x {s}" for f, s in zip(f1s, sup)) + f") / {n} = {wf1:.4f}")
print(f"   MACRO F1 = simple average of the three F1 scores = {sum(f1s) / 3:.4f}\n")

print("4. LOW vs HIGH CONFUSION (the most costly mistake)")
print(f"   Actual Low predicted High: {M[0][2]};  actual High predicted Low: {M[2][0]}\n")

print("5. ENGINEERED FEATURES (example: tomato, 30 C, 80 % humidity, 10 days)")
hmi = 30 * 80
print(f"   Heat-Moisture Index  = temperature x humidity = 30 x 80 = {hmi}")
print(f"   Temporal decay       = days x HMI / 1000      = 10 x {hmi} / 1000 = {10 * hmi / 1000}\n")

print("6. REPORTED BY train.py (should match the hand calculations above)")
print("  ", m["test_metrics"])
