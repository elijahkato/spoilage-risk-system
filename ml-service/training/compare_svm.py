"""Train a tuned SVM on exactly the same cleaned data, split and features as the Random Forest (report Section 4.5)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.svm import SVC
from app.features import CATEGORICAL_FEATURES, NUMERIC_FEATURES, add_engineered_features
from training.train import SEED, clean, make_pipeline, metrics

df, _ = clean(pd.read_csv(Path(__file__).resolve().parents[1] / "data" / "spoilage_dataset_raw.csv"))
df = add_engineered_features(df)
X, y = df[NUMERIC_FEATURES + CATEGORICAL_FEATURES], df["risk_level"]
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.20, stratify=y, random_state=SEED)
print(f"Train {len(Xtr)}  Test {len(Xte)}")
default = make_pipeline(SVC(kernel="rbf", class_weight="balanced", random_state=SEED)).fit(Xtr, ytr)
print("SVM (RBF, default settings):", metrics(yte, default.predict(Xte)))
grid = GridSearchCV(make_pipeline(SVC(kernel="rbf", class_weight="balanced", random_state=SEED)),
                    {"model__C": [0.1, 1, 10, 100], "model__gamma": ["scale", 0.1, 1, 10]},
                    cv=StratifiedKFold(5, shuffle=True, random_state=SEED), scoring="f1_weighted", n_jobs=-1).fit(Xtr, ytr)
print("SVM (RBF, tuned):", grid.best_params_, metrics(yte, grid.predict(Xte)))
