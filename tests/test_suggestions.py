"""Unit tests for ai/suggestions.py"""
import textwrap, pytest
from ai.suggestions import SuggestionEngine

BARE_EXCEPT = textwrap.dedent("""\
    def risky():
        try:
            x = int(input())
        except:
            pass
""")

MUTABLE_DEFAULT = "def add_item(item, lst=[]):\n    lst.append(item)\n    return lst\n"
NULL_DEREF      = "result = None\nprint(None.value)\n"
PRINT_DEBUG     = "def process(data):\n    print(data)\n    return data * 2\n"
LONG_FUNC       = "def big(x):\n" + "".join(f"    x += {i}\n" for i in range(50)) + "    return x\n"
CLEAN           = '"""Clean module."""\n\n\ndef greet(name: str) -> str:\n    """Greeting."""\n    return f"Hello {name}"\n'


@pytest.fixture
def engine(): return SuggestionEngine()

def _file(tmp_path, name, content):
    p = tmp_path / name; p.write_text(content); return str(p)


class TestDetectBugs:
    def test_returns_list(self, engine, tmp_path):
        assert isinstance(engine.detect_bugs(_file(tmp_path, "c.py", CLEAN)), list)

    def test_bare_except(self, engine, tmp_path):
        bugs = engine.detect_bugs(_file(tmp_path, "b.py", BARE_EXCEPT))
        assert any(b["bug_type"] == "bare_except" for b in bugs)

    def test_mutable_default(self, engine, tmp_path):
        bugs = engine.detect_bugs(_file(tmp_path, "m.py", MUTABLE_DEFAULT))
        assert any(b["bug_type"] == "mutable_default" for b in bugs)

    def test_null_deref(self, engine, tmp_path):
        bugs = engine.detect_bugs(_file(tmp_path, "n.py", NULL_DEREF))
        assert any(b["bug_type"] == "null_deref" for b in bugs)

    def test_print_debug(self, engine, tmp_path):
        bugs = engine.detect_bugs(_file(tmp_path, "p.py", PRINT_DEBUG))
        assert any(b["bug_type"] == "print_debug" for b in bugs)

    def test_long_function(self, engine, tmp_path):
        bugs = engine.detect_bugs(_file(tmp_path, "l.py", LONG_FUNC))
        assert any(b["bug_type"] == "long_function" for b in bugs)

    def test_clean_no_high_bugs(self, engine, tmp_path):
        bugs = engine.detect_bugs(_file(tmp_path, "ok.py", CLEAN))
        assert all(b["severity"] != "HIGH" for b in bugs)

    def test_required_keys(self, engine, tmp_path):
        bugs = engine.detect_bugs(_file(tmp_path, "b2.py", BARE_EXCEPT))
        required = {"bug_type", "severity", "line_number", "description", "suggestion", "is_resolved"}
        for b in bugs:
            assert required.issubset(b.keys())

    def test_no_duplicates(self, engine, tmp_path):
        bugs = engine.detect_bugs(_file(tmp_path, "b3.py", BARE_EXCEPT))
        keys = [(b["bug_type"], b["line_number"]) for b in bugs]
        assert len(keys) == len(set(keys))

    def test_missing_file(self, engine):
        assert engine.detect_bugs("/no/such/file.py") == []


class TestGenerate:
    def test_returns_list(self, engine, tmp_path):
        assert isinstance(engine.generate(_file(tmp_path, "c.py", CLEAN)), list)

    def test_cpp_returns_empty(self, engine, tmp_path):
        assert engine.generate(_file(tmp_path, "f.cpp", "int main(){return 0;}")) == []

    def test_missing_file(self, engine):
        assert engine.generate("/no/file.py") == []

    def test_strings(self, engine, tmp_path):
        for tip in engine.generate(_file(tmp_path, "c2.py", CLEAN)):
            assert isinstance(tip, str)
