"""Train, tune and evaluate the Random Forest spoilage-risk classifier.

Steps (mirrors Chapter 3.5-3.8):
 1. Load raw data and clean it (missing / implausible values).
 2. Engineer features (HMI, temporal decay).
 3. 80/20 stratified train-test split.
 4. Pipeline: Min-Max scaling (numeric) + one-hot encoding (produce type)
    + RandomForestClassifier.
 5. Grid search over n_estimators, max_depth, min_samples_leaf with 5-fold CV.
 6. Evaluate on the held-out 20 %: accuracy, precision, recall, F1,
    confusion matrix, feature importance.
 7. Compare against baseline models and an ablation without engineered
    features.
 8. Save model + all results (JSON, CSV, PNG figures) to reports/.

Usage:  python training/train.py
"""
import json
import sys
import time
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score, precision_score,
                             recall_score)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.features import (CATEGORICAL_FEATURES, DAYS_MAX, DAYS_MIN,  # noqa: E402
                          HUMIDITY_MAX, HUMIDITY_MIN, NUMERIC_FEATURES,
                          PRODUCE_TYPES, RISK_LABELS, TEMP_MAX, TEMP_MIN,
                          add_engineered_features)

DATA = ROOT / "data" / "spoilage_dataset_raw.csv"
MODEL_DIR = ROOT / "model"
REPORTS = ROOT / "reports"
FIGS = REPORTS / "figures"
SEED = 42


def clean(df):
    log = {"raw_records": int(len(df))}
    log["missing_values"] = int(df[["temperature", "humidity", "storage_days", "produce_type"]].isna().any(axis=1).sum())
    df = df.dropna(subset=["temperature", "humidity", "storage_days", "produce_type"])
    bad = ~df["temperature"].between(TEMP_MIN, TEMP_MAX) | ~df["humidity"].between(HUMIDITY_MIN, HUMIDITY_MAX) \
        | ~df["storage_days"].between(DAYS_MIN, DAYS_MAX) | ~df["produce_type"].isin(PRODUCE_TYPES)
    log["implausible_values"] = int(bad.sum())
    df = df[~bad]
    dups = df.duplicated(subset=["produce_type", "temperature", "humidity", "storage_days"])
    log["duplicates"] = int(dups.sum())
    df = df[~dups].reset_index(drop=True)
    log["clean_records"] = int(len(df))
    return df, log


def make_pipeline(model, numeric=NUMERIC_FEATURES):
    pre = ColumnTransformer([
        ("num", MinMaxScaler(), numeric),
        ("cat", OneHotEncoder(categories=[PRODUCE_TYPES], handle_unknown="ignore"), CATEGORICAL_FEATURES),
    ])
    return Pipeline([("preprocess", pre), ("model", model)])


def metrics(y_true, y_pred):
    return {
        "accuracy": round(accuracy_score(y_true, y_pred), 4),
        "precision_weighted": round(precision_score(y_true, y_pred, average="weighted"), 4),
        "recall_weighted": round(recall_score(y_true, y_pred, average="weighted"), 4),
        "f1_weighted": round(f1_score(y_true, y_pred, average="weighted"), 4),
        "f1_macro": round(f1_score(y_true, y_pred, average="macro"), 4),
    }


def main():
    FIGS.mkdir(parents=True, exist_ok=True)
    MODEL_DIR.mkdir(exist_ok=True)

    raw = pd.read_csv(DATA)
    df, clean_log = clean(raw)
    df = add_engineered_features(df)
    df.to_csv(ROOT / "data" / "spoilage_dataset_clean.csv", index=False)
    print("Cleaning:", clean_log)

    X = df[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    y = df["risk_level"]
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.20, stratify=y, random_state=SEED)

    # ---- Hyperparameter tuning --------------------------------------------
    grid = {
        "model__n_estimators": [100, 200, 300],
        "model__max_depth": [None, 10, 15, 20],
        "model__min_samples_leaf": [1, 2, 4],
    }
    rf = make_pipeline(RandomForestClassifier(random_state=SEED, class_weight="balanced", n_jobs=-1))
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    search = GridSearchCV(rf, grid, cv=cv, scoring="f1_weighted", n_jobs=-1)
    t0 = time.time()
    search.fit(X_tr, y_tr)
    tune_seconds = time.time() - t0
    best = search.best_estimator_
    print("Best params:", search.best_params_, "CV F1:", round(search.best_score_, 4))

    cv_table = pd.DataFrame(search.cv_results_)[
        ["param_model__n_estimators", "param_model__max_depth", "param_model__min_samples_leaf",
         "mean_test_score", "std_test_score", "rank_test_score"]].sort_values("rank_test_score")
    cv_table.to_csv(REPORTS / "grid_search_results.csv", index=False)

    # ---- Held-out evaluation ----------------------------------------------
    t0 = time.time()
    y_pred = best.predict(X_te)
    infer_ms_per_record = (time.time() - t0) / len(X_te) * 1000
    test_metrics = metrics(y_te, y_pred)
    report = classification_report(y_te, y_pred, labels=RISK_LABELS, output_dict=True)
    per_class = {c: {k: round(report[c][k], 4) for k in ["precision", "recall", "f1-score", "support"]} for c in RISK_LABELS}
    cm = confusion_matrix(y_te, y_pred, labels=RISK_LABELS)
    print("Test metrics:", test_metrics)
    print(classification_report(y_te, y_pred, labels=RISK_LABELS))

    # Per-crop accuracy
    per_crop = {}
    for crop in PRODUCE_TYPES:
        m = X_te["produce_type"] == crop
        per_crop[crop] = round(accuracy_score(y_te[m], y_pred[m]), 4)

    # ---- Feature importance -----------------------------------------------
    names = best.named_steps["preprocess"].get_feature_names_out()
    names = [n.replace("num__", "").replace("cat__", "") for n in names]
    imp = pd.Series(best.named_steps["model"].feature_importances_, index=names).sort_values(ascending=False)
    imp.round(4).to_csv(REPORTS / "feature_importance.csv", header=["importance"])

    # ---- Baselines --------------------------------------------------------
    baselines = {
        "Logistic Regression": LogisticRegression(max_iter=2000, class_weight="balanced"),
        "Decision Tree": DecisionTreeClassifier(random_state=SEED, class_weight="balanced"),
        "K-Nearest Neighbours (k=7)": KNeighborsClassifier(n_neighbors=7),
    }
    comparison = {"Random Forest (tuned)": test_metrics}
    for name, model in baselines.items():
        p = make_pipeline(model).fit(X_tr, y_tr)
        comparison[name] = metrics(y_te, p.predict(X_te))

    # Ablation: Random Forest without the engineered features
    base_numeric = ["temperature", "humidity", "storage_days"]
    rf_plain = make_pipeline(RandomForestClassifier(random_state=SEED, class_weight="balanced", n_jobs=-1,
                                                    **{k.replace("model__", ""): v for k, v in search.best_params_.items()}),
                             numeric=base_numeric)
    rf_plain.fit(X_tr[base_numeric + CATEGORICAL_FEATURES], y_tr)
    comparison["Random Forest (no HMI / decay features)"] = metrics(
        y_te, rf_plain.predict(X_te[base_numeric + CATEGORICAL_FEATURES]))
    pd.DataFrame(comparison).T.to_csv(REPORTS / "model_comparison.csv")

    # ---- Figures ----------------------------------------------------------
    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    im = ax.imshow(cm, cmap="Greens")
    ax.set_xticks(range(3), RISK_LABELS); ax.set_yticks(range(3), RISK_LABELS)
    ax.set_xlabel("Predicted risk"); ax.set_ylabel("Actual risk")
    ax.set_title("Confusion matrix (test set, n=%d)" % len(y_te))
    for i in range(3):
        for j in range(3):
            ax.text(j, i, cm[i, j], ha="center", va="center",
                    color="white" if cm[i, j] > cm.max() / 2 else "black", fontsize=12)
    fig.colorbar(im, ax=ax, fraction=0.046); fig.tight_layout()
    fig.savefig(FIGS / "confusion_matrix.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.5, 4))
    imp.iloc[::-1].plot.barh(ax=ax, color="#2f7d4f")
    ax.set_xlabel("Mean decrease in impurity"); ax.set_title("Random Forest feature importance")
    fig.tight_layout(); fig.savefig(FIGS / "feature_importance.png", dpi=200); plt.close(fig)

    comp = pd.DataFrame(comparison).T[["accuracy", "f1_weighted"]]
    fig, ax = plt.subplots(figsize=(7.5, 4))
    comp.plot.barh(ax=ax, color=["#2f7d4f", "#a3c9a8"])
    ax.set_xlim(0, 1); ax.set_xlabel("Score"); ax.set_title("Model comparison on the test set")
    ax.legend(["Accuracy", "Weighted F1"], loc="lower right"); fig.tight_layout()
    fig.savefig(FIGS / "model_comparison.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 4))
    pd.crosstab(df["produce_type"], df["risk_level"])[RISK_LABELS].plot.bar(
        ax=ax, color=["#2e9e5b", "#e0a526", "#d64545"])
    ax.set_xlabel("Produce type"); ax.set_ylabel("Records"); ax.set_title("Class distribution by produce type")
    plt.xticks(rotation=0); fig.tight_layout(); fig.savefig(FIGS / "class_distribution.png", dpi=200); plt.close(fig)

    # ---- Save model + metadata --------------------------------------------
    joblib.dump(best, MODEL_DIR / "spoilage_rf.joblib")
    results = {
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "versions": {"python": sys.version.split()[0], "scikit_learn": sklearn.__version__,
                     "pandas": pd.__version__, "numpy": np.__version__},
        "cleaning": clean_log,
        "split": {"train": int(len(X_tr)), "test": int(len(X_te)), "test_size": 0.20, "stratified": True},
        "class_distribution": df["risk_level"].value_counts().to_dict(),
        "features": NUMERIC_FEATURES + CATEGORICAL_FEATURES,
        "grid_search": {"param_grid": {k.replace("model__", ""): [str(v) for v in vals] for k, vals in grid.items()},
                        "cv_folds": 5, "scoring": "f1_weighted", "combinations": len(cv_table),
                        "best_params": {k.replace("model__", ""): v for k, v in search.best_params_.items()},
                        "best_cv_f1_weighted": round(search.best_score_, 4),
                        "tuning_seconds": round(tune_seconds, 1)},
        "test_metrics": test_metrics,
        "per_class": per_class,
        "per_crop_accuracy": per_crop,
        "confusion_matrix": {"labels": RISK_LABELS, "matrix": cm.tolist()},
        "feature_importance": imp.round(4).to_dict(),
        "model_comparison": comparison,
        "batch_inference_ms_per_record": round(infer_ms_per_record, 4),
    }
    (REPORTS / "metrics.json").write_text(json.dumps(results, indent=2, default=str))
    print("Saved model and reports.")


if __name__ == "__main__":
    main()
