"""Tests for three parsing rules of skills/product-backlog/scripts/lint_backlog.py: a verification-plan
row that names several AC ids, a requirement whose text mentions withdrawal, and a duration in `Does:`.

Run: uv run --with pytest pytest skills/product-backlog/scripts/tests/test_lint_backlog_parsing.py

Offline; every name, path and requirement below is fictional.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
LINT = ROOT / "skills/product-backlog/scripts/lint_backlog.py"
sys.path.insert(0, str(LINT.parent))
import lint_backlog  # noqa: E402

SPEC = """# Feature specification: kiln

## Functional requirements
- REQ-1: The shop shows each glaze with its price. Source: brief
- REQ-2: A withdrawn price is shown struck through beside the new one. Source: brief
{extra}
## Acceptance criteria
- AC-1:
  Given a glaze
  Then its price is shown
  Covers: REQ-1
- AC-2:
  Given a glaze whose price changed
  Then the old price is struck through
  Covers: REQ-2
- AC-3:
  Given a glaze out of stock
  Then it is marked sold out
  Covers: REQ-1
"""

DESIGN = """# Design: kiln

## Components

| Component | Responsibility | Location |
|-----------|----------------|----------|
| Price list | Shows the prices | site/prices.mjs |

## Verification plan

| AC | Check | Type | Command or location |
|----|-------|------|---------------------|
| {cell} | the prices are shown | integration | `node --test test/prices.test.mjs` |

## Assumptions to verify before implementation

- none
"""

BACKLOG = """# Backlog: kiln

## Feature: kiln (`T-kil`)

### Tasks

- T-kil-1: Price list
  Does: {does}
  Delivers: {delivers}
  Touches: Price list
  Depends on: none
  Check: `node --test test/prices.test.mjs`; the prices are shown (verification plan: {origin})
  Size: S, because one file
  Milestone: M1

### Milestones

- M1 prices shown: T-kil-1 → usable state: every glaze shows its price
"""


def lint(tmp_path, *, extra="", cell="AC-1, AC-2, AC-3", delivers="REQ-1, REQ-2, AC-1, AC-2, AC-3",
         origin="AC-1, AC-2, AC-3", does="shows each glaze with its price"):
    (tmp_path / "spec.md").write_text(SPEC.format(extra=extra), encoding="utf-8")
    (tmp_path / "design.md").write_text(DESIGN.format(cell=cell), encoding="utf-8")
    (tmp_path / "backlog.md").write_text(BACKLOG.format(does=does, delivers=delivers, origin=origin),
                                         encoding="utf-8")
    r = subprocess.run([sys.executable, str(LINT), "--backlog", str(tmp_path / "backlog.md"),
                        "--spec", str(tmp_path / "spec.md"), "--design", str(tmp_path / "design.md")],
                       capture_output=True, text=True, timeout=60)
    return r, json.loads(r.stdout)


# 1. A verification-plan row may name a list or a range of AC ids in its first cell.

@pytest.mark.parametrize("cell", ["AC-1, AC-2, AC-3", "AC-1 to AC-3", "AC-1–AC-3", "AC-1..3",
                                  "AC-1, AC-2 and AC-3"])
def test_a_row_with_several_ac_ids_covers_each_of_them(tmp_path, cell):
    r, out = lint(tmp_path, cell=cell)
    assert out["errors"] == [], out["errors"]
    assert r.returncode == 0
    assert out["coverage"]["AC"] == {"required": 3, "covered": 3}


def test_a_multi_id_row_gives_its_command_to_every_id():
    design = DESIGN.format(cell="AC-4, AC-5")
    _, plan = lint_backlog.design_facts(design)
    assert plan == {"AC-4": ["node --test test/prices.test.mjs"], "AC-5": ["node --test test/prices.test.mjs"]}


@pytest.mark.parametrize("cell, ids", [
    ("AC-7", ["AC-7"]),
    ("AC-21, AC-22, AC-23", ["AC-21", "AC-22", "AC-23"]),
    ("AC-4 to AC-6", ["AC-4", "AC-5", "AC-6"]),
    ("AC-4-6, AC-9", ["AC-4", "AC-5", "AC-6", "AC-9"]),
    ("**AC-2**", ["AC-2"]),
    ("AC", []),
    ("----", []),
    ("AC-1 is checked by hand", []),
])
def test_plan_row_ids_reads_one_id_a_list_or_a_range_and_nothing_else(cell, ids):
    assert lint_backlog.plan_row_ids(cell) == ids


def test_a_check_citing_an_ac_absent_from_every_row_is_still_reported(tmp_path):
    _, out = lint(tmp_path, cell="AC-1, AC-2", origin="AC-1, AC-2, AC-3")
    assert any("AC-3, which has no row" in e for e in out["errors"]), out["errors"]


# 2. Only a definition marked withdrawn drops its id; a mention of withdrawal keeps it.

def test_a_requirement_that_mentions_withdrawn_keeps_its_id(tmp_path):
    _, out = lint(tmp_path, delivers="REQ-1, AC-1, AC-2, AC-3")
    assert any("REQ-2" in e and "delivered by no task" in e for e in out["errors"]), out["errors"]
    assert "REQ-2" in lint_backlog.defined_ids(SPEC.format(extra=""))


@pytest.mark.parametrize("line", ["- REQ-3 (withdrawn): Glazes are sold by weight. Source: brief",
                                  "- REQ-3: Withdrawn. Glazes are sold by weight. Source: brief",
                                  "- REQ-3: **Withdrawn** on review: glazes are sold by weight."])
def test_an_explicit_withdrawal_marker_drops_its_id(tmp_path, line):
    r, out = lint(tmp_path, extra=line)
    assert out["errors"] == [], out["errors"]
    assert r.returncode == 0
    assert "REQ-3" not in lint_backlog.defined_ids(SPEC.format(extra=line))


@pytest.mark.parametrize("line, kept", [
    ("- REQ-3: Hide a withdrawn value from the cart.", True),
    ("- REQ-3 (Must): A withdrawn coupon is refused.", True),
    ("- NFR-1: Withdrawals are logged within 1 second.", True),
    ("- REQ-3 (withdrawn, see decision D4): Glazes are sold by weight.", False),
    ("- AC-9: withdrawn", False),
])
def test_defined_ids_drops_only_marked_definitions(line, kept):
    the_id = lint_backlog.ID_RE.search(line).group(1)
    assert (the_id in lint_backlog.defined_ids(line)) is kept


# 3. A duration in Does: is reported only when it is worded as the task's own effort.

@pytest.mark.parametrize("does", ["keeps a withdrawn price on show for 7 days",
                                  "hides glazes not restocked in 30 days"])
def test_a_duration_the_task_builds_is_not_reported(tmp_path, does):
    _, out = lint(tmp_path, does=does)
    assert out["errors"] == [], out["errors"]


@pytest.mark.parametrize("does, found", [("shows the prices; takes 3 days", "takes 3 days"),
                                         ("shows the prices (2 days)", "(2 days)"),
                                         ("shows the prices, about 2 days of work", "2 days of work"),
                                         ("shows the prices by 2026-05-01", "2026-05-01")])
def test_an_effort_estimate_or_a_date_in_does_is_still_reported(tmp_path, does, found):
    _, out = lint(tmp_path, does=does)
    assert any("Does: carries a duration or a date" in e and found in e for e in out["errors"]), out["errors"]


def test_any_duration_in_size_is_still_reported(tmp_path):
    (tmp_path / "x").mkdir()
    _, out = lint(tmp_path / "x")
    assert out["errors"] == []
    backlog = (tmp_path / "x" / "backlog.md").read_text(encoding="utf-8").replace(
        "S, because one file", "M, because it takes 4 days")
    (tmp_path / "x" / "backlog.md").write_text(backlog, encoding="utf-8")
    r = subprocess.run([sys.executable, str(LINT), "--backlog", str(tmp_path / "x" / "backlog.md"),
                        "--spec", str(tmp_path / "x" / "spec.md")], capture_output=True, text=True, timeout=60)
    assert any("Size: carries a duration" in e for e in json.loads(r.stdout)["errors"])
