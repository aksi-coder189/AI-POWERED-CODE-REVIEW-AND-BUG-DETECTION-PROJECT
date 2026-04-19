"""Defect Predictor — inference wrapper for the trained Random Forest model.

Usage
-----
    from ml.predictor import DefectPredictor

    p     = DefectPredictor()
    score = p.predict("path/to/file.py")   # float in [0, 1]
    risk  = p.risk_label(score)            # "LOW" | "MEDIUM" | "HIGH"
"""
import os
import joblib
import numpy as np
from analyzer.metrics import extract_metrics

_DIR         = os.path.join(os.path.dirname(__file__), "models")
MODEL_PATH   = os.path.join(_DIR, "rf_defect.pkl")
SCALER_PATH  = os.path.join(_DIR, "scaler.pkl")
FEATURES     = ["loc", "complexity", "functions", "nesting", "avg_params"]
LOW_TH, MED_TH = 0.35, 0.65


class DefectPredictor:
    """Wraps the trained sklearn model for single-file inference."""

    def __init__(self) -> None:
        for p in (MODEL_PATH, SCALER_PATH):
            if not os.path.exists(p):
                raise FileNotFoundError(
                    f"Model file not found: '{p}'\n"
                    "Run `python -m ml.train` first."
                )
        self.model  = joblib.load(MODEL_PATH)
        self.scaler = joblib.load(SCALER_PATH)

    def predict(self, filepath: str) -> float:
        """Return defect probability in [0, 1] for the given Python file."""
        m        = extract_metrics(filepath)
        X        = np.array([[m.get(k, 0.0) for k in FEATURES]])
        prob     = self.model.predict_proba(self.scaler.transform(X))[0][1]
        return round(float(prob), 4)

    def predict_from_metrics(self, metrics: dict) -> float:
        """Predict directly from a pre-computed metrics dict (C++ support)."""
        X    = np.array([[metrics.get(k, 0.0) for k in FEATURES]])
        prob = self.model.predict_proba(self.scaler.transform(X))[0][1]
        return round(float(prob), 4)

    @staticmethod
    def risk_label(score: float) -> str:
        if score < LOW_TH:  return "LOW"
        if score < MED_TH:  return "MEDIUM"
        return "HIGH"

    @staticmethod
    def risk_colour(score: float) -> str:
        if score < LOW_TH:  return "#22c55e"
        if score < MED_TH:  return "#f59e0b"
        return "#ef4444"


if __name__ == "__main__":
    import sys, json
    p = DefectPredictor()
    s = p.predict(sys.argv[1])
    print(json.dumps({"file": sys.argv[1], "score": s, "risk": p.risk_label(s)}, indent=2))
