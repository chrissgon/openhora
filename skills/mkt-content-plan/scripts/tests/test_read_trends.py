"""Offline tests of read_trends.py: the age of a trend scan, which passed candidates a slot may take, and the usage
errors. Every name, publisher and address below is fictional.

Run: uv run --with pytest pytest skills/mkt-content-plan/scripts/tests
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "read_trends.py"
PILLARS = "Small tools|Database performance|AI for databases, built in public"


def scan(date="2038-10-04", passed=None, rejected=None):
    passed = passed if passed is not None else """### T1: Group commit is back
- Pillar: Database performance
- Audience: Database people
- Angle: batching fsync, told through a demo. Material: docs/notes/2038-10.md: "41,000 writes/s"
- Gates: FIT pass; SAFETY pass; TIMING pass
- Lifecycle: emerging
- Sources: [1], [2]
"""
    rejected = rejected if rejected is not None else "| R1 | LLMs replace query planners | SAFETY | a forbidden claim | not evaluated | [3] |\n"
    return f"""# Trend scan: Dana Example

- Owner: mkt-trend-scan
- Status: draft
- Date: {date}

## Passed
{passed}
## Rejected
| # | Candidate | Failed gate | Reason | Lifecycle | Sources |
|---|-----------|-------------|--------|-----------|---------|
{rejected}
## Sources
[1] Publisher: Storage Weekly | Published: 2038-09-30 | Accessed: 2038-10-04 | URL: https://storageweekly.example/a | Quote: "group commit"
[2] Publisher: Latency Digest | Published: 2038-10-02 | Accessed: 2038-10-04 | URL: https://latencydigest.example/b | Quote: "fsync"
[3] Publisher: Hype Daily | Published: 2038-10-03 | Accessed: 2038-10-04 | URL: https://hypedaily.example/c | Quote: "planners"
"""


def run(tmp_path, text, today="2038-10-07", pillars=PILLARS, extra=()):
    f = tmp_path / "trends.md"
    f.write_text(text, encoding="utf-8")
    p = subprocess.run([sys.executable, str(SCRIPT), "--trends", str(f), "--today", today, "--pillars", pillars, *extra],
                       capture_output=True, text=True)
    return p.returncode, (json.loads(p.stdout) if p.stdout.strip() else None), p.stderr


def test_a_scan_three_days_old_is_fresh_and_its_candidate_is_usable_with_both_sources(tmp_path):
    code, out, _ = run(tmp_path, scan(date="2038-10-04"))
    assert code == 0 and out["fresh"] is True and out["age_days"] == 3 and out["max_age_days"] == 7
    [t1] = out["usable"]
    assert t1["id"] == "T1" and t1["pillar"] == "Database performance" and t1["needs_material"] is False
    assert t1["material"] == 'docs/notes/2038-10.md: "41,000 writes/s"'
    assert t1["sources"] == [{"n": 1, "url": "https://storageweekly.example/a", "accessed": "2038-10-04"},
                             {"n": 2, "url": "https://latencydigest.example/b", "accessed": "2038-10-04"}]


def test_a_scan_eight_days_old_is_stale_and_gives_no_candidate(tmp_path):
    code, out, _ = run(tmp_path, scan(date="2038-09-29"))
    assert code == 1 and out["fresh"] is False and out["age_days"] == 8
    assert out["usable"] == []
    assert out["not_taken"] == [{"id": "T1", "candidate": "Group commit is back", "pillar": "Database performance",
                                 "reason": "the scan is 8 days old; at most 7"}]


def test_a_scan_exactly_seven_days_old_is_still_fresh(tmp_path):
    code, out, _ = run(tmp_path, scan(date="2038-09-30"))
    assert code == 0 and out["fresh"] is True and out["age_days"] == 7 and len(out["usable"]) == 1


def test_a_rejected_candidate_is_listed_and_never_usable(tmp_path):
    code, out, _ = run(tmp_path, scan())
    assert out["rejected"] == ["R1: LLMs replace query planners"]
    assert all(c["id"].startswith("T") for c in out["usable"] + out["not_taken"])


def test_a_candidate_whose_pillar_is_not_a_strategy_pillar_is_not_taken(tmp_path):
    passed = """### T2: Split keyboards
- Pillar: Developer ergonomics
- Angle: needs the person's material
- Sources: [1]
"""
    code, out, _ = run(tmp_path, scan(passed=passed))
    assert code == 0 and out["usable"] == []
    assert out["not_taken"][0]["id"] == "T2"
    assert out["not_taken"][0]["reason"] == "its pillar 'Developer ergonomics' is not a pillar of the strategy"


def test_the_pillar_is_matched_without_case_or_punctuation(tmp_path):
    passed = """### T1: Index hints in public
- Pillar: ai for databases built in public
- Angle: needs the person's material
- Sources: [2]
"""
    code, out, _ = run(tmp_path, scan(passed=passed))
    [t1] = out["usable"]
    assert t1["needs_material"] is True and t1["material"] == ""


def test_a_scan_dated_after_the_planning_date_is_a_usage_error(tmp_path):
    code, out, err = run(tmp_path, scan(date="2038-10-08"))
    assert code == 2 and out is None and "after the planning date" in err


def test_a_scan_with_a_malformed_date_is_a_usage_error(tmp_path):
    code, out, err = run(tmp_path, scan().replace("- Date: 2038-10-04", "- Date: last week"))
    assert code == 2 and out is None and "is not a date" in err


def test_a_scan_without_a_date_line_is_a_usage_error(tmp_path):
    code, out, err = run(tmp_path, scan().replace("- Date: 2038-10-04\n", ""))
    assert code == 2 and "no `- Date:` line" in err


def test_a_bad_today_and_a_missing_file_are_usage_errors(tmp_path):
    code, _, err = run(tmp_path, scan(), today="next monday")
    assert code == 2 and "--today" in err
    p = subprocess.run([sys.executable, str(SCRIPT), "--trends", str(tmp_path / "none.md"), "--today", "2038-10-07",
                        "--pillars", PILLARS], capture_output=True, text=True)
    assert p.returncode == 2 and "cannot read" in p.stderr


@pytest.mark.parametrize("heading, translated", [("Passed", "Aprovados"), ("Sources", "Fontes")])
def test_a_scan_without_a_section_it_reads_is_a_usage_error_that_names_it(tmp_path, heading, translated):
    code, out, err = run(tmp_path, scan().replace(f"## {heading}\n", f"## {translated}\n"))
    assert code == 2 and out is None and f"no `## {heading}` section" in err


def test_empty_sections_that_say_none_are_still_a_fresh_scan(tmp_path):
    text = scan(passed="none\n").split("## Sources")[0] + "## Sources\nnone\n"
    code, out, _ = run(tmp_path, text)
    assert code == 0 and out["usable"] == [] and out["not_taken"] == []


def test_help_runs():
    p = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert p.returncode == 0 and "--today" in p.stdout
