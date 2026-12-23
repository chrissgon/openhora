"""The extra-CA mark of an event is what its passes ran behind, never what the shell of a later --close has set: a close takes
no mark from its own shell and loses none the passes left. No model is called.

Run: uv run --with pytest pytest evals/tests/test_close_extra_ca.py
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path


def load(module, name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{module}.py"))
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


d = load("test_dropped_record", "dropped_record_tests_for_close_extra_ca")
t, er = d.t, d.er
own_lock_folder = t.own_lock_folder
ACCEPTED = {"extra_ca_evidence": True}


def event_of(tmp_path, out):
    return json.loads((tmp_path / out["iteration_dir"] / "event.json").read_text())


def event_line(skill):
    written, = (skill / "evals" / "evidence").glob("lab-*.jsonl")
    return json.loads(written.read_text().splitlines()[0])


def open_demo(tmp_path, monkeypatch, gate=None):
    """A demo skill and its gate file, with the lead model's run of case 2 set to fail, so that the event stays open."""
    monkeypatch.chdir(tmp_path)
    skill = t.control_demo(tmp_path, monkeypatch, fail_q_with_m=99)
    t.configure_gate(tmp_path, **(gate or {}))
    d.versioned(tmp_path, skill)
    return skill


def test_a_close_from_a_shell_with_the_extra_ca_does_not_make_a_trial_of_an_event_that_never_ran_behind_it(tmp_path, monkeypatch, capsys):
    skill, out = d.make_open(tmp_path, monkeypatch, capsys, change=False)
    with monkeypatch.context() as behind:
        t.in_ca_mode(behind)
        closed, _ = d.close(capsys, out["iteration_dir"])
    event = event_of(tmp_path, out)
    assert closed["evidence"]["written"] is True and event["state"] == "closed" and event["scratch"] is None
    assert "extra_ca_trial" not in event and "upstream_ca_passes" not in event
    assert "upstream_tls" not in event_line(skill)


def test_a_close_from_a_shell_without_the_extra_ca_keeps_the_mark_of_the_passes_behind_it(tmp_path, monkeypatch, capsys):
    skill = open_demo(tmp_path, monkeypatch, ACCEPTED)
    with monkeypatch.context() as behind:
        t.in_ca_mode(behind)
        assert er.main(["--skill", "demo"]) == 1
    out = json.loads(capsys.readouterr().out)
    d.close(capsys, out["iteration_dir"])
    assert event_of(tmp_path, out)["upstream_ca_passes"] == [t.CA_HASH]
    assert event_line(skill)["upstream_tls"] == "extra-ca"


def test_an_event_with_some_passes_behind_the_extra_ca_and_some_not_is_behind_it(tmp_path, monkeypatch, capsys):
    skill = open_demo(tmp_path, monkeypatch, ACCEPTED)
    assert er.main(["--skill", "demo"]) == 1  # the first pass without the CA
    out = json.loads(capsys.readouterr().out)
    with monkeypatch.context() as behind:
        t.in_ca_mode(behind)
        assert er.main(["--resume", out["iteration_dir"]]) == 1  # the second behind it
    assert er.main(["--resume", out["iteration_dir"]]) == 1  # the third without it again
    capsys.readouterr()
    d.close(capsys, out["iteration_dir"])
    assert event_of(tmp_path, out)["upstream_ca_passes"] == [t.CA_HASH]
    assert event_line(skill)["upstream_tls"] == "extra-ca"
