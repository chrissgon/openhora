"""Tests for two parsing rules of skills/eng-architecture/scripts/check_design.py: a requirement whose text
mentions withdrawal, and a verification-plan row that names a list or a range of AC ids.

Run: uv run --with pytest pytest skills/eng-architecture/scripts/tests/test_check_design_parsing.py

Offline; every name, path and requirement below is fictional.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

CHECK = Path(__file__).resolve().parents[1] / "check_design.py"
sys.path.insert(0, str(CHECK.parent))
import check_design  # noqa: E402

SPEC = """# Feature specification: kiln

## Functional requirements
- REQ-1: The shop shows each glaze with its price. Source: brief
- REQ-2: A withdrawn price is shown struck through beside the new one. Source: brief
{extra}
## Acceptance criteria
- AC-1: Given a glaze, then its price is shown. Covers: REQ-1
- AC-2: Given a glaze whose price changed, then the old price is struck through. Covers: REQ-2
- AC-3: Given a glaze out of stock, then it is marked sold out. Covers: REQ-1
"""

DESIGN = """# Design: kiln

## Summary

The price list of the kiln shop.

## Sources

- docs/product/specs/kiln.md

## Decisions

| Decision | Choice | Where |
|----------|--------|-------|
| rendering | static page | decided |

## Components

| Component | Responsibility | Location | Covers |
|-----------|----------------|----------|--------|
| Price list | Shows the prices | site/prices.mjs | {components} |

## Data or content model

A glaze has a name and a price.

## Contracts

None.

## Flows

The page reads the glazes and lists them.

## Verification plan

| AC | Check | Type | Command or location |
|----|-------|------|---------------------|
| {cell} | the prices are shown | integration | test/prices.test.mjs |

## Traceability

| Id | Where in this design |
|----|----------------------|
| all | Components |

## Assumptions to verify before implementation

- none
"""


def check(tmp_path, *, extra="", components="REQ-1, REQ-2", cell="AC-1, AC-2, AC-3"):
    (tmp_path / "spec.md").write_text(SPEC.format(extra=extra), encoding="utf-8")
    (tmp_path / "design.md").write_text(DESIGN.format(components=components, cell=cell), encoding="utf-8")
    r = subprocess.run([sys.executable, str(CHECK), "--spec", str(tmp_path / "spec.md"),
                        "--design", str(tmp_path / "design.md")], capture_output=True, text=True, timeout=60)
    return r, json.loads(r.stdout)


def test_the_fixture_passes_as_written(tmp_path):
    r, out = check(tmp_path)
    assert out["errors"] == [], out["errors"]
    assert r.returncode == 0
    assert out["spec_ids"] == 5 and out["covered"] == 5


# 1. Only a definition marked withdrawn drops its id; a mention of withdrawal keeps it.

def test_a_requirement_that_mentions_withdrawn_keeps_its_id(tmp_path):
    r, out = check(tmp_path, components="REQ-1")
    assert r.returncode == 1
    assert any("not mentioned in the design" in e and "REQ-2" in e for e in out["errors"]), out["errors"]
    assert "REQ-2" in check_design.defined_ids(SPEC.format(extra=""))


@pytest.mark.parametrize("line", ["- REQ-3 (withdrawn): Glazes are sold by weight. Source: brief",
                                  "- REQ-3: Withdrawn. Glazes are sold by weight. Source: brief",
                                  "- REQ-3: **Withdrawn** on review: glazes are sold by weight."])
def test_an_explicit_withdrawal_marker_drops_its_id(tmp_path, line):
    r, out = check(tmp_path, extra=line)
    assert out["errors"] == [], out["errors"]
    assert r.returncode == 0
    assert "REQ-3" not in check_design.defined_ids(SPEC.format(extra=line))


@pytest.mark.parametrize("line, kept", [
    ("- REQ-3: Hide a withdrawn value from the cart.", True),
    ("- REQ-3 (Must): A withdrawn coupon is refused.", True),
    ("- NFR-1: Withdrawals are logged within 1 second.", True),
    ("- EDGE-2: The glaze was withdrawn while in a cart.", True),
    ("- REQ-3 (withdrawn, see decision D4): Glazes are sold by weight.", False),
    ("- AC-9: withdrawn", False),
])
def test_defined_ids_drops_only_marked_definitions(line, kept):
    the_id = check_design.ID_RE.search(line).group(1)
    assert (the_id in check_design.defined_ids(line)) is kept


# 2. A verification-plan row may name a list or a range of AC ids in its first cell.

@pytest.mark.parametrize("cell", ["AC-1, AC-2, AC-3", "AC-1 to AC-3", "AC-1–AC-3", "AC-1..3", "AC-1-3",
                                  "AC-1, AC-2 and AC-3"])
def test_a_row_with_a_list_or_a_range_covers_each_id(tmp_path, cell):
    r, out = check(tmp_path, cell=cell)
    assert out["errors"] == [], out["errors"]
    assert r.returncode == 0


def test_an_ac_outside_every_row_is_still_reported(tmp_path):
    r, out = check(tmp_path, cell="AC-1 to AC-2")
    assert r.returncode == 1
    assert any("without a row in the verification plan" in e and "AC-3" in e for e in out["errors"]), out["errors"]
    assert any("not mentioned in the design" in e and "AC-3" in e for e in out["errors"]), out["errors"]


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
    assert check_design.plan_row_ids(cell) == ids


def test_plan_ids_keeps_every_mention_and_adds_the_ids_inside_a_range():
    plan = ("\n| AC | Check |\n|----|-------|\n| AC-4 to AC-6 | shown |\n"
            "| AC-8 | see also AC-11 |\n\nAC-12 is checked by hand.\n")
    assert check_design.plan_ids(plan) == {"AC-4", "AC-5", "AC-6", "AC-8", "AC-11", "AC-12"}
