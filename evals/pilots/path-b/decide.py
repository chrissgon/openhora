"""The decision rule of the path B pilot (PILOT-SPEC section 7) as code. Standard library only, Python 3.9.

  decide(b, p, cb, cp)        {"rule": 1..6, "answer": "report" | "b-ahead" | "stop-b", "text": the rule's line}
  cost_per_correct(usd, n)    the cost of an arm's runs divided by its completed count; infinity when the count is 0
  rounded(x)                  a cost to 4 decimal places, the form in which costs are compared

b and p are the completed counts of the two arms out of 15, whole numbers from 0 to 15; cb and cp are the costs
per correct result. The rule is committed before any run, so nothing here reads a file.
"""
from __future__ import annotations

import math

RULES = {
    1: ('`b < 8` → report to the maintainer, with nothing built, **whatever P scored**. This is the floor, and it '
        'applies to every "go" (supervisor\'s ruling).'),
    2: '`p − b ≥ 3` → report to the maintainer, with nothing built.',
    3: '`b − p ≥ 3` → B goes ahead.',
    4: '`|b − p| ≤ 2` and `cb < cp` → B goes ahead.',
    5: '`|b − p| ≤ 2` and `cp < cb` → stop B, and invest in checks and skills instead (path C, or plain Mode B).',
    6: 'Otherwise (`cb = cp`) → report to the maintainer, with nothing built.',
}
ANSWERS = {1: "report", 2: "report", 3: "b-ahead", 4: "b-ahead", 5: "stop-b", 6: "report"}
RUNS = 15


def rounded(x: float) -> float:
    """x to 4 decimal places; infinity stays infinity (deviation D6: exact float equality means nothing)."""
    return x if math.isinf(x) else round(x, 4)


def cost_per_correct(total_usd: float, correct: int) -> float:
    """The arm's total cost over its counted runs divided by the runs that completed; infinity when none did."""
    return math.inf if correct == 0 else total_usd / correct


def _count(name: str, value) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= RUNS:
        raise ValueError(f"{name} must be a whole number from 0 to {RUNS}, not {value!r}")
    return value


def decide(b: int, p: int, cb: float, cp: float) -> dict:
    """The first of the six rules that holds. cb and cp are compared after rounding to 4 decimal places."""
    b, p = _count("b", b), _count("p", p)
    cb, cp = rounded(cb), rounded(cp)
    if b < 8:
        rule = 1
    elif p - b >= 3:
        rule = 2
    elif b - p >= 3:
        rule = 3
    elif cb < cp:
        rule = 4
    elif cp < cb:
        rule = 5
    else:
        rule = 6
    return {"rule": rule, "answer": ANSWERS[rule], "text": RULES[rule]}
