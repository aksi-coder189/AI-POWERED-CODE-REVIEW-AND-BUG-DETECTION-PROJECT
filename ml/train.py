"""ML Model Training Script.

Trains a Random Forest classifier on the NASA KC1 defect dataset and saves
the fitted model and scaler for use by predictor.py.

Usage
-----
    python -m ml.train
    python -m ml.train --data ml/data/kc1.csv --output ml/models/

Dataset columns expected
------------------------
    loc, complexity, functions, nesting, avg_params, defective
    (defective: 0 = clean, 1 = defective)
"""
import argparse
import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split, cross_val_score, StratifiedKFold
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score, f1_score

FEATURES  = ["loc", "complexity", "functions", "nesting", "avg_params"]
TARGET    = "defective"
MODEL_DIR = os.path.join(os.path.dirname(__file__), "models")


def load_data(csv_path: str):
    if not os.path.exists(csv_path):
        raise FileNotFoundError(
            f"Dataset not found at '{csv_path}'.\n"
            "Download kc1.csv from https://github.com/klainfo/NASADefectDataset\n"
            "and place it in ml/data/kc1.csv"
        )
    df = pd.read_csv(csv_path)
    missing = [c for c in FEATURES + [TARGET] if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing columns: {missing}")
    df = df.dropna(subset=FEATURES + [TARGET])
    X  = df[FEATURES].values.astype(float)
    y  = df[TARGET].values.astype(int)
    print(f"Loaded {len(df)} samples  |  defective={y.sum()}  clean={len(y)-y.sum()}")
    return X, y


def train(csv_path: str = "ml/data/kc1.csv", output_dir: str = MODEL_DIR) -> None:
    X, y = load_data(csv_path)

    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    scaler   = StandardScaler().fit(X_tr)
    X_tr_s   = scaler.transform(X_tr)
    X_te_s   = scaler.transform(X_te)

    clf = RandomForestClassifier(
        n_estimators=300, max_depth=12, min_samples_leaf=2,
        class_weight="balanced", random_state=42, n_jobs=-1,
    )
    clf.fit(X_tr_s, y_tr)

    # ── Evaluation ─────────────────────────────────────────────────────────────
    preds = clf.predict(X_te_s)
    proba = clf.predict_proba(X_te_s)[:, 1]

    print("\n── Test-set results ──────────────────────────────")
    print(classification_report(y_te, preds, target_names=["Clean", "Defective"]))
    print("Confusion matrix:\n", confusion_matrix(y_te, preds))
    print(f"ROC-AUC : {roc_auc_score(y_te, proba):.4f}")
    print(f"F1      : {f1_score(y_te, preds):.4f}")

    cv = cross_val_score(
        clf, scaler.transform(X), y,
        cv=StratifiedKFold(5, shuffle=True, random_state=42),
        scoring="f1", n_jobs=-1,
    )
    print(f"CV F1   : {cv.mean():.4f} ± {cv.std():.4f}")

    # ── Feature importance ─────────────────────────────────────────────────────
    print("\n── Feature importances ───────────────────────────")
    for feat, imp in sorted(zip(FEATURES, clf.feature_importances_), key=lambda x: -x[1]):
        print(f"  {feat:<15} {imp:.4f}  {'█' * int(imp * 40)}")

    # ── Save ───────────────────────────────────────────────────────────────────
    os.makedirs(output_dir, exist_ok=True)
    joblib.dump(clf,    os.path.join(output_dir, "rf_defect.pkl"))
    joblib.dump(scaler, os.path.join(output_dir, "scaler.pkl"))
    print(f"\nSaved model  → {output_dir}/rf_defect.pkl")
    print(f"Saved scaler → {output_dir}/scaler.pkl")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data",   default="ml/data/kc1.csv")
    ap.add_argument("--output", default=MODEL_DIR)
    args = ap.parse_args()
    train(args.data, args.output)
