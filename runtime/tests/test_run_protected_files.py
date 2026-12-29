"""The files a project protects, said to the runs before they work and to the person when one was changed anyway (package
REAL-JOB-2-REPAIRS-3): a change there never goes with the work, so a review does not ask for it and nobody asks for the same work
again. The protection itself is test_protected_paths.py. Offline: the stand-in skills; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_run_protected_files.py
"""
from __future__ import annotations

import pytest

import standin_tree as st
from test_changeset import tree as plain_tree  # noqa: F401  (the fixtures)
from test_changeset_resumed import answer, holds, keep_prompts, run, start as start_code, tries
from test_send_back import IMPLEMENT, REVIEW, flow, go, page, reviews, start, tree  # noqa: F401  (tree is a fixture)

changeset, ops, phrases, refusal_note = (st.load(name) for name in ("changeset", "ops", "phrases", "refusal_note"))
WALL, OWN = "ci/**", "docs/client-example.md"      # OWN: a file of the person's own that Git does not track
TOLD, REVIEWED = changeset.PROTECTED_LINE, changeset.PROTECTED_REVIEW
NOTE, NOW = ["RUN_FILES_PROTECTED", {}], ["RUN_FILES_PROTECTED_NOW", {}]
COUNTED = "- and 1 pattern that covers no file Git tracks today"


def prompt(tree, skill: str, n: int = 1) -> str:
    return (tree["adapter"] / f"prompt-{skill}.{n}").read_text(encoding="utf-8")


def test_the_work_the_review_and_the_repair_are_told_and_only_the_review_how_to_count_it(tree):
    name = flow(tree, "one-job", [("implement", IMPLEMENT, []), ("review", REVIEW, ["implement"])])
    (tree["adapter"] / f"{IMPLEMENT}.1.sh").write_text("echo v2 > made.txt\n")
    reviews(tree, 1, page("request changes", where="made.txt:1"))
    path, _request = start(tree, name, protected_paths=["src/**", WALL])
    go(path)      # the mode sends the work back by itself
    listed = f'{TOLD}\n- "src/**"\n{COUNTED}\n'
    assert listed in prompt(tree, IMPLEMENT) and listed in prompt(tree, IMPLEMENT, 2)
    assert REVIEWED not in prompt(tree, IMPLEMENT) + prompt(tree, IMPLEMENT, 2)
    assert f'{TOLD} {REVIEWED}\n- "src/**"\n' in prompt(tree, REVIEW)


@pytest.mark.parametrize("protected, tracked, named, own", [
    ([], [], [], 0), ([WALL], ["ci/run.txt"], [WALL], 0), (["src/"], ["src/app.py"], ["src/"], 0), (["src/app.py"], ["src/app.py"], ["src/app.py"], 0),
    ([OWN], ["src/app.py"], [], 1), (["clients/client-example/**"], ["src/app.py"], [], 1), ([OWN, "clients/client-example/**", "src/*"], ["src/app.py"], ["src/*"], 2)])
def test_an_entry_is_named_only_when_it_covers_a_file_git_tracks(protected, tracked, named, own):
    lines = changeset.protected_note({"protected_paths": protected}, tracked, False)
    assert [line for line in lines if line.startswith('- "')] == [f'- "{entry}"' for entry in named]
    assert "client-example" not in "\n".join(lines) and (not protected or lines[0] == TOLD)
    assert lines[1 + len(named):] == ([] if not own else [COUNTED] if own == 1 else ["- and 2 patterns that cover no file Git tracks today"])


def test_the_words_keep_missing_work_out_and_the_proposed_lines_under_review():
    assert "Only a change to a protected file goes there" in TOLD and "that line names it too" in TOLD
    assert "Suggested by the AI, read it before you use it." in TOLD and "a pull request for example" in TOLD
    for danger in ("a secret", "a wider permission", "a program fetched from the network", "other missing work listed there"):
        assert danger in REVIEWED


def test_a_long_list_is_cut_and_counted():
    lines = changeset.protected_note({"protected_paths": [f"ci/{n}/**" for n in range(60)]}, [f"ci/{n}/x" for n in range(60)], False)
    assert len(lines) == 52 and lines[-1] == "- and 10 more"


def test_a_task_that_is_not_of_code_is_told_nothing(plain_tree):
    path = start_code(plain_tree, "echo one > src/one.txt", protected=[WALL])
    run(path)
    keep_prompts(plain_tree)
    ops.request(path, "Choose the invented market.", "demo")
    assert ops.run_next(path)["status"] == "ok"
    [told] = [p.read_text(encoding="utf-8") for p in plain_tree["adapter"].glob("prompt-*")]
    assert "Choose the invented market." in told and TOLD not in told


def test_the_card_says_that_only_the_person_changes_it_and_the_next_run_reads_no_card_sentence(plain_tree):
    path = start_code(plain_tree, tries("echo one > src/one.txt; mkdir ci; echo x > ci/run.txt", "echo two > src/two.txt"), protected=[WALL])
    keep_prompts(plain_tree)
    first, item = run(path)
    assert item["payload"]["notes"] == [["RUN_FILES_REFUSED_CHOICE", {}], NOTE] and "- refused: ci/run.txt: protected path" in item["body"]
    assert item["body"].startswith(phrases.en("RUN_FILES_REFUSED_CHOICE") + "\n\n" + phrases.en(NOTE[0]) + "\n\n")
    second, item = answer(path, first)
    assert NOTE not in item["payload"]["notes"] and holds(second) == {"src/one.txt", "src/two.txt"}
    assert phrases.en(NOTE[0]) not in (plain_tree["adapter"] / "prompt-2").read_text(encoding="utf-8")


def test_a_file_refused_for_another_reason_does_not_say_so(plain_tree):
    path = start_code(plain_tree, 'echo one > src/one.txt; echo x > "src/a=b.txt"', protected=[WALL])
    _out, item = run(path)
    assert item["payload"]["notes"] == [["RUN_FILES_REFUSED_CHOICE", {}]]


REFUSED_NEW = "mkdir -p ci; echo x > ci/run.txt"


@pytest.mark.parametrize("script, note, asks", [
    (f"echo one > src/one.txt; {REFUSED_NEW}", NOTE, "RUN_FILES_REFUSED_CHOICE"),
    (f'echo one > src/one.txt; {REFUSED_NEW}; echo x > "src/a=b.txt"', NOTE, "RUN_FILES_REFUSED_CHOICE"),      # and another, for its name
    (f"mkdir ci; mv src/app.py ci/app.py; echo one > src/one.txt", NOW, "RUN_FILES_REFUSED"),       # a rename into the protected folder
    (REFUSED_NEW, NOW, "RUN_FILES_REFUSED_AGAIN")],                                                          # there is no rest
    ids=["alone", "beside-another", "rename", "nothing-else"])
def test_the_card_says_that_the_rest_can_go_on_only_when_a_release_is_taken(plain_tree, script, note, asks):
    path = start_code(plain_tree, script, protected=[WALL])
    out, item = run(path)
    assert item["payload"]["notes"] == [[asks, {}], note]
    assert ("The rest of the work can go on without it." in item["body"]) is (note == NOTE)
    if note == NOTE:
        assert "ci/run.txt" in ops.release(path, out["pending_id"])["without"]
    else:
        with pytest.raises(ops.OpsError, match="blocked"):
            ops.release(path, out["pending_id"])


def test_the_sentences_only_tell():
    assert {NOTE[0], NOW[0]} <= set(refusal_note.RUN) - set(refusal_note.ASKING)
