"""AI Suggestion Engine.

Combines regex scanning and AST inspection to produce structured bug reports
and file-level improvement suggestions.

Bug patterns detected
---------------------
null_deref        HIGH   attribute access on a potential None value
bare_except       HIGH   bare ``except:`` clause
broad_exception   MEDIUM catching generic Exception
mutable_default   MEDIUM mutable default argument (list/dict)
long_function     MEDIUM function body > MAX_FUNC_STMTS statements
deep_nesting      MEDIUM nesting depth > MAX_NESTING_DEPTH
missing_docstring LOW    public function/class without docstring
unused_variable   LOW    variable assigned but never loaded (heuristic)
print_debug       LOW    leftover print() calls
todo_comment      LOW    TODO/FIXME/HACK/XXX markers
"""
import ast
import re
from typing import Dict, List, Tuple

MAX_FUNC_STMTS  = 40
MAX_NESTING     = 4

# (bug_type, severity, regex, hint)
_PATTERNS: List[Tuple[str, str, str, str]] = [
    ("null_deref",      "HIGH",   r"\bNone\s*\.",
     "Add a None-check before accessing attributes on potentially null values."),
    ("bare_except",     "HIGH",   r"^\s*except\s*:",
     "Catch specific exception types instead of a bare 'except:' clause."),
    ("broad_exception", "MEDIUM", r"except\s+Exception\s*:",
     "Catch the most specific exception type possible."),
    ("mutable_default", "MEDIUM", r"def\s+\w+\s*\([^)]*=\s*[\[{]",
     "Use None as default; initialise the mutable object inside the function body."),
    ("print_debug",     "LOW",    r"^\s*print\s*\(",
     "Replace debug print() calls with proper logging (import logging)."),
    ("todo_comment",    "LOW",    r"#\s*(TODO|FIXME|HACK|XXX)\b",
     "Resolve outstanding TODO/FIXME/HACK markers before release."),
]

_NEST_NODES = (ast.If, ast.For, ast.While, ast.With, ast.Try,
               ast.AsyncFor, ast.AsyncWith)


# ── AST checks ────────────────────────────────────────────────────────────────

def _long_functions(tree: ast.AST) -> List[Dict]:
    out = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if len(node.body) > MAX_FUNC_STMTS:
                out.append(dict(
                    bug_type="long_function", severity="MEDIUM",
                    line_number=node.lineno,
                    description=f"Function '{node.name}' has {len(node.body)} statements "
                                f"(threshold: {MAX_FUNC_STMTS}).",
                    suggestion="Split into smaller, single-responsibility helpers.",
                    is_resolved=False,
                ))
    return out


def _missing_docstrings(tree: ast.AST) -> List[Dict]:
    out = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name.startswith("_"):
                continue
            if not ast.get_docstring(node):
                kind = "Class" if isinstance(node, ast.ClassDef) else "Function"
                out.append(dict(
                    bug_type="missing_docstring", severity="LOW",
                    line_number=node.lineno,
                    description=f"{kind} '{node.name}' is missing a docstring.",
                    suggestion=f"Add a descriptive docstring to '{node.name}'.",
                    is_resolved=False,
                ))
    return out


def _deep_nesting(tree: ast.AST) -> List[Dict]:
    out = []

    def _walk(node: ast.AST, depth: int) -> None:
        if isinstance(node, _NEST_NODES):
            depth += 1
        if depth > MAX_NESTING:
            out.append(dict(
                bug_type="deep_nesting", severity="MEDIUM",
                line_number=getattr(node, "lineno", 0),
                description=f"Control flow nested {depth} levels (threshold: {MAX_NESTING}).",
                suggestion="Use early returns, guard clauses, or extract inner blocks.",
                is_resolved=False,
            ))
            return
        for child in ast.iter_child_nodes(node):
            _walk(child, depth)

    _walk(tree, 0)
    return out


def _unused_variables(tree: ast.AST) -> List[Dict]:
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        assigned: Dict[str, int] = {}
        loaded: set = set()
        for child in ast.walk(node):
            if isinstance(child, ast.Name):
                if isinstance(child.ctx, ast.Store):
                    assigned[child.id] = child.lineno
                elif isinstance(child.ctx, ast.Load):
                    loaded.add(child.id)
        for name, lineno in assigned.items():
            if name not in loaded and not name.startswith("_"):
                out.append(dict(
                    bug_type="unused_variable", severity="LOW",
                    line_number=lineno,
                    description=f"Variable '{name}' is assigned but never used "
                                f"in '{node.name}'.",
                    suggestion=f"Remove '{name}' or prefix with '_' to signal intentional non-use.",
                    is_resolved=False,
                ))
    return out


# ── File-level suggestions ────────────────────────────────────────────────────

def _file_suggestions(tree: ast.AST) -> List[str]:
    tips: List[str] = []
    funcs = [n for n in ast.walk(tree)
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]

    unannotated = [f for f in funcs if not f.returns]
    if unannotated:
        sample = ", ".join(f"'{f.name}'" for f in unannotated[:3])
        suffix = " and others" if len(unannotated) > 3 else ""
        tips.append(f"Consider adding return-type annotations to {sample}{suffix}.")

    star_imports = [n for n in ast.walk(tree)
                    if isinstance(n, ast.ImportFrom)
                    and any(a.name == "*" for a in n.names)]
    if star_imports:
        tips.append("Avoid 'from module import *' — import only what you need.")

    magic = [n for n in ast.walk(tree)
             if isinstance(n, ast.Constant)
             and isinstance(n.value, (int, float))
             and n.value not in {0, 1, -1, 2, 100}]
    if len(magic) > 4:
        tips.append("Magic numbers detected — define them as named constants.")

    return tips


# ── Public API ────────────────────────────────────────────────────────────────

class SuggestionEngine:
    """Detects bugs and generates improvement suggestions for source files."""

    def detect_bugs(self, filepath: str) -> List[Dict]:
        """Return list of bug dicts compatible with the BugReport ORM model."""
        source = self._read(filepath)
        if source is None:
            return []

        bugs: List[Dict] = []
        lines = source.splitlines()

        # Regex patterns
        for bug_type, severity, pattern, hint in _PATTERNS:
            for i, line in enumerate(lines, start=1):
                if re.search(pattern, line):
                    bugs.append(dict(
                        bug_type=bug_type, severity=severity,
                        line_number=i,
                        description=f"[{bug_type}] line {i}: {line.strip()[:80]}",
                        suggestion=hint, is_resolved=False,
                    ))

        # AST patterns (Python only)
        if filepath.endswith(".py"):
            try:
                tree = ast.parse(source, filename=filepath)
                bugs += _long_functions(tree)
                bugs += _missing_docstrings(tree)
                bugs += _deep_nesting(tree)
                bugs += _unused_variables(tree)
            except SyntaxError:
                pass

        # Deduplicate on (type, line)
        seen, unique = set(), []
        for b in bugs:
            k = (b["bug_type"], b["line_number"])
            if k not in seen:
                seen.add(k)
                unique.append(b)

        return unique

    def generate(self, filepath: str) -> List[str]:
        """Return file-level improvement suggestions."""
        source = self._read(filepath)
        if source is None or not filepath.endswith(".py"):
            return []
        try:
            tree = ast.parse(source, filename=filepath)
        except SyntaxError:
            return ["Fix the syntax error before re-running analysis."]
        return _file_suggestions(tree)

    @staticmethod
    def _read(filepath: str):
        try:
            return open(filepath, "r", errors="ignore").read()
        except OSError:
            return None


if __name__ == "__main__":
    import sys, json
    e = SuggestionEngine()
    print(json.dumps({
        "bugs":        e.detect_bugs(sys.argv[1]),
        "suggestions": e.generate(sys.argv[1]),
    }, indent=2))
