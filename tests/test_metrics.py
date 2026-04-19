"""Unit tests for analyzer/metrics.py"""
import ast, textwrap
import pytest
from analyzer.metrics import count_lines, cyclomatic_complexity, extract_metrics

SIMPLE = textwrap.dedent("""\
    def add(a, b):
        return a + b

    def divide(a, b):
        if b == 0:
            raise ValueError("zero")
        return a / b
""")

COMPLEX = textwrap.dedent("""\
    def classify(x):
        if x > 100:
            if x > 200:
                return "very high"
            return "high"
        elif x > 50:
            for i in range(x):
                if i % 2 == 0:
                    print(i)
            return "medium"
        else:
            while x < 0:
                x += 1
            return "low"
""")


@pytest.fixture
def simple_file(tmp_path):
    p = tmp_path / "simple.py"; p.write_text(SIMPLE); return str(p)

@pytest.fixture
def complex_file(tmp_path):
    p = tmp_path / "complex.py"; p.write_text(COMPLEX); return str(p)


class TestCountLines:
    def test_nonzero(self, simple_file):
        assert count_lines(simple_file) > 0

    def test_blank_excluded(self, simple_file):
        assert count_lines(simple_file) == 6   # 6 non-blank non-comment lines

    def test_comment_excluded(self, tmp_path):
        p = tmp_path / "c.py"; p.write_text("# comment\n\n"); return
        assert count_lines(str(p)) == 0


class TestCyclomaticComplexity:
    def test_base(self):
        assert cyclomatic_complexity(ast.parse("def f(): return 1")) == 1

    def test_one_if(self):
        src = "def f(x):\n    if x > 0:\n        return x\n    return -x"
        assert cyclomatic_complexity(ast.parse(src)) == 2

    def test_complex(self):
        assert cyclomatic_complexity(ast.parse(COMPLEX)) >= 6

    def test_empty(self):
        assert cyclomatic_complexity(ast.parse("")) == 1


class TestExtractMetrics:
    def test_keys(self, simple_file):
        m = extract_metrics(simple_file)
        assert set(m) == {"loc", "complexity", "functions", "nesting", "avg_params"}

    def test_functions(self, simple_file):
        assert extract_metrics(simple_file)["functions"] == 2

    def test_avg_params(self, simple_file):
        assert extract_metrics(simple_file)["avg_params"] == 2.0

    def test_nesting_complex(self, complex_file):
        assert extract_metrics(complex_file)["nesting"] >= 3

    def test_syntax_error(self, tmp_path):
        bad = tmp_path / "bad.py"; bad.write_text("def f(:\n    pass")
        with pytest.raises(SyntaxError):
            extract_metrics(str(bad))
