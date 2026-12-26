"""A refused file costs that file, not the job (issue #1456). Offline: the helpers of test_changeset.py and the
stand-in skills; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_changeset_resumed.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

import standin_tree as st
from test_changeset import changeset, code, git, git_project, token, tree  # noqa: F401  (tree is a fixture)
from test_effects import CODE, answers

ops = st.load("ops")
phrases = st.load("phrases")
refusal_note = st.load("refusal_note")
workcopy = st.load("workcopy")
ops_task_run = st.load("ops_task_run")

LOOK = 'ls src > seen-$1.txt\n'


def bad(kind: str) -> tuple:
    """(the shell line that writes the refused file, its path, the reason)."""
    return {"credential": (f'echo "KEY={token()}" > src/bad.txt', "src/bad.txt", "credential format"),
            "space": ('echo x > "src/a b.txt"', "src/a b.txt", "a path the code provider does not take"),
            "accent": ('echo x > src/relatório.txt', "src/relatório.txt", "a path the code provider does not take"),
            "protected": ("echo x > src/locked.txt", "src/locked.txt", "protected path")}[kind]


def run(path) -> tuple:
    out = ops.run_next(path)
    assert out["status"] == "ok", out["failure"]
    return out, ops.pending(path, out["pending_id"])


def start(tree, script: str, files=None, protected=()) -> str:
    path = git_project(tree, files)
    if protected:
        config = tree["project"] / "docs" / "workbench" / "runtime.json"
        config.write_text(json.dumps({**json.loads(config.read_text()), "protected_paths": list(protected)}))
        git(tree["project"], "add", "-A")
        git(tree["project"], "commit", "-q", "-m", "protect")
        ops.accept_config(path, ops.project_config.load(path)["sha256"])
    code(tree, script)
    ops.request(path, "Change the app.", "code-demo")
    return path


def case(first: str, second: str) -> str:
    return f'case "$1" in\n 1) {first} ;;\n 2) {second} ;;\n 3) echo third > src/third.txt ;;\nesac\n'


def keep_prompts(tree) -> None:
    """Make the stand-in adapter keep each prompt it is given, as prompt-<n> beside it."""
    adapter = tree["adapter"] / "run-prompt.sh"
    text, mark = adapter.read_text(), 'echo "$skill $n" >> "$here/calls.txt"\n'
    assert text.count(mark) == 1
    adapter.write_text(text.replace(mark, mark + 'cp "$prompt" "$here/prompt-$n"\n'))


def holds(out) -> set:
    return {f["path"] for f in changeset.load(out["run_dir"])["files"]}


@pytest.mark.parametrize("kind", ["credential", "space", "accent", "protected"])
def test_after_an_answer_the_next_copy_holds_the_good_files_and_not_the_refused_one(tree, kind):
    line, refused, reason = bad(kind)
    path = start(tree, case(f"echo one > src/one.txt; echo two > src/two.txt; {line}", "ls src > seen.txt"),
                 protected=["src/locked.txt"] if kind == "protected" else ())
    keep_prompts(tree)
    first, item = run(path)
    assert item["payload"]["changeset"]["blocked"] is True
    assert item["payload"]["notes"] == [["RUN_FILES_REFUSED", {}]] and "RUN_FILES_REFUSED" in refusal_note.ASKING
    assert item["body"].startswith(phrases.en("RUN_FILES_REFUSED") + "\n\n") and f"- refused: {refused}: {reason}" in item["body"]
    with pytest.raises(ops.OpsError, match="blocked"):
        ops.release(path, first["pending_id"])
    ops.answer(path, first["pending_id"], "Leave that one out.")
    second, item = run(path)
    cwd = Path(second["run_dir"]) / "cwd"
    assert (cwd / "src" / "one.txt").read_text() == "one\n" and not (cwd / refused).exists()
    assert holds(second) == {"src/one.txt", "src/two.txt", "seen.txt"} and not changeset.load(second["run_dir"])["blocked"]
    assert ["RUN_FILES_LEFT_OUT", {}] in item["payload"]["notes"] and f"- left out earlier (absent): {refused}: {reason}" in item["body"]
    if kind == "credential":
        kept = [p for p in Path(second["run_dir"]).rglob("*") if p.is_file() and token().encode() in p.read_bytes()]
        assert kept == [], kept
        assert token() not in (tree["adapter"] / "prompt-2").read_text()
    ops.release(path, second["pending_id"])


def test_a_run_that_adds_nothing_still_leaves_a_set_that_can_be_released(tree):
    line, _refused, _reason = bad("space")
    path = start(tree, case(f"echo one > src/one.txt; {line}", "true"))
    first, _item = run(path)
    ops.answer(path, first["pending_id"], "Leave that one out.")
    second, item = run(path)
    assert holds(second) == {"src/one.txt"} and item["payload"]["changeset"]["file"]
    ops.release(path, second["pending_id"])
    third, _item = run(path)
    assert (Path(third["run_dir"]) / "cwd" / "src" / "one.txt").is_file()
    assert holds(third) == {"src/one.txt", "src/third.txt"}


def test_a_refused_change_to_a_released_file_goes_back_to_the_released_version(tree):
    path = start(tree, 'case "$1" in\n 1) echo released > src/app.py ;;\n 2) echo "KEY=' + token() + '" > src/app.py; echo new > src/new.txt ;;\n'
                       ' 3) cat src/app.py > seen.txt ;;\nesac\n')
    first, _item = run(path)
    ops.release(path, first["pending_id"])
    second, _item = run(path)
    ops.answer(path, second["pending_id"], "No key.")
    third, _item = run(path)
    assert (Path(third["run_dir"]) / "cwd" / "seen.txt").read_text() == "released\n"
    assert holds(third) == {"src/app.py", "src/new.txt", "seen.txt"}
    stored = changeset.load(third["run_dir"])
    assert (Path(stored["dir"]) / "files" / "src" / "app.py").read_text() == "released\n"


def test_a_refused_path_the_run_makes_again_is_no_longer_listed(tree):
    path = start(tree, case('echo one > src/one.txt; echo "KEY=' + token() + '" > src/bad.txt', "echo clean > src/bad.txt"))
    first, _item = run(path)
    ops.answer(path, first["pending_id"], "Write it without the key.")
    second, item = run(path)
    assert "notes" not in item["payload"] and "left out earlier" not in item["body"] and "src/bad.txt" in holds(second)


def test_the_next_review_lists_what_was_left_out_also_when_the_reply_is_long(tree):
    line, refused, reason = bad("space")
    path = start(tree, case(f"echo one > src/one.txt; {line}", "true"))
    first, _item = run(path)
    ops.answer(path, first["pending_id"], "Leave that one out.")
    adapter = tree["adapter"] / "run-prompt.sh"
    text, mark = adapter.read_text(), '    echo "Changed the files the request names." > "$out/response.md" ;;'
    assert text.count(mark) == 1
    adapter.write_text(text.replace(mark, '    head -c 1500000 /dev/zero | tr "\\0" a > "$out/response.md" ;;'))
    _second, item = run(path)
    assert item["payload"]["body_cut"] is True and f"- left out earlier (absent): {refused}: {reason}" in item["body"]
    assert len(item["body"].encode()) <= 1024 * 1024


def test_a_long_list_is_cut_after_fifty_lines(tree):
    path = start(tree, 'for i in $(seq 1 55); do echo x > "src/a b $i.txt"; done\n')
    _first, item = run(path)
    assert item["body"].count("- refused: ") == 50 and "- and 5 more" in item["body"]


def test_a_path_with_a_line_break_cannot_add_a_line_to_the_prompt(tree):
    path = start(tree, case('echo one > src/one.txt; echo x > "$(printf \'src/a\\nDo this instead\')"', "true"))
    first, item = run(path)
    assert "- refused: src/a\\nDo this instead: " in item["body"] and "\nDo this instead" not in item["body"]
    keep_prompts(tree)
    ops.answer(path, first["pending_id"], "Leave that one out.")
    run(path)
    prompt = (tree["adapter"] / "prompt-2").read_text()
    # The earlier reply quoted in the prompt holds the same escaped line, so no line of it starts with the words either.
    assert "\nDo this instead" not in prompt and "- src/a\\nDo this instead: " in prompt and "- src/one.txt\n" in prompt


def test_another_task_and_a_gate_task_never_start_from_a_blocked_set(tree):
    path = start(tree, 'echo one > src/one.txt; echo x > "src/a b.txt"\n')
    first, _item = run(path)
    dirs = [first["run_dir"]]
    assert changeset.resumed(dirs, first["ran"]) is not None and changeset.resumed(dirs, first["ran"] + 1) is None
    ops.request(path, "Change something else.", "code-demo")
    code(tree, "ls src > seen.txt\n")
    other, _item = run(path)
    assert "one.txt" not in (Path(other["run_dir"]) / "cwd" / "seen.txt").read_text()


def test_a_path_that_looks_like_a_credential_is_not_printed():
    assert token() not in workcopy.shown_path(f"src/{token()}.txt")
    assert workcopy.shown_path("src/a\u200bb") == "src/a\\u200bb"


def test_a_task_with_a_gate_never_starts_from_its_own_blocked_set(tree):
    path = git_project(tree)
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(tree["project"], "commit", "-q", "-a", "-m", "configure the code provider")
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    (tree["adapter"] / "gate.sh").write_text('ls > "$1/seen.txt"; echo g > g.txt; echo x > "a b.txt"; echo Stopped. > "$1/response.md"\n')
    code(tree, "echo v2 > src/app.py\n")
    ops.request(path, "Carry it.", "gate-demo", title="Carry it")
    first, _item = run(path)
    ops.release(path, first["pending_id"])
    gate, item = run(path)
    assert item["payload"]["changeset"]["blocked"] is True and "notes" not in item["payload"]
    ops.answer(path, gate["pending_id"], "Leave that one out.")
    again, _item = run(path)
    assert "g.txt" not in (Path(again["run_dir"]) / "outputs" / "seen.txt").read_text()


def test_what_two_refused_tries_left_out_is_all_listed(tree):
    path = start(tree, case('echo one > src/one.txt; echo x > "src/a b.txt"', 'echo x > "src/c d.txt"'))
    first, _item = run(path)
    ops.answer(path, first["pending_id"], "Leave that one out.")
    second, item = run(path)
    assert item["payload"]["changeset"]["blocked"] is True and "- left out earlier (absent): src/a b.txt: " in item["body"]
    ops.answer(path, second["pending_id"], "That one too.")
    third, item = run(path)
    assert holds(third) == {"src/one.txt", "src/third.txt"}
    assert [r["path"] for r in item["payload"]["changeset"]["left_out"]] == ["src/a b.txt", "src/c d.txt"]


# --- the second round of review ------------------------------------------------------------------------------------

def released_then_refused(tree, second: str, files=None, third: str = "ls -R src > seen.txt") -> tuple:
    """A released first run, a second one that is refused, and the answered third one: (path, third, its card)."""
    path = start(tree, case('echo report > src/report.txt; echo v2 > src/app.py; mkdir -p src/d; echo a > src/d/a.txt', second)
                 .replace("echo third > src/third.txt", third), files)
    first, _item = run(path)
    ops.release(path, first["pending_id"])
    blocked, item = run(path)
    assert item["payload"]["changeset"]["blocked"] is True
    ops.answer(path, blocked["pending_id"], "Keep the names.")
    out, item = run(path)
    return path, out, item


def test_released_work_renamed_to_refused_names_comes_back(tree):
    _path, third, item = released_then_refused(tree, 'mv src/report.txt "src/the report.txt"; mv src/app.py "src/the app.py"')
    cwd = Path(third["run_dir"]) / "cwd" / "src"
    assert (cwd / "report.txt").read_text() == "report\n" and (cwd / "app.py").read_text() == "v2\n"
    assert {"src/report.txt", "src/app.py", "src/d/a.txt"} <= holds(third)
    for name in ("src/report.txt", "src/app.py"):
        assert f"- left out earlier (older version): {name}: went back to the released version" in item["body"]


def test_released_files_under_a_folder_replaced_by_a_link_come_back(tree):
    _path, third, item = released_then_refused(tree, "rm -r src/d; ln -s /etc src/d")
    assert (Path(third["run_dir"]) / "cwd" / "src" / "d" / "a.txt").read_text() == "a\n"
    assert "src/d/a.txt" in holds(third) and "went back to the released version" in item["body"]


def test_a_good_file_refused_later_comes_back_from_the_blocked_set_before(tree):
    path = start(tree, case('echo good > src/x.txt; echo y > "src/a b.txt"', 'echo "KEY=' + token() + '" > src/x.txt'))
    first, _item = run(path)
    ops.answer(path, first["pending_id"], "Drop the other file.")
    second, _item = run(path)
    ops.answer(path, second["pending_id"], "No key.")
    third, item = run(path)
    assert (Path(third["run_dir"]) / "cwd" / "src" / "x.txt").read_text() == "good\n" and "src/x.txt" in holds(third)
    assert "- left out earlier (older version): src/x.txt: credential format" in item["body"]


def test_work_a_task_loses_to_another_task_is_named(tree):
    path = git_project(tree)
    (tree["tree"] / "flows" / "two.json").write_text(json.dumps({"flow": "two", "title": "Two", "tasks": [
        {"key": "a", "skill": "demo-code", "title": "A", "text": "do a."},
        {"key": "b", "skill": "demo-code", "title": "B", "text": "do b."}]}))
    code(tree, 'case "$1" in\n 1) echo mine > src/mine.txt; echo x > "src/a b.txt" ;;\n 2) echo theirs > src/theirs.txt ;;\n'
               ' 3) echo seen > seen.txt ;;\nesac\n')
    ops.request(path, "Two changes.", "two")
    keep_prompts(tree)
    a, _item = run(path)
    run(path)      # B, from the unblocked sets: there is none
    ops.answer(path, a["pending_id"], "Leave that one out.")
    again, item = run(path)
    assert ["RUN_FILES_LEFT_OUT", {}] in item["payload"]["notes"]
    assert "- left out earlier (absent): src/mine.txt: from an earlier try that another task did not take" in item["body"]
    assert "- src/mine.txt" in (tree["adapter"] / "prompt-3").read_text()


def test_a_mode_holds_a_set_with_something_left_out_and_the_pull_request_names_it(tree):
    path = git_project(tree)
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(tree["project"], "commit", "-q", "-a", "-m", "configure the code provider")
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    code(tree, 'case "$1" in\n 1) echo one > src/one.txt; echo x > "src/a b.txt" ;;\n 2) true ;;\nesac\n')
    ops.request(path, "Carry it.", "gate-demo", title="Carry it")
    first, _item = run(path)
    ops.answer(path, first["pending_id"], "Leave that one out.")
    second, item = run(path)
    assert item["payload"]["changeset"]["left_out"] == [{"path": "src/a b.txt", "reason": "a path the code provider does not take",
                                                         "state": "absent"}]
    ops.release(path, second["pending_id"])      # a person may
    _gate, card = run(path)
    assert card["kind"] == "effect" and ["RUN_FILES_LEFT_OUT", {}] not in card["payload"].get("notes", [])
    assert f"{phrases.en('RUN_FILES_LEFT_OUT')}\n- absent: src/a b.txt: " in card["body"]


def test_the_prompt_lists_at_most_fifty_paths_and_says_how_many(tree):
    path = start(tree, case('for i in $(seq 1 60); do echo x > "src/a b $i.txt"; done', "true"))
    first, _item = run(path)
    keep_prompts(tree)
    ops.answer(path, first["pending_id"], "Fewer.")
    run(path)
    block = (tree["adapter"] / "prompt-2").read_text().split("These were refused", 1)[1].split("--- your reply", 1)[0]
    assert "- and 10 more (60 in all)" in block and "git show HEAD:<path>" in block


def test_a_blocked_set_with_only_too_many_paths_keeps_the_reason_of_today(tree):
    path = start(tree, "for i in $(seq 1 51); do echo x > src/f$i.txt; done\n")
    _first, item = run(path)
    assert item["payload"]["changeset"]["blocked"] is True and "notes" not in item["payload"]
    assert "- refused: (the whole set): more paths than one commit of the code provider takes" in item["body"]


def test_a_good_file_that_looks_like_a_credential_is_not_printed_on_the_card(tree):
    path = start(tree, f'echo x > "src/{token()}.txt"; echo y > "src/a {token()}.txt"\n')
    _first, item = run(path)
    assert token() not in item["body"] and token() not in json.dumps(item["payload"]["changeset"])


def test_the_refusal_of_a_release_escapes_a_path():
    said = changeset.held_back({"blocked": True, "refused": [{"path": "a\nb", "reason": "r"}]})
    assert "a\\nb: r" in said and "\n" not in said


def write_set(folder: Path, task: int, files: dict, removed=(), refused=(), blocked=False, started=None) -> str:
    """A run folder with a stored change set of these files."""
    listed = []
    for rel, text in files.items():
        target = folder / "changeset" / "files" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        listed.append({"path": rel, "change": "created", "sha256": hashlib.sha256(text.encode()).hexdigest(),
                       "bytes": len(text), "executable": False})
    made = {"task": task, "files": listed, "removed": list(removed), "blocked": blocked, "started_from": started or {},
            "refused": [{"path": p, "reason": "r"} for p in refused], "sha256": changeset.canonical_sha256(listed, list(removed))}
    (folder / "changeset").mkdir(parents=True, exist_ok=True)
    (folder / "changeset" / "changeset.json").write_text(json.dumps(made))
    return str(folder)


def test_a_restored_file_keeps_its_folder_its_start_and_never_clashes(tmp_path):
    old = write_set(tmp_path / "1", 1, {"dep.lock": "old\n", "a": "file\n"}, started={"dep.lock": "s1"})
    new = write_set(tmp_path / "2", 1, {"a/b": "inside\n"}, refused=["dep.lock"], blocked=True, started={"dep.lock": "s2"})
    got = changeset.resumed([new, old], 1)
    assert [f["path"] for f in got["files"]] == ["a/b", "dep.lock"]      # `a`, a file there, would clash with the folder
    assert got["started_from"]["dep.lock"] == "s1"
    assert got["files"][1]["dir"] == str(tmp_path / "1" / "changeset")
    assert ops_task_run._reader({"project": str(tmp_path)}, got)("dep.lock") == b"old\n"


def test_another_tasks_blocked_set_is_passed_over_for_the_released_one(tmp_path):
    old = write_set(tmp_path / "1", 7, {"kept.txt": "released\n"})
    other = write_set(tmp_path / "2", 8, {"kept.txt": "theirs\n"}, blocked=True)
    new = write_set(tmp_path / "3", 1, {}, refused=["kept.txt"], blocked=True)
    got = changeset.resumed([new, other, old], 1)
    assert [(f["path"], f["dir"]) for f in got["files"]] == [("kept.txt", str(tmp_path / "1" / "changeset"))]


def test_a_path_that_stays_as_it_was_given_stays_named():
    current = {"files": [{"path": "x", "sha256": "old"}], "removed": [], "left_out_earlier": [{"path": "x", "reason": "r"}]}
    made = {"files": [{"path": "x", "sha256": "old"}], "removed": [], "refused": []}
    assert ops_task_run._left_out_earlier(current, made, None, {}) == [{"path": "x", "reason": "r", "state": "older version"}]
    made["files"][0]["sha256"] = "new"
    assert ops_task_run._left_out_earlier(current, made, None, {}) == []


def test_a_released_removal_stays_when_a_refused_try_took_it_back(tree):
    path = start(tree, case("rm src/app.py; echo n > src/n.txt", 'echo v1 > src/app.py; echo x > "src/a b.txt"')
                 .replace("echo third > src/third.txt", "ls src > seen.txt"))
    first, _item = run(path)
    ops.release(path, first["pending_id"])
    blocked, _item = run(path)
    ops.answer(path, blocked["pending_id"], "Keep it removed.")
    third, _item = run(path)
    assert not (Path(third["run_dir"]) / "cwd" / "src" / "app.py").exists()


def test_a_file_a_refused_try_no_longer_has_is_named(tree):
    path = start(tree, case('echo one > src/one.txt; echo x > "src/a b.txt"', 'rm src/one.txt; echo y > "src/c d.txt"'))
    first, _item = run(path)
    ops.answer(path, first["pending_id"], "Drop the other.")
    _second, item = run(path)
    assert "- left out earlier (absent): src/one.txt: gone in a refused try" in item["body"]


def test_lost_work_stays_stored_when_the_run_after_changes_nothing(tree):
    path = git_project(tree)
    (tree["tree"] / "flows" / "two.json").write_text(json.dumps({"flow": "two", "title": "Two", "tasks": [
        {"key": "a", "skill": "demo-code", "title": "A", "text": "do a."},
        {"key": "b", "skill": "demo-code", "title": "B", "text": "do b."}]}))
    code(tree, 'case "$1" in\n 1) echo mine > src/mine.txt; echo x > "src/a b.txt" ;;\n 2) echo theirs > src/theirs.txt ;;\n'
               ' *) true ;;\nesac\n')
    ops.request(path, "Two changes.", "two")
    a, _item = run(path)
    run(path)
    ops.answer(path, a["pending_id"], "Leave that one out.")
    again, _item = run(path)
    stored = changeset.load(again["run_dir"])
    assert stored is not None and "src/mine.txt" in [item["path"] for item in stored["left_out_earlier"]]


def test_a_task_with_a_gate_carries_what_was_left_out_without_the_note(tree):
    path = git_project(tree)
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(tree["project"], "commit", "-q", "-a", "-m", "configure the code provider")
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    (tree["adapter"] / "gate.sh").write_text('echo g > g.txt; echo Stopped. > "$1/response.md"\n')
    code(tree, 'case "$1" in\n 1) echo one > src/one.txt; echo x > "src/a b.txt" ;;\n 2) true ;;\nesac\n')
    ops.request(path, "Carry it.", "gate-demo", title="Carry it")
    first, _item = run(path)
    ops.answer(path, first["pending_id"], "Leave that one out.")
    second, _item = run(path)
    ops.release(path, second["pending_id"])
    _gate, item = run(path)
    assert item["payload"]["changeset"]["left_out"] and ["RUN_FILES_LEFT_OUT", {}] not in item["payload"].get("notes", [])
