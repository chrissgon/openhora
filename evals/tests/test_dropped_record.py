"""Tests of the record left when the skill folder changed during an event ("record": "dropped"), by `--close` of an open event
or by the end of a completed one: its closed form, who writes it, and that no figure reads it. No model is called.

Run: uv run --with pytest pytest evals/tests/test_dropped_record.py
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import shutil
from pathlib import Path

import pytest


def load(module, name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{module}.py"))
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


sc = load("test_skill_changed_message", "skill_changed_tests_for_dropped_record")
t, ti, er = sc.t, sc.ti, sc.er
es = ti.es  # eval_status itself: er.load_status() is the runner's own view of it
own_lock_folder = t.own_lock_folder
FOLDER = sc.FOLDER
KINDS = sc.KINDS


def versioned(tmp_path, skill):
    line = {"version": "0.3.0", "content_sha256": es.content_hash(str(skill)), "class": "new", "date": "2030-01-01"}
    (skill / "evals" / "versions.jsonl").write_text(json.dumps(line) + "\n")


def dropped_files(skill):
    found = []
    for path in sorted((skill / "evals" / "evidence").glob("lab-*.jsonl")) if (skill / "evals" / "evidence").is_dir() else []:
        lines = [json.loads(line) for line in path.read_text().splitlines()]
        if lines[0]["record"] == "dropped":
            found.append((path, lines))
    return found


def make_open(tmp_path, monkeypatch, capsys, argv=None, gate=None, prior=False, change=True, marker="fail-q-with-m", **markers):
    """A demo skill with an event left open (the lead model's run of case 2 failed), its folder changed during it."""
    monkeypatch.chdir(tmp_path)
    skill = t.control_demo(tmp_path, monkeypatch, **markers)
    t.configure_gate(tmp_path, **(gate or {}))
    versioned(tmp_path, skill)
    if prior:
        assert er.main(["--skill", "demo"]) == 0
        capsys.readouterr()
    (tmp_path / "adapters" / "h" / marker).write_text("99\n")
    stop = sc.change_during(monkeypatch, skill) if change else (lambda: None)
    assert er.main(argv or ["--skill", "demo"]) == 1
    stop()
    out = json.loads(capsys.readouterr().out)
    return skill, out


def close(capsys, folder, code=0):
    assert er.main(["--close", folder]) == code
    captured = capsys.readouterr()
    return json.loads(captured.out), captured.err


def last_json(capsys):
    return json.loads(capsys.readouterr().out)


# --- the close ------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", KINDS)
def test_the_close_of_a_changed_folder_writes_one_record_and_runs_nothing(tmp_path, monkeypatch, capsys, kind):
    monkeypatch.chdir(tmp_path)
    skill = t.control_demo(tmp_path, monkeypatch, fail_q_with_m=99)
    t.configure_gate(tmp_path)
    original = es.content_hash(str(skill))
    stop = sc.change_during(monkeypatch, skill)
    assert er.main(KINDS[kind][0]) == 1
    stop()
    out = last_json(capsys)
    expected_runs = sc.benchmark(tmp_path, out)["expected_runs"]
    benchmark = (tmp_path / FOLDER / "benchmark.json").read_bytes()
    before = t.calls(tmp_path)
    result, err = close(capsys, FOLDER)
    assert t.calls(tmp_path) == before and (tmp_path / FOLDER / "benchmark.json").read_bytes() == benchmark
    (path, lines), = dropped_files(skill)
    record, = lines
    assert record["kind"] == kind and record["skill"] == "demo" and path.name == f"lab-{record['test']}.jsonl"
    assert record["content_sha256"] == original and record["found_sha256"] == es.content_hash(str(skill)) != original
    assert record["reason"] == "skill-folder-changed" and record["version"] == "0.3.0"
    assert record["planned_runs"] == expected_runs and record["scored_runs"] == expected_runs - 1
    assert record["models"] == ["m", "f"] and record["adapters"] == {"m": "h", "f": "h"} and "imported" not in record
    assert result == {"iteration_dir": FOLDER, "evidence": {
        "written": False, "record": str(path.relative_to(tmp_path)), "reason": "skill-folder-changed",
        "test": record["test"], "kind": kind, "home": "repository"}}
    assert str(path.relative_to(tmp_path)) in err and "Commit it" in err and sc.named(err) == [KINDS[kind][2]]
    state = json.loads((tmp_path / FOLDER / "event.json").read_text())
    assert state["state"] == "closed" and state["dropped"] is True and state["written"] == result["evidence"]["record"]
    assert es.evidence_problems(str(tmp_path)) == ({}, 1)
    assert es.evidence_file_problems(str(path), str(tmp_path), "demo", strict=True) == []


def test_a_closed_event_is_neither_closed_nor_resumed_again(tmp_path, monkeypatch, capsys):
    skill, _ = make_open(tmp_path, monkeypatch, capsys)
    close(capsys, FOLDER)
    for argv in (["--close", FOLDER], ["--resume", FOLDER]):
        err = sc.refused(capsys, argv)
        assert "was closed with a record of a dropped test" in err and "wrote its evidence" not in err
    assert len(dropped_files(skill)) == 1


def test_a_folder_put_back_closes_as_before_and_keeps_its_run_lines(tmp_path, monkeypatch, capsys):
    skill, _ = make_open(tmp_path, monkeypatch, capsys, change=False)
    original = (skill / "SKILL.md").read_text()
    (skill / "SKILL.md").write_text(original + "An edit.\n")
    (skill / "SKILL.md").write_text(original)
    result, _ = close(capsys, FOLDER)
    assert result["evidence"]["written"] is True and dropped_files(skill) == []
    (event, runs), = t.evidence_of(skill)
    assert event["record"] == "test" and len(runs) >= 1


def test_a_trial_is_closed_with_no_record(tmp_path, monkeypatch, capsys):
    skill, _ = make_open(tmp_path, monkeypatch, capsys, argv=["--skill", "demo", "--scratch"])
    result, err = close(capsys, FOLDER)
    assert result["evidence"]["record"] is None and "trial" in err and not (skill / "evals" / "evidence").exists()
    state = json.loads((tmp_path / FOLDER / "event.json").read_text())
    assert state["state"] == "closed" and "dropped" not in state
    assert "there is nothing to close" in sc.refused(capsys, ["--close", FOLDER])


def test_a_folder_that_is_gone_is_refused_until_it_is_back(tmp_path, monkeypatch, capsys):
    skill, _ = make_open(tmp_path, monkeypatch, capsys)
    moved = tmp_path / "moved"
    shutil.move(str(skill), str(moved))
    err = sc.refused(capsys, ["--close", FOLDER])
    assert "put the folder back" in err and not skill.exists()
    assert json.loads((tmp_path / FOLDER / "event.json").read_text())["state"] == "open"
    shutil.move(str(moved), str(skill))
    close(capsys, FOLDER)
    assert len(dropped_files(skill)) == 1


def test_a_missing_skill_md_is_refused_and_an_unparseable_one_is_recorded(tmp_path, monkeypatch, capsys):
    skill, _ = make_open(tmp_path, monkeypatch, capsys)
    (skill / "SKILL.md").rename(skill / "gone.md")
    assert "put the folder back" in sc.refused(capsys, ["--close", FOLDER])
    (skill / "SKILL.md").write_bytes(b"\xff\xfe not text at all")
    close(capsys, FOLDER)
    (_, (record,)), = dropped_files(skill)
    assert record["found_sha256"] == es.content_hash(str(skill)) and record["version"] == "0.3.0"


@pytest.mark.parametrize("broken", ['{"evals": [{"id": 1, "prompt": "changed", "assertions": ["a"]}]}', "not json"],
                         ids=["case changed", "evals.json broken"])
def test_the_close_reads_neither_the_cases_nor_the_keys_nor_the_container(tmp_path, monkeypatch, capsys, broken):
    monkeypatch.setenv("FLOORKEY", "floorkey-value")
    skill, _ = make_open(tmp_path, monkeypatch, capsys, gate={"f": {"pass_env": ["FLOORKEY"]}})
    (skill / "evals" / "evals.json").write_text(broken)
    monkeypatch.delenv("FLOORKEY")

    def down():
        raise RuntimeError("no container")
    monkeypatch.setattr(er.load_executor(), "ensure", down)
    close(capsys, FOLDER)
    assert len(dropped_files(skill)) == 1


def test_an_event_killed_before_its_ledger_has_no_scored_run(tmp_path, monkeypatch, capsys):
    skill, out = make_open(tmp_path, monkeypatch, capsys)
    (tmp_path / FOLDER / "ledger.jsonl").unlink()
    close(capsys, FOLDER)
    (_, (record,)), = dropped_files(skill)
    assert record["scored_runs"] == 0 and record["planned_runs"] > 0


def test_a_crash_between_the_record_and_the_event_file_is_finished_by_closing_again(tmp_path, monkeypatch, capsys):
    skill, _ = make_open(tmp_path, monkeypatch, capsys)
    event_file = tmp_path / FOLDER / "event.json"
    before = event_file.read_text()
    close(capsys, FOLDER)
    (path, _), = dropped_files(skill)
    kept = path.read_bytes()
    event_file.write_text(before)
    result, _ = close(capsys, FOLDER)
    assert path.read_bytes() == kept and result["evidence"]["record"] == str(path.relative_to(tmp_path))
    assert json.loads(event_file.read_text())["state"] == "closed"
    event_file.write_text(before)
    path.write_text("{}\n")
    assert "is never overwritten" in sc.refused(capsys, ["--close", FOLDER])
    assert path.read_text() == "{}\n" and json.loads(event_file.read_text())["state"] == "open"


@pytest.mark.parametrize("gone", [False, True], ids=["folder there", "folder gone"])
def test_an_imported_skill_is_recorded_in_the_local_folder(tmp_path, tmp_path_factory, monkeypatch, capsys, gone):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ti, "t", t)
    monkeypatch.setattr(ti, "er", er)
    ti.standin(tmp_path, monkeypatch, runner=t.CONTROL)
    t.configure_gate(tmp_path)
    folder = ti.imported(tmp_path, tmp_path_factory)
    (tmp_path / "adapters" / "h" / "fail-q-with-m").write_text("99\n")
    stop = sc.change_during(monkeypatch, folder)
    assert er.main(["--skill-dir", str(folder)]) == 1
    stop()
    capsys.readouterr()
    if gone:
        shutil.rmtree(folder)
    result, err = close(capsys, FOLDER)
    path = Path(result["evidence"]["record"])
    record = json.loads(path.read_text())
    assert path.parent == ti.local_base() / "imported" / "demo" and result["evidence"]["home"] == "local"
    assert record["imported"] is True and (record["found_sha256"] is None) is gone
    assert "Commit it" not in err and "scripts/skill_import.py check" in err and "scripts/skill_import.py audit" in err
    assert not (tmp_path / "skills").exists()


def test_resume_of_a_changed_folder_is_still_refused(tmp_path, monkeypatch, capsys):
    skill, _ = make_open(tmp_path, monkeypatch, capsys)
    assert "changed since the event" in sc.refused(capsys, ["--resume", FOLDER])
    assert dropped_files(skill) == []


# --- the record's closed form ---------------------------------------------------------------------------------------------------

TEST = "20300102T030405Z-0123abcd"
RECORD = {"record": "dropped", "skill": "demo", "test": TEST, "kind": "full", "version": "0.3.0", "content_sha256": "a" * 64,
          "found_sha256": "b" * 64, "reason": "skill-folder-changed", "started": "2030-01-02", "date": "2030-01-03",
          "models": ["m", "f"], "adapters": {"m": "h", "f": "h"}, "cases": {"1": "c" * 64}, "planned_runs": 4, "scored_runs": 3}
STRICT = {"models": {"m", "f"}, "runs": 3, "lab": {"m": "h", "f": "h"}}


def written(tmp_path, lines, name=f"lab-{TEST}.jsonl"):
    folder = tmp_path / "skills" / "demo" / "evals" / "evidence"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return str(path)


def changed(**changes):
    return {**copy.deepcopy(RECORD), **changes}


@pytest.mark.parametrize("record", [RECORD, changed(found_sha256=None), changed(scored_runs=0), changed(scored_runs=4)],
                         ids=["as it is", "no found hash", "none scored", "all scored"])
def test_a_valid_record_has_no_problem(tmp_path, record):
    assert es.evidence_file_problems(written(tmp_path, [record]), str(tmp_path), "demo", strict=STRICT) == []


BAD = {
    "extra key": [changed(note="x")],
    "score key": [changed(score=1.0)],
    "gate key": [changed(gate={})],
    "missing key": [{k: v for k, v in RECORD.items() if k != "reason"}],
    "second line": [RECORD, RECORD],
    "run line after it": [RECORD, {"record": "run"}],
    "equal hashes": [changed(found_sha256="a" * 64)],
    "bad found hash": [changed(found_sha256="zz")],
    "unknown reason": [changed(reason="because")],
    "bad kind": [changed(kind="big")],
    "bad version": [changed(version="0.3")],
    "bad date": [changed(date="yesterday")],
    "bad started": [changed(started=None)],
    "other test": [changed(test="20300102T030405Z-ffffffff")],
    "other skill": [changed(skill="other")],
    "no cases": [changed(cases={})],
    "more scored than planned": [changed(scored_runs=5)],
    "negative": [changed(scored_runs=-1)],
    "a rate": [changed(scored_runs=0.5)],
    "adapters do not match": [changed(adapters={"m": "h"})],
    "imported false": [changed(imported=False)],
    "not a lab model": [changed(models=["m", "x"], adapters={"m": "h", "x": "h"})],
    "not the lab adapter": [changed(adapters={"m": "h", "f": "other"})],
}


@pytest.mark.parametrize("lines", BAD.values(), ids=list(BAD))
def test_a_malformed_record_is_refused(tmp_path, lines):
    assert es.evidence_file_problems(written(tmp_path, lines), str(tmp_path), "demo", strict=STRICT)


def test_a_record_under_another_name_or_marked_imported_is_refused_in_the_repository(tmp_path):
    assert es.evidence_file_problems(written(tmp_path, [RECORD], name="lab-x.jsonl"), str(tmp_path), "demo")
    (tmp_path / "skills" / "demo" / "evals" / "evidence" / "lab-x.jsonl").unlink()
    (tmp_path / "skills" / "demo" / "SKILL.md").write_text("# demo\n")
    path = written(tmp_path, [changed(imported=True)])
    assert es.evidence_file_problems(path, str(tmp_path), "demo") == []
    found, _ = es.evidence_problems(str(tmp_path))
    assert "imported marks" in str(found)


# --- no figure reads it ---------------------------------------------------------------------------------------------------------

def figures(tmp_path, skill):
    root, folder = str(tmp_path), str(skill)
    gate = es.load_gate(root)
    cfg = es.as_subject(gate, "m")
    return (es.skill_band(root, folder, gate, None), es.gate_of(folder, cfg),
            es.pooled_state(root, folder, cfg, es.skill_evidence(folder)), es.newest_lab_version(folder),
            es.z_spent(es.read_versions(folder)[0], folder))


@pytest.mark.parametrize("newer", [False, True], ids=["same X.Y", "newer X.Y"])
@pytest.mark.parametrize("prior", [False, True], ids=["no prior test", "a prior passing full test"])
@pytest.mark.parametrize("kind", KINDS)
def test_no_figure_changes_with_the_record(tmp_path, monkeypatch, capsys, kind, prior, newer):
    skill, out = make_open(tmp_path, monkeypatch, capsys, argv=KINDS[kind][0], prior=prior)
    original = (skill / "SKILL.md").read_text().replace("An edit made while the event runs.\n", "")
    close(capsys, out["iteration_dir"])
    (path, lines), = dropped_files(skill)
    if newer:
        (skill / "SKILL.md").write_text(original.replace('version: "0.3"', 'version: "0.4"'))
        with open(skill / "evals" / "versions.jsonl", "a") as f:
            f.write(json.dumps({"version": "0.4.0", "content_sha256": es.content_hash(str(skill)), "class": "y",
                                "date": "2030-01-02"}) + "\n")
    else:
        (skill / "SKILL.md").write_text(original)
    with_record = figures(tmp_path, skill)
    assert es.evidence_problems(str(tmp_path))[0] == {}
    assert es.evidence_file_problems(str(path), str(tmp_path), "demo", strict=True) == []
    path.unlink()
    assert figures(tmp_path, skill) == with_record
    if prior:
        assert with_record[0]["last_full_test"] and with_record[3] == "0.3.0"


# --- status says it, on stderr only ---------------------------------------------------------------------------------------------

def status_of(tmp_path, capsys, *argv):
    assert es.main(["status", *argv], root=str(tmp_path)) == 0
    captured = capsys.readouterr()
    return captured.out, captured.err


def test_status_names_each_dropped_test_and_prints_the_same_figures(tmp_path, monkeypatch, capsys):
    skill, _ = make_open(tmp_path, monkeypatch, capsys)
    close(capsys, FOLDER)
    (path, (record,)), = dropped_files(skill)
    out, err = status_of(tmp_path, capsys, "--skill", "demo")
    line = (f"DROPPED TEST demo: full test {record['test']} of version 0.3.0, closed {record['date']}: the skill folder changed "
            f"({record['scored_runs']} of {record['planned_runs']} runs scored)\n")
    assert line in err
    (tmp_path / "docs").mkdir()
    shutil.copyfile(Path(es.__file__).parents[1] / "docs" / "inventory.md", tmp_path / "docs" / "inventory.md")
    table = es.inventory_text(str(tmp_path))[1]
    path.unlink()
    assert status_of(tmp_path, capsys, "--skill", "demo") == (out, err.replace(line, ""))
    assert es.inventory_text(str(tmp_path))[1] == table


def test_status_names_a_local_and_an_imported_record(tmp_path, tmp_path_factory, monkeypatch, capsys):
    monkeypatch.setattr(ti, "t", t)
    monkeypatch.setattr(ti, "er", er)
    ti.standin(tmp_path, monkeypatch, runner=t.CONTROL)
    folder = ti.imported(tmp_path, tmp_path_factory)
    for base, imported in ((ti.local_base() / "demo", False), (ti.local_base() / "imported" / "demo", True)):
        base.mkdir(parents=True, exist_ok=True)
        (base / f"lab-{TEST}.jsonl").write_text(json.dumps(changed(**({"imported": True} if imported else {}))) + "\n")
    (tmp_path / "skills" / "demo").mkdir(parents=True)
    (tmp_path / "skills" / "demo" / "SKILL.md").write_text(t.SKILL_MD)
    assert status_of(tmp_path, capsys, "--skill", "demo")[1].count("DROPPED TEST demo:") == 1
    shutil.rmtree(tmp_path / "skills")
    assert status_of(tmp_path, capsys, "--skill-dir", str(folder))[1].count("DROPPED TEST demo:") == 1


def test_the_author_of_a_record_is_no_owner_in_the_field_signal(tmp_path, monkeypatch, capsys):
    """An owner's failed verdicts are not held to one per contributor (field_view): a record must not make one of its author."""
    skill, out = make_open(tmp_path, monkeypatch, capsys)
    written, _ = close(capsys, out["iteration_dir"])
    rel = written["evidence"]["record"].replace(os.sep, "/")
    folder, content = skill / "evals" / "evidence", es.content_hash(str(skill))
    field = folder / "field-0a1b2c3d4e5f.jsonl"
    lines = []
    for n in range(3):
        use = f"{n:08x}"
        lines += [{"record": "use", "use": use, "model": "m"}, {"record": "verdict", "use": use, "model": "m", "judge": "user", "score": 0}]
    field.write_text("".join(json.dumps({**line, "skill": "demo", "version": "0.3.0", "content_sha256": content, "week": "2030-W01"}) + "\n"
                             for line in lines))
    monkeypatch.setattr(es, "field_file_problems", lambda *a, **k: [])
    authors = {str(field.relative_to(tmp_path)).replace(os.sep, "/"): "sam@mail.example"}
    signal = lambda extra: es.field_view(str(tmp_path), str(skill), es.as_subject(es.load_gate(str(tmp_path)), "m"), {**authors, **extra}, [], "0.3.0")["signal"]
    assert signal({}) == signal({rel: "sam@mail.example"}) == 1
    lab = folder / "lab-20300101T000000Z-0a1b2c3d.jsonl"
    lab.write_text(json.dumps({"record": "test"}) + "\n")
    assert signal({str(lab.relative_to(tmp_path)).replace(os.sep, "/"): "sam@mail.example"}) == 3  # real lab evidence does


def test_the_close_keeps_what_the_event_left_in_its_run_folder(tmp_path, monkeypatch, capsys):
    skill, out = make_open(tmp_path, monkeypatch, capsys)
    kept = tmp_path / out["evidence"]["scratch"]
    before = kept.read_bytes()
    close(capsys, out["iteration_dir"])
    assert kept.read_bytes() == before and json.loads(before.splitlines()[0])["record"] == "test"


def test_resume_of_an_imported_skill_that_changed_names_the_close_before_the_audit(tmp_path, tmp_path_factory, monkeypatch, capsys):
    monkeypatch.setattr(ti, "t", t)
    monkeypatch.setattr(ti, "er", er)
    ti.standin(tmp_path, monkeypatch, runner=t.CONTROL)
    folder = ti.imported(tmp_path, tmp_path_factory)
    (tmp_path / "adapters" / "h" / "fail-q-with-m").write_text("99\n")
    assert er.main(["--skill-dir", str(folder), "--quick", "--model", "m"]) == 1
    event = str(tmp_path / json.loads(capsys.readouterr().out)["iteration_dir"])
    (folder / "SKILL.md").write_text((folder / "SKILL.md").read_text() + "An edit.\n")
    with pytest.raises(SystemExit) as e:
        er.main(["--resume", event])
    err = capsys.readouterr().err
    assert e.value.code == 2 and "not tested yet" not in err
    assert err.index("--close ") < err.index("skill_import.py check") and "--skill-dir" in err


# --- an event whose process is alive, a folder that is gone, a gate file that moved ------------------------------------------------

@pytest.mark.parametrize("fails", [True, False], ids=["ends open", "ends complete, folder put back"])
def test_a_running_event_is_not_closed_with_a_record(tmp_path, monkeypatch, capsys, fails):
    monkeypatch.chdir(tmp_path)
    skill = t.control_demo(tmp_path, monkeypatch, **({"fail_q_with_m": 99} if fails else {}))
    t.configure_gate(tmp_path)
    versioned(tmp_path, skill)
    before, real, tried = (skill / "SKILL.md").read_text(), er.stage_run, []

    def spy(*args, **kwargs):
        staged = real(*args, **kwargs)
        if not tried:
            tried.append(None)
            (skill / "SKILL.md").write_text(before + "An edit.\n")
            event = "evals-workspace/demo/iteration-1"
            for argv in (["--close", event], ["--resume", event], ["--skill", "demo"]):
                with pytest.raises(SystemExit) as e:
                    er.run(argv)  # main() would sweep the live event's folders: it is one process here
                tried.append((e.value.code, capsys.readouterr().err))
            if not fails:
                (skill / "SKILL.md").write_text(before)
        return staged
    monkeypatch.setattr(er, "stage_run", spy)
    code = er.main(["--skill", "demo", "--jobs", "1"])
    monkeypatch.setattr(er, "stage_run", real)
    out = last_json(capsys)
    assert [c for c, _ in tried[1:]] == [2, 2, 2]
    assert all("still running" in err and "python3 evals/eval_run.py --" not in err for _, err in tried[1:])
    if fails:
        assert code == 1 and not dropped_files(skill)
        close(capsys, out["iteration_dir"])
        assert len(dropped_files(skill)) == 1
        assert er.main(["--skill", "demo", "--quick", "--model", "f"]) == 0
    else:
        assert code == 0 and out["evidence"]["written"] is True and not dropped_files(skill)


def test_the_messages_say_to_put_a_missing_folder_back_before_the_close(tmp_path, monkeypatch, capsys):
    skill, out = make_open(tmp_path, monkeypatch, capsys)
    (skill / "SKILL.md").unlink()
    with pytest.raises(SystemExit) as e:
        er.main(["--resume", out["iteration_dir"]])
    err = capsys.readouterr().err
    assert e.value.code == 2 and err.index("folder back, with any content") < err.index("--close ")


def test_the_rebuilt_command_is_no_trial_when_the_gate_file_moved(tmp_path, monkeypatch, capsys):
    skill, out = make_open(tmp_path, monkeypatch, capsys)
    t.configure_gate(tmp_path, runs=2, timeout_seconds=1200, retries=1)
    with pytest.raises(SystemExit):
        er.main(["--resume", out["iteration_dir"]])
    refused = capsys.readouterr().err
    _, err = close(capsys, out["iteration_dir"])
    for text in (refused, err):
        assert "--skill demo --model m --model f`" in text
        assert not any(flag in text for flag in ("--runs", "--timeout", "--retries", "--grader"))


def test_an_open_event_of_another_skill_of_the_same_name_is_judged_by_its_own_folder(tmp_path, tmp_path_factory, monkeypatch, capsys):
    monkeypatch.setattr(ti, "t", t)
    monkeypatch.setattr(ti, "er", er)
    ti.standin(tmp_path, monkeypatch, runner=t.CONTROL)
    folder = ti.imported(tmp_path, tmp_path_factory)
    marker = tmp_path / "adapters" / "h" / "fail-q-with-m"
    marker.write_text("99\n")
    assert er.main(["--skill-dir", str(folder), "--quick", "--model", "m"]) == 1
    event = last_json(capsys)["iteration_dir"]
    shutil.copytree(folder, tmp_path / "skills" / "demo")
    (tmp_path / "skills" / "demo" / "SKILL.md").write_text((folder / "SKILL.md").read_text() + "An edit.\n")
    with pytest.raises(SystemExit) as e:
        er.main(["--skill", "demo", "--quick", "--model", "m"])
    err = capsys.readouterr().err
    assert e.value.code == 2 and f"resume it (--resume {event})" in err and "changed" not in err
    marker.unlink()
    assert er.main(["--resume", str(tmp_path / event)]) == 0  # as the message says


@pytest.mark.parametrize("fails", [True, False], ids=["a run failed", "every run passed"])
def test_an_event_closed_while_it_ran_with_its_lock_file_removed_stays_dropped(tmp_path, monkeypatch, capsys, fails):
    monkeypatch.chdir(tmp_path)
    skill = t.control_demo(tmp_path, monkeypatch, **({"fail_q_with_m": 99} if fails else {}))
    t.configure_gate(tmp_path)
    versioned(tmp_path, skill)
    before, real, done = (skill / "SKILL.md").read_text(), er.stage_run, []

    def spy(*args, **kwargs):
        staged = real(*args, **kwargs)
        if not done:
            done.append(True)
            (skill / "SKILL.md").write_text(before + "An edit.\n")
            (tmp_path / "evals-workspace/demo/iteration-1" / er.EVENT_LOCK).unlink()
            assert er.run(["--close", "evals-workspace/demo/iteration-1"]) == 0
            (skill / "SKILL.md").write_text(before)
        return staged
    monkeypatch.setattr(er, "stage_run", spy)
    with pytest.raises(SystemExit) as e:
        er.main(["--skill", "demo", "--jobs", "1"])
    monkeypatch.setattr(er, "stage_run", real)
    assert e.value.code == 2 and "not evidence" in capsys.readouterr().err
    (path, lines), = dropped_files(skill)
    assert len(lines) == 1
    state = tmp_path / "evals-workspace/demo/iteration-1/event.json"
    event = json.loads(state.read_text())
    assert (event["state"], event["dropped"]) == ("closed", True)
    # What a runner of before the lock leaves: its own state over the close. A new event is still accepted.
    state.write_text(json.dumps({**event, "state": "open", "written": None}))
    for left in (tmp_path / "adapters" / "h").glob("fail-*"):
        left.unlink()
    assert er.main(["--skill", "demo"]) == 0


def no_lock(monkeypatch):
    real = er.fcntl.flock

    def flock(handle, how):
        if str(getattr(handle, "name", "")).endswith(er.EVENT_LOCK):
            raise OSError(37, "No locks available")
        return real(handle, how)
    monkeypatch.setattr(er.fcntl, "flock", flock)


def test_a_file_system_with_no_lock_runs_the_event_without_it(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    t.control_demo(tmp_path, monkeypatch)
    t.configure_gate(tmp_path)
    no_lock(monkeypatch)
    assert er.main(["--skill", "demo"]) == 0 and last_json(capsys)["evidence"]["written"] is True


def test_a_file_system_with_no_lock_closes_a_changed_event_with_a_record(tmp_path, monkeypatch, capsys):
    skill, out = make_open(tmp_path, monkeypatch, capsys)
    no_lock(monkeypatch)
    close(capsys, out["iteration_dir"])
    assert len(dropped_files(skill)) == 1


def test_with_no_lock_an_event_closed_while_its_resume_starts_stays_dropped(tmp_path, monkeypatch, capsys):
    skill, out = make_open(tmp_path, monkeypatch, capsys, change=False)
    no_lock(monkeypatch)
    before, executor = (skill / "SKILL.md").read_text(), er.load_executor()
    real, done = executor.ensure, []

    def ensure():
        if not done:
            done.append(True)
            (skill / "SKILL.md").write_text(before + "An edit.\n")
            assert er.run(["--close", out["iteration_dir"]]) == 0
            (skill / "SKILL.md").write_text(before)
        return real()
    monkeypatch.setattr(executor, "ensure", ensure)
    for left in (tmp_path / "adapters" / "h").glob("fail-*"):
        left.unlink()
    calls = t.calls(tmp_path)
    with pytest.raises(SystemExit) as e:
        er.main(["--resume", out["iteration_dir"]])
    assert done and e.value.code == 2 and "was closed with a record" in capsys.readouterr().err
    assert t.calls(tmp_path) == calls and len(dropped_files(skill)) == 1
    assert json.loads((tmp_path / out["iteration_dir"] / "event.json").read_text())["dropped"] is True


def test_an_event_that_ends_while_it_is_being_closed_gets_no_record(tmp_path, monkeypatch, capsys):
    skill, out = make_open(tmp_path, monkeypatch, capsys)
    state, real = tmp_path / out["iteration_dir"] / "event.json", er.held_alone

    def ended(handle):  # its process writes its last state between the first reading and the lock
        state.write_text(json.dumps({**json.loads(state.read_text()), "state": "complete"}))
        return real(handle)
    monkeypatch.setattr(er, "held_alone", ended)
    with pytest.raises(SystemExit) as e:
        er.main(["--close", out["iteration_dir"]])
    assert e.value.code == 2 and "ended while it was being closed" in capsys.readouterr().err
    assert dropped_files(skill) == [] and json.loads(state.read_text())["state"] == "complete"


def test_a_new_event_names_what_the_close_of_the_other_folder_needs(tmp_path, tmp_path_factory, monkeypatch, capsys):
    monkeypatch.setattr(ti, "t", t)
    monkeypatch.setattr(ti, "er", er)
    ti.standin(tmp_path, monkeypatch, runner=t.CONTROL)
    folder = ti.imported(tmp_path, tmp_path_factory)
    skill = tmp_path / "skills" / "demo"
    shutil.copytree(folder, skill)
    (tmp_path / "adapters" / "h" / "fail-q-with-m").write_text("99\n")
    assert er.main(["--skill", "demo", "--quick", "--model", "m"]) == 1
    capsys.readouterr()
    shutil.rmtree(skill)
    with pytest.raises(SystemExit) as e:
        er.main(["--skill-dir", str(folder), "--quick", "--model", "m"])
    assert e.value.code == 2 and "put the skill's folder back, with any content, then close it first" in capsys.readouterr().err


@pytest.mark.parametrize("given, moved, kept", [([], 0.9, False), (["--threshold", "0.7"], 0.9, True)])
def test_the_threshold_is_named_only_when_it_was_given(tmp_path, monkeypatch, capsys, given, moved, kept):
    skill, out = make_open(tmp_path, monkeypatch, capsys, argv=["--skill", "demo", *given])
    t.configure_gate(tmp_path, threshold=moved)
    _, err = close(capsys, out["iteration_dir"])
    assert ("--threshold 0.7" in err) is kept and ("--threshold" in err) is kept


def test_no_harness_is_named_for_several_listed_models():
    gate = {"models": {"m": {"aliases": [], "adapter": "h2"}, "f": {"aliases": [], "adapter": "h"}}}
    o = {"skill": "demo", "models": ["m", "f"], "adapters": {"m": "h", "f": "h"}}
    assert "--harness" not in er.same_event_command(o, gate)
    one = er.same_event_command({**o, "models": ["m"], "adapters": {"m": "h"}}, gate)
    assert one.split()[-2:] == ["--harness", "h"]


def test_the_harness_named_is_the_one_of_the_unlisted_model():
    gate = {"models": {"m": {"aliases": [], "adapter": "h2"}}}
    o = {"skill": "demo", "models": ["m", "x"], "adapters": {"m": "h", "x": "k"}}
    assert er.same_event_command(o, gate).split()[-2:] == ["--harness", "k"]


# --- a completed test whose evidence is refused leaves the record itself (no --close) -------------------------------------------

def demo(tmp_path, monkeypatch, **markers):
    monkeypatch.chdir(tmp_path)
    skill = t.control_demo(tmp_path, monkeypatch, **markers)
    t.configure_gate(tmp_path)
    versioned(tmp_path, skill)
    return skill


def ended(capsys, argv):
    code = er.main(argv)
    captured = capsys.readouterr()
    return code, json.loads(captured.out), captured.err


def ended_changed(monkeypatch, capsys, folder, argv):
    stop = sc.change_during(monkeypatch, folder)
    found = ended(capsys, argv)
    stop()
    return found


def state_of(tmp_path, out):
    return json.loads((tmp_path / out["iteration_dir"] / "event.json").read_text())


@pytest.mark.parametrize("kind", KINDS)
def test_a_completed_event_of_a_changed_folder_leaves_one_record(tmp_path, monkeypatch, capsys, kind):
    skill = demo(tmp_path, monkeypatch)
    original = es.content_hash(str(skill))
    code, out, err = ended_changed(monkeypatch, capsys, skill, KINDS[kind][0])
    (path, (record,)), = dropped_files(skill)
    rel = str(path.relative_to(tmp_path))
    runs = sc.benchmark(tmp_path, out)["expected_runs"]
    assert code == 0 and record["kind"] == kind and (record["planned_runs"], record["scored_runs"]) == (runs, runs)
    assert record["content_sha256"] == original and record["found_sha256"] == es.content_hash(str(skill)) != original
    assert es.evidence_file_problems(str(path), str(tmp_path), "demo", strict=True) == []
    evidence = out["evidence"]
    assert (evidence["written"], evidence["path"], evidence["record"]) == (False, None, rel)
    assert sc.benchmark(tmp_path, out)["evidence"] == evidence
    state = state_of(tmp_path, out)
    assert (state["state"], state["dropped"], state["written"]) == ("closed", True, rel)
    reason = evidence["reason"]
    assert reason.startswith(f"{sc.CHANGED}: its runs are of another content, and the dropped test is recorded in {rel}; "
                             "the event cannot be resumed; start a new event, which runs everything again: `")
    assert sc.named(reason) == [KINDS[kind][2]]
    assert (f"EVIDENCE demo: no score and no run line written, only the record of the dropped test ({reason}). "
            "Commit it; it is never edited.\n") in err
    assert er.main(sc.named(reason)[0]) == 0 and last_json(capsys)["evidence"]["written"] is True


@pytest.mark.parametrize("prior", [False, True], ids=["no prior test", "a prior passing full test"])
def test_no_figure_nor_status_stdout_changes_with_the_record_of_a_completed_event(tmp_path, monkeypatch, capsys, prior):
    skill = demo(tmp_path, monkeypatch)
    original = (skill / "SKILL.md").read_text()
    if prior:
        assert er.main(["--skill", "demo"]) == 0
        capsys.readouterr()
    ended_changed(monkeypatch, capsys, skill, ["--skill", "demo"])
    (skill / "SKILL.md").write_text(original)
    (path, (record,)), = dropped_files(skill)
    with_record = figures(tmp_path, skill)
    out, err = status_of(tmp_path, capsys, "--skill", "demo")
    line = (f"DROPPED TEST demo: full test {record['test']} of version 0.3.0, closed {record['date']}: the skill folder changed "
            f"({record['scored_runs']} of {record['planned_runs']} runs scored)\n")
    assert line in err
    (tmp_path / "docs").mkdir()
    shutil.copyfile(Path(es.__file__).parents[1] / "docs" / "inventory.md", tmp_path / "docs" / "inventory.md")
    table = es.inventory_text(str(tmp_path))[1]
    path.unlink()
    assert figures(tmp_path, skill) == with_record
    assert status_of(tmp_path, capsys, "--skill", "demo") == (out, err.replace(line, ""))
    assert es.inventory_text(str(tmp_path))[1] == table


def test_a_failed_run_of_another_model_is_not_counted_as_scored(tmp_path, monkeypatch, capsys):
    skill = demo(tmp_path, monkeypatch, fail_q_with_f=9)
    code, out, err = ended_changed(monkeypatch, capsys, skill, ["--skill", "demo"])
    (_, (record,)), = dropped_files(skill)
    assert code == 1 and record["scored_runs"] == record["planned_runs"] - 1
    assert "INCOMPLETE:" in err and "--resume" not in err and "--close" not in err
    assert "--resume" not in out["evidence"]["reason"] and "--close" not in out["evidence"]["reason"]


@pytest.mark.parametrize("whole", [False, True], ids=["SKILL.md deleted", "folder deleted"])
def test_a_record_that_cannot_be_written_leaves_the_event_open(tmp_path, monkeypatch, capsys, whole):
    skill = demo(tmp_path, monkeypatch)
    kept, real = tmp_path / "kept", er.early_end_stats

    def gone(*args, **kwargs):  # after the last run, before the event's end reads the folder
        shutil.copytree(skill, kept)
        shutil.rmtree(skill) if whole else (skill / "SKILL.md").unlink()
        return real(*args, **kwargs)
    monkeypatch.setattr(er, "early_end_stats", gone)
    code, out, err = ended(capsys, ["--skill", "demo"])
    monkeypatch.setattr(er, "early_end_stats", real)
    assert code == 1 and out["evidence"]["written"] is False and "record" not in out["evidence"]
    assert state_of(tmp_path, out)["state"] == "open" and dropped_files(skill) == []
    reason = out["evidence"]["reason"]
    assert sc.named(reason)[0] == ["--close", FOLDER] and " The record could not be written now: " in reason
    assert reason.index("--close") < reason.index("The record could not be written now")
    shutil.copytree(kept, skill, dirs_exist_ok=True)
    (skill / "SKILL.md").write_text((skill / "SKILL.md").read_text() + "Other content.\n")
    assert "is open" in sc.refused(capsys, ["--skill", "demo"])
    close(capsys, FOLDER)
    assert len(dropped_files(skill)) == 1


@pytest.mark.parametrize("problem", ["invalid", "unwritable"])
def test_a_record_that_fails_its_check_or_its_write_leaves_the_event_open(tmp_path, monkeypatch, capsys, problem):
    skill = demo(tmp_path, monkeypatch)
    status = er.load_status()
    if problem == "invalid":
        real = status.evidence_file_problems
        monkeypatch.setattr(status, "evidence_file_problems", lambda path, *a, **k:
                            ["boom"] if f"{os.sep}dropped{os.sep}" in path else real(path, *a, **k))
        monkeypatch.setattr(er, "load_status", lambda: status)
    else:
        (skill / "evals" / "evidence").write_text("a file where the folder goes\n")
    code, out, _ = ended_changed(monkeypatch, capsys, skill, ["--skill", "demo"])
    assert code == 1 and state_of(tmp_path, out)["state"] == "open"
    assert " The record could not be written now: " in out["evidence"]["reason"]


def test_a_completed_event_of_an_imported_skill_is_recorded_in_the_local_folder(tmp_path, tmp_path_factory, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ti, "t", t)
    monkeypatch.setattr(ti, "er", er)
    ti.standin(tmp_path, monkeypatch, runner=t.CONTROL)
    t.configure_gate(tmp_path)
    folder = ti.imported(tmp_path, tmp_path_factory)
    code, out, err = ended_changed(monkeypatch, capsys, folder, ["--skill-dir", str(folder)])
    path = Path(out["evidence"]["record"])
    record = json.loads(path.read_text())
    assert code == 0 and path.parent == ti.local_base() / "imported" / "demo"
    assert record["imported"] is True and record["found_sha256"] == es.content_hash(str(folder))
    assert "Commit it" not in err and "It stays on this machine, outside the checkout.\n" in err
    assert not (tmp_path / "skills").exists()


def test_a_run_at_the_cap_of_resumptions_counts_as_scored_in_the_record(tmp_path, monkeypatch, capsys):
    skill = demo(tmp_path, monkeypatch, fail_q_with_m=99)
    t.configure_gate(tmp_path, max_resumes=1, retries=0)
    code, out, _ = ended(capsys, ["--skill", "demo"])
    assert code == 1 and state_of(tmp_path, out)["state"] == "open"
    _, out, _ = ended_changed(monkeypatch, capsys, skill, ["--resume", FOLDER])
    assert sc.benchmark(tmp_path, out)["timeouts"]
    (_, (record,)), = dropped_files(skill)
    assert record["scored_runs"] == record["planned_runs"] > 0


def test_a_crash_after_the_record_of_a_completed_event_is_finished_by_close(tmp_path, monkeypatch, capsys):
    skill = demo(tmp_path, monkeypatch)
    _, out, _ = ended_changed(monkeypatch, capsys, skill, ["--skill", "demo"])
    (path, _), = dropped_files(skill)
    kept = path.read_bytes()
    state = {k: v for k, v in state_of(tmp_path, out).items() if k != "dropped"}
    (tmp_path / FOLDER / "event.json").write_text(json.dumps({**state, "state": "open", "written": None}))
    result, _ = close(capsys, FOLDER)
    assert path.read_bytes() == kept and result["evidence"]["record"] == str(path.relative_to(tmp_path))


def test_a_completed_trial_leaves_no_record(tmp_path, monkeypatch, capsys):
    skill = demo(tmp_path, monkeypatch)
    _, out, _ = ended_changed(monkeypatch, capsys, skill, ["--skill", "demo", "--scratch"])
    assert not (skill / "evals" / "evidence").exists() and "record" not in out["evidence"]


def test_a_folder_put_back_before_the_end_leaves_its_lines_and_no_record(tmp_path, monkeypatch, capsys):
    skill = demo(tmp_path, monkeypatch)
    stop = sc.change_during(monkeypatch, skill, restore=True)
    code, out, _ = ended(capsys, ["--skill", "demo", "--jobs", "1"])
    stop()
    assert code == 0 and out["evidence"]["written"] is True and "record" not in out["evidence"]
    assert dropped_files(skill) == [] and t.evidence_of(skill)[0][1]


# --- a refused event stays refused when the folder is put back -------------------------------------------------------------------

def unrecorded(monkeypatch, capsys, skill, argv):
    """A complete event whose runs were staged from an edited SKILL.md, removed before the end so that no record can be written;
    the original text is put back afterwards."""
    original, real = (skill / "SKILL.md").read_text(), er.early_end_stats

    def gone(*args, **kwargs):
        (skill / "SKILL.md").unlink()
        return real(*args, **kwargs)
    monkeypatch.setattr(er, "early_end_stats", gone)
    code, out, _ = ended_changed(monkeypatch, capsys, skill, argv)
    monkeypatch.setattr(er, "early_end_stats", real)
    assert code == 1 and dropped_files(skill) == []
    (skill / "SKILL.md").write_text(original)
    return out


def only_the_record(skill):
    (path, (record,)), = dropped_files(skill)
    assert list((skill / "evals" / "evidence").glob("*.jsonl")) == [path]
    return path, record


@pytest.mark.parametrize("kind", KINDS)
def test_the_close_of_a_refused_event_with_the_folder_put_back_leaves_the_record(tmp_path, monkeypatch, capsys, kind):
    skill = demo(tmp_path, monkeypatch)
    original = es.content_hash(str(skill))
    out = unrecorded(monkeypatch, capsys, skill, KINDS[kind][0])
    runs = sc.benchmark(tmp_path, out)["expected_runs"]
    before = t.calls(tmp_path)
    result, _ = close(capsys, FOLDER)
    path, record = only_the_record(skill)
    assert t.calls(tmp_path) == before and result["evidence"]["record"] == str(path.relative_to(tmp_path))
    assert record["content_sha256"] == original and record["found_sha256"] is None  # what was found when it was refused
    assert (record["planned_runs"], record["scored_runs"]) == (runs, runs)


def test_the_resume_of_a_refused_event_with_the_folder_put_back_is_refused(tmp_path, monkeypatch, capsys):
    skill = demo(tmp_path, monkeypatch)
    unrecorded(monkeypatch, capsys, skill, ["--skill", "demo"])
    err = sc.refused(capsys, ["--resume", FOLDER])
    assert sc.named(err)[0] == ["--close", FOLDER] and not (skill / "evals" / "evidence").exists()


def test_a_new_event_beside_a_refused_one_names_the_close_and_no_resume(tmp_path, monkeypatch, capsys):
    skill = demo(tmp_path, monkeypatch)
    unrecorded(monkeypatch, capsys, skill, ["--skill", "demo"])
    err = sc.refused(capsys, ["--skill", "demo"])
    assert sc.named(err)[0] == ["--close", FOLDER] and "--resume" not in err


def test_the_record_of_a_refused_event_counts_a_run_at_the_cap(tmp_path, monkeypatch, capsys):
    skill = demo(tmp_path, monkeypatch, fail_q_with_m=99)
    t.configure_gate(tmp_path, max_resumes=1, retries=0)
    assert ended(capsys, ["--skill", "demo"])[0] == 1
    unrecorded(monkeypatch, capsys, skill, ["--resume", FOLDER])
    close(capsys, FOLDER)
    _, record = only_the_record(skill)
    assert record["scored_runs"] == record["planned_runs"] > 0


def test_a_crash_after_the_record_keeps_it_when_the_folder_is_put_back(tmp_path, monkeypatch, capsys):
    skill = demo(tmp_path, monkeypatch)
    original = (skill / "SKILL.md").read_text()
    _, out, _ = ended_changed(monkeypatch, capsys, skill, ["--skill", "demo"])
    path, _ = only_the_record(skill)
    kept = path.read_bytes()
    state = {k: v for k, v in state_of(tmp_path, out).items() if k != "dropped"}
    (tmp_path / FOLDER / "event.json").write_text(json.dumps({**state, "state": "open", "written": None}))
    (skill / "SKILL.md").write_text(original)
    close(capsys, FOLDER)
    assert only_the_record(skill)[0].read_bytes() == kept
