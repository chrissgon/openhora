"""Offline tests of check_trends.py: the lifecycle computation, each rule of the check, the platform check, the
usage errors and the --report record. Every name, publisher and address below is fictional.

Run: uv run --with pytest pytest skills/mkt-trend-scan/scripts/tests
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "check_trends.py"
spec = importlib.util.spec_from_file_location("check_trends", SCRIPT)
ct = importlib.util.module_from_spec(spec)
sys.modules["check_trends"] = ct
spec.loader.exec_module(ct)

D = datetime.date
START, END = D(2026, 11, 26), D(2026, 12, 9)

HEADER = """# Trend scan: Mira Costa

- Owner: mkt-trend-scan
- Language: en
- Status: draft
- Date: 2026-12-09
- Window: 2026-11-26 to 2026-12-09
- Reads: docs/brand/strategy.md (approved)
- Search capability: full
- Scope: open web only; no platform's internal trends, hashtag volumes or feed signals
"""

SOURCES = """## Sources
[1] Publisher: Bike Weekly | Published: 2026-12-05 | Accessed: 2026-12-09 | URL: https://bikeweekly.example/a | Quote: "repair cafes double"
[2] Publisher: Pedal Post | Published: 2026-12-07 | Accessed: 2026-12-09 | URL: https://pedalpost.example/b | Quote: "cafes spread"
[3] Publisher: Gear Daily | Published: 2026-11-28 | Accessed: 2026-12-09 | URL: https://geardaily.example/c | Quote: "a first cafe opens"
[4] Publisher: Old News | Published: 2026-10-01 | Accessed: 2026-12-09 | URL: https://oldnews.example/d | Quote: "last quarter"
[5] Publisher: Quiet Blog | Published: undated | Accessed: 2026-12-09 | URL: https://quiet.example/e | Quote: "no date"
"""

PASSED = """## Passed
### T1: Repair cafes
- Pillar: Maintenance
- Audience: Commuters
- Angle: a three-step fix from a real workshop day. Material: docs/brand/strategy.md: "the chain story"
- Gates: FIT pass; SAFETY pass; TIMING pass
- Lifecycle: rising
- Sources: [1], [2], [3]
"""

REJECTED = """## Rejected
| # | Candidate | Failed gate | Reason | Lifecycle | Sources |
|---|-----------|-------------|--------|-----------|---------|
| R1 | Viral dance | FIT | maps to no pillar | not evaluated | [1] |
"""


def doc(header=HEADER, passed=PASSED, rejected=REJECTED, sources=SOURCES, extra="## Assumptions\nnone\n\n"):
    return "\n".join([header, passed, rejected, extra, sources])


def run(text, platforms=None):
    return ct.check(text, platforms)[0]


def has(errors, word):
    return any(word in e for e in errors)


def test_good_document_is_ok():
    assert run(doc()) == []


def test_lifecycle_labels():
    day = lambda n: START + datetime.timedelta(days=n)
    assert ct.lifecycle([day(8), day(10)], START, END) == "emerging"
    assert ct.lifecycle([day(1), day(8), day(10)], START, END) == "rising"
    assert ct.lifecycle([day(1), day(8)], START, END) == "peak"
    assert ct.lifecycle([day(1), day(2), day(8)], START, END) == "saturated"
    assert ct.lifecycle([D(2026, 10, 1), D(2026, 10, 2)], START, END) == "dead"
    assert ct.lifecycle([day(3)], START, END) == "unknown"
    assert ct.lifecycle([None, None], START, END) == "unknown"
    assert ct.lifecycle([], START, END) == "unknown"


def test_lifecycle_window_edges_and_future():
    assert ct.lifecycle([START, START + datetime.timedelta(days=6)], START, END) == "saturated"
    assert ct.lifecycle([START + datetime.timedelta(days=7), END], START, END) == "emerging"
    assert ct.lifecycle([END + datetime.timedelta(days=1)], START, END) == "dead"
    assert ct.lifecycle([START, END], START, END) == "peak"


def test_wrong_lifecycle_label():
    assert has(run(doc(passed=PASSED.replace("Lifecycle: rising", "Lifecycle: emerging"))), "differs from the computed")


def test_passed_with_a_lifecycle_that_does_not_pass():
    text = doc(passed=PASSED.replace("[1], [2], [3]", "[2], [3]").replace("rising", "peak"))
    assert has(run(text), "cannot pass TIMING")


def test_passed_gate_not_pass():
    assert has(run(doc(passed=PASSED.replace("SAFETY pass", "SAFETY fail"))), "SAFETY is not `pass`")
    assert has(run(doc(passed=PASSED.replace("TIMING pass", "TIMING not evaluated"))), "TIMING is not `pass`")


def test_two_publishers_needed():
    two = PASSED.replace("[1], [2], [3]", "[1], [2]").replace("rising", "emerging")
    assert run(doc(passed=two)) == []
    same = SOURCES.replace("Pedal Post", "Bike Weekly")
    assert has(run(doc(passed=two, sources=same)), "different publishers")
    one_dated = PASSED.replace("[1], [2], [3]", "[1], [4], [5]")
    assert has(run(doc(passed=one_dated)), "different publishers")


def test_impossible_date_is_an_error_and_never_counts():
    bad = SOURCES.replace("2026-12-07", "2026-13-02")
    two = PASSED.replace("[1], [2], [3]", "[1], [2]").replace("rising", "emerging")
    errors = run(doc(passed=two, sources=bad))
    assert has(errors, "not a real date; write `undated`")
    assert has(errors, "different publishers")


def test_source_field_missing():
    broken = SOURCES.replace(" | Accessed: 2026-12-09 | URL: https://quiet.example/e", " | URL: https://quiet.example/e")
    assert has(run(doc(sources=broken)), "field Accessed is missing")
    no_quote = SOURCES.replace(' | Quote: "no date"', "")
    assert has(run(doc(sources=no_quote)), "field Quote is missing")


@pytest.mark.parametrize("url", ["https://example.com/x", "https://www.example.org/y", "<url>", "TBD",
                                 "ftp://files.example/z", "https://localhost/p", "https://news.example/..."])
def test_placeholder_urls(url):
    bad = SOURCES.replace("https://quiet.example/e", url)
    assert has(run(doc(sources=bad)), "placeholder")


def test_example_tld_is_not_a_placeholder():
    assert not ct.placeholder("https://news.example/a/b")


def test_rejected_rules():
    no_gate = REJECTED.replace("| FIT |", "|  |")
    assert has(run(doc(rejected=no_gate)), "no failed gate")
    no_reason = REJECTED.replace("maps to no pillar", "")
    assert has(run(doc(rejected=no_reason)), "no reason")
    odd_gate = REJECTED.replace("| FIT |", "| TASTE |")
    assert has(run(doc(rejected=odd_gate)), "not FIT, SAFETY or TIMING")


def test_fit_rejection_must_not_evaluate_timing():
    wrong = REJECTED.replace("not evaluated", "dead")
    assert has(run(doc(rejected=wrong)), "TIMING is not evaluated")


def test_timing_rejection_uses_the_computed_label():
    row = "| R2 | Old fad | TIMING | all sources before the window | dead | [4] |\n"
    assert run(doc(rejected=REJECTED + row)) == []
    wrong = row.replace("| dead |", "| saturated |")
    assert has(run(doc(rejected=REJECTED + wrong)), "differs from the computed")
    passing = "| R2 | Fresh | TIMING | thought it was old | emerging | [1], [2] |\n"
    assert has(run(doc(rejected=REJECTED + passing)), "passes")


def test_rejected_without_a_source_needs_the_person_note():
    row = "| R2 | A disaster | SAFETY | a tragedy | not evaluated | none (named by the person) |\n"
    assert run(doc(rejected=REJECTED + row)) == []
    bare = row.replace("none (named by the person)", "")
    assert has(run(doc(rejected=REJECTED + bare)), "Sources holds no")


def test_undefined_source_number():
    assert has(run(doc(passed=PASSED.replace("[3]", "[9]"))), "[9], which has no line")


def test_angle_needs_material_or_the_marker():
    no_material = PASSED.replace(' Material: docs/brand/strategy.md: "the chain story"', "")
    assert has(run(doc(passed=no_material)), "angle")
    marked = no_material.replace("- Angle: a three-step fix from a real workshop day.",
                                 "- Angle: needs the person's material")
    assert run(doc(passed=marked)) == []


def test_scope_line():
    no_scope = HEADER.replace(
        "- Scope: open web only; no platform's internal trends, hashtag volumes or feed signals\n", "")
    assert has(run(doc(header=no_scope)), "Scope line is missing")
    weak = HEADER.replace("open web only", "the whole internet")
    assert has(run(doc(header=weak)), "open web only")


def test_window_must_fit_the_date():
    assert has(run(doc(header=HEADER.replace("2026-11-26 to", "2026-11-20 to"))), "span 14 days")
    assert has(run(doc(header=HEADER.replace("Date: 2026-12-09", "Date: 2026-12-10"))), "end on the Date")


def test_limited_needs_a_query_plan():
    limited = HEADER.replace("Status: draft", "Status: limited")
    assert has(run(doc(header=limited)), "Query plan")
    plan = "## Query plan\n1. search for repair cafes, past 14 days\n\n"
    assert run(doc(header=limited, extra=plan + "## Assumptions\nnone\n")) == []


def test_empty_passed_and_rejected_hold_none():
    limited = HEADER.replace("Status: draft", "Status: limited")
    text = doc(header=limited, passed="## Passed\nnone\n", rejected="## Rejected\nnone\n",
               sources="## Sources\nnone\n", extra="## Query plan\n1. q\n\n## Assumptions\nnone\n")
    assert run(text) == []


def test_missing_sections():
    text = doc(extra="")
    assert has(run(text), "## Assumptions")


PLATFORMS = {"photogram": ["www.photogram.example"]}


def test_platform_trend_claim_needs_a_source_from_it():
    claim = PASSED.replace("### T1: Repair cafes", "### T1: Repair cafes trending on Photogram")
    assert has(run(doc(passed=claim), PLATFORMS), "trending on photogram")
    ok = SOURCES.replace("https://bikeweekly.example/a", "https://www.photogram.example/p/1")
    assert run(doc(passed=claim, sources=ok), PLATFORMS) == []


def test_platform_named_without_a_trend_claim_is_fine():
    text = PASSED.replace("a three-step fix", "a three-step fix posted as a Photogram carousel")
    assert run(doc(passed=text), PLATFORMS) == []


def test_platform_check_skipped_without_the_folder():
    errors, warnings, _ = ct.check(doc(), None)
    assert errors == [] and warnings and "platform names were not checked" in warnings[0]


def test_platform_names_read_from_data_files(tmp_path):
    (tmp_path / "photogram.json").write_text(json.dumps({"platform": "photogram", "hosts": ["www.photogram.example"]}))
    (tmp_path / ("photogram." + "extra" + ".json")).write_text(json.dumps({"platform": "other"}))
    (tmp_path / "broken.json").write_text("{")
    assert ct.platform_names(str(tmp_path)) == {"photogram": ["www.photogram.example"]}


def cli(*args, cwd=None):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, cwd=cwd)


def test_cli_ok_and_report(tmp_path):
    f = tmp_path / "trends.md"
    f.write_text(doc(), encoding="utf-8")
    r = cli("--file", str(f), "--report", str(tmp_path / "r.json"))
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert out["ok"] is True and out["errors"] == []
    rec = json.loads((tmp_path / "r.json").read_text())
    assert set(rec) == {"script", "date", "arguments", "ok", "summary", "errors", "warnings", "counts"}
    assert rec["script"] == "check_trends.py" and rec["ok"] is True
    assert rec["summary"] == out["summary"] and "--report" not in rec["arguments"]
    assert rec["arguments"]["--file"] == str(f)


def test_cli_errors_exit_one(tmp_path):
    f = tmp_path / "trends.md"
    f.write_text(doc(passed=PASSED.replace("rising", "peak")), encoding="utf-8")
    r = cli("--file", str(f), "--report", str(tmp_path / "r.json"))
    assert r.returncode == 1
    assert json.loads((tmp_path / "r.json").read_text())["ok"] is False


def test_cli_usage_errors(tmp_path):
    assert cli("--file", str(tmp_path / "missing.md")).returncode == 2
    f = tmp_path / "t.md"
    f.write_text(doc(), encoding="utf-8")
    assert cli("--file", str(f), "--platforms-dir", str(tmp_path / "nope")).returncode == 2
    assert cli().returncode == 2
    assert "--file" in cli("--help").stdout


def test_cli_lifecycle_form():
    r = cli("--lifecycle", "2026-12-05,2026-12-07,undated,2026-13-02", "--scan-date", "2026-12-09")
    out = json.loads(r.stdout)
    assert r.returncode == 0
    assert out == {"lifecycle": "emerging", "window": "2026-11-26 to 2026-12-09", "dated_in_window": 2, "undated": 2}
    old = json.loads(cli("--lifecycle", "2026-10-01,2026-10-02", "--scan-date", "2026-12-09").stdout)
    assert old["lifecycle"] == "dead"
    assert cli("--lifecycle", "2026-12-05").returncode == 2
