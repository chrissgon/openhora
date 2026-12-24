"""runtime/quotes.py is a leaf: the step engine imports it, so it brings no other module of runtime/ with it.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_quotes.py
"""
from __future__ import annotations

import ast

import standin_tree as st


def test_the_quotes_module_imports_nothing_of_the_runtime():
    tree = ast.parse((st.RUNTIME / "quotes.py").read_text(encoding="utf-8"))
    imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert imported == {"__future__", "sys"}


def test_natural_writes_gives_the_same_reading():
    assert st.load("natural_writes").unquoted('"a"') == st.load("quotes").unquoted('"a"') == "a"
