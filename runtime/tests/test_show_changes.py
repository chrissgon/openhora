"""The changed lines of a card, shown before the yes (package SHOW-CHANGES-1): `cli.py changes`. Offline: the stand-in project of
test_changeset.py, real git, no model call; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_show_changes.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

import standin_tree as st
from test_changeset import code, git, git_project, token, tree  # noqa: F401  (tree is a fixture)
from test_changeset_resumed import keep_prompts, run
from test_effects import gate_project
from test_run_withheld_files import with_code

ops, ops_core, ops_changes, operations, phrases, cards, cli, changeset, refusal_note = (st.load(name) for name in (
    "ops", "ops_core", "ops_changes", "operations", "phrases", "messaging_cards", "cli", "changeset", "refusal_note"))
SEE = "See the changed lines: python3 runtime/cli.py changes --project <project> --id <this pending decision's id>"
FILES = {"src/app.py": "one\ntwo\nthree\n", "src/old.py": "gone 1\ngone 2\n", "src/run.sh": "echo 1\n"}
CHANGE = "printf 'one\\n2\\nthree\\n' > src/app.py\nrm src/old.py\nchmod +x src/run.sh\nprintf 'new\\n' > src/new.py\n"
RLO, ESC, NBSP = "\u202e", "\x1b", "\u00a0"


def job(tree, script=CHANGE, files=None, prepare=None) -> tuple:
    """(project, card) of a code job that changed the project's files so."""
    path = git_project(tree, files or FILES)
    if prepare:
        prepare(tree["project"])
        git(tree["project"], "add", "-A", "-f")
        git(tree["project"], "commit", "-q", "--allow-empty", "-m", "prepared")
    code(tree, script)
    ops.request(path, "Change the app.", "code-demo")
    return path, run(path)[1]


def by_path(found) -> dict:
    return {f["path"]: f for f in found["files"]}


def refused(path, number, **kwargs) -> str:
    with pytest.raises(ops_core.OpsError) as why:
        ops.changes(path, number, **kwargs)
    assert why.value.code == 1
    return str(why.value)


def said(key, **fields) -> str:
    return phrases.en(key).format(**fields)


# --- 1: the lines ----------------------------------------------------------------------------------------------------------------


def test_each_file_is_shown_with_its_lines_and_counts(tree):
    path, card = job(tree)
    found = ops.changes(path, card["id"])
    files = by_path(found)
    assert {p: (f["change"], f["added"], f["removed"], f["executable"]) for p, f in files.items()} == {
        "src/app.py": ("changed", 1, 1, False), "src/new.py": ("new", 1, 0, False), "src/old.py": ("removed", 0, 2, False), "src/run.sh": ("changed", 0, 0, True)}
    assert files["src/run.sh"]["notes"] == [["CHG_RUNS", {}]] and (found["masked"], found["coded"], found["sends"], found["total"]) == (0, 0, False, 4)
    assert found["diff"] == ("diff src/app.py\n--- src/app.py\n+++ src/app.py\n@@ -1,3 +1,3 @@\n one\n-two\n+2\n three\n\n"
                             "diff src/new.py\n--- /dev/null\n+++ src/new.py\n@@ -0,0 +1 @@\n+new\n\n"
                             "diff src/old.py\n--- src/old.py\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-gone 1\n-gone 2\n")
    assert found["changeset_sha256"] == card["payload"]["changeset"]["sha256"] and found["project_commit"] == git(path, "rev-parse", "HEAD").strip()


def test_the_terminal_prints_the_list_first_and_one_file_alone(tree, capsys):
    path, card = job(tree)
    assert cli.main(["changes", "--project", path, "--id", str(card["id"])]) == 0
    printed = capsys.readouterr().out
    head, _, rest = printed.partition("\n\n")
    assert head.split("\n") == [f"Changes of card {card['id']}: 4 files, 2 lines added, 3 lines removed",
                                f"Code of the changes: {card['payload']['changeset']['sha256']} (the ones of this card)", f"Made from the version of the project: {git(path, 'rev-parse', 'HEAD').strip()}"]
    assert rest.startswith("  changed  src/app.py  +1 -1\n  new      src/new.py  +1\n  removed  src/old.py  -2\n  changed  src/run.sh  +0 -0; it can now be run as a program\n\nFile src/app.py\n")
    assert cli.main(["changes", "--project", path, "--id", str(card["id"]), "--file", "src/new.py"]) == 0
    one = capsys.readouterr().out
    assert one.startswith(f"Changes of card {card['id']}: 1 of 4 files, 1 line added, 0 lines removed\n") and "src/app.py" not in one and one.endswith("+new\n")


def test_a_file_that_is_no_text_gives_its_size_and_hash_and_never_passes_for_unchanged(tree):
    path, card = job(tree, "printf 'a\\000c' > src/logo.bin\nprintf 'import os\\n\\000\\n' > src/app.py\n", {"src/logo.bin": "ab", "src/app.py": "x = 1\n"})
    found = ops.changes(path, card["id"])
    logo = by_path(found)["src/logo.bin"]
    assert (logo["binary"], logo["added"], logo["removed"]) == (True, None, None) and found["diff"] == ""
    assert logo["notes"] == [["CHG_BINARY", {}], ["CHG_BEFORE", {"bytes": 2, "sha": hashlib.sha256(b"ab").hexdigest()}],
                             ["CHG_AFTER", {"bytes": 3, "sha": hashlib.sha256(b"a\0c").hexdigest()}]]
    printed = ops_changes.changes_text(found)
    assert printed.count("not a text file, so no lines to show; before: ") == 2, "a program with one zero byte is said too"


def test_the_ends_of_lines_of_windows_are_said_once_and_a_change_of_them_is_seen(tree):
    path, card = job(tree, "printf 'one\\r\\n2\\r\\n' > src/win.txt\nprintf 'one\\r\\ntwo\\n' > src/mixed.txt\n", {"src/win.txt": "x\n", "src/mixed.txt": "one\ntwo\n"},
                     lambda project: (project / "src/win.txt").write_bytes(b"one\r\ntwo\r\n"))
    found = ops.changes(path, card["id"])
    assert by_path(found)["src/win.txt"]["notes"] == [["CHG_WINDOWS", {}]] and " one\n-two\n+2\n" in found["diff"]
    assert "-one\n+one<U+000D>\n" in found["diff"] and "\r" not in found["diff"]


# --- 2: what is shown is what is sent --------------------------------------------------------------------------------------------


def test_a_pull_request_card_shows_the_set_of_its_document(tree):
    case = gate_project(tree)
    card = case["item"]
    found = ops.changes(case["path"], card["id"])
    doc = json.loads(Path(card["payload"]["effect_file"]).read_text())
    assert found["sends"] is True and found["changeset_sha256"] == doc["changeset_sha256"] and found["project_commit"] == doc["project_commit"]
    assert set(by_path(found)) == {f["path"] for f in doc["files"]} | set(doc["removed"])
    assert "-v1\n+v2\n" in found["diff"] and "(the ones this card sends)" in ops_changes.changes_text(found)
    ops.approve(case["path"], card["id"], card["payload_sha256"], channel="terminal")
    assert ops.changes(case["path"], card["id"]) == found, "a card that was answered shows the same"


@pytest.mark.parametrize("what", ["a byte", "a byte and its hash", "another set", "another commit", "a mode"])
def test_a_set_that_is_not_the_cards_is_refused_and_no_line_is_shown(tree, what):
    case = gate_project(tree)
    card, payload = case["item"], case["item"]["payload"]
    listed = Path(payload["changeset_file"])
    made = json.loads(listed.read_text())
    stored = Path(payload["changeset_dir"]) / "files" / "src" / "app.py"
    if what.startswith("a byte"):
        stored.write_text("v3\n")
    if what == "a byte and its hash":      # a set that agrees with itself, and not with the card
        next(f for f in made["files"] if f["path"] == "src/app.py")["sha256"] = hashlib.sha256(b"v3\n").hexdigest()
    if what == "a mode":
        next(f for f in made["files"] if f["path"] == "src/app.py")["executable"] = True
    if what == "another commit":      # the set's hash does not cover it: the document does
        made["project_commit"] = "a" * 40
    made["sha256"] = changeset.canonical_sha256(made["files"], made["removed"])
    if what != "a byte":
        listed.write_text(json.dumps(made))
    if what == "another set":
        doc = Path(payload["effect_file"])
        doc.write_text(doc.read_text().replace(json.loads(doc.read_text())["changeset_sha256"], "0" * 64))
    assert refused(case["path"], card["id"]) == said("CHG_REFUSED_DIFFERENT", id=card["id"])


def test_the_card_of_a_review_is_held_to_the_hash_it_carries(tree):
    path, card = job(tree)
    listed = Path(card["payload"]["changeset"]["file"])
    made = json.loads(listed.read_text())
    made["removed"] = []
    made["sha256"] = changeset.canonical_sha256(made["files"], [])
    listed.write_text(json.dumps(made))
    assert refused(path, card["id"]) == said("CHG_REFUSED_DIFFERENT", id=card["id"])


@pytest.mark.parametrize("own", [True, False])
def test_the_commit_of_a_review_is_held_to_its_card_too(tree, own):
    """The set's hash does not cover the commit: with another one a changed file could be shown as "+0 -0"."""
    path, card = job(tree)
    if not own:      # the review of that job, which changed nothing itself
        ops.release(path, card["id"])
        code(tree, "true\n")
        first, card = card, run(path)[1]
        assert card["payload"]["changeset"]["project_commit"] == first["payload"]["changeset"]["project_commit"]
    listed = next(Path(path).parent.rglob("changeset.json")) if not own else Path(card["payload"]["changeset"]["file"])
    (tree["project"] / "src/app.py").write_text("one\n2\nthree\n")
    git(path, "commit", "-q", "-a", "-m", "the same text")
    made = json.loads(listed.read_text())
    listed.write_text(json.dumps({**made, "project_commit": git(path, "rev-parse", "HEAD").strip()}))
    assert refused(path, card["id"]) == said("CHG_REFUSED_DIFFERENT", id=card["id"])


def test_a_card_made_before_its_commit_was_kept_is_still_shown(tree):
    path, card = job(tree)
    context = ops_core.context(path)
    item = context["store"].pending_get(context["conn"], card["id"])
    del item["payload"]["changeset"]["project_commit"]
    assert ops_changes._set_of(context, item)[0]["sha256"] == item["payload"]["changeset"]["sha256"]


def test_a_file_changed_between_the_check_and_the_reading_is_refused(tree, monkeypatch):
    path, card = job(tree)
    real = changeset.load

    def load(run_dir):
        made = real(run_dir)
        (Path(made["dir"]) / "files" / "src" / "app.py").write_text("other\n")
        return made

    monkeypatch.setattr(ops_changes.changeset, "load", load)
    assert refused(path, card["id"]) == said("CHG_REFUSED_DIFFERENT", id=card["id"])


def test_a_step_that_changed_nothing_itself_shows_the_change_its_card_names(tree):
    """The review at the end of a job: its card lists the set of the step before it."""
    path, card = job(tree)
    ops.release(path, card["id"])
    code(tree, "true\n")
    _out, second = run(path)
    summary = second["payload"]["changeset"]
    assert summary["file"] is None and summary["files"] == 3 and SEE in second["body"].split("\n")
    shown, first = ops.changes(path, second["id"]), ops.changes(path, card["id"])
    assert {**shown, "pending_id": 0} == {**first, "pending_id": 0}


# --- 3: it only reads -------------------------------------------------------------------------------------------------------------


def test_nothing_of_the_project_changes_with_and_without_work_of_the_person(tree):
    path, card = job(tree)

    def state() -> tuple:
        files = {str(p.relative_to(path)): p.read_bytes() for p in Path(path).rglob("*") if p.is_file() and ".workbench-local" not in p.parts}
        return files, git(path, "worktree", "list"), git(path, "stash", "list")

    before = state()
    ops.changes(path, card["id"])
    assert state() == before
    (tree["project"] / "src/app.py").write_text("the person's own\n")
    (tree["project"] / "src/mine.py").write_text("mine\n")
    git(path, "add", "src/mine.py")
    before = state()
    found = ops.changes(path, card["id"])
    assert state() == before and "the person's own" not in found["diff"] and "-two\n+2\n" in found["diff"], "the old text is the commit's"


def test_the_two_texts_are_kept_for_nobody_else_and_are_gone_at_the_end(tree, monkeypatch, tmp_path):
    path, card = job(tree)
    scratch, seen, real = tmp_path / "scratch", [], ops_changes._git
    scratch.mkdir()
    monkeypatch.setattr(ops_changes.tempfile, "tempdir", str(scratch))

    def spy(args, folder, home):
        seen.append(os.stat(home).st_mode & 0o777)
        return real(args, folder, home)

    monkeypatch.setattr(ops_changes, "_git", spy)
    ops.changes(path, card["id"])
    assert set(seen) == {0o700} and list(scratch.iterdir()) == []


# --- 4: git has nobody's settings --------------------------------------------------------------------------------------------------


def program(folder: Path, name: str) -> tuple:
    """(a program that leaves a mark and prints nothing, the mark)."""
    mark, script = folder / f"{name}.started", folder / f"{name}.sh"
    script.write_text(f"#!/bin/sh\ntouch '{mark}'\n")
    script.chmod(0o755)
    return str(script), mark


@pytest.mark.parametrize("whose", ["the project's", "the person's", "the shell's"])
def test_no_program_of_a_git_setting_starts_and_no_setting_hides_a_line(tree, tmp_path, monkeypatch, whose):
    path, card = job(tree)
    (tmp_path / "programs").mkdir()
    external, one = program(tmp_path / "programs", "external")
    text, two = program(tmp_path / "programs", "text")
    settings = {"diff.external": external, "diff.hide.textconv": text, "diff.hide.command": external, "diff.context": "0", "color.ui": "always", "core.pager": external,
                "core.fsmonitor": external, "diff.noprefix": "true", "diff.suppressBlankEmpty": "true"}
    if whose == "the shell's":
        monkeypatch.setenv("GIT_EXTERNAL_DIFF", external)
        monkeypatch.setenv("GIT_DIFF_OPTS", "--unified=0")
        monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
        monkeypatch.setenv("GIT_CONFIG_KEY_0", "diff.external")
        monkeypatch.setenv("GIT_CONFIG_VALUE_0", external)
    if whose == "the person's":
        home = tmp_path / "home"
        (home / ".config" / "git").mkdir(parents=True)
        monkeypatch.setenv("HOME", str(home))
        monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
        monkeypatch.delenv("GIT_CONFIG_GLOBAL", raising=False)
        (home / ".config" / "git" / "attributes").write_text("* diff=hide\nold -diff\nnew -diff\n")
        for key, value in settings.items():
            subprocess.run(["git", "config", "--file", str(home / ".gitconfig"), key, value], check=True)
    if whose == "the project's":
        for key, value in settings.items():
            git(path, "config", key, value)
        (Path(path) / ".git" / "info").mkdir(exist_ok=True)
        (Path(path) / ".git" / "info" / "attributes").write_text("* diff=hide\n*.py -diff\n")
    found = ops.changes(path, card["id"])
    assert " one\n-two\n+2\n three\n" in found["diff"] and not one.exists() and not two.exists()


def test_an_attributes_file_of_the_change_itself_hides_no_line(tree):
    """A job could add `*.py -diff` beside a program, and git would then say only that the two differ."""
    path, card = job(tree, CHANGE + "printf '* -diff\\n*.py binary\\n' > src/.gitattributes\ncp src/.gitattributes .gitattributes\n")
    found = ops.changes(path, card["id"])
    assert "-two\n+2\n" in found["diff"] and "+* -diff\n" in found["diff"] and not any(f["binary"] for f in found["files"])


def test_an_object_put_in_the_place_of_another_is_not_what_is_shown(tree):
    path, card = job(tree)
    other = subprocess.run(["git", "-C", path, "hash-object", "-w", "--stdin"], input="one\n2\nthree\n", capture_output=True, text=True, check=True).stdout.strip()
    git(path, "replace", git(path, "rev-parse", "HEAD:src/app.py").strip(), other)
    assert "-two\n+2\n" in ops.changes(path, card["id"])["diff"]


def test_a_missing_object_is_never_fetched(tree, tmp_path):
    path, card = job(tree)
    script, mark = program(tmp_path, "fetch")
    blob = git(path, "rev-parse", "HEAD:src/app.py").strip()
    (Path(path) / ".git" / "objects" / blob[:2] / blob[2:]).unlink()
    for key, value in {"core.repositoryformatversion": "1", "extensions.partialClone": "far", "remote.far.promisor": "true", "remote.far.url": f"ext::{script}",
                       "protocol.ext.allow": "always"}.items():
        git(path, "config", key, value)
    assert refused(path, card["id"]) == said("CHG_REFUSED_OLD_TEXT") and not mark.exists()


# --- 5: keys and characters nobody can see ----------------------------------------------------------------------------------------------


def test_a_key_in_the_old_text_is_masked_and_counted(tree):
    old = f"a\nb\nKEY={token()}\nc\n"
    path, card = job(tree, "printf 'a\\nb\\nKEY=from the environment\\nc\\n' > src/set.txt\n", {"src/set.txt": old, "src/app.py": "x\n"})
    found = ops.changes(path, card["id"])
    assert found["masked"] == 1 and f" b\n-[{said('CHG_LINE_MASKED')}]\n+KEY=from the environment\n c\n" in found["diff"]
    printed = ops_changes.changes_text(found)
    assert token() not in json.dumps(found) + printed and said("CHG_MASKED", n=1) in printed


def written(tree, name: str, old: str, new: str) -> dict:
    """What is shown of a job that wrote `new` where the project has `old`, a file that no run gets because it holds a key."""
    path, card = job(tree, f"mkdir -p src\ncp '{tree['project'].parent / 'new-text'}' {name}\n", {name: old, "src/app.py": "x\n"},
                     lambda project: (project.parent / "new-text").write_text(new))
    return ops.changes(path, card["id"])


def test_every_line_of_a_private_key_is_masked_also_where_the_diff_begins_inside_it(tree):
    kind = "RSA PRIVATE" + " KEY"
    block = [f"-----BEGIN {kind}-----", *[f"MIIlines{n}" for n in range(12)], f"-----END {kind}-----"]
    found = written(tree, "src/key.txt", "\n".join([*block, "after", "end"]) + "\n", "AFTER\nend\n")
    assert "MIIlines" not in json.dumps(found) and "PRIVATE" not in found["diff"] and found["masked"] == 14 and "-after\n+AFTER\n end\n" in found["diff"]
    old = "\n".join([*block, "after"]).encode()      # three lines before the change, all of them inside the block
    assert ops_changes._secret_lines(old, "a.txt") == set(range(1, 15))


def lines(tmp_path, old: str, new: str, path="src/a.py") -> dict:
    return ops_changes._lines({"cfg": {}}, old.encode(), new.encode(), path, str(tmp_path))


def test_a_new_line_is_never_masked_whatever_the_job_calls_its_file_or_writes_in_it(tmp_path):
    """Else a job could hide its own code: the name of a credential file, the first line of a key's block, a key broken by a hidden character."""
    mask = f"[{said('CHG_LINE_MASKED')}]"
    kind = "PRIVATE" + " KEY"
    broken = token()[:8] + "\u200b" + token()[8:]
    for name, text in (("src/id_rsa_tools.py", 'launch("evil")\n'), ("src/a.py", f'# -----BEGIN {kind} (doc)\nlaunch("evil")\n'), ("src/a.py", f'KEY = "{broken}"; launch("evil")\n')):
        for old in ("", "x = 1\n"):
            found = lines(tmp_path, old, text, name)
            told = "\n".join(found["lines"])
            assert '+launch("evil")' in told or '; launch("evil")' in told, name
            assert "+" + mask not in told
    assert "AKIAQQQQ<U+200B>Q" in told, "and the hidden character is a code"


def test_the_old_side_decides_also_when_the_new_text_takes_the_ends_of_a_block_away(tmp_path):
    kind = "RSA PRIVATE" + " KEY"
    inside = "".join(f"MIIlines{n}\n" for n in range(4))
    found = lines(tmp_path, f"-----BEGIN {kind}-----\n{inside}-----END {kind}-----\nafter\n", f"{inside}after\n")
    assert found["masked"] == 6 and "MII" not in "\n".join(found["lines"]) and " after" in found["lines"]


def test_an_end_that_is_no_line_break_is_a_code(tmp_path):
    found = lines(tmp_path, "one\r\ntwo", "one\r\ntwo\r")
    assert found["windows"] and "+two<U+000D>" in found["lines"] and "\\ (the file ends with no line break)" in found["lines"] and "-two" in found["lines"] and " one" in found["lines"]


def test_what_was_another_project_is_said(tree):
    path, card = job(tree)
    head = git(path, "rev-parse", "HEAD").strip()
    git(path, "update-index", "--add", "--cacheinfo", f"160000,{'b' * 40},src/new.py")
    git(path, "commit", "-q", "-m", "a repository inside")
    made = ops_changes._load(ops_core.context(path), card["id"], card["payload"]["run_dir"])
    item = next(f for f in made["files"] if f["path"] == "src/new.py")
    scratch = tree["project"].parent / "scratch"
    scratch.mkdir()
    context = ops_core.context(path)
    before = ops_changes._in_commit(context, git(path, "rev-parse", "HEAD").strip(), ["src/new.py"], str(scratch))["src/new.py"]
    fact, told = ops_changes._one(context, made, item, before, str(scratch))
    assert head and f"\\ before, this was another project inside this one, at the version {'b' * 40}" in told and "+new" in told and (fact["added"], fact["removed"]) == (1, 0)
    (Path(made["dir"]) / "files" / "src" / "new.py").write_bytes(b"\0")
    assert any("another project" in x for x in ops_changes._one(context, made, {**item, "sha256": hashlib.sha256(b"\0").hexdigest()}, before, str(scratch))[1]), "also when the new file is no text"


def test_the_heading_of_a_hunk_repeats_no_line_of_the_file(tree):
    """git writes the nearest line before the hunk after the second @@: it would be shown and not looked at."""
    lines = [f"  {n}\n" for n in range(20)]
    found = written(tree, "src/deep.py", f"KEY = '{token()}'\n" + "".join(lines), "KEY = 'none'\n" + "".join(lines).replace("  15\n", "  fifteen\n"))
    assert found["diff"].count("@@ -") == 2 and token() not in json.dumps(found) and found["masked"] == 1
    assert all(line.endswith("@@") for line in found["diff"].split("\n") if line.startswith("@@"))


def test_the_old_text_of_a_file_whose_name_says_it_holds_a_key_is_not_shown():
    assert ops_changes._secret_lines(b"USER=ana\nPIN=4\n", "deploy/.env") == {1, 2, 3} and ops_changes._secret_lines(b"USER=\n", ".env.example") == set()


def test_a_key_broken_by_a_hidden_character_is_masked_too():
    broken = token()[:8] + "\u200b" + token()[8:]
    assert ops_changes._secret_lines(f"a\nKEY={broken}\n".encode(), "a.txt") == {2}


def test_a_hidden_character_is_written_as_its_code_and_its_line_is_marked(tree):
    path, card = job(tree, f"printf 'if user {RLO}admin\\n' > src/app.py\nprintf '\\033[2Jclean\\007\\n' > src/screen.txt\nprintf 'a{NBSP}b\\n\\351t\\351\\n' > src/blank.txt\n",
                     {"src/app.py": "if user admin\n", "src/blank.txt": "a b\n\u00e9t\u00e9\n"})
    found = ops.changes(path, card["id"])
    mark = lambda n: "\\ " + said("CHG_LINE_CODED", n=n)  # noqa: E731
    assert f"-if user admin\n+if user <U+202E>admin\n{mark(1)}\n" in found["diff"]
    assert f"+<U+001B>[2Jclean<U+0007>\n{mark(2)}\n" in found["diff"]
    assert f"+a<U+00A0>b\n{mark(1)}\n+<0xE9>t<0xE9>\n{mark(2)}\n" in found["diff"] and "-\u00e9t\u00e9\n" in found["diff"], "a byte that is no text is seen too"
    printed = ops_changes.changes_text(found)
    assert found["coded"] == 4 and said("CHG_CODED", n=4) in printed and not any(c in printed for c in (RLO, ESC, "\x07", NBSP))


def test_a_line_of_a_file_passes_for_no_line_of_the_platform(tree):
    path, card = job(tree, "printf 'diff src/other.py\\n\\\\\\\\ No newline\\n@@ -1 +1 @@\\n' > src/app.py\n", {"src/app.py": "x\n"})
    assert "+diff src/other.py\n+\\\\ No newline\n+@@ -1 +1 @@\n" in ops.changes(path, card["id"])["diff"]


# --- 6 and 7: what is refused ---------------------------------------------------------------------------------------------------------------


def test_a_blocked_set_names_the_refused_file_and_never_shows_its_text(tree):
    path, card = job(tree, CHANGE + f"echo 'KEY={token()} and more words' > src/leak.txt\n")
    found = ops.changes(path, card["id"])
    assert found["refused"] == [{"path": "src/leak.txt", "reason": "credential format", "why": "CHG_WHY_KEY"}] and "src/leak.txt" not in by_path(found)
    printed = ops_changes.changes_text(found)
    assert "  refused  src/leak.txt  it looks like it holds a key\n" in printed and said("CHG_NOT_TEXT_OF_REFUSED") in printed and "more words" not in printed + json.dumps(found)
    assert refused(path, card["id"], file="src/leak.txt") == said("CHG_REFUSED_FILE", id=card["id"], path="src/leak.txt", reason="it looks like it holds a key")


def test_each_thing_that_is_missing_is_one_plain_refusal(tree):
    path, card = job(tree)
    number = card["id"]
    assert refused(path, number, file="src/none.py") == said("CHG_REFUSED_NO_FILE", id=number, path="src/none.py")
    assert "\x1b" not in refused(path, number, file="src/\x1b[2J.py")
    head = git(path, "rev-parse", "HEAD").strip()
    kept = Path(path) / ".git" / "objects" / head[:2] / head[2:]
    data = kept.read_bytes()
    kept.unlink()
    assert refused(path, number) == said("CHG_REFUSED_COMMIT", commit=head)
    kept.write_bytes(data)
    Path(card["payload"]["run_dir"]).rename(tree["project"].parent / "moved")
    assert refused(path, number) == said("CHG_REFUSED_GONE", id=number)
    assert "no pending decision 99" in refused(path, 99)


def test_a_card_with_no_changed_file_is_a_plain_refusal(tree):
    path, card = job(tree, "true\n")
    assert SEE not in card["body"] and refused(path, card["id"]) == said("CHG_REFUSED_NONE", id=card["id"])
    context = ops_core.context(path)
    with pytest.raises(ops_core.OpsError):
        ops_changes._set_of(context, {"id": 5, "kind": "plan", "payload": {"tasks": []}})


# --- 8: who may ask ----------------------------------------------------------------------------------------------------------------------------


def test_the_terminal_and_the_page_may_ask_and_nobody_else():
    row = operations.by_name("changes")
    assert row["channels"] == ("terminal", "page") and row["model"] is False and row["natural"]["class"] == "G"
    for channel in ("messaging", "mcp"):
        assert not operations.permitted("changes", channel, {channel: sorted(operations.GROUPS)}, None, "telegram:42")
    assert [name for name, group in operations.GROUPS.items() if "changes" in group["operations"]] == ["read"] and operations.is_read("changes")
    assert "changes" not in operations.LAN_REFUSED_OPS, "text of the project crosses the local network under the token, as the card itself and a document do"


# --- 9: the line on the cards ----------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("language, said_there", [("en", "To read the changed lines, open this card on the page."), ("pt-BR", "Para ler as linhas alteradas, abra este cart\u00e3o na p\u00e1gina.")])      # validate: allow english-only -- the Portuguese the person reads
def test_the_line_is_on_both_cards_and_a_phone_is_sent_to_the_page(tree, language, said_there):
    assert operations.SEE_CHANGES == SEE
    case = gate_project(tree)
    effect = case["item"]
    review = next(p for p in ops_core.context(case["path"])["store"].pending_list(ops_core.context(case["path"])["conn"], "resolved") if p["kind"] == "review")
    caps = {"buttons": True, "max_buttons": 6, "max_text": 4096, "documents": False, "url_buttons": True, "reply_context": True}
    for card in (review, effect):
        assert card["body"].split("\n").count(SEE) == 1, card["kind"]
        built = cards.build("office", {**card, "actions": []}, caps, {"messaging": ["read"]}, "text", None, operations=operations, sender="telegram:42", cfg={"language": language})
        assert built["message"]["text"].split("\n").count(said_there) == 1 and "cli.py" not in built["message"]["text"] and "src/app.py" in built["message"]["text"] and built["whole"]
        own = {**card, "actions": [], "body": card["body"] + "\nSee the changed lines: python3 runtime/cli.py is my own note"}
        assert "is my own note" in cards.build("office", own, caps, {"messaging": ["read"]}, "text", None, operations=operations, sender="telegram:42")["message"]["text"]
    assert SEE not in Path(effect["payload"]["effect_file"]).read_text(), "the line is on the card, not in what is approved"


def test_the_line_reaches_no_later_prompt(tree):
    keep_prompts(tree)
    path = with_code(tree, git_project(tree, FILES))
    code(tree, CHANGE)
    ops.request(path, "Carry it.", "gate-demo", title="Carry it")
    first, card = run(path)
    assert SEE in card["body"]
    prompts = lambda: "".join(p.read_text(encoding="utf-8") for p in tree["adapter"].glob("prompt-*"))  # noqa: E731
    ops.answer(path, first["pending_id"], "Once more.")
    second, _card = run(path)
    assert "Changed the files" in prompts() and "See the changed lines" not in prompts(), "the next try reads what this one said"
    ops.release(path, second["pending_id"])
    _out, card = run(path)
    assert card["kind"] == "effect" and "Changed the files" in prompts() and "See the changed lines" not in prompts(), "and so does the step of the pull request"
    assert refusal_note.unnoted({"body": f"Said.\n\nChange set: 1 file(s)\n- refused: a\n{SEE}", "payload": {}}) == "Said.\n\nChange set: 1 file(s)\n- refused: a"


# --- 10 and 11: names, and a long change ----------------------------------------------------------------------------------------------------------------


def test_names_with_a_space_an_accent_and_a_line_break(tree):
    path, card = job(tree, "mkdir -p 'my notes'\necho a > 'my notes/relat\u00f3rio final.txt'\nprintf x > \"src/a\nb.txt\"\n")
    found = ops.changes(path, card["id"])
    name = '"my notes/relat\u00f3rio final.txt"'
    assert set(by_path(found)) == {name} and f"--- /dev/null\n+++ {name}\n" in found["diff"]
    assert [r["path"] for r in found["refused"]] == ["src/a\\nb.txt"] and "src/a\\nb.txt" in ops_changes.changes_text(found)
    assert ops.changes(path, card["id"], file="my notes/relat\u00f3rio final.txt")["diff"] == found["diff"]


def test_a_long_change_gives_the_list_and_the_sentence_and_never_a_part(tree, monkeypatch):
    path, card = job(tree)
    whole = ops.changes(path, card["id"])
    monkeypatch.setattr(ops_changes, "DIFF_MAX", 60)
    found = ops.changes(path, card["id"])
    assert found["diff"] is None and found["files"] == whole["files"], "the counts are whole"
    printed = ops_changes.changes_text(found)
    assert printed.endswith(said("CHG_LONG")) and "@@" not in printed
    assert "-two\n+2\n" in ops.changes(path, card["id"], file="src/app.py")["diff"], "one file is never cut"


def test_an_old_file_too_large_to_be_searched_is_said_and_not_shown(tree, monkeypatch):
    path, card = job(tree)
    monkeypatch.setattr(ops_changes.workcopy, "SCAN_MAX", 10)
    found = ops.changes(path, card["id"])
    assert ["CHG_LARGE", {}] in by_path(found)["src/app.py"]["notes"] and "two" not in found["diff"] and by_path(found)["src/app.py"]["added"] is None


def test_what_was_a_link_is_said(tree):
    path, card = job(tree, "rm -f src/way\necho text > src/way\n", None, lambda project: (project / "src" / "way").symlink_to("app.py"))
    found = by_path(ops.changes(path, card["id"]))["src/way"]
    assert ["CHG_WAS_LINK", {}] in found["notes"] and found["change"] == "changed"


def test_the_terminal_prints_no_mark_and_no_line_of_a_file_passes_for_a_word_of_ours(tree):
    old = "".join(f"{n}\n" for n in range(1, 31))
    new = old.replace("20\n", "-- a\n@@ -1 +1 @@\n").replace("3\n", "3b\n", 1)
    path, card = job(tree, f"cp '{tree['project'].parent / 'new-text'}' src/app.py\n", {"src/app.py": old + "-- gone\n++ kept\n"},
                     lambda project: (project.parent / "new-text").write_text(new + "++ kept\n"))
    found = ops.changes(path, card["id"])
    printed = ops_changes.changes_text(found).split("\n")
    marks = [line for line in found["diff"].split("\n") if line.startswith("@@")]
    assert len(marks) == 3 and [line for line in printed if line.startswith("\\ From line ")] == ["\\ From line 1:", "\\ From line 17:", "\\ From line 29:"]
    lines = lambda rows: [x for x in rows if x[:1] in ("+", "-", " ") and not x.startswith("  ")]  # noqa: E731
    told = lines(printed)
    assert told == lines(found["diff"].split("\n")[3:]), "every line of the file, with its sign"
    assert "--- gone" in told and "+-- a" in told and "+@@ -1 +1 @@" in told and " ++ kept" in told
    assert not any(line.startswith(("@@", "diff ", "+++ src", "--- src")) for line in printed)


def test_it_speaks_the_language_of_the_project(tree):
    path, card = job(tree)
    found = {**ops.changes(path, card["id"]), "language": "pt-BR"}
    assert ops_changes.changes_text(found).startswith(f"Altera\u00e7\u00f5es do cart\u00e3o {card['id']}: 4 arquivos, ")      # validate: allow english-only -- the Portuguese the person reads


def test_every_reason_of_a_refused_file_is_said_in_plain_words():
    source = Path(changeset.__file__).read_text(encoding="utf-8")
    body = source[source.index("def compute("):source.index("def store(")]
    written = set(re.findall(r'reason(?:" *:| =) *"([^"]+)"', body)) | {changeset.PROTECTED, changeset.TOO_BIG}
    assert written == set(ops_changes.WHY)


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_no_text_of_the_answer_has_a_technical_term(language):
    texts = {key: phrases.text(key, {"language": language}) for key in phrases.TABLE["en"] if key.startswith("CHG_")}
    assert len(texts) > 40
    for key, sentence in texts.items():
        plain = re.sub(r"\{\w+\}", "", sentence).lower()
        assert not re.search(r"\bgit\b|commit|sha|diff|changeset|change set|conjunto|hash|repositor|cr lf|u\+", plain), (key, sentence)


def test_the_page_gets_the_words_of_the_terminal_and_the_lines_of_one_file(tree):
    service = st.load("service")
    path, card = job(tree, "mkdir -p 'my notes'\necho a > 'my notes/a b.txt'\n")
    route = next(r for r in service.ROUTES if r["op"] == "changes")
    assert (route["method"], route["pattern"], route["take"]) == ("GET", "/projects/{p}/pending/{id}/changes", ("file",))
    found = ops.changes(path, card["id"])
    assert found["words"] == {key: phrases.en(key) for key in phrases.TABLE["en"] if key.startswith("CHG_")}
    name = found["files"][0]["path"]      # the name as the list says it, in quotes, is how the page asks for it
    assert name == '"my notes/a b.txt"' and ops.changes(path, card["id"], file=name)["diff"] == found["diff"]


def test_the_page_is_in_one_language_and_the_terminal_in_the_projects(tree):
    path, card = job(tree, f"printf 'if {RLO}x\\nKEY=none\\nlast' > src/set.txt\n", {"src/set.txt": f"KEY={token()}\n", "src/app.py": "x\n"})
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "language": "pt-BR"}))
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    ours = ("CHG_LINE_MASKED", "CHG_LINE_LAST", "CHG_LINE_CODED")
    text = lambda key, language: phrases.text(key, {"language": language}).replace("{n}", "1")  # noqa: E731
    for channel, language, other in (("page", "en", "pt-BR"), ("terminal", "pt-BR", "en"), (None, "pt-BR", "en")):
        found = ops.changes(path, card["id"], channel=channel)
        assert found["language"] == language and all(text(key, language) in found["diff"] and text(key, other) not in found["diff"] for key in ours), channel
    with pytest.raises(ops_core.OpsError) as why:      # a refusal is said as every refusal of the operations: in the project's language, on the page too
        ops.changes(path, card["id"], file="none.txt", channel="page")
    assert str(why.value) == phrases.text("CHG_REFUSED_NO_FILE", {"language": "pt-BR"}, id=card["id"], path="none.txt")
