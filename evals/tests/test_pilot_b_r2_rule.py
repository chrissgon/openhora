"""The committed rule of round 2 of the path B pilot (evals/pilots/path-b/round-2/RULE.md): its frozen hashes, its P skills
table and its decision rule cannot drift from the files and the code they name. Offline; no model, no git.

The six files with a sha256 line are frozen, so they are compared with the working tree. The tree and manifest lines are a
record of what the runs used at the base commit, not a freeze: only their form is checked, so that a later change of flows/,
runtime/ or a manifest does not fail this test for no fault."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PILOT = os.path.join(ROOT, "evals", "pilots", "path-b")
ROUND = os.path.join(PILOT, "round-2")
TASKS_DIR = os.path.join(ROUND, "tasks")
TASKS = tuple(sorted(n for n in os.listdir(TASKS_DIR) if os.path.isdir(os.path.join(TASKS_DIR, n))))


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


decide = _load("pilot_b_decide_for_r2_rule", os.path.join(PILOT, "decide.py"))
drive = _load("pilot_b_drive_for_r2_rule", os.path.join(PILOT, "drive.py"))
RUNS = len(drive.report.RUNS)


def rule_text() -> str:
    with open(os.path.join(ROUND, "RULE.md"), encoding="utf-8") as f:
        return f.read()


def load(task: str, name: str) -> dict:
    with open(os.path.join(TASKS_DIR, task, name), encoding="utf-8") as f:
        return json.load(f)


def numbered_rules() -> list:
    """(label, text) of every line of section 8 that starts with a rule number."""
    section = rule_text().split("\n## 8. ", 1)[1].split("\n## ", 1)[0]
    return re.findall(r"^(\d[bc]?)\. (.+)$", section, re.M)


def hash_lines() -> list:
    return re.findall(r"^- `([^`]+)`: sha256 `([0-9a-f]{64})`$", rule_text(), re.M)


def p_skills_rows() -> list:
    """(task, skills) of the table under the header `| Task | P skills |`."""
    table = rule_text().split("\n| Task | P skills |\n", 1)[1].split("\n\n", 1)[0]
    rows = [line.strip("|").split("|") for line in table.splitlines()[1:]]
    return [(task.strip(), re.findall(r"`([^`]+)`", skills)) for task, skills in rows]


def test_every_rule_line_is_in_the_rule():
    n, n_held = RUNS * len(TASKS), RUNS * sum(t.startswith("H") for t in TASKS)
    labels = ["1", "1b", "1c", "2", "3", "4", "5", "6"] if decide.HELD_RULES and n_held else ["1", "2", "3", "4", "5", "6"]
    assert numbered_rules() == list(zip(labels, decide.rule_lines(n, n_held)))


def test_the_hashes_match_the_files():
    found = hash_lines()
    assert len(found) == 6 and rule_text().count("sha256 `") == 6
    for rel, digest in found:
        with open(os.path.join(ROOT, rel), "rb") as f:
            assert hashlib.sha256(f.read()).hexdigest() == digest, rel


def test_one_freeze_commit_line():
    assert rule_text().count("Freeze commit: `") == 1
    assert re.search(r"^- Freeze commit: `[0-9a-f]{40}`$", rule_text(), re.M)


def test_p_skills_table_lists_every_task_once():
    assert sorted(task for task, _ in p_skills_rows()) == list(TASKS)


def test_p_skills_are_those_of_the_expected_compile():
    rows = dict(p_skills_rows())
    for task in TASKS:
        expected = load(task, "expected.json")
        want = load(task, "key.json")["p_skills"] if "refused" in expected else expected["report"]["skills"]
        assert rows.get(task) == want, task


def test_held_rules_agree_with_the_line_of_rule_1b():
    n_held = RUNS * sum(t.startswith("H") for t in TASKS)
    line = decide.HELD_LINES["1b"].format(F_h=decide.thresholds(n_held)[0])
    assert decide.HELD_RULES == (line in rule_text())


def test_the_hashed_files_are_the_ones_a_resume_checks():
    round_ = os.path.relpath(ROUND, ROOT).replace(os.sep, "/")
    pilot = os.path.relpath(PILOT, ROOT).replace(os.sep, "/")
    frozen = {f"{round_}/{n}" for n in drive.FROZEN_ROUND if n != "RULE.md"} | {f"{pilot}/{n}" for n in drive.FROZEN_DRIVER}
    assert {rel for rel, _ in hash_lines()} == frozen


def test_the_recorded_trees_and_manifests_are_there():
    text = rule_text()
    for folder in ("flows/", "runtime/"):
        assert len(re.findall(rf"^- Recorded tree of `{folder}`: git tree `[0-9a-f]{{40}}`$", text, re.M)) == 1, folder
    manifests = re.findall(r"^- Recorded manifests of (.+): (\d+) files, combined hash `([0-9a-f]{64})`$", text, re.M)
    assert [which for which, _, _ in manifests] == ["the skills of the expected compiles", "every skill"]


def test_the_numbers_of_the_prose_are_those_of_the_code():
    n, n_held = RUNS * len(TASKS), RUNS * sum(t.startswith("H") for t in TASKS)
    (f, m), (f_h, m_h) = decide.thresholds(n), decide.thresholds(n_held)
    text = rule_text()
    for part in (f"N = {n} counted runs per arm", f"N_h = {n_held} held-out runs per arm", f"= {f} (more than half)",
                 f"M = ⌈N/5⌉ = {m} (at least a fifth)", f"M − 1 = {m - 1}.", f"F_h = ⌊N_h/2⌋ + 1 = {f_h} (rule 1b)",
                 f"M_h = ⌈N_h/5⌉ = {m_h} (rule 1c)"):
        assert part in text, part
    assert re.findall(r"^- Per arm run: (\d+\.\d\d) USD", text, re.M) == [f"{drive.CAP_USD:.2f}"]
    assert set(re.findall(r"arm-run cap of (\d+\.\d\d) USD", text)) == {f"{drive.CAP_USD:.2f}"}
