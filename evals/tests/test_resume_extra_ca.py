"""A --resume behind the extra CA never turns an event that may write evidence into a trial, and what a close or a refusal says
about the CA comes from the event, not from the shell. No model is called.

Run: uv run --with pytest pytest evals/tests/test_resume_extra_ca.py
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest


def load(module, name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{module}.py"))
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


x = load("test_close_extra_ca", "close_extra_ca_tests_for_resume_extra_ca")
d, t, er = x.d, x.t, x.er  # one instance of the runner and its stand-ins for this file
sc = d.sc
own_lock_folder = t.own_lock_folder


def start(capsys, code=1):
    assert er.main(["--skill", "demo"]) == code
    return json.loads(capsys.readouterr().out)


def refusal(capsys, argv):
    with pytest.raises(SystemExit) as stop:
        er.main(argv)
    assert stop.value.code == 2
    return capsys.readouterr().err


def test_a_resume_behind_the_extra_ca_of_an_event_that_ran_without_it_is_refused_before_any_run(tmp_path, monkeypatch, capsys):
    skill = x.open_demo(tmp_path, monkeypatch)
    out = start(capsys)
    folder = tmp_path / out["iteration_dir"]
    before = {name: (folder / name).read_bytes() for name in ("event.json", "ledger.jsonl", "benchmark.json")}
    with monkeypatch.context() as behind:
        t.in_ca_mode(behind)
        said = refusal(capsys, ["--resume", out["iteration_dir"]])
    assert "ran without the extra CA" in said and f"--close {out['iteration_dir']}" in said
    assert {name: (folder / name).read_bytes() for name in before} == before
    (tmp_path / "adapters" / "h" / "fail-q-with-m").unlink()
    assert er.main(["--resume", out["iteration_dir"]]) == 0  # without the CA, where it began
    capsys.readouterr()
    assert "upstream_tls" not in x.event_line(skill)


def test_an_event_that_began_behind_the_extra_ca_resumes_with_it(tmp_path, monkeypatch, capsys):
    x.open_demo(tmp_path, monkeypatch)
    t.in_ca_mode(monkeypatch)
    out = start(capsys)
    assert er.main(["--resume", out["iteration_dir"]]) == 1


def test_with_the_gate_key_on_a_resume_behind_the_extra_ca_goes_on(tmp_path, monkeypatch, capsys):
    x.open_demo(tmp_path, monkeypatch, x.ACCEPTED)
    out = start(capsys)
    t.in_ca_mode(monkeypatch)
    assert er.main(["--resume", out["iteration_dir"]]) == 1
    assert x.event_of(tmp_path, out)["upstream_ca_passes"] == [t.CA_HASH]


def test_a_close_without_the_extra_ca_keeps_the_host_cpus_and_prints_no_ca(tmp_path, monkeypatch, capsys):
    x.open_demo(tmp_path, monkeypatch, x.ACCEPTED)
    with monkeypatch.context() as behind:
        t.in_ca_mode(behind, cpus=4)
        out = start(capsys)
    d.close(capsys, out["iteration_dir"])
    bench = json.loads((tmp_path / out["iteration_dir"] / "benchmark.json").read_text())
    assert bench["host_cpus"] == 4


def test_a_close_from_a_shell_with_the_extra_ca_prints_no_ca(tmp_path, monkeypatch, capsys):
    x.open_demo(tmp_path, monkeypatch)
    out = start(capsys)
    t.in_ca_mode(monkeypatch)
    _, err = d.close(capsys, out["iteration_dir"])
    assert "UPSTREAM TLS" not in err


def new_event_refusal(tmp_path, monkeypatch, capsys, opened_behind, asked_behind):
    skill = x.open_demo(tmp_path, monkeypatch, x.ACCEPTED)
    stop = sc.change_during(monkeypatch, skill)
    with monkeypatch.context() as shell:
        if opened_behind:
            t.in_ca_mode(shell)
        start(capsys)
    stop()
    with monkeypatch.context() as shell:
        if asked_behind:
            t.in_ca_mode(shell)
        return refusal(capsys, ["--skill", "demo"])


def test_the_refused_new_event_names_the_ca_variable_of_an_open_event_behind_it(tmp_path, monkeypatch, capsys):
    assert sc.CA_NOTE in new_event_refusal(tmp_path, monkeypatch, capsys, opened_behind=True, asked_behind=False)


def test_the_refused_new_event_does_not_take_the_ca_variable_from_the_shell(tmp_path, monkeypatch, capsys):
    assert sc.CA_NOTE not in new_event_refusal(tmp_path, monkeypatch, capsys, opened_behind=False, asked_behind=True)
