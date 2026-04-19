"""Unit tests for ml/predictor.py  (skipped if model not trained)."""
import os, textwrap, pytest

MODEL = os.path.join(os.path.dirname(__file__), "..", "ml", "models", "rf_defect.pkl")
pytestmark = pytest.mark.skipif(
    not os.path.exists(MODEL),
    reason="Run `python -m ml.train` first."
)

from ml.predictor import DefectPredictor

CLEAN = '"""Clean."""\n\ndef add(a: int, b: int) -> int:\n    """Sum."""\n    return a + b\n'
BUGGY = ("def mega(x,y,z,w):\n    r=None\n    for i in range(x):\n"
         + "".join(f"        for j in range({i+2}):\n            r+=i*j\n" for i in range(6))
         + "    try:\n        pass\n    except:\n        pass\n    return r.value\n")


@pytest.fixture
def p(): return DefectPredictor()

@pytest.fixture
def clean_f(tmp_path):
    f = tmp_path / "c.py"; f.write_text(CLEAN); return str(f)

@pytest.fixture
def buggy_f(tmp_path):
    f = tmp_path / "b.py"; f.write_text(BUGGY); return str(f)


class TestPredict:
    def test_float(self, p, clean_f):
        assert isinstance(p.predict(clean_f), float)

    def test_range(self, p, clean_f):
        assert 0.0 <= p.predict(clean_f) <= 1.0

    def test_clean_lower(self, p, clean_f, buggy_f):
        assert p.predict(clean_f) < p.predict(buggy_f)

    def test_from_metrics(self, p):
        s = p.predict_from_metrics({"loc":50,"complexity":8,"functions":3,"nesting":3,"avg_params":2.0})
        assert 0.0 <= s <= 1.0


class TestRiskLabel:
    def test_low(self):   assert DefectPredictor.risk_label(0.20) == "LOW"
    def test_medium(self): assert DefectPredictor.risk_label(0.50) == "MEDIUM"
    def test_high(self):  assert DefectPredictor.risk_label(0.80) == "HIGH"
    def test_boundary_low_med(self): assert DefectPredictor.risk_label(0.35) == "MEDIUM"
    def test_boundary_med_high(self): assert DefectPredictor.risk_label(0.65) == "HIGH"


class TestRiskColour:
    def test_hex(self):
        for s in (0.1, 0.5, 0.9):
            c = DefectPredictor.risk_colour(s)
            assert c.startswith("#") and len(c) == 7
