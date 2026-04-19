"""Python static metric extractor using the built-in ast module.

Metrics returned
----------------
loc          int   non-blank, non-comment lines
complexity   int   McCabe cyclomatic complexity (whole file)
functions    int   function + method definitions
nesting      int   maximum control-flow nesting depth
avg_params   float average parameters per function
"""
import ast
from typing import Dict

_DECISION = (ast.If, ast.For, ast.While, ast.ExceptHandler,
             ast.Assert, ast.comprehension, ast.BoolOp)
_NEST     = (ast.If, ast.For, ast.While, ast.With, ast.Try,
             ast.AsyncFor, ast.AsyncWith)


def count_lines(filepath: str) -> int:
    count = 0
    with open(filepath, "r", errors="ignore") as fh:
        for line in fh:
            s = line.strip()
            if s and not s.startswith("#"):
                count += 1
    return count


def cyclomatic_complexity(tree: ast.AST) -> int:
    return 1 + sum(1 for n in ast.walk(tree) if isinstance(n, _DECISION))


def _max_nesting(node: ast.AST, depth: int = 0) -> int:
    children = list(ast.iter_child_nodes(node))
    if not children:
        return depth
    return max(
        _max_nesting(c, depth + (1 if isinstance(c, _NEST) else 0))
        for c in children
    )


def extract_metrics(filepath: str) -> Dict:
    """Parse *filepath* and return quality metrics dict.

    Raises SyntaxError if the file cannot be parsed.
    """
    source = open(filepath, "r", errors="ignore").read()
    tree   = ast.parse(source, filename=filepath)
    funcs  = [n for n in ast.walk(tree)
              if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    return {
        "loc":        count_lines(filepath),
        "complexity": cyclomatic_complexity(tree),
        "functions":  len(funcs),
        "nesting":    _max_nesting(tree),
        "avg_params": round(
            sum(len(f.args.args) for f in funcs) / len(funcs), 2
        ) if funcs else 0.0,
    }


if __name__ == "__main__":
    import sys, json
    print(json.dumps(extract_metrics(sys.argv[1]), indent=2))
