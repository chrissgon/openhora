"""Offline tests of the round-3 compile of the path B pilot (evals/pilots/path-b/round-3/compile.py, R3-A).

Run from the repository root:
    python3 scripts/test_slots.py -- uv run --with pytest==9.1.1 --with pytest-xdist==3.8.0 pytest -q \
        -n "$(python3 scripts/test_slots.py --workers)" evals/tests/test_pilot_b_r3_compile.py

The file loads both compile.py files by their paths. No model, no network and no runtime operation is used: each project
is a copy of a task's fixture, with git, in a temporary folder."""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "evals" / "pilots" / "path-b"
R2 = PILOT / "round-2"
R3 = PILOT / "round-3"
sys.path.insert(0, str(ROOT / "runtime"))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


C = _load("pilot_b_r3_compile", R3 / "compile.py")
C2 = _load("pilot_b_r3_compile_round_two", R2 / "compile.py")

FIXTURES = {**{f"T{i}": PILOT / "tasks" / f"T{i}" / "fixture" for i in range(1, 6)},
            **{f"H{i}": R2 / "tasks" / f"H{i}" / "fixture" for i in range(1, 5)}}
COUNTS = {"build-feature": 9, "fix-bug": 6, "improve-code": 6}
CASES = [(task, preset) for task in FIXTURES for preset in COUNTS]
BRIEF = "new:docs/design/briefs/<artifact>.md="
ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def project_of(task, tmp_path):
    dest = tmp_path / task
    shutil.copytree(FIXTURES[task], dest)
    for args in (["init", "-q"], ["add", "-A"],
                 ["-c", "user.name=t", "-c", "user.email=t@t.example", "-c", "commit.gpgsign=false",
                  "commit", "-q", "-m", "fixture"]):
        subprocess.run(["git"] + args, cwd=dest, check=True, env=ENV)
    return dest


def compiled(task, preset, tmp_path):
    view = C.view_of(str(project_of(task, tmp_path)))
    return C.compile(view, C.ROOT, ["preset:" + preset], name=f"pb-{task.lower()}-0")


def without_web(flow):
    return dict(flow, tasks=[{k: v for k, v in t.items() if k != "web"} for t in flow["tasks"]])


# 1, 2, 3 ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("task,preset", CASES)
def test_code_presets_have_a_fix_step_and_no_web(task, preset, tmp_path):
    got = compiled(task, preset, tmp_path)
    tasks = got["flow"]["tasks"]
    assert len(tasks) == COUNTS[preset]
    assert all(t["web"] is False for t in tasks)
    keys = [t["key"] for t in tasks]
    assert keys[-3:] == ["review", "fix", "pull-request"]
    by = {t["key"]: t for t in tasks}
    assert by["fix"]["skill"] == "eng-implement"
    assert "review" in by["fix"]["depends_on"]
    assert {"review", "fix"} <= set(by["pull-request"]["depends_on"])
    assert f"docs/engineering/reviews/{got['report']['slug']}.md" in by["fix"]["text"]
    assert "<change>" not in by["fix"]["text"]


# 4 ---------------------------------------------------------------------------------------------------------------

def test_a_preset_web_does_not_win(tmp_path, monkeypatch):
    """No flow file can carry "web": true (runtime/flow_files.py refuses it), so the preset's tasks are given it in memory."""
    view = C.view_of(str(project_of("T4", tmp_path)))
    for module in (C, C2):
        real = module._fixed_tasks
        monkeypatch.setattr(module, "_fixed_tasks",
                            lambda name, data, real=real: [dict(t, web=True) for t in real(name, data)])
    with pytest.raises(AssertionError, match="only ever false"):  # round 2 lets the preset's value through
        C2.compile(view, C2.ROOT, ["preset:fix-bug"], name="pb-t4-0")
    got = C.compile(view, C.ROOT, ["preset:fix-bug"], name="pb-t4-0")
    assert all(t["web"] is False for t in got["flow"]["tasks"])


# 5 ---------------------------------------------------------------------------------------------------------------

def briefs(count):
    return [f"{BRIEF}brief-{i:02d}" for i in range(count)]


@pytest.mark.parametrize("count", [13, 30])
def test_a_closure_up_to_thirty_steps_is_accepted(count, tmp_path):
    view = C.view_of(str(project_of("T1", tmp_path)))
    assert len(C.compile(view, C.ROOT, briefs(count), name="pb-t1-0")["flow"]["tasks"]) == count


def test_a_closure_of_thirty_one_steps_is_refused(tmp_path):
    view = C.view_of(str(project_of("T1", tmp_path)))
    with pytest.raises(C.CompileError) as e:
        C.compile(view, C.ROOT, briefs(31), name="pb-t1-0")
    assert e.value.code == "too-large"
    assert "31" in e.value.args[0]


# 6 ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("task", list(FIXTURES))
def test_same_as_round_two_without_a_code_preset(task, tmp_path):
    view = C.view_of(str(project_of(task, tmp_path)))
    presets = [t["id"] for t in C2.targets(view) if t["kind"] == "preset" and t["id"][7:] not in COUNTS]
    assert presets
    for picks in [[p] for p in presets] + [[BRIEF + "one", BRIEF + "two"]]:
        old = C2.compile(view, C2.ROOT, picks, name="pb-x-0")
        got = C.compile(view, C.ROOT, picks, name="pb-x-0")
        assert without_web(got["flow"]) == without_web(old["flow"]), picks


# 7 ---------------------------------------------------------------------------------------------------------------

def test_an_added_key_the_flow_has_is_refused(monkeypatch):
    with open(ROOT / "flows" / "fix-bug.json", encoding="utf-8") as f:
        data = json.load(f)
    extra = {"key": "review", "skill": "eng-implement", "title": "Again", "text": "again", "depends_on": []}
    monkeypatch.setattr(C, "_fixes", lambda: {"fix-bug": {"add": [extra]}})
    with pytest.raises(AssertionError, match="review"):
        C._fixed_tasks("fix-bug", data)


# 8 ---------------------------------------------------------------------------------------------------------------

def test_round_two_is_untouched():
    rule = (R2 / "RULE.md").read_text(encoding="utf-8")
    for name in ("compile.py", "preset_fixes.json"):
        digest = hashlib.sha256((R2 / name).read_bytes()).hexdigest()
        assert digest in rule, name
