# Results pack for Chapter Four (measured, not illustrative)

Every figure below comes from actually running `train.py`, the test suites and the performance test on 6 Nov 2026.
If you re-run training (e.g. in Colab), the numbers can shift slightly because of library versions. Use the numbers
from your final run (they are printed in notebook Section 4 and saved in `ml-service/reports/metrics.json`).

## 4.2 Implementation environment (actual versions)

| Component | Version / service |
|---|---|
| Python | 3.13 (Colab uses its own 3.x) |
| scikit-learn / pandas / NumPy | 1.9.1 / 3.0.5 / 2.5.3 |
| FastAPI + Uvicorn | ML microservice |
| Node.js | 22 |
| Express / Mongoose / jsonwebtoken / bcryptjs | 5.3 / 9.12 / 9.0 / 3.0 |
| React / Vite / Tailwind CSS / Recharts | 19.3 / 8.3 / 4.3 / 3.10 |
| Database | MongoDB (Atlas for hosting); in-memory store for automated tests |
| Testing | pytest (ML service), Jest + Supertest (backend), Playwright (UI screenshots) |
| Hosting | Google Colab (submission), Hugging Face Spaces Docker (presentation) |

## Dataset (replaces the "consolidated global dataset" wording in 3.4)

- Synthetic dataset of 5,200 records simulated from FAO (López Camelo, 2004) storage conditions and Kader (2002)
  temperature/chilling relationships. Five crops: tomato, pepper, yam, onion, Irish potato.
- Inputs: produce type, temperature (°C), relative humidity (%), storage days.
- Label: fraction of expected storage life consumed. Below 0.50 is Low, 0.50–0.90 is Medium, 0.90 and above is High.
- Hidden batch variability (log-normal multiplier, σ = 0.18) keeps the task from being perfectly predictable.

| Cleaning step | Records |
|---|---|
| Raw records | 5,200 |
| Removed: missing values | 39 |
| Removed: implausible values (e.g. RH 130 %, 85 °C, negative days) | 117 |
| Removed: duplicates | 3 |
| **Clean records** | **5,041** |

Class distribution after cleaning: High 2,080 · Low 1,523 · Medium 1,438.
Split: 4,032 training / 1,009 test (80/20, stratified).

## 4.4 Model implementation

- Pipeline: Min-Max scaling (numeric) + one-hot encoding (produce type) + RandomForestClassifier (`class_weight="balanced"`).
- Engineered features: HMI = temperature × humidity; temporal decay = storage days × HMI / 1000.
- Grid search: n_estimators {100, 200, 300} × max_depth {None, 10, 15, 20} × min_samples_leaf {1, 2, 4} = 36 combinations,
  5-fold stratified CV, scoring = weighted F1. Took 86 s.
- **Best: n_estimators = 100, max_depth = 15, min_samples_leaf = 2, random_state = 42. CV weighted F1 = 0.8145 (±0.013).**

## 4.5 Model evaluation (held-out test set, n = 1,009)

| Metric | Value |
|---|---|
| Accuracy | 81.86 % |
| Weighted precision | 82.05 % |
| Weighted recall | 81.86 % |
| Weighted F1 | 81.94 % |
| Macro F1 | 81.23 % |

| Risk class | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| Low | 0.911 | 0.875 | 0.893 | 305 |
| Medium | 0.678 | 0.694 | 0.686 | 288 |
| High | 0.853 | 0.863 | 0.858 | 416 |

Confusion matrix (rows = actual, columns = predicted, order Low / Medium / High):

|  | Low | Medium | High |
|---|---|---|---|
| **Low** | 267 | 38 | 0 |
| **Medium** | 26 | 200 | 62 |
| **High** | 0 | 57 | 359 |

Key observation: **no Low batch was ever predicted High, and no High batch was ever predicted Low.** All errors are
between neighbouring classes, and Medium is the hardest class.

Accuracy by crop: pepper 85.2 %, onion 83.6 %, potato 81.4 %, tomato 81.3 %, yam 78.4 %.

Feature importance: temporal decay 0.239, storage days 0.209, humidity 0.158, temperature 0.154, HMI 0.107,
produce type (one-hot) about 0.024–0.029 each.

### Comparison with other models (same split)

| Model | Accuracy | Weighted F1 |
|---|---|---|
| **Random Forest (tuned)** | **0.819** | **0.819** |
| Decision Tree | 0.749 | 0.750 |
| K-Nearest Neighbours (k=7) | 0.689 | 0.683 |
| Logistic Regression | 0.638 | 0.630 |
| Random Forest without HMI / decay features | 0.790 | 0.791 |

The engineered features add about 3 percentage points, which supports the feature-engineering rationale in 3.6.

Figures: `ml-service/reports/figures/` holds confusion_matrix.png, feature_importance.png, model_comparison.png and
class_distribution.png.

## 4.6 System testing

| Test level | Tool | Tests | Result |
|---|---|---|---|
| Unit + API (ML service) | pytest | 11 (health, feature maths, valid prediction, known Low/High cases, 5 invalid inputs, latency) | 11 passed |
| Unit (backend) | Jest | 9 (6 validation cases, schema enums/ranges, email normalisation, valid input) | all passed |
| Integration (backend) | Jest + Supertest | 7 (register/login/profile, duplicate/weak/wrong password, token required, full prediction workflow with alerts and acknowledgement, invalid input blocked before ML call, 502 when ML service down, users isolated from each other's history) | all passed |
| End-to-end UI | Playwright | Register → validation errors → 8 predictions → dashboard → history; desktop and Pixel 7 phone | passed, no horizontal scrolling on mobile |
| User acceptance | Not yet done | Do this with 3–5 real users (storage managers/farmers/classmates) and report what they said | **you must run this yourself** |

### Performance test (200 end-to-end requests through browser API → Node → FastAPI → store)

| Scenario | Mean | Median | 95th percentile | Max | Within 2 s |
|---|---|---|---|---|---|
| Sequential | 32.4 ms | 31.7 ms | 35.6 ms | 49.2 ms | 200/200 |
| 20 concurrent users | 479 ms | 481 ms | 544 ms | 554 ms | 200/200 (≈40 requests/s) |

Requirement 3.2.2 (prediction within ~2 s) is met. Note that this was measured on the development machine. Hosted
response times will be higher because of network latency.

## 4.7 Sample outputs (screenshots in `docs/screenshots/`)

| Input | Prediction |
|---|---|
| Tomato, 13 °C, 92 % RH, 2 days (cold room) | Low |
| Tomato, 33 °C, 88 % RH, 9 days (open market) | High (94 %) |
| Pepper, 29 °C, 70 % RH, 5 days | High |
| Yam, 27 °C, 72 % RH, 40 days | Medium |
| Onion, 31 °C, 85 % RH, 60 days | High |
| Irish potato, 18 °C, 90 % RH, 20 days | Low |
| Pepper, 10 °C, 92 % RH, 3 days | Low |
| Yam, 30 °C, 92 % RH, 90 days | High |

## Things in Chapters 1–3 that now differ from what was built (fix before final submission)

1. 3.4 says the data is "historical storage logs" from "consolidated global agricultural data". It is a **synthetic,
   literature-based** dataset. Say so plainly and list it as a limitation in 1.6 and 5.4.
2. 3.2.1 mentions "early-warning notifications". These are implemented as **in-app alerts** on the dashboard
   (Red Alert / Warning / Safe, with acknowledgement), not SMS or email.
3. 3.2.2's 99 % uptime is a design target. It was not measured.
4. Figures 3.1 and 3.2 are still empty placeholders, so the architecture and use case diagrams need to be drawn.
5. Crops covered: tomato, pepper, yam, onion, Irish potato.
