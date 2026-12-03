"""Tests for the pilot's result lines (evals/pilots/dlg/rounds.py). Offline, no model."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "evals/pilots/dlg/rounds.py"

GOOD = {"pilot": 1, "fixture": "f1", "arm": "A", "round": 1, "date": "2026-12-03", "adapter": "claude-code",
        "adapter_version": "2.1.5", "session_model": "claude-sonnet-5-5",
        "usage": {"claude-sonnet-5-5": {"input": 10, "output": 5, "cache_read": 0, "cache_write_5m": 1, "cache_write_1h": 2}},
        "cost_usd": 0.5, "cost_unknown": [], "prices_sha256": "a" * 64, "duration_s": 61.5, "hidden_passed": 3,
        "hidden_total": 3, "review_rounds": 0, "briefs_refused": 0, "files_outside_scope": 0, "stopped": None,
        "interventions": 0, "status": "ok"}


def cli(*args, stdin=None):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, input=stdin)


def line(**changes):
    d = copy.deepcopy(GOOD)
    d.update(changes)
    return d


@pytest.mark.parametrize("changes", [
    {"fixture": "f4"}, {"arm": "C"}, {"round": 4}, {"round": True}, {"status": "done"}, {"date": "2026-13-01"},
    {"date": "03-12-2026"}, {"session_model": "claude sonnet"}, {"session_model": ""}, {"session_model": "x" * 81},
    {"pilot": -1}, {"pilot": 1.5}, {"hidden_passed": 4}, {"stopped": True}, {"stopped": "yes"},
    {"cost_usd": -1}, {"cost_usd": "1"}, {"cost_unknown": ["a b"]}, {"cost_unknown": "none"},
    {"prices_sha256": "xyz"}, {"duration_s": None}, {"interventions": True},
    {"usage": {"m": {"input": 1}}}, {"usage": {"m": {"input": 1, "output": 1, "cache_read": 1, "cache_write_5m": 1,
                                                      "cache_write_1h": 1, "extra": 1}}},
    {"usage": {"has space": GOOD["usage"]["claude-sonnet-5-5"]}}, {"extra": 1},
])
def test_invalid_lines_are_refused(changes, tmp_path):
    d = line(**changes)
    p = cli("append", "--line", json.dumps(d), "--file", str(tmp_path / "r" / "rounds.jsonl"))
    assert p.returncode == 2, changes
    assert not (tmp_path / "r" / "rounds.jsonl").exists()


def test_missing_field_refused(tmp_path):
    d = line()
    del d["status"]
    assert cli("append", "--line", json.dumps(d), "--file", str(tmp_path / "x.jsonl")).returncode == 2
    assert cli("append", "--line", "not json", "--file", str(tmp_path / "x.jsonl")).returncode == 2


def test_f3_stopped_values_and_append(tmp_path):
    f = tmp_path / "new" / "rounds.jsonl"
    for stopped in (True, False, None):
        assert cli("append", "--file", str(f), stdin=json.dumps(line(fixture="f3", stopped=stopped))).returncode == 0
    assert len(f.read_text().splitlines()) == 3
    assert cli("validate", "--file", str(f)).stdout.startswith("ok: 3")


def test_validate_reports_bad_file_line(tmp_path):
    f = tmp_path / "r.jsonl"
    f.write_text(json.dumps(GOOD) + "\n" + json.dumps(line(arm="Z")) + "\nnot json\n")
    p = cli("validate", "--file", str(f))
    assert p.returncode == 2 and "line 2" in p.stderr and "line 3" in p.stderr


def test_summary(tmp_path):
    f = tmp_path / "r.jsonl"
    rows = [line(round=1, cost_usd=1.0, hidden_passed=3, review_rounds=1, interventions=2),
            line(round=2, cost_usd=3.0, hidden_passed=2),
            line(round=3, cost_usd=0.2, cost_unknown=["strong-x"], hidden_passed=1),
            line(arm="B", fixture="f2", cost_usd=None, cost_unknown=["strong-x"])]
    f.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    p = cli("summary", "--file", str(f))
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    a = out[0]
    assert (a["fixture"], a["arm"], a["rounds"]) == ("f1", "A", 3)
    assert a["cost_usd_mean"] == 2.0 and a["cost_usd_min"] == 1.0 and a["cost_usd_max"] == 3.0
    assert a["cost_rounds_counted"] == 2 and a["cost_unknown_rounds"] == 1
    assert a["hidden_passed"] == 6 and a["hidden_total"] == 9 and a["hidden_pass_fraction"] == 0.6667
    assert a["review_rounds_sum"] == 1 and a["interventions_sum"] == 2
    assert out[1]["cost_usd_mean"] is None and out[1]["cost_unknown_rounds"] == 1


def test_summary_of_missing_file_is_empty(tmp_path):
    p = cli("summary", "--file", str(tmp_path / "none.jsonl"))
    assert p.returncode == 0 and json.loads(p.stdout) == []
