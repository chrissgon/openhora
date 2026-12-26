"""The logs of the local service and of the MCP server keep no words of the content in an error (RUN-OUT-3): an error nobody expected is its type and
place, and so is the one behind it (runtime/error_place.py).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_service_log_without_content.py
"""
from __future__ import annotations

import ast
import errno
import re

import standin_tree as st

ops = st.load("ops")
ops_core = st.load("ops_core")

MARK = "Zanzibar"                    # planted in a message, in the error behind it and in a path: it must be in no log and no answer
THIS = "test_service_log_without_content.py"


def error_place():
    return st.load("error_place")


def raised(fn) -> BaseException:
    try:
        fn()
    except BaseException as e:
        return e
    raise AssertionError("nothing was raised")


def chained():
    try:
        raise KeyError(f"{MARK} cause")
    except KeyError as cause:
        raise RuntimeError(f"the invoice of {MARK}") from cause


def by_context():
    try:
        raise KeyError(f"{MARK} context")
    except KeyError:
        raise ValueError(f"plain {MARK}")


def from_none():
    try:
        raise KeyError(f"{MARK} hidden")
    except KeyError:
        raise ValueError("plain") from None


def a_missing_file():
    open(f"/nowhere/{MARK}/note.md")


# --- the leaf ---------------------------------------------------------------------------------------------------------


def test_a_place_is_the_type_and_the_last_calls_and_never_the_message():
    def down(n):
        if n:
            down(n - 1)
        else:
            raise KeyError(MARK)

    said = error_place().place(raised(lambda: down(12)))
    assert re.fullmatch(rf"KeyError at ({THIS}:\d+ > ){{7}}{THIS}:\d+", said), said      # eight calls, as ops_core.place named them
    said = error_place().place(raised(a_missing_file))
    assert re.fullmatch(rf"FileNotFoundError ENOENT at {THIS}:\d+( > {THIS}:\d+)+", said) and MARK not in said, said
    assert error_place().place(KeyError(MARK)) == "KeyError"                              # never raised: no call to name
    assert error_place().place(OSError(errno.ENOSPC, MARK)) == "OSError ENOSPC"


def test_a_trail_names_the_error_behind_by_raise_from_and_by_context_and_respects_from_none():
    for make, expected in ((chained, ("RuntimeError", "KeyError")), (by_context, ("ValueError", "KeyError")), (from_none, ("ValueError",))):
        said = error_place().trail(raised(make))
        assert [part.split()[0] for part in said.split("; from ")] == list(expected), said
        assert all(f" at {THIS}:" in part for part in said.split("; from ")), said
        assert MARK not in said and "\n" not in said, said


def test_an_error_behind_that_is_false_to_a_test_of_truth_is_still_named():
    class Empty(Exception):
        def __len__(self):
            return 0

    error = RuntimeError(MARK)
    error.__cause__ = Empty(MARK)
    assert error_place().trail(error) == "RuntimeError; from Empty"


def test_a_trail_of_a_chain_that_loops_or_of_an_endless_recursion_is_bounded():
    first, second = KeyError(MARK), ValueError(MARK)
    first.__cause__, second.__cause__ = second, first
    assert error_place().trail(first) == "KeyError; from ValueError"
    head = error = RuntimeError(MARK)
    for _ in range(20):
        error.__cause__ = error = KeyError(MARK)
    assert error_place().trail(head).count("; from ") == 4

    def forever():
        forever()

    said = error_place().trail(raised(forever))
    assert said.startswith("RecursionError at ") and said.count(" > ") == 59 and len(said) < 4000, len(said)


def test_a_file_with_an_odd_name_is_unknown():
    for name in (f"/x/{MARK} owes us.py", f"/x/{MARK}\n.py", "<frozen " + MARK + ">"):
        said = error_place().place(raised(lambda: exec(compile("1 / 0", name, "exec"))))      # security-scan: allow dynamic-eval -- a fixed line of this test, to make a call in a file with an odd name
        assert said.endswith(" > unknown:1") and MARK not in said, said


def test_the_leaf_imports_nothing_of_the_runtime_and_the_layer_reads_its_place():
    tree = ast.parse((st.RUNTIME / "error_place.py").read_text(encoding="utf-8"))
    imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert imported == {"__future__", "errno", "os", "re", "sys", "threading", "traceback"}
    assert ops_core.place is ops_core.error_place.place and ops_core.PLACES == ops_core.error_place.PLACES == 8
