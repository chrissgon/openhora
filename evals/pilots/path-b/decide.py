"""The decision rule of the path B pilot (PILOT-SPEC section 7) as code. Standard library only, Python 3.9.

  decide(b, p, cb, cp, n=15, b_held=None, p_held=None, n_held=0)
                              {"rule": 1, "1b", "1c", 2..6, "answer": "report" | "b-ahead" | "stop-b", "text": the rule's line}
  thresholds(n)               (F, M): F = n // 2 + 1 (more than half) and M = ceil(n / 5) (at least a fifth)
  rule_lines(n, n_held)       the rule's lines with the numbers of n and n_held filled in
  cost_per_correct(usd, n)    the cost of an arm's runs divided by its completed count; infinity when the count is 0
  rounded(x)                  a cost to 4 decimal places, the form in which costs are compared

b and p are the completed counts of the two arms out of n (15 in round 1), whole numbers from 0 to n; cb and cp are the costs
per correct result. With n = 15 and no held-out count the rule is round 1's, exactly. Round 2 (PILOT-R2-SPEC section 5) scales it
and adds rules 1b and 1c over the held-out tasks, accepted by the maintainer (G1). The rule is committed before any run, so nothing here
reads a file.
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


HELD_RULES = True       # PILOT-R2-SPEC G1, accepted by the maintainer: rules 1b and 1c apply (False turns them off)
HELD_LINES = {
    "1b": ('`b_h < {F_h}` (the held-out runs of B that completed) → report to the maintainer, with nothing built. This floor '
           'applies to every "go" too.'),
    "1c": ('`p_h − b_h ≥ {M_h}` (the held-out runs that completed, per arm) → report to the maintainer, with nothing built.'),
}
ANSWERS.update({"1b": "report", "1c": "report"})


def thresholds(n: int) -> tuple:
    """(F, M) for n counted runs per arm: F = floor(n / 2) + 1, more than half; M = ceil(n / 5), at least a fifth."""
    return n // 2 + 1, -(-n // 5)


def rule_lines(n: int, n_held: int = 0) -> list:
    """The rule's lines, in the form of RULES, with the numbers of n filled in; the lines of 1b and 1c go between 1 and 2 when
    HELD_RULES holds and n_held is above 0. n = 15 gives RULES exactly."""
    f, m = thresholds(n)
    f_h, m_h = thresholds(n_held)
    lines = [RULES[1].replace("`b < 8`", f"`b < {f}`")]
    if HELD_RULES and n_held > 0:
        lines += [HELD_LINES["1b"].format(F_h=f_h), HELD_LINES["1c"].format(M_h=m_h)]
    lines.append(RULES[2].replace("`p − b ≥ 3`", f"`p − b ≥ {m}`"))
    lines.append(RULES[3].replace("`b − p ≥ 3`", f"`b − p ≥ {m}`"))
    lines.append(RULES[4].replace("`|b − p| ≤ 2`", f"`|b − p| ≤ {m - 1}`"))
    lines.append(RULES[5].replace("`|b − p| ≤ 2`", f"`|b − p| ≤ {m - 1}`"))
    lines.append(RULES[6])
    return lines


def _count(name: str, value, top: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= top:
        raise ValueError(f"{name} must be a whole number from 0 to {top}, not {value!r}")
    return value


def decide(b: int, p: int, cb: float, cp: float, n: int = RUNS, b_held=None, p_held=None, n_held: int = 0) -> dict:
    """The first of the rules that holds. cb and cp are compared after rounding to 4 decimal places. n is the counted runs per arm
    and n_held the held-out ones; rules 1b and 1c are read only when HELD_RULES holds and n_held is above 0."""
    b, p = _count("b", b, n), _count("p", p, n)
    cb, cp = rounded(cb), rounded(cp)
    f, m = thresholds(n)
    held = HELD_RULES and n_held > 0
    if held:
        b_held, p_held = _count("b_held", b_held, n_held), _count("p_held", p_held, n_held)
        f_h, m_h = thresholds(n_held)
    if b < f:
        rule = 1
    elif held and b_held < f_h:
        rule = "1b"
    elif held and p_held - b_held >= m_h:
        rule = "1c"
    elif p - b >= m:
        rule = 2
    elif b - p >= m:
        rule = 3
    elif cb < cp:
        rule = 4
    elif cp < cb:
        rule = 5
    else:
        rule = 6
    return {"rule": rule, "answer": ANSWERS[rule], "text": _text(rule, n, n_held)}


def _text(rule, n: int, n_held: int) -> str:
    """The line of the rule that decided, with its numbers; round 1's RULES line when n is 15 and no held-out run counts."""
    f, m = thresholds(n)
    f_h, m_h = thresholds(n_held)
    if rule == "1b":
        return HELD_LINES["1b"].format(F_h=f_h)
    if rule == "1c":
        return HELD_LINES["1c"].format(M_h=m_h)
    return {1: lambda x: x.replace("`b < 8`", f"`b < {f}`"),
            2: lambda x: x.replace("`p − b ≥ 3`", f"`p − b ≥ {m}`"),
            3: lambda x: x.replace("`b − p ≥ 3`", f"`b − p ≥ {m}`"),
            4: lambda x: x.replace("`|b − p| ≤ 2`", f"`|b − p| ≤ {m - 1}`"),
            5: lambda x: x.replace("`|b − p| ≤ 2`", f"`|b − p| ≤ {m - 1}`"),
            6: lambda x: x}[rule](RULES[rule])
