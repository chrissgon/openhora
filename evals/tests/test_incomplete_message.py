"""Tests of the INCOMPLETE message: what it tells the operator to run depends on whether the event wrote its evidence.
No model is called.

Run: uv run --with pytest pytest evals/tests/test_incomplete_message.py
"""
from __future__ import annotations

import importlib.util
import json
import shlex
from pathlib import Path

import pytest


def load(module, name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{module}.py"))
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


t = load("test_eval_run", "eval_run_tests_for_incomplete_message")
er = t.er
own_lock_folder = t.own_lock_folder  # the autouse fixture: this file's locks are its own too
BOTH = ["--skill", "demo", "--baseline-on", "f"]
PREFIX = "python3 evals/eval_run.py "


def new_events(err):
    """The argument lists of the new events the INCOMPLETE message names."""
    block = err.split("INCOMPLETE:", 1)[1].split("Do not change the skill for them.", 1)[0]
    return [shlex.split(line.strip()[len(PREFIX):]) for line in block.splitlines() if line.strip().startswith(PREFIX)]


def plan(argv, capsys):
    """The (case, variant, model) set of the runs a command makes, from the runner's own parser and plan."""
    assert er.main(argv + ["--dry-run"]) == 0
    return {(r["case"], r["variant"], r["model"]) for r in json.loads(capsys.readouterr().out)["runs"]}


def failed_event(tmp_path, monkeypatch, capsys, argv=BOTH, gate=None, code=1, **markers):
    skill = t.control_demo(tmp_path, monkeypatch, **markers)
    t.configure_gate(tmp_path, **(gate or {}))
    assert er.main(argv) == code
    captured = capsys.readouterr()
    return skill, json.loads(captured.out), captured.err


def test_evidence_written_a_failed_baseline_of_another_model_names_a_new_event_and_no_resume(tmp_path, monkeypatch, capsys):
    skill, out, err = failed_event(tmp_path, monkeypatch, capsys, fail_q_without_f=9)
    assert out["evidence"]["written"] is True and out["failures"] == 1
    assert "INCOMPLETE: 1 of 8 runs failed on infrastructure" in err and "--resume" not in err
    assert f"The evidence of this event is written ({out['evidence']['path']})" in err
    assert "the failed runs are not part of it" in err and "This event wrote no gate for f" in err
    assert new_events(err) == [["--skill", "demo", "--cases", "2", "--baseline", "--model", "f"]]
    assert plan(new_events(err)[0], capsys) == {(2, "with_skill", "f"), (2, "without_skill", "f")}


def test_evidence_written_a_failed_run_with_the_skill_names_a_new_event_without_a_baseline(tmp_path, monkeypatch, capsys):
    skill, out, err = failed_event(tmp_path, monkeypatch, capsys, fail_q_with_f=9)
    assert out["evidence"]["written"] is True and "--resume" not in err
    assert new_events(err) == [["--skill", "demo", "--cases", "2", "--model", "f"]]
    assert plan(new_events(err)[0], capsys) == {(2, "with_skill", "f")}


def test_evidence_written_a_case_is_named_once_per_model_and_the_command_really_runs(tmp_path, monkeypatch, capsys):
    skill, out, err = failed_event(tmp_path, monkeypatch, capsys, fail_q_with_f=9, fail_q_without_f=9, fail_p_with_f=9)
    assert new_events(err) == [["--skill", "demo", "--cases", "2", "--baseline", "--model", "f"],
                               ["--skill", "demo", "--cases", "1", "--model", "f"]]
    for path in (tmp_path / "adapters" / "h").glob("fail-*"):
        path.unlink()
    for argv in new_events(err):
        assert er.main(argv) == 0
        assert json.loads(capsys.readouterr().out)["evidence"]["written"] is True
    assert len(t.evidence_of(skill)) == 3 and er.load_status().evidence_problems(str(tmp_path)) == ({}, 3)


def test_evidence_not_written_the_message_still_names_resume(tmp_path, monkeypatch, capsys):
    skill, out, err = failed_event(tmp_path, monkeypatch, capsys, fail_q_with_m=9)
    assert out["evidence"]["written"] is False and t.evidence_of(skill) == []
    assert ("INCOMPLETE: 1 of 8 runs failed on infrastructure and have no score (benchmark.json infra_failures). Run them again, "
            f"and only them, with: python3 evals/eval_run.py --resume {out['iteration_dir']} (a run still failing after 3 "
            "resumption(s) is written as a timeout with score 0). Do not change the skill for them.\n") in err
    assert new_events(err) == []


def test_a_trial_that_wrote_no_evidence_still_names_resume(tmp_path, monkeypatch, capsys):
    skill, out, err = failed_event(tmp_path, monkeypatch, capsys, argv=BOTH + ["--scratch"], fail_q_without_f=9)
    assert out["evidence"]["written"] is False and f"--resume {out['iteration_dir']}" in err and new_events(err) == []


def test_a_closed_event_wrote_its_evidence_so_it_names_no_resume(tmp_path, monkeypatch, capsys):
    skill, out, err = failed_event(tmp_path, monkeypatch, capsys, fail_q_without_m=9)
    assert out["evidence"]["written"] is False
    assert er.main(["--close", str(tmp_path / out["iteration_dir"])]) == 0
    err = capsys.readouterr().err
    assert "--resume" not in err and new_events(err) == [["--skill", "demo", "--cases", "2", "--baseline", "--model", "m"]]


def test_a_key_refused_after_the_lead_model_finished_names_no_resume(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FLOORKEY", "floorkey-value")
    skill, out, err = failed_event(tmp_path, monkeypatch, capsys, argv=BOTH + ["--jobs", "1"],
                                   gate={"f": {"pass_env": ["FLOORKEY"]}}, auth_q_without_f=9)
    assert out["evidence"]["written"] is True and err.count("KEY REFUSED") == 2
    assert "--resume" not in err and "floorkey-value" not in err
    assert new_events(err) == [["--skill", "demo", "--cases", "2", "--baseline", "--model", "f"]]


MODEL = [("m1", "own/x")]


@pytest.mark.parametrize("options, failure, expected", [
    ({"platform": "chirp"}, "with_skill", ["--skill", "demo", "--platform", "chirp", "--cases", "c-1", "--model", "own/x", "--harness", "h"]),
    ({"skill_dir": "/a folder/demo", "allow_web_cases": True}, "without_skill",
     ["--skill-dir", "/a folder/demo", "--cases", "c-1", "--baseline", "--model", "own/x", "--allow-web-cases"]),
    ({"max_cost": "0.50"}, "with_skill", ["--skill", "demo", "--cases", "c-1", "--model", "own/x", "--harness", "h", "--max-cost-usd", "0.50"]),
])
def test_the_new_event_keeps_what_the_failed_one_was_run_with(options, failure, expected):
    failures = [{"case": "c-1", "variant": failure, "slot": "m1", "run": k} for k in (1, 2)]
    command, = er.new_event_commands({"skill": "demo", **options}, {}, MODEL, {"m1": "h"}, failures)
    assert command.startswith(PREFIX) and shlex.split(command[len(PREFIX):]) == expected
