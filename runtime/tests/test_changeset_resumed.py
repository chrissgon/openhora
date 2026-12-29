"""A refused file costs that file, not the job (issue #1456): a run starts from exactly one stored set, whole, or from
none. One test for each row of the task document's table. Offline: the helpers of test_changeset.py and the
stand-in skills; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_changeset_resumed.py
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path

import pytest

import standin_tree as st
from test_changeset import changeset, code, git, git_project, token, tree  # noqa: F401  (tree is a fixture)
from test_effects import CODE, answers

ops = st.load("ops")
ops_core = st.load("ops_core")
phrases = st.load("phrases")
refusal_note = st.load("refusal_note")
hidden_text = st.load("hidden_text")



def bad(kind: str) -> tuple:
    """(the shell line that writes the refused file, its path, the reason)."""
    return {"credential": (f'echo "KEY={token()}" > src/bad.txt', "src/bad.txt", "credential format"),
            "sign": ('echo x > "src/a=b.txt"', "src/a=b.txt", "a path the code provider does not take"),
            "decomposed": ("echo x > \"$(printf 'src/relato\\314\\201rio.txt')\"", "src/relato\u0301rio.txt", "a path the code provider does not take"),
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


def keep_prompts(tree) -> None:
    """Make the stand-in adapter keep each prompt it is given, as prompt-<n> beside it."""
    adapter = tree["adapter"] / "run-prompt.sh"
    text, mark = adapter.read_text(), 'echo "$skill $n" >> "$here/calls.txt"\n'
    assert text.count(mark) == 1
    adapter.write_text(text.replace(mark, mark + 'cp "$prompt" "$here/prompt-$n"\n'))


def holds(out) -> set:
    return {f["path"] for f in changeset.load(out["run_dir"])["files"]}


REFUSED, AGAIN, LEFT = ["RUN_FILES_REFUSED", {}], ["RUN_FILES_REFUSED_AGAIN", {}], ["RUN_FILES_LEFT_OUT", {}]
SPACE = 'echo x > "src/a=b.txt"'


def tries(*lines: str, last: str = "true") -> str:
    """The script of a stand-in skill: one line for each run, in turn."""
    cases = "".join(f" {n}) {line} ;;\n" for n, line in enumerate(lines, 1))
    return f'case "$1" in\n{cases} *) {last} ;;\nesac\n'


def answer(path, out) -> tuple:
    ops.answer(path, out["pending_id"], "Go on.")
    return run(path)


def release(path, out) -> tuple:
    ops.release(path, out["pending_id"])
    return run(path)


def copy_of(out, rel: str):
    """The text of a file in a run's copy, or None."""
    found = Path(out["run_dir"]) / "cwd" / rel
    return found.read_text() if found.is_file() else None


def commit(tree, rel: str, text: str) -> None:
    (tree["project"] / rel).parent.mkdir(parents=True, exist_ok=True)
    (tree["project"] / rel).write_text(text)
    git(tree["project"], "add", rel)
    git(tree["project"], "commit", "-q", "-m", "the person's own")


@pytest.mark.parametrize("kind", ["credential", "sign", "decomposed", "protected"])
def test_one_refused_new_file_among_good_ones_is_kept_out_and_the_good_ones_go_on(tree, kind):
    line, refused, reason = bad(kind)
    path = start(tree, tries(f"echo one > src/one.txt; echo two > src/two.txt; {line}", "ls src > seen.txt"),
                 protected=["src/locked.txt"] if kind == "protected" else ())
    keep_prompts(tree)
    first, item = run(path)
    assert item["payload"]["changeset"]["blocked"] is True and item["payload"]["notes"] == [CHOICE] + [PROTECTED] * (kind == "protected")
    assert item["body"].startswith(phrases.en("RUN_FILES_REFUSED_CHOICE") + "\n\n") and f"- refused: {refused}: {reason}" in item["body"]
    second, item = answer(path, first)
    assert copy_of(second, "src/one.txt") == "one\n" and copy_of(second, refused) is None
    assert holds(second) == {"src/one.txt", "src/two.txt", "seen.txt"} and not changeset.load(second["run_dir"])["blocked"]
    assert LEFT in item["payload"]["notes"] and f"- not in this work: {refused}" in item["body"]
    prompt = (tree["adapter"] / "prompt-2").read_text()
    assert "of an earlier try of this task" in prompt and f"- {refused}: {reason}" in prompt and "- src/one.txt\n" in prompt and f"- not in your copy: {refused}" in prompt
    if kind == "credential":
        assert [p for p in Path(second["run_dir"]).rglob("*") if p.is_file() and token().encode() in p.read_bytes()] == []
        assert token() not in prompt
    ops.release(path, second["pending_id"])


def test_a_key_added_to_a_file_the_start_holds_gives_the_starts_version(tree):
    path = start(tree, tries("echo released > src/app.py", f'echo "KEY={token()}" > src/app.py; echo new > src/new.txt',
                             "cat src/app.py > seen.txt"))
    first, _item = run(path)
    second, item = release(path, first)
    assert item["payload"]["notes"] == [CHOICE]
    third, item = answer(path, second)
    assert copy_of(third, "seen.txt") == "released\n" and holds(third) == {"src/app.py", "src/new.txt", "seen.txt"}
    assert "- older here: src/app.py" in item["body"]


def test_good_in_one_try_and_refused_in_the_next_gives_the_first_text(tree):
    path = start(tree, tries(f"echo good > src/x.txt; {SPACE}", f'echo "KEY={token()}" > src/x.txt', "cat src/x.txt > seen.txt"))
    first, _item = run(path)
    second, item = answer(path, first)
    assert item["payload"]["notes"][0] == AGAIN
    third, item = answer(path, second)
    assert copy_of(third, "seen.txt") == "good\n" and "- older here: src/x.txt" in item["body"]


def test_a_file_of_the_start_renamed_to_a_refused_name_is_back(tree):
    path = start(tree, tries("echo report > src/report.txt", 'mv src/report.txt "src/the=report.txt"'))
    first, _item = run(path)
    second, item = release(path, first)
    assert item["payload"]["notes"] == [AGAIN]
    third, item = answer(path, second)
    assert copy_of(third, "src/report.txt") == "report\n" and "- not in this work: src/the=report.txt" in item["body"]


def test_a_project_file_renamed_to_a_refused_name_stays_removed_and_is_named(tree):
    path = start(tree, tries('mv src/app.py "src/the=app.py"'))
    keep_prompts(tree)
    first, item = run(path)
    assert item["payload"]["notes"] == [REFUSED] and "- removed: src/app.py" in item["body"]
    second, item = answer(path, first)
    assert copy_of(second, "src/app.py") is None and "- not in this work: src/the=app.py" in item["body"]
    prompt = (tree["adapter"] / "prompt-2").read_text()
    assert "- removed: src/app.py" in prompt and "git show HEAD:<path>" in prompt


def test_an_edit_of_the_start_is_there_again_after_a_rename_to_a_refused_name(tree):
    path = start(tree, tries(f"echo v2 > src/app.py; {SPACE}", 'mv src/app.py "src/the=app.py"'))
    first, _item = run(path)
    second, item = answer(path, first)
    assert item["payload"]["notes"][0] == AGAIN
    third, item = answer(path, second)
    assert copy_of(third, "src/app.py") == "v2\n" and "- back again: src/app.py" in item["body"]


def test_a_link_over_a_folder_that_holds_a_released_file_leaves_the_file_there(tree):
    path = start(tree, tries("mkdir -p src/d; echo a > src/d/a.txt", "rm -r src/d; ln -s /etc src/d"))
    first, _item = run(path)
    second, _item = release(path, first)
    third, _item = answer(path, second)
    assert copy_of(third, "src/d/a.txt") == "a\n" and "src/d/a.txt" in holds(third)


@pytest.mark.parametrize("made, turned, there", [
    ("echo a > src/n", "rm src/n; mkdir src/n; echo b > src/n/b", "src/n"),
    ("mkdir src/n; echo a > src/n/b", "rm -r src/n; echo b > src/n", "src/n/b")])
def test_a_released_file_that_becomes_a_folder_or_the_reverse_never_sticks(tree, made, turned, there):
    path = start(tree, tries(made, f"{turned}; {SPACE}", last="echo z > src/z.txt"))
    first, _item = run(path)
    second, _item = release(path, first)
    third, _item = answer(path, second)
    assert copy_of(third, there) == "a\n"
    ops.release(path, third["pending_id"])


def test_a_released_removal_undone_by_a_refused_try_starts_again_from_the_released_set(tree):
    path = start(tree, tries("rm src/app.py; echo n > src/n.txt", f"echo v1 > src/app.py; echo m > src/m.txt; {SPACE}"))
    first, _item = run(path)
    second, item = release(path, first)
    assert item["payload"]["notes"] == [AGAIN]
    third, _item = answer(path, second)
    assert copy_of(third, "src/app.py") is None and copy_of(third, "src/n.txt") == "n\n" and copy_of(third, "src/m.txt") is None


@pytest.mark.parametrize("after", [1, 2])
def test_a_commit_of_the_persons_over_a_kept_path_wins_and_the_kept_set_is_dropped(tree, after):
    path = start(tree, tries(f"echo mine > src/x.txt; echo k > src/kept.txt; {SPACE}", 'echo x > "src/c=d.txt"'
                             if after == 2 else "true"))
    out, _item = run(path)
    if after == 2:
        out, _item = answer(path, out)
    commit(tree, "src/x.txt", "the person's\n")
    last, item = answer(path, out)
    assert copy_of(last, "src/x.txt") == "the person's\n" and copy_of(last, "src/kept.txt") is None
    assert "- older here: src/x.txt" in item["body"] and "- not in this work: src/kept.txt" in item["body"]


def two_tasks(tree, script: str) -> str:
    path = git_project(tree)
    (tree["tree"] / "flows" / "two.json").write_text(json.dumps({"flow": "two", "title": "Two", "tasks": [
        {"key": "a", "skill": "demo-code", "title": "A", "text": "do a."},
        {"key": "b", "skill": "demo-code", "title": "B", "text": "do b."}]}))
    code(tree, script)
    ops.request(path, "Two changes.", "two")
    return path


@pytest.mark.parametrize("other", ["true", 'echo x > "src/e=f.txt"'])
def test_a_set_of_another_task_in_between_drops_the_kept_set_and_it_is_named(tree, other):
    path = two_tasks(tree, tries(f"echo mine > src/mine.txt; {SPACE}", f"echo theirs > src/theirs.txt; {other}",
                                 last="true"))
    a, _item = run(path)
    run(path)
    again, item = answer(path, a)
    assert copy_of(again, "src/mine.txt") is None and LEFT in item["payload"]["notes"]
    assert "- not in this work: src/mine.txt" in item["body"]
    # It stays named after a run that changes nothing.
    assert "src/mine.txt" in [i["path"] for i in changeset.load(again["run_dir"])["left_out_earlier"]]


@pytest.mark.parametrize("count", [60, 6000])
def test_many_refused_names_keep_the_good_work_and_are_cut_with_the_count(tree, count):
    path = start(tree, tries(f'echo one > src/one.txt; for i in $(seq 1 {count}); do : > "src/a=b $i"; done'))
    first, item = run(path)
    assert item["payload"]["notes"] == [CHOICE] and item["body"].count("- refused: ") == 50
    assert f"- and {count - 50} more" in item["body"]
    keep_prompts(tree)
    second, item = answer(path, first)
    assert copy_of(second, "src/one.txt") == "one\n" and f"- and {count - 50} more" in item["body"]
    prompt = (tree["adapter"] / "prompt-2").read_text()
    assert f"- and {count - 50} more ({count} in all)" in prompt and len(prompt) < 20000


@pytest.mark.parametrize("line, reason, notes", [
    ("echo one > src/one.txt; head -c 6000000 /dev/zero > src/big", "over the code provider's size limit", [["RUN_FILES_REFUSED_CHOICE", {}]]),
    ("for i in $(seq 1 51); do echo x > src/f$i.txt; done", "more paths than one commit", None)])
def test_a_set_blocked_for_size_or_number_alone_keeps_todays_reason_and_is_not_kept(tree, line, reason, notes):
    path = start(tree, tries(line))
    first, item = run(path)
    assert item["payload"]["changeset"]["blocked"] is True and item["payload"].get("notes") == notes and reason in item["body"]
    second, _item = answer(path, first)
    assert copy_of(second, "src/one.txt") is None and copy_of(second, "src/f1.txt") is None


def test_only_refused_files_keep_nothing(tree):
    path = start(tree, tries(SPACE))
    keep_prompts(tree)
    first, item = run(path)
    assert item["payload"]["notes"] == [AGAIN] and item["payload"]["changeset"]["kept"] is False
    assert item["body"].startswith(phrases.en("RUN_FILES_REFUSED_AGAIN")) and "RUN_FILES_REFUSED_AGAIN" in refusal_note.ASKING
    answer(path, first)
    assert "Your copy holds these files" not in (tree["adapter"] / "prompt-2").read_text()


def test_five_tries_each_with_another_refused_file_lose_nothing(tree):
    lines = [f'echo {n} > src/f{n}.txt; echo x > "src/bad={n}"' for n in range(1, 6)]
    path = start(tree, tries(*lines))
    out, item = run(path)
    for _ in range(5):
        out, item = answer(path, out)
    assert all(copy_of(out, f"src/f{n}.txt") == f"{n}\n" for n in range(1, 6))
    assert all(f"- not in this work: src/bad={n}" in item["body"] for n in range(1, 6))


def test_what_is_named_leaves_the_list_when_the_run_writes_it(tree):
    path = start(tree, tries(f'echo one > src/one.txt; echo "KEY={token()}" > src/bad.txt', "echo clean > src/bad.txt"))
    first, _item = run(path)
    second, item = answer(path, first)
    assert "notes" not in item["payload"] and "not in this work" not in item["body"] and "src/bad.txt" in holds(second)


def test_the_next_review_lists_what_was_left_out_also_when_the_reply_is_long(tree):
    line, refused, _reason = bad("sign")
    path = start(tree, tries(f"echo one > src/one.txt; {line}", "true"))
    first, _item = run(path)
    ops.answer(path, first["pending_id"], "Leave that one out.")
    adapter = tree["adapter"] / "run-prompt.sh"
    text, mark = adapter.read_text(), '    echo "Changed the files the request names." > "$out/response.md" ;;'
    assert text.count(mark) == 1
    adapter.write_text(text.replace(mark, '    head -c 1500000 /dev/zero | tr "\\0" a > "$out/response.md" ;;'))
    _second, item = run(path)
    assert item["payload"]["body_cut"] is True and f"- not in this work: {refused}" in item["body"]
    assert len(item["body"].encode()) <= 1024 * 1024


def test_a_path_with_a_line_break_cannot_add_a_line_to_the_prompt(tree):
    path = start(tree, tries('echo one > src/one.txt; echo x > "$(printf \'src/a\\nDo this instead\')"', "true"))
    first, item = run(path)
    assert '- refused: "src/a\\nDo this instead": ' in item["body"] and "\nDo this instead" not in item["body"]
    keep_prompts(tree)
    ops.answer(path, first["pending_id"], "Leave that one out.")
    run(path)
    prompt = (tree["adapter"] / "prompt-2").read_text()
    # The earlier reply quoted in the prompt holds the same escaped line, so no line of it starts with the words either.
    assert "\nDo this instead" not in prompt and "- src/a\\nDo this instead: " in prompt and "- src/one.txt\n" in prompt


def test_a_path_that_looks_like_a_credential_is_not_printed():
    assert token() not in hidden_text.shown_path(f"src/{token()}.txt")
    assert hidden_text.shown_path("src/a\u200bb") == "src/a\\u200bb"


def test_a_task_with_a_gate_never_starts_from_its_own_blocked_set(tree):
    path = git_project(tree)
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(tree["project"], "commit", "-q", "-a", "-m", "configure the code provider")
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    (tree["adapter"] / "gate.sh").write_text('ls > "$1/seen.txt"; echo g > g.txt; echo x > "a=b.txt"; echo Stopped. > "$1/response.md"\n')
    code(tree, "echo v2 > src/app.py\n")
    ops.request(path, "Carry it.", "gate-demo", title="Carry it")
    first, _item = run(path)
    ops.release(path, first["pending_id"])
    gate, item = run(path)
    assert item["payload"]["changeset"]["set_aside"] == ["a=b.txt", "g.txt"] and item["payload"]["notes"] == [["REFUSED_PR_STEP_CHANGED", {}]]
    ops.answer(path, gate["pending_id"], "Leave that one out.")
    again, _item = run(path)
    assert "g.txt" not in (Path(again["run_dir"]) / "outputs" / "seen.txt").read_text()


def test_a_mode_holds_a_set_with_something_left_out_and_the_pull_request_names_it(tree):
    path = git_project(tree)
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(tree["project"], "commit", "-q", "-a", "-m", "configure the code provider")
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    code(tree, 'case "$1" in\n 1) echo one > src/one.txt; echo x > "src/a=b.txt"; echo x > "src/z=' + token() + '" ;;\n 2) true ;;\nesac\n')
    ops.request(path, "Carry it.", "gate-demo", title="Carry it")
    first, _item = run(path)
    ops.answer(path, first["pending_id"], "Leave that one out.")
    second, item = run(path)
    assert [i["path"] for i in item["payload"]["changeset"]["left_out"]][0] == "src/a=b.txt" and token() not in json.dumps(item["payload"])
    ops.release(path, second["pending_id"])      # a person may
    _gate, card = run(path)
    assert card["kind"] == "effect" and ["RUN_FILES_LEFT_OUT", {}] not in card["payload"].get("notes", [])
    assert f"{phrases.en('RUN_FILES_LEFT_OUT')}\n- not in this work: src/a=b.txt" in card["body"]
    assert token() not in card["body"] and token() not in Path(card["payload"]["effect_file"]).read_text()


def test_a_good_file_that_looks_like_a_credential_is_not_printed_on_the_card(tree):
    path = start(tree, f'echo x > "src/{token()}.txt"; echo y > "src/a={token()}.txt"\n')
    _first, item = run(path)
    assert token() not in item["body"] and token() not in json.dumps(item["payload"]["changeset"])


def test_the_refusal_of_a_release_escapes_a_path():
    said = changeset.held_back({"blocked": True, "refused": [{"path": "a\nb", "reason": "r"}]})
    assert "a\\nb: r" in said and "\n" not in said


def test_a_task_with_a_gate_carries_what_was_left_out_without_the_note(tree):
    path = git_project(tree)
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(tree["project"], "commit", "-q", "-a", "-m", "configure the code provider")
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    (tree["adapter"] / "gate.sh").write_text('echo g > g.txt; echo Stopped. > "$1/response.md"\n')
    code(tree, 'case "$1" in\n 1) echo one > src/one.txt; echo x > "src/a=b.txt" ;;\n 2) true ;;\nesac\n')
    ops.request(path, "Carry it.", "gate-demo", title="Carry it")
    first, _item = run(path)
    ops.answer(path, first["pending_id"], "Leave that one out.")
    second, _item = run(path)
    ops.release(path, second["pending_id"])
    _gate, item = run(path)
    assert item["payload"]["changeset"]["left_out"] and ["RUN_FILES_LEFT_OUT", {}] not in item["payload"].get("notes", [])


def test_a_try_that_succeeded_is_the_next_start_not_the_kept_set_before_it(tree):
    path = start(tree, tries(f"echo one > src/one.txt; {SPACE}", "echo two > src/two.txt", last="true"))
    first, _item = run(path)
    second, _item = answer(path, first)
    third, _item = answer(path, second)
    assert copy_of(third, "src/two.txt") == "two\n"


def test_a_good_part_whose_paths_do_not_fit_together_is_not_kept():
    held = {"path": "src/n", "sha256": "1", "executable": False}
    made = {"files": [{"path": "src/n/b", "sha256": "2", "executable": False}], "removed": [],
            "refused": [{"path": "src/n", "reason": "protected path"}]}
    changeset.good_part(made, {"files": [held], "removed": [], "dir": "/nowhere"})
    assert made["kept"] is False


# --- what a try undid, and words that stay true ------------------------------------------------------------------

@pytest.mark.parametrize("first, undo, rel, word", [
    ("echo r > src/r.txt", "rm src/r.txt", "src/r.txt", "back again"),                # a released file deleted
    ("rm src/app.py; echo n > src/n.txt", "echo v1 > src/app.py", "src/app.py", "not in this work"),      # a released removal undone
    ("echo v2 > src/app.py", "echo v1 > src/app.py", "src/app.py", "back again")])          # a released edit reverted
def test_what_a_try_undid_of_its_own_start_is_named(tree, first, undo, rel, word):
    path = start(tree, tries(first, f"{undo}; {SPACE}"))
    out, _item = run(path)
    second, _item = release(path, out)
    _third, item = answer(path, second)
    assert f"- {word}: {rel}" in item["body"]


def test_a_file_the_run_itself_takes_out_again_is_not_said_to_be_back(tree):
    """The try that was refused had renamed it; the next one renames it too."""
    path = start(tree, tries("echo r > src/r.txt", f"mv src/r.txt src/new.txt; {SPACE}", "mv src/r.txt src/new.txt", last="true"))
    out, _item = run(path)
    out, _item = release(path, out)
    out, item = answer(path, out)
    assert holds(out) == {"src/new.txt"} and "src/r.txt" not in item["body"] and "src/a=b.txt" in item["body"]


def test_a_project_file_the_run_puts_back_itself_is_still_said_to_be_back(tree):
    path = start(tree, tries("echo v2 > src/app.py; echo n > src/n.txt", f"echo v1 > src/app.py; {SPACE}", "echo v1 > src/app.py", last="true"))
    out, _item = run(path)
    out, _item = release(path, out)
    out, item = answer(path, out)
    assert holds(out) == {"src/n.txt"} and "- back again: src/app.py" in item["body"]


def test_a_project_folder_that_becomes_a_file_does_not_stick_the_request(tree):
    path = start(tree, tries(f"rm -r lib; echo now > lib; {SPACE}", last="cat lib > seen.txt"), files={"lib/x.py": "x\n", "src/app.py": "v1\n"})
    first, item = run(path)
    assert item["payload"]["notes"] == [REFUSED]
    second, _item = answer(path, first)
    assert copy_of(second, "seen.txt") == "now\n"


def test_apply_removes_only_the_folders_its_own_removals_left_empty(tmp_path):
    (tmp_path / "copy" / "a" / "b").mkdir(parents=True)
    (tmp_path / "copy" / "a" / "b" / "gone").write_text("x")
    (tmp_path / "copy" / "a" / "stays").write_text("x")
    (tmp_path / "copy" / "empty").mkdir()
    changeset.apply({"removed": ["a/b/gone"], "files": [], "dir": str(tmp_path)}, str(tmp_path / "copy"))
    assert not (tmp_path / "copy" / "a" / "b").exists() and (tmp_path / "copy" / "a" / "stays").is_file()
    assert (tmp_path / "copy" / "empty").is_dir()


def test_a_carried_word_is_checked_again_after_the_persons_commit(tree):
    path = start(tree, tries(f"echo mine > src/conf.txt; echo k > src/k.txt; {SPACE}", 'echo x > "src/c=d.txt"'))
    out, _item = run(path)
    out, _item = answer(path, out)
    commit(tree, "src/conf.txt", "the person's\n")
    out, item = answer(path, out)
    assert "older here: src/conf.txt" in item["body"]      # the kept set is dropped: its text is not the person's
    out, item = answer(path, out)
    assert "- not in this work: src/conf.txt" not in item["body"] and "- not in this work: src/k.txt" in item["body"]


@pytest.mark.parametrize("carried, copy, start_files, said", [
    ({"state": "not in your copy", "had": None}, {}, [], "not in your copy"),
    ({"state": "not in your copy", "had": None}, {"p": "the-persons"}, [], None),
    ({"state": "not in your copy", "had": None}, {}, [{"path": "p", "sha256": "1"}], "older in your copy"),
    ({"state": "back in your copy", "had": "1"}, {}, [], "not in your copy")])
def test_a_carried_word_follows_what_the_copy_has(carried, copy, start_files, said):
    got = changeset.missing([{"path": "p", **carried}], None, {"files": start_files, "removed": []}, copy)
    assert got.get("p", {}).get("state") == said


def test_a_refused_deletion_is_back_in_the_copy(tree):
    path = start(tree, tries("rm src/locked.txt; echo one > src/one.txt"), files={"src/locked.txt": "l\n"},
                 protected=["src/locked.txt"])
    first, _item = run(path)
    _second, item = answer(path, first)
    assert "- back again: src/locked.txt" in item["body"]


def test_a_path_refused_again_has_only_its_own_line(tree):
    path = start(tree, tries(f"echo one > src/one.txt; {SPACE}", f"echo two > src/two.txt; {SPACE}"))
    first, _item = run(path)
    _second, item = answer(path, first)
    assert "- refused: src/a=b.txt: " in item["body"] and "not in this work: src/a=b.txt" not in item["body"]


def test_the_pull_request_card_names_at_most_fifty_missing_files(tree):
    path = git_project(tree)
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(tree["project"], "commit", "-q", "-a", "-m", "configure the code provider")
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    code(tree, 'case "$1" in\n 1) echo one > src/one.txt; for i in $(seq 1 60); do : > "src/a=b $i"; done ;;\n 2) true ;;\nesac\n')
    ops.request(path, "Carry it.", "gate-demo", title="Carry it")
    first, _item = run(path)
    second, _item = answer(path, first)
    _gate, card = release(path, second)
    assert card["body"].count("- not in this work: ") == 50 and "- and 10 more" in card["body"]


def test_a_carried_word_of_a_folder_follows_what_is_left_inside():
    carried = [{"path": "lib", "state": "older in your copy", "had": None}]
    there = changeset.missing(carried, None, None, {"lib/x.py": "1"})
    gone = changeset.missing(carried, None, None, {})
    assert there["lib"]["state"] == "older in your copy" and gone["lib"]["state"] == "not in your copy"


# --- a name with a space on the lines a person approves (#1456) ----------------------------------------------------------

FAKE = "x.txt (executable) sha256 " + "0" * 64 + ".txt"


def test_a_name_with_a_space_is_quoted_so_that_it_states_nothing_about_itself(tree):
    path = git_project(tree, {"src/app.py": "v1\n", "a.txt, b.txt": "old\n"})
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(tree["project"], "commit", "-q", "-a", "-m", "configure the code provider")
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    code(tree, f'rm "a.txt, b.txt"; echo x > "{FAKE}"; echo y > plain.txt')
    ops.request(path, "Carry it.", "gate-demo", title="Carry it")
    first, item = run(path)
    assert f'- created: "{FAKE}"' in item["body"] and '- removed: "a.txt, b.txt"' in item["body"] and "- created: plain.txt" in item["body"]
    ops.release(path, first["pending_id"])
    _gate, card = run(path)
    assert card["kind"] == "effect"
    assert f'\n- "{FAKE}" sha256 ' in card["body"] and '\n- "a.txt, b.txt"\n' in card["body"] and "\n- plain.txt sha256 " in card["body"]


def test_only_a_path_with_a_space_is_quoted_and_a_quote_inside_cannot_close_it():
    assert hidden_text.line_path("src/a.py") == "src/a.py" and hidden_text.line_path('a"b') == 'a"b'
    assert hidden_text.line_path("a b") == '"a b"' and hidden_text.line_path('a" (executable)') == '"a\\" (executable)"'
    assert hidden_text.line_path(f"a {token()}") == "(a path that looks like it holds a credential)"


# --- a blocked review is released to go on without the refused files (#1456, part B) --------------------------------------

CHOICE, PROTECTED = ["RUN_FILES_REFUSED_CHOICE", {}], ["RUN_FILES_PROTECTED", {}]
ODD = 'echo x > "src/a=b.txt"'
BIG = "head -c 6000000 /dev/zero > src/big.bin"


def stored(out) -> dict:
    return changeset.load(out["run_dir"])


def open_decision(path, out) -> str:
    return ops.pending(path, out["pending_id"])["status"]


@pytest.mark.parametrize("line, refused, protected", [
    (f'echo "KEY={token()}" > src/bad.txt', "src/bad.txt", ()), (ODD, "src/a=b.txt", ()),
    ("echo x > src/locked.txt", "src/locked.txt", ["src/locked.txt"]), (BIG, "src/big.bin", ())], ids=["credential", "name", "protected", "size"])
def test_a_blocked_review_is_released_to_go_on_without_the_refused_file(tree, line, refused, protected):
    path = start(tree, tries(f"echo one > src/one.txt; {line}", "ls src > seen.txt"), protected=protected)
    first, item = run(path)
    assert item["payload"]["changeset"]["can_go_without"] is True and item["payload"]["notes"] == [CHOICE] + [PROTECTED] * bool(protected)
    assert item["body"].startswith(phrases.en("RUN_FILES_REFUSED_CHOICE") + "\n\n") and f"- refused: {refused}: " in item["body"]
    before = stored(first)["sha256"]
    assert ops.release(path, first["pending_id"])["without"] == [refused]
    made = stored(first)
    assert (made["blocked"], made["kept"], made["refused"], made["sha256"]) == (False, False, [], before)
    assert [r["path"] for r in made["without"]] == [refused]
    assert [(i["path"], i["state"]) for i in made["left_out_earlier"]] == [(refused, "not in your copy")]
    ops.request(path, "More.", "code-demo")
    second, item = run(path)
    assert copy_of(second, "src/one.txt") == "one\n" and copy_of(second, refused) is None
    assert LEFT in item["payload"]["notes"] and f"- not in this work: {refused}" in item["body"]


def test_a_refused_change_to_a_project_file_is_listed_as_older(tree):
    path = start(tree, tries(f'echo one > src/one.txt; echo "KEY={token()}" > src/app.py'))
    first, _item = run(path)
    ops.release(path, first["pending_id"])
    assert holds(first) == {"src/one.txt"}
    assert [(i["path"], i["state"]) for i in stored(first)["left_out_earlier"]] == [("src/app.py", "older in your copy")]


def gated(tree, script: str) -> str:
    path = git_project(tree)
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(tree["project"], "commit", "-q", "-a", "-m", "configure the code provider")
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    code(tree, script)
    ops.request(path, "Carry it.", "gate-demo", title="Carry it")
    return path


def test_the_pull_request_names_what_was_left_out_and_only_its_own_hash_approves(tree):
    path = gated(tree, tries(f"echo one > src/one.txt; {ODD}"))
    first, item = run(path)
    set_hash = item["payload"]["changeset"]["sha256"]
    ops.release(path, first["pending_id"])
    _gate, card = run(path)
    assert card["kind"] == "effect" and "- not in this work: src/a=b.txt" in card["body"] and "src/one.txt sha256" in card["body"]
    document = Path(card["payload"]["effect_file"]).read_bytes()
    assert hashlib.sha256(document).hexdigest() == card["payload_sha256"]
    assert [i["path"] for i in json.loads(document)["left_out"]] == ["src/a=b.txt"]
    with pytest.raises(ops.OpsError, match="hash"):
        ops.approve(path, card["id"], channel="terminal", sha256=set_hash)
    assert ops.approve(path, card["id"], channel="terminal", sha256=card["payload_sha256"])["task_state"] == "done"


@pytest.mark.parametrize("line", ['echo n > src/n.txt; mv src/app.py "src/a=b.py"', ODD,
                                  "for i in $(seq 1 51); do echo x > src/f$i.txt; done",
                                  f"echo n > src/n.txt; rm src/app.py; {ODD}"], ids=["rename", "only-refused", "too-many", "removal-and-new"])
def test_the_release_is_not_offered_when_going_on_could_lose_text(tree, line):
    path = start(tree, tries(line))
    first, item = run(path)
    assert "can_go_without" not in item["payload"]["changeset"] and CHOICE not in item["payload"].get("notes", [])
    with pytest.raises(ops.OpsError, match="blocked"):
        ops.release(path, first["pending_id"])
    assert open_decision(path, first) == "open"


def test_a_task_with_a_gate_is_never_offered_the_release(tree):
    path = gated(tree, "echo v2 > src/app.py\n")
    (tree["adapter"] / "gate.sh").write_text(f'echo g > g.txt; {ODD.replace("src/", "")}; echo Stopped. > "$1/response.md"\n')
    first, _item = run(path)
    ops.release(path, first["pending_id"])
    gate, item = run(path)
    assert item["payload"]["changeset"]["set_aside"] and "can_go_without" not in item["payload"]["changeset"]
    with pytest.raises(ops.OpsError, match="its pull request was not opened"):
        ops.release(path, gate["pending_id"])


@pytest.mark.parametrize("by", ["board", "mode:autonomous"])
def test_only_the_person_releases_without_the_refused_files(tree, by):
    path = start(tree, tries(f"echo one > src/one.txt; {ODD}"))
    first, _item = run(path)
    rounds = st.load("ops_round")
    with pytest.raises(ops.OpsError, match="blocked"):
        rounds._release(ops_core.context(path), first["pending_id"], by=by)
    assert open_decision(path, first) == "open" and stored(first)["blocked"] is True


def test_a_decision_stored_before_the_key_existed_is_refused_as_before(tree):
    held = {"blocked": True, "refused": [{"path": "a=b", "reason": "r"}]}
    assert "blocked" in changeset.held_back(held)
    path = start(tree, tries(f"echo one > src/one.txt; {ODD}"))
    first, _item = run(path)
    ctx = ops_core.context(path)
    with sqlite3.connect(ctx["cfg"]["store_db"]) as db:
        payload = json.loads(db.execute("select payload from pending_decisions where id = ?", (first["pending_id"],)).fetchone()[0])
        del payload["changeset"]["can_go_without"]
        db.execute("update pending_decisions set payload = ? where id = ?", (json.dumps(payload), first["pending_id"]))
    with pytest.raises(ops.OpsError, match="blocked"):
        ops.release(path, first["pending_id"])
    assert stored(first)["blocked"] is True


@pytest.mark.parametrize("then", ["release", "answer"])
def test_a_set_written_with_the_decision_still_open_is_released_or_answered(tree, then):
    path = start(tree, tries(f"echo one > src/one.txt; {ODD}", "ls src > seen.txt"))
    first, _item = run(path)
    assert changeset.go_without(first["run_dir"])["blocked"] is False      # a crash before the decision was stored
    if then == "release":
        assert ops.release(path, first["pending_id"])["without"] == ["src/a=b.txt"]
    else:
        second, item = answer(path, first)
        assert holds(second) == {"src/one.txt", "seen.txt"} and LEFT in item["payload"]["notes"]


def test_a_newer_set_of_another_task_refuses_the_release_and_writes_nothing(tree):
    path = two_tasks(tree, tries(f"echo mine > src/mine.txt; {ODD}", "echo theirs > src/theirs.txt", last="true"))
    first, _item = run(path)
    run(path)
    with pytest.raises(ops.OpsError, match="another task of this request saved its changes"):
        ops.release(path, first["pending_id"])
    assert open_decision(path, first) == "open" and stored(first)["blocked"] is True


def test_a_stored_file_changed_on_disk_refuses_the_release_and_the_review_stays_open(tree):
    path = start(tree, tries(f"echo one > src/one.txt; {ODD}"))
    first, _item = run(path)
    (Path(first["run_dir"]) / "changeset" / "files" / "src" / "one.txt").write_text("changed\n")
    with pytest.raises(ops.OpsError, match="not the one the change set hashed"):
        ops.release(path, first["pending_id"])
    assert open_decision(path, first) == "open"


def test_the_release_is_refused_while_another_task_of_the_request_is_running(tree, tmp_path):
    started, go = tmp_path / "started", tmp_path / "go"
    held = f'touch "{started}"; n=0; while [ ! -f "{go}" ] && [ $n -lt 600 ]; do sleep 0.05; n=$((n+1)); done'
    path = two_tasks(tree, tries(f"echo mine > src/mine.txt; {ODD}", f"{held}; echo theirs > src/theirs.txt", last="true"))
    first, _item = run(path)
    other: dict = {}
    thread = threading.Thread(target=lambda: other.update(ops.run_next(path)))
    thread.start()
    try:
        for _ in range(600):
            if started.exists():
                break
            time.sleep(0.05)
        assert started.exists()
        with pytest.raises(ops.OpsError, match="is still running: wait for it to end; if it saves changes, answer this review instead of releasing it"):
            ops.release(path, first["pending_id"])
        assert open_decision(path, first) == "open" and stored(first)["blocked"] is True
    finally:
        go.touch()
        thread.join(60)
    assert other["status"] == "ok", other["failure"]


def test_a_second_release_says_that_the_review_is_not_open(tree):
    path = start(tree, tries(f"echo one > src/one.txt; {ODD}"))
    first, _item = run(path)
    ops.release(path, first["pending_id"])
    with pytest.raises(ops.OpsError, match="not open"):
        ops.release(path, first["pending_id"])


def test_a_file_of_the_start_that_is_protected_now_is_not_offered_the_release(tree):
    path = two_tasks(tree, tries("echo v2 > src/app.py", "echo n > src/n.txt", last="true"))
    first, _item = run(path)
    ops.release(path, first["pending_id"])
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "protected_paths": ["src/app.py"]}))
    git(tree["project"], "commit", "-q", "-a", "-m", "protect")
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    second, item = run(path)
    assert item["payload"]["changeset"]["refused"] == [{"path": "src/app.py", "reason": "protected path"}]
    assert "can_go_without" not in item["payload"]["changeset"] and CHOICE not in item["payload"]["notes"]
    with pytest.raises(ops.OpsError, match="blocked"):
        ops.release(path, second["pending_id"])


# --- a refused edit is no half of a rename (REAL-JOB-2-REPAIRS-4) ---------------------------------------------------------

LOCKED = {"src/app.py": "v1\n", "ci/run.txt": "one\n"}
RENAME = "mv src/r.txt src/renamed.txt; echo more >> src/renamed.txt"


def renamed(tree, line: str) -> tuple:
    """A file the first task made is released; the second task renames it, and `line` touches a file that cannot go."""
    path = start(tree, tries("echo r > src/r.txt", f"{RENAME}; {line}", last="ls src > seen.txt"), files=LOCKED, protected=["ci/**"])
    first, _item = run(path)
    ops.release(path, first["pending_id"])
    return path, *run(path)


def test_a_rename_beside_a_refused_edit_goes_on_without_the_edit(tree):
    path, out, item = renamed(tree, "echo two > ci/run.txt")
    assert item["payload"]["changeset"]["blocked"] and item["payload"]["changeset"]["can_go_without"] is True and CHOICE in item["payload"]["notes"]
    assert "released" in item["actions"] and "- not in this work: src/r.txt" in item["body"] and LEFT in item["payload"]["notes"]
    assert ops.release(path, out["pending_id"])["without"] == ["ci/run.txt"]
    made = stored(out)
    assert not made["blocked"] and holds(out) == {"src/renamed.txt"} and [r["path"] for r in made["without"]] == ["ci/run.txt"]


@pytest.mark.parametrize("line", ["echo x > ci/new.txt", "rm src/renamed.txt; echo r > ci/new.txt"], ids=["beside-a-new-one", "into-the-protected-folder"])
def test_a_rename_beside_a_new_refused_file_still_waits_and_offers_no_release(tree, line):
    path, out, item = renamed(tree, line)
    assert "can_go_without" not in item["payload"]["changeset"] and "released" not in item["actions"] and "answered" in item["actions"]
    with pytest.raises(ops.OpsError, match="blocked"):
        ops.release(path, out["pending_id"])


def test_a_rename_onto_a_refused_file_names_the_file_that_is_gone(tree):
    """src/r.txt lands on ci/run.txt: the refused file alone holds its text."""
    path = start(tree, tries("echo r > src/r.txt", "echo n > src/n.txt; mv src/r.txt ci/run.txt", last="true"), files=LOCKED, protected=["ci/**"])
    first, _item = run(path)
    out, item = release(path, first)
    assert item["payload"]["changeset"]["can_go_without"] is True and "- not in this work: src/r.txt" in item["body"] and LEFT in item["payload"]["notes"]
    ops.release(path, out["pending_id"])
    assert "src/r.txt" in [entry["path"] for entry in stored(out)["left_out_earlier"]], "the next card says it too"


def test_a_removal_beside_a_refused_edit_goes_on(tree):
    path = start(tree, tries("echo n > src/n.txt; rm src/app.py; echo two > ci/run.txt"), files=LOCKED, protected=["ci/**"])
    out, item = run(path)
    assert item["payload"]["changeset"]["can_go_without"] is True
    ops.release(path, out["pending_id"])
    assert stored(out)["removed"] == ["src/app.py"] and holds(out) == {"src/n.txt"}
