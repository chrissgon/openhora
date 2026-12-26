"""A refused file costs that file, not the job (issue #1456). Offline: the helpers of test_changeset.py and the
stand-in skills; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_changeset_resumed.py
"""
from __future__ import annotations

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
    assert ["RUN_FILES_LEFT_OUT", {}] in item["payload"]["notes"] and f"- left out earlier: {refused}: {reason}" in item["body"]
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
    assert item["payload"]["body_cut"] is True and f"- left out earlier: {refused}: {reason}" in item["body"]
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
    assert item["payload"]["changeset"]["blocked"] is True and "- left out earlier: src/a b.txt: " in item["body"]
    ops.answer(path, second["pending_id"], "That one too.")
    third, item = run(path)
    assert holds(third) == {"src/one.txt", "src/third.txt"}
    assert [r["path"] for r in item["payload"]["changeset"]["left_out"]] == ["src/a b.txt", "src/c d.txt"]
