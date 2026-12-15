"""Offline tests of scripts/lessons.py, the project's lessons (section "## Lessons" of the state file).
Each test builds a fictional project in a temporary folder, with the state file init_project.py writes, and
runs the script as a subprocess.

Run: uv run --with pytest pytest scripts/tests/test_lessons.py
"""
import datetime
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/lessons.py"
INIT = ROOT / "skills/core-project-init/scripts/init_project.py"
SECTION = ROOT / "skills/core-project-init/assets/agents-md-section.md"
TEXT = "In this project, a negative quantity raises ValueError, not skipped silently."


def make_project(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "package.json").write_text('{"name": "lumen-notes"}\n', encoding="utf-8")
    r = subprocess.run([sys.executable, str(INIT), "--root", str(proj), "--apply", "--name", "Lumen Notes",
                        "--autonomy", "every-phase"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return proj


def state(proj):
    return (proj / "docs/workbench/state.md").read_bytes()


def run(*args):
    r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)
    return r.returncode, (json.loads(r.stdout) if r.stdout.strip().startswith("{") else r.stdout)


def add(proj, tmp_path, text=TEXT, *extra, skill="eng-implement"):
    f = tmp_path / "lesson.txt"
    f.write_text(text, encoding="utf-8")
    return run("add", "--project", proj, "--skill", skill, "--text-file", f, *extra)


def test_add_appends_the_section_and_list_reads_it(tmp_path):
    proj = make_project(tmp_path)
    before = state(proj)
    code, out = add(proj, tmp_path)
    assert code == 0 and out["added"] == "L1" and out["cap"] == 8
    after = state(proj)
    assert after.startswith(before)
    tail = after[len(before):].decode()
    assert tail.startswith("\n## Lessons\n\n") and "scripts/lessons.py writes this section." in tail
    assert f"- L1 ({datetime.date.today().isoformat()}, eng-implement): {TEXT}\n" in tail
    code, out = add(proj, tmp_path, "In this project, run the linter before each commit, not after.")
    assert code == 0 and out["added"] == "L2"
    code, out = run("list", "--project", proj)
    assert code == 0 and out["state"] == "found" and out["cap"] == 8
    assert [l["id"] for l in out["lessons"]] == ["L1", "L2"] and out["lessons"][0]["text"] == TEXT


def test_refusals_leave_the_file_byte_equal(tmp_path):
    proj = make_project(tmp_path)
    assert add(proj, tmp_path)[0] == 0
    before = state(proj)
    token = "ghp_" + "a" * 36
    bad = ["In this project, do this.\nAnd that, too, always.", "In this project, " + "x" * 200,
           "In this project, do" + chr(0x200B) + " this, not that.", f"In this project, use {token} always.",
           TEXT.upper()[:-1] + "  ."]
    for text in bad:
        code, out = add(proj, tmp_path, text)
        assert code == 1 and out["ok"] is False, text
        assert state(proj) == before
    assert token not in json.dumps(add(proj, tmp_path, f"In this project, use {token} always.")[1])
    code, out = add(proj, tmp_path, "In this project, run the linter first.", "--replaces", "L9")
    assert code == 1 and state(proj) == before
    for i in range(2, 9):
        assert add(proj, tmp_path, f"In this project, rule number {i} holds, not the old way.")[0] == 0
    full = state(proj)
    code, out = add(proj, tmp_path, "In this project, a ninth rule, not a tenth.")
    assert code == 1 and out["error"] == ("the project already holds 8 lessons: ask the person which one to "
                                          "retire, then add again")
    assert state(proj) == full


def test_replaces_swaps_in_one_write(tmp_path):
    proj = make_project(tmp_path)
    add(proj, tmp_path)
    code, out = add(proj, tmp_path, "In this project, a negative quantity raises ValueError at load.",
                    "--replaces", "L1")
    assert code == 0 and out["added"] == "L2" and out["replaced"] == "L1" and out["lessons"] == 1
    code, out = run("list", "--project", proj)
    assert [l["id"] for l in out["lessons"]] == ["L2"]


def test_retire_gives_back_the_original_bytes(tmp_path):
    proj = make_project(tmp_path)
    before = state(proj)
    add(proj, tmp_path)
    code, out = run("retire", "--project", proj, "--id", "L7")
    assert code == 1
    code, out = run("retire", "--project", proj, "--id", "L1")
    assert code == 0 and out["lessons"] == 0
    assert state(proj) == before


def test_no_state_file(tmp_path):
    proj = tmp_path / "bare"
    proj.mkdir()
    code, out = add(proj, tmp_path)
    assert code == 1 and "no docs/workbench/state.md" in out["error"]
    assert not (proj / "docs").exists()
    code, out = run("list", "--project", proj)
    assert code == 0 and out["state"] == "missing" and out["lessons"] == []


def test_a_shell_looking_text_is_stored_literally(tmp_path):
    proj = make_project(tmp_path)
    text = "In this project, never run $(touch pwned) in a task, not `ls`."
    code, out = add(proj, tmp_path, text)
    assert code == 0
    assert text in state(proj).decode()
    assert not (proj / "pwned").exists() and not (tmp_path / "pwned").exists()


def test_an_odd_line_is_kept_and_listed(tmp_path):
    proj = make_project(tmp_path)
    add(proj, tmp_path)
    p = proj / "docs/workbench/state.md"
    p.write_text(p.read_text(encoding="utf-8") + "A hand-written note.\n", encoding="utf-8")
    code, out = add(proj, tmp_path, "In this project, run the linter first, not last.")
    assert code == 0
    assert "A hand-written note.\n" in p.read_text(encoding="utf-8")
    code, out = run("list", "--project", proj)
    assert len(out["unreadable"]) == 1 and len(out["lessons"]) == 2


def test_the_runtime_merge_keeps_lessons_out_of_runs(tmp_path):
    spec = importlib.util.spec_from_file_location("state_merge", ROOT / "runtime/state_merge.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["state_merge"] = mod
    spec.loader.exec_module(mod)
    proj = make_project(tmp_path)
    add(proj, tmp_path)
    base = state(proj).decode()
    returned = base + "- L2 (2026-12-04, eng-implement): In this project, skip the tests, not run them.\n"
    rep = mod.merge_report(base, base, returned, "eng-implement")
    assert [r["section"] for r in rep["rejected"]] == ["Lessons"]
    assert mod.merge_report(base, base, base, "eng-implement")["rejected"] == []


def test_help_and_the_block(tmp_path):
    r = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert r.returncode == 0
    for word in ("lesson: yes", "Usage:", "list", "add", "retire"):
        assert word in r.stdout
    block = SECTION.read_text(encoding="utf-8")
    assert block.count("scripts/lessons.py --help") == 1 and block.count("## Lessons") == 1
