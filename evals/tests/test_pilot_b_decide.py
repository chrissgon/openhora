"""The decision rule of the path B pilot (evals/pilots/path-b/decide.py): offline, no model, no container.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_pilot_b_decide.py
"""
from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import pytest

PILOT = Path(__file__).resolve().parents[1] / "pilots" / "path-b"
_spec = importlib.util.spec_from_file_location("pilot_b_decide_under_test", PILOT / "decide.py")
decide = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(decide)

INF = math.inf

# The six lines of PILOT-SPEC section 7, verbatim.
LINES = {
    1: ('`b < 8` → report to the maintainer, with nothing built, **whatever P scored**. This is the floor, and it '
        'applies to every "go" (supervisor\'s ruling).'),
    2: '`p − b ≥ 3` → report to the maintainer, with nothing built.',
    3: '`b − p ≥ 3` → B goes ahead.',
    4: '`|b − p| ≤ 2` and `cb < cp` → B goes ahead.',
    5: '`|b − p| ≤ 2` and `cp < cb` → stop B, and invest in checks and skills instead (path C, or plain Mode B).',
    6: 'Otherwise (`cb = cp`) → report to the maintainer, with nothing built.',
}
ANSWER = {1: "report", 2: "report", 3: "b-ahead", 4: "b-ahead", 5: "stop-b", 6: "report"}

# The conditions, written again from the spec and not from decide.py; rule 6 is "none of the others".
CONDITIONS = [
    lambda b, p, cb, cp: b < 8,
    lambda b, p, cb, cp: p - b >= 3,
    lambda b, p, cb, cp: b - p >= 3,
    lambda b, p, cb, cp: abs(b - p) <= 2 and cb < cp,
    lambda b, p, cb, cp: abs(b - p) <= 2 and cp < cb,
]
COST_ORDERS = [(0.10, 0.20), (0.20, 0.10), (0.15, 0.15), (0.10, INF), (INF, 0.10), (INF, INF)]


def first_rule(b, p, cb, cp):
    for number, holds in enumerate(CONDITIONS, 1):
        if holds(b, p, cb, cp):
            return number
    return 6


def test_rules_partition():
    seen = set()
    for b in range(16):
        for p in range(16):
            for cb, cp in COST_ORDERS:
                got = decide.decide(b, p, cb, cp)
                assert got["rule"] == first_rule(b, p, rounded(cb), rounded(cp)), (b, p, cb, cp)
                assert got["answer"] == ANSWER[got["rule"]]
                seen.add(got["rule"])
    assert seen == {1, 2, 3, 4, 5, 6}


def rounded(x):
    return x if math.isinf(x) else round(x, 4)


def test_floor():
    for b in range(8):
        for p in range(16):
            for cb, cp in COST_ORDERS:
                assert decide.decide(b, p, cb, cp)["rule"] == 1


def test_rounding():
    got = decide.decide(10, 10, 0.12341, 0.12344)
    assert got["rule"] == 6 and got["answer"] == "report"
    assert decide.decide(10, 10, 0.12341, 0.12346)["rule"] == 4


def test_text_verbatim():
    for number, line in LINES.items():
        assert decide.RULES[number] == line
    for b, p, cb, cp, rule in ((5, 5, 1, 1, 1), (8, 11, 1, 1, 2), (11, 8, 1, 1, 3), (9, 9, 1, 2, 4),
                               (9, 9, 2, 1, 5), (9, 9, 1, 1, 6)):
        got = decide.decide(b, p, cb, cp)
        assert got["rule"] == rule and got["text"] == LINES[rule]


@pytest.mark.parametrize("bad", [-1, 16, 3.0, True, "3", None])
def test_bad_counts(bad):
    with pytest.raises(ValueError):
        decide.decide(bad, 5, 1.0, 1.0)
    with pytest.raises(ValueError):
        decide.decide(5, bad, 1.0, 1.0)


def test_cost_per_correct_and_rounded():
    assert decide.cost_per_correct(3.0, 0) == INF
    assert decide.cost_per_correct(3.0, 4) == 0.75
    assert decide.rounded(INF) == INF
    assert decide.rounded(0.123456) == 0.1235
