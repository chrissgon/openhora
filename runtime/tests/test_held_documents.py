"""A code run never writes over a text this request did not write: the new version waits in the run folder and enters
when the card is released or approved (issue #1486). Offline: the helpers of test_changeset.py and test_effects.py and the
stand-in skills; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_held_documents.py
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import threading
import time
from pathlib import Path

import pytest

import standin_tree as st
from unreadable_kit import bytes_of, unreadable
from test_changeset import changeset, code, git, git_project, tree  # noqa: F401  (tree is a fixture)
from test_changeset_unread import break_difference
from test_effects import CODE, answers, provider_calls

ops = st.load("ops")
ops_core = st.load("ops_core")
ops_round = st.load("ops_round")
phrases = st.load("phrases")

PLAN = "docs/business/plan.md"
MINE = "the person's text\n"
RUN = "mkdir -p docs/business; echo run > docs/business/plan.md\n"


def persons(tree, text: str = MINE, ignored: bool = False) -> None:
    """A document of the person, not committed."""
    target = tree["project"] / PLAN
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)
    if ignored:
        with open(tree["project"] / ".git" / "info" / "exclude", "a") as f:
            f.write(PLAN + "\n")


def read(tree) -> str:
    return (tree["project"] / PLAN).read_text()


def ran(path) -> tuple:
    out = ops.run_next(path)
    assert out["status"] == "ok", out["failure"]
    return out, ops.pending(path, out["pending_id"])


def started(tree, script: str = RUN, **how) -> str:
    """A project with the person's document and a request of two code steps, the code step running `script`."""
    path = git_project(tree)
    persons(tree, **how)
    code(tree, script)
    ops.request(path, "Change the app.", "code-demo")
    return path


def loose(tree) -> str:
    """A project whose git ignores the plan: a code step's new version of it is a loose file, never part of the change set."""
    path = git_project(tree)
    with open(tree["project"] / ".git" / "info" / "exclude", "a") as f:
        f.write(PLAN + "\n")
    return path


def held(item) -> list:
    return [h["path"] for h in item["payload"].get("held") or []]


def apart(tree) -> None:
    """A flow of two code steps that do not wait for each other."""
    (tree["tree"] / "flows" / "apart.json").write_text(json.dumps({"flow": "apart", "title": "Apart", "tasks": [
        {"key": "one", "skill": "demo-code", "title": "One", "text": "do it."},
        {"key": "two", "skill": "demo-code", "title": "Two", "text": "do it."}]}))


@pytest.mark.parametrize("how", ["untracked", "ignored", "web"])
def test_a_persons_document_waits_for_the_yes(tree, monkeypatch, how):
    if how == "web":
        lab = st.load("lab")
        standing = lab.standing
        monkeypatch.setattr(lab, "standing", lambda skill: {**(found := standing(skill)), "models": {"m": {**found["models"]["m"], "web_measured": True}}})
        md = tree["tree"] / "skills" / "demo-code" / "SKILL.md"
        md.write_text(md.read_text().replace("requires: []", "requires: [search:web]")
                      .replace("inputs: [docs/workbench/state.md]", f"inputs: [docs/workbench/state.md, {PLAN}]")
                      .replace("outputs: []", f"outputs: [{PLAN}]"))
    path = started(tree, ignored=how == "ignored")
    out, item = ran(path)
    assert item["payload"]["routing"]["web"] == (how == "web")
    assert read(tree) == MINE
    assert held(item) == [PLAN] and PLAN not in [r["path"] for r in item["payload"]["returned"]]
    assert (Path(out["run_dir"]) / "held" / "files" / PLAN).read_text() == "run\n"
    assert phrases.en("RUN_DOCUMENTS_WAIT") in item["body"] and item["body"].rstrip().splitlines()[-1].startswith(f"- waiting: {PLAN}")


def test_release_places_it_and_the_next_step_reads_it(tree):
    path = started(tree, f'case "$1" in\n 1) {RUN.strip()} ;;\n 2) cat {PLAN} > src/seen.txt ;;\nesac\n')
    out, item = ran(path)
    done = ops.release(path, item["id"])
    assert done["after"]["documents"] == {"placed": [PLAN], "left": []}
    assert read(tree) == "run\n"
    assert (Path(out["run_dir"]) / "held" / "before" / PLAN).read_text() == MINE
    record = json.loads((Path(out["run_dir"]) / "returned.json").read_text())["files"]
    assert [(r["path"], r["after"]) for r in record] == [(PLAN, hashlib.sha256(b"run\n").hexdigest())]
    second, _item = ran(path)
    made = changeset.load(second["run_dir"])
    assert (Path(made["dir"]) / "files" / "src" / "seen.txt").read_text() == "run\n"


def test_the_requests_own_document_is_updated_at_once(tree):
    path = loose(tree)
    code(tree, f'mkdir -p docs/business; echo "step $1" >> {PLAN}\n')
    ops.request(path, "Change the app.", "code-demo")
    _out, item = ran(path)
    assert read(tree) == "step 1\n" and held(item) == []
    ops.release(path, item["id"])
    _out, item = ran(path)
    assert read(tree) == "step 1\nstep 2\n" and held(item) == []
    assert phrases.en("RUN_DOCUMENTS_WAIT") not in item["body"]


def test_a_persons_edit_between_two_steps_waits(tree):
    path = loose(tree)
    code(tree, f'mkdir -p docs/business; echo "step $1" >> {PLAN}\n')
    ops.request(path, "Change the app.", "code-demo")
    _out, item = ran(path)
    ops.release(path, item["id"])
    persons(tree)
    _out, item = ran(path)
    assert read(tree) == MINE and held(item) == [PLAN]


@pytest.mark.parametrize("how", ["edit", "delete"])
def test_an_edit_or_a_delete_while_the_card_is_open_stays_the_persons(tree, how):
    path = started(tree)
    _out, item = ran(path)
    if how == "edit":
        persons(tree, "a newer line\n")
    else:
        (tree["project"] / PLAN).unlink()
    done = ops.release(path, item["id"])
    assert done["after"]["documents"] == {"placed": [], "left": [PLAN]}
    assert read(tree) == "a newer line\n" if how == "edit" else not (tree["project"] / PLAN).exists()


@pytest.mark.parametrize("second", ["goes-on", "leaves-it-alone"])
def test_a_run_after_an_answer_goes_on_from_the_waiting_text(tree, second):
    more = f"echo two >> {PLAN}" if second == "goes-on" else "echo v2 > src/app.py"
    path = started(tree, f'case "$1" in\n 1) {RUN.strip()} ;;\n 2) {more} ;;\nesac\n')
    _out, item = ran(path)
    ops.answer(path, item["id"], "Say more.")
    out, item = ran(path)
    wanted = "run\ntwo\n" if second == "goes-on" else "run\n"
    assert read(tree) == MINE and held(item) == [PLAN]
    assert (Path(out["run_dir"]) / "held" / "files" / PLAN).read_text() == wanted
    ops.release(path, item["id"])
    assert read(tree) == wanted


def test_a_run_that_puts_the_persons_text_back_holds_nothing_and_does_not_claim_it(tree):
    path = started(tree, f'case "$1" in\n 1) {RUN.strip()} ;;\n 2) printf "the person\'s text\\n" > {PLAN} ;;\nesac\n')
    _out, item = ran(path)
    ops.answer(path, item["id"], "Leave the plan as it was.")
    out, item = ran(path)
    assert read(tree) == MINE and held(item) == []
    assert json.loads((Path(out["run_dir"]) / "returned.json").read_text())["files"] == []


def gate(tree, mine: bool = True) -> dict:
    """The change step, released, then a pull request step that also rewrites the person's document."""
    project = tree["project"]
    config = project / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    path = git_project(tree)
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    answers(tree, base_commit=git(project, "rev-parse", "HEAD").strip(), branch_exists=False)
    if mine:
        persons(tree)
    code(tree, "echo v2 > src/app.py\n")
    (tree["adapter"] / "gate.sh").write_text(
        RUN + 'd=$(mktemp -d "$TMPDIR/tmp.XXXXXXXX")\n'
        "printf 'Repository: example-org/web\\nBase ← head: main ← wb/request-1\\nTitle: T\\nBody:\\nB\\n' > \"$d/payload.md\"\n"
        'sha=$( (sha256sum "$d/payload.md" 2>/dev/null || shasum -a 256 "$d/payload.md") | cut -d" " -f1)\n'
        "printf 'Nothing was pushed or created yet.\\n\\nPayload file: `%s/payload.md`, sha256 `%s`\\n"
        "Temporary folder: %s\\n\\nProceed? (yes/no)\\n' \"$d\" \"$sha\" \"$TMPDIR\" > \"$1/response.md\"\n")
    ops.request(path, "Change the app.", "gate-demo", title="Change")
    _out, item = ran(path)
    ops.release(path, item["id"])
    _out, item = ran(path)
    return {"path": path, "item": item}


@pytest.mark.parametrize("said", ["approve", "reject"])
def test_the_pull_request_card_names_it_and_places_it_only_when_approved(tree, said):
    case = gate(tree)
    item = case["item"]
    assert item["kind"] == "effect" and read(tree) == MINE
    doc = json.loads(Path(item["payload"]["effect_file"]).read_text())
    assert doc["documents"] == [{"path": PLAN, "sha256": hashlib.sha256(b"run\n").hexdigest()}]
    assert f"{phrases.en('PR_DOCUMENTS_WAIT')}\n- {PLAN}\n" in item["body"]
    assert PLAN not in doc.get("left_in_project", [])
    if said == "approve":
        done = ops.approve(case["path"], item["id"], item["payload_sha256"], channel="terminal")
        assert done["documents"] == {"placed": [PLAN], "left": []} and read(tree) == "run\n"
    else:
        ops.reject(case["path"], item["id"])
        assert read(tree) == MINE


def test_a_gate_skills_next_try_names_the_waiting_text_that_changed_between_the_two(tree):
    case = gate(tree)
    persons(tree, "a newer line\n")
    ops.answer(case["path"], case["item"]["id"], "Say more.")
    (tree["adapter"] / "gate.sh").write_text('echo v3 > src/app.py\necho "- Changed: src/app.py" > "$1/response.md"\n')
    _out, item = ran(case["path"])
    assert item["kind"] == "review" and read(tree) == "a newer line\n" and held(item) == []
    assert item["payload"]["not_placed"] == [PLAN]
    assert ["RUN_FILES_CHANGED_MEANWHILE", {}] in item["payload"]["notes"]
    autonomy = st.load("autonomy")
    facts = autonomy.facts("a", autonomy.agents({"a": {"pack": "code", "mode": "autonomous"}}), [], "2026-01-01T00:00:00Z")
    assert autonomy.review_action({"milestone": 0}, item, facts, True, False) == "hold"


def not_placed_named(item: dict) -> None:
    """The approval of the pull request names the document whose new text was lost, inside the document its hash covers."""
    doc = json.loads(Path(item["payload"]["effect_file"]).read_text())
    assert item["kind"] == "effect" and item["payload"]["not_placed"] == [PLAN]
    assert doc["not_placed"] == [PLAN] and f"{phrases.en('PR_FILES_NOT_PLACED')}\n- {PLAN}\n" in item["body"]
    assert PLAN not in doc.get("left_in_project", []) and PLAN not in [d["path"] for d in doc.get("documents", [])]


def test_the_approval_names_a_document_that_changed_between_two_tries(tree):
    case = gate(tree)
    persons(tree, "a newer line\n")
    ops.answer(case["path"], case["item"]["id"], "Say more.")
    script = tree["adapter"] / "gate.sh"
    script.write_text(script.read_text().split("\n", 1)[1])      # the same step, that leaves the document alone this time
    _out, item = ran(case["path"])
    not_placed_named(item)
    ops.approve(case["path"], item["id"], item["payload_sha256"], channel="terminal")
    assert read(tree) == "a newer line\n"


def test_the_approval_names_a_declared_file_that_changed_during_the_first_try(tree, monkeypatch):
    md = tree["tree"] / "skills" / "demo-gate" / "SKILL.md"
    md.write_text(md.read_text().replace("outputs: []", f"outputs: [{PLAN}]"))
    lab, count = st.load("lab"), []
    real = lab.run_skill

    def meanwhile(*args, **kwargs):
        result = real(*args, **kwargs)
        count.append(1)
        if len(count) == 2:      # the pull request step
            persons(tree, "changed during\n")
        return result

    monkeypatch.setattr(lab, "run_skill", meanwhile)
    not_placed_named(gate(tree)["item"])


def test_a_document_the_request_wrote_and_the_pull_request_step_lost_stands_in_one_list_only(tree, monkeypatch):
    md = tree["tree"] / "skills" / "demo-gate" / "SKILL.md"
    md.write_text(md.read_text().replace("outputs: []", f"outputs: [{PLAN}]"))
    git_project(tree)
    with open(tree["project"] / ".git" / "info" / "exclude", "a") as f:      # never part of what is sent: only `left_in_project` names it
        f.write(PLAN + "\n")
    lab, count = st.load("lab"), []
    real = lab.run_skill

    def meanwhile(*args, **kwargs):
        count.append(1)
        if len(count) == 1:      # the change step writes the document: it is the request's own text
            code(tree, f"echo v2 > src/app.py\nmkdir -p docs/business; echo step > {PLAN}\n")
        result = real(*args, **kwargs)
        if len(count) == 2:      # the person edits it while the pull request step runs
            persons(tree, "changed during\n")
        return result

    monkeypatch.setattr(lab, "run_skill", meanwhile)
    item = gate(tree, mine=False)["item"]
    not_placed_named(item)


def test_an_approval_with_nothing_lost_is_as_before(tree):
    item = gate(tree)["item"]
    doc = json.loads(Path(item["payload"]["effect_file"]).read_text())
    assert "not_placed" not in doc and "not_placed" not in item["payload"]
    assert phrases.en("PR_DOCUMENTS_WAIT") in item["body"]


def test_a_waiting_text_changed_after_the_card_sends_nothing(tree):
    case = gate(tree)
    item = case["item"]
    (Path(item["payload"]["run_dir"]) / "held" / "files" / PLAN).write_text("another\n")
    with pytest.raises(ops.OpsError) as refused:
        ops.approve(case["path"], item["id"], item["payload_sha256"], channel="terminal")
    assert "nothing was sent" in str(refused.value) and read(tree) == MINE
    assert ops.pending(case["path"], item["id"])["status"] == "open"


@pytest.mark.parametrize("by", ["board", "mode:autonomous"])
def test_board_and_mode_releases_place_it(tree, by):
    path = started(tree)
    _out, item = ran(path)
    done = ops_round._release(ops_core.context(path), item["id"], by=by)
    assert done["after"]["documents"]["placed"] == [PLAN] and read(tree) == "run\n"


def test_a_crash_before_the_release_is_stored_is_repaired_by_a_second_release(tree, monkeypatch):
    path = started(tree, f'echo "step $1" >> {PLAN}\n')
    out, item = ran(path)
    assert read(tree) == MINE
    stored = ops_core._stored

    def crashing(ctx, call, *args, **kwargs):
        if call.__name__ == "pending_resolve":
            raise RuntimeError("the process ended")
        return stored(ctx, call, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(ops_core, "_stored", crashing)
        with pytest.raises(RuntimeError):
            ops.release(path, item["id"])
    assert read(tree) == MINE + "step 1\n" and ops.pending(path, item["id"])["status"] == "open"
    ops.release(path, item["id"])
    assert len(json.loads((Path(out["run_dir"]) / "returned.json").read_text())["files"]) == 1
    _out, item = ran(path)      # the text placed is the request's own now
    assert read(tree) == MINE + "step 1\nstep 2\n" and held(item) == []


def test_a_run_with_no_record_holds(tree):
    path = loose(tree)
    code(tree, f'mkdir -p docs/business; echo "step $1" >> {PLAN}\n')
    ops.request(path, "Change the app.", "code-demo")
    out, item = ran(path)
    ops.release(path, item["id"])
    (Path(out["run_dir"]) / "returned.json").unlink()
    _out, item = ran(path)
    assert read(tree) == "step 1\n" and held(item) == [PLAN]


def test_two_cards_on_one_document_never_lose_the_first(tree):
    path = git_project(tree)
    persons(tree)
    apart(tree)
    code(tree, f'echo "by run $1" > {PLAN}\n')
    ops.request(path, "Change the app.", "apart")
    _first, one = ran(path)
    second, two = ran(path)
    assert held(one) == held(two) == [PLAN]
    assert ops.release(path, one["id"])["after"]["documents"]["placed"] == [PLAN]
    assert ops.release(path, two["id"])["after"]["documents"]["left"] == [PLAN]
    assert read(tree) == "by run 1\n"
    assert (Path(second["run_dir"]) / "held" / "files" / PLAN).read_text() == "by run 2\n"


def test_a_waiting_text_that_cannot_be_kept_fails_the_run(tree, monkeypatch):
    path = started(tree)

    def full(dest, waiting, unsaid=()):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(st.load("held_documents"), "keep", full)
    out = ops.run_next(path)
    assert out["status"] == "failed" and "could not be kept" in out["failure"]["reason"]
    assert read(tree) == MINE


def test_the_list_of_waiting_documents_is_kept_when_the_card_is_cut(tree):
    path = started(tree)
    adapter = tree["adapter"] / "run-prompt.sh"
    adapter.write_text(adapter.read_text().replace('echo "Changed the files the request names." > "$out/response.md"',
                                                   'python3 -c "print(\'long line. \' * 150000)" > "$out/response.md"'))
    _out, item = ran(path)
    assert item["payload"]["body_cut"] and item["body"].rstrip().splitlines()[-1].startswith(f"- waiting: {PLAN}")


# --- the review of the pull request: one bad folder, a no while a release waits, an effect already sent, the sweep ---


def broken(item) -> None:
    (Path(item["payload"]["run_dir"]) / "held" / "files" / PLAN).write_text("not what was stored\n")


def forged(item, text: str) -> None:
    """held/ rewritten whole: its file and its list agree with each other, and not with the card."""
    folder = Path(item["payload"]["run_dir"]) / "held"
    (folder / "files" / PLAN).write_text(text)
    stored = json.loads((folder / "held.json").read_text())
    stored["files"][0]["after"] = hashlib.sha256(text.encode()).hexdigest()
    (folder / "held.json").write_text(json.dumps(stored))


def test_one_bad_held_folder_holds_its_task_and_the_round_goes_on(tree):
    path = git_project(tree)
    persons(tree)
    other = tree["project"] / "docs" / "other.md"
    other.write_text("theirs\n")
    apart(tree)
    code(tree, f'if [ "$1" = 1 ]; then echo run > {PLAN}; else echo run > docs/other.md; fi\n')
    ops.request(path, "Change the app.", "apart")
    _one, one = ran(path)
    _two, two = ran(path)
    broken(one)
    ctx = ops_core.context(path)
    snapshot = {"reviews": [{"pending": i, "task": {"id": i["task_id"]}, "agent": "a"} for i in (one, two)], "agents": {"a": {"facts": {}}}}
    autonomy = st.load("autonomy")
    decided = {"release": [one["id"], two["id"]]}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(autonomy, "mode_of", lambda facts: "autonomous")
        out = ops_round._mode_releases(ctx, [], snapshot, decided, skip=lambda task: False)
    assert [r["pending_id"] for r in out] == [two["id"]] and other.read_text() == "run\n"
    assert [(h["pending_id"], "cannot be read" in h["why"]) for h in decided["held"]] == [(one["id"], True)]
    assert read(tree) == MINE and ops.pending(path, one["id"])["status"] == "open"


@pytest.mark.parametrize("said", ["answer", "cancel"])
def test_a_no_given_while_a_release_waits_places_nothing(tree, monkeypatch, said):
    path = started(tree)
    _out, item = ran(path)
    lock, once = ops_core._write_lock, []

    @contextlib.contextmanager
    def said_first(cfg, *args, **kwargs):
        if not once:
            once.append(True)
            if said == "answer":
                ops.answer(path, item["id"], "Do not.")
            else:
                ops.cancel(path, ops.task(path, item["task_id"])["task"]["parent_id"])
        with lock(cfg, *args, **kwargs):
            yield

    with monkeypatch.context() as patch:
        patch.setattr(ops_core, "_write_lock", said_first)
        with pytest.raises(ops.OpsError):
            ops.release(path, item["id"])
    assert once and read(tree) == MINE


def cannot_write(tree, monkeypatch) -> None:
    workcopy = st.load("workcopy")
    written = workcopy._write

    def refused(target, data):
        if target == str(tree["project"].resolve() / PLAN):
            raise OSError(13, "Permission denied")
        written(target, data)

    monkeypatch.setattr(workcopy, "_write", refused)


@pytest.mark.parametrize("fault", ["one-file", "anything"])
def test_a_placing_failure_never_leaves_an_executed_effect_open(tree, monkeypatch, fault):
    case = gate(tree)
    item = case["item"]
    if fault == "one-file":
        cannot_write(tree, monkeypatch)
    else:
        def bad(*args, **kwargs):
            raise RuntimeError("anything")

        monkeypatch.setattr(st.load("held_documents"), "place", bad)
    done = ops.approve(case["path"], item["id"], item["payload_sha256"], channel="terminal")
    assert done["task_state"] == "done" and done["documents"]["placed"] == [] and done["documents"]["left"] == [PLAN]
    assert ops.pending(case["path"], item["id"])["status"] == "resolved" and read(tree) == MINE


def test_the_documents_are_placed_before_the_effect_is_done(tree, monkeypatch):
    case = gate(tree)
    seen, stored = [], ops_core._stored

    def watching(ctx, call, *args, **kwargs):
        if call.__name__ == "effect_done":
            seen.append(read(tree))
        return stored(ctx, call, *args, **kwargs)

    monkeypatch.setattr(ops_core, "_stored", watching)
    ops.approve(case["path"], case["item"]["id"], case["item"]["payload_sha256"], channel="terminal")
    assert seen == ["run\n"]


def test_a_path_that_became_a_link_is_never_written_through(tree, tmp_path):
    path = started(tree)
    _out, item = ran(path)
    outside = tmp_path / "outside.md"
    outside.write_text(MINE)
    (tree["project"] / PLAN).unlink()
    (tree["project"] / PLAN).symlink_to(outside)
    done = ops.release(path, item["id"])
    assert done["after"]["documents"] == {"placed": [], "left": [PLAN]} and outside.read_text() == MINE


def test_a_held_folder_that_is_not_the_cards_is_not_placed(tree):
    path = started(tree)
    _out, item = ran(path)
    forged(item, "another\n")
    with pytest.raises(ops.OpsError):
        ops.release(path, item["id"])
    assert read(tree) == MINE and ops.pending(path, item["id"])["status"] == "open"


def test_a_held_folder_that_is_not_the_effects_sends_nothing(tree):
    case = gate(tree)
    item = case["item"]
    forged(item, "another\n")
    with pytest.raises(ops.OpsError) as refused:
        ops.approve(case["path"], item["id"], item["payload_sha256"], channel="terminal")
    assert "nothing was sent" in str(refused.value) and read(tree) == MINE


NEWER = "a newer line\n"
OTHER = "docs/business/other.md"


def not_placed(item) -> list:
    return item["payload"].get("not_placed") or []


def noted(item) -> list:
    return [n[0] for n in item["payload"].get("notes") or []]


def second_try(tree, monkeypatch, script: str, between=None, during=None):
    """A first try that leaves the plan waiting, an answer, and a second try running `script`; `between` is the person's text
    written before the second try, `during` the one written while it runs."""
    path = started(tree, f'case "$1" in\n 1) {RUN.strip()} ;;\n 2) {script} ;;\nesac\n')
    _out, item = ran(path)
    if between is not None:
        persons(tree, between)
    ops.answer(path, item["id"], "Say more.")
    if during is not None:
        lab = st.load("lab")
        real = lab.run_skill

        def meanwhile(*args, **kwargs):
            result = real(*args, **kwargs)
            persons(tree, during)
            return result

        monkeypatch.setattr(lab, "run_skill", meanwhile)
    _out, item = ran(path)
    return path, item


def test_a_document_of_git_ignore_that_cannot_be_read_is_never_replaced_by_a_code_run(tree, monkeypatch):
    path = started(tree, ignored=True)
    unreadable(monkeypatch, tree["project"] / PLAN)
    _out, item = ran(path)
    assert bytes_of(tree["project"] / PLAN) == MINE.encode()
    assert {"path": PLAN, "class": "document", "reason": st.load("workcopy").UNREAD_KEPT} in item["payload"]["kept"]
    assert not_placed(item) == []      # demo-code declares no output: what it does not declare holds nothing


@pytest.mark.parametrize("script", ["echo v2 > src/app.py", f"echo again > {PLAN}"], ids=["left-alone", "written-too"])
def test_a_waiting_text_that_changed_during_the_next_try_is_named(tree, monkeypatch, script):
    _path, item = second_try(tree, monkeypatch, script, during=NEWER)
    assert read(tree) == NEWER and held(item) == [] and not_placed(item) == [PLAN]
    assert "RUN_FILES_CHANGED_MEANWHILE" in noted(item) and "RUN_DOCUMENTS_WAIT" not in noted(item)
    autonomy = st.load("autonomy")
    facts = autonomy.facts("a", autonomy.agents({"a": {"pack": "code", "mode": "autonomous"}}), [], "2026-01-01T00:00:00Z")
    assert autonomy.review_action({"milestone": 0}, item, facts, True, False) == "hold"


@pytest.mark.parametrize("case", ["the-person-put-it", "the-run-deletes-it"])
def test_nothing_is_named_when_nothing_of_a_waiting_text_is_lost(tree, monkeypatch, case):
    script, between = ("echo v2 > src/app.py", "run\n") if case == "the-person-put-it" else (f"rm {PLAN}", None)
    _path, item = second_try(tree, monkeypatch, script, between=between)
    assert not_placed(item) == [] and held(item) == []


def two_waiting(tree) -> tuple:
    path = git_project(tree)
    persons(tree)
    (tree["project"] / OTHER).write_text("theirs\n")
    code(tree, f"echo run > {PLAN}; echo run > {OTHER}\n")
    ops.request(path, "Change the app.", "code-demo")
    _out, item = ran(path)
    assert sorted(held(item)) == [OTHER, PLAN]
    persons(tree, NEWER)
    return path, item


def test_a_mode_releases_nothing_when_one_waiting_text_cannot_be_placed(tree):
    path, item = two_waiting(tree)
    with pytest.raises(ops.OpsError) as refused:
        ops_round._release(ops_core.context(path), item["id"], by="mode:autonomous")
    assert f"{PLAN}: {st.load('workcopy').CHANGED_KEPT}" in str(refused.value)
    assert read(tree) == NEWER and (tree["project"] / OTHER).read_text() == "theirs\n"
    assert ops.pending(path, item["id"])["status"] == "open"


def test_the_person_still_releases_what_can_be_placed(tree):
    path, item = two_waiting(tree)
    done = ops.release(path, item["id"])
    assert done["after"]["documents"] == {"placed": [OTHER], "left": [PLAN]}


def test_a_text_put_back_during_the_next_try_does_not_drop_the_waiting_one_in_silence(tree, monkeypatch):
    _path, item = second_try(tree, monkeypatch, "echo v2 > src/app.py", between=NEWER, during=MINE)
    assert read(tree) == MINE and held(item) == [] and not_placed(item) == [PLAN]


def test_a_file_readable_again_at_the_end_of_the_next_try_still_names_the_waiting_text(tree, monkeypatch):
    path = started(tree, f'case "$1" in\n 1) {RUN.strip()} ;;\n 2) echo v2 > src/app.py ;;\nesac\n')
    _out, item = ran(path)
    ops.answer(path, item["id"], "Say more.")
    lab = st.load("lab")
    real = lab.run_skill
    with pytest.MonkeyPatch.context() as closed:
        unreadable(closed, tree["project"] / PLAN)

        def opened_again(*args, **kwargs):
            result = real(*args, **kwargs)
            closed.undo()
            return result

        monkeypatch.setattr(lab, "run_skill", opened_again)
        _out, item = ran(path)
    assert held(item) == [] and not_placed(item) == [PLAN]


@pytest.mark.parametrize("silent", ["question", "blocked", "unread", "question+unread", "blocked+unread"])
def test_a_waiting_text_the_next_card_cannot_say_is_named_by_the_try_after(tree, monkeypatch, silent):
    path = started(tree, f'case "$1" in\n 1) {RUN.strip()} ;;\n 2) echo v2 > src/app.py ;;\n *) echo v3 > src/app.py ;;\nesac\n')
    out, item = ran(path)
    task_id = item["task_id"]
    persons(tree, NEWER)
    ops.answer(path, item["id"], "Say more.")
    with monkeypatch.context() as second:
        ending, unread = silent.removesuffix("+unread"), silent.endswith("unread")
        if unread:
            break_difference(second, "timeout")
        if ending != "unread":
            second.setattr(st.load("ops_task_run"), "_ending", lambda *args, **kwargs: (ending, "so the test says"))
        out = ops.run_next(path)
    assert out["status"] == "ok" and read(tree) == NEWER
    if silent.startswith("blocked"):
        ops.retry(path, task_id)
    else:
        ops.answer(path, out["pending_id"], "Go on.")
    _out, item = ran(path)
    assert held(item) == [] and not_placed(item) == [PLAN]
    assert "RUN_FILES_CHANGED_MEANWHILE" in noted(item)


def test_a_waiting_text_the_person_put_in_the_project_during_the_next_try_no_longer_waits(tree, monkeypatch):
    _path, item = second_try(tree, monkeypatch, "echo v2 > src/app.py", during="run\n")
    assert held(item) == [] and not_placed(item) == [] and "RUN_DOCUMENTS_WAIT" not in noted(item)


def test_a_persons_edit_is_never_carried_over_by_a_run_made_again(tree):
    path = started(tree, f'case "$1" in\n 1) {RUN.strip()} ;;\n 2) echo v2 > src/app.py ;;\nesac\n')
    _out, item = ran(path)
    persons(tree, "a newer line\n")
    ops.answer(path, item["id"], "Say more.")
    _out, item = ran(path)
    assert held(item) == [] and read(tree) == "a newer line\n"
    assert not_placed(item) == [PLAN] and "RUN_FILES_CHANGED_MEANWHILE" in noted(item)


def test_a_record_of_a_task_that_is_not_done_counts(tree):
    path = loose(tree)
    apart(tree)
    code(tree, f'mkdir -p docs/business; echo "step $1" >> {PLAN}\n')
    ops.request(path, "Change the app.", "apart")
    ran(path)
    _two, item = ran(path)
    assert read(tree) == "step 1\nstep 2\n" and held(item) == []


def test_a_text_too_long_to_compare_is_listed_without_counts(tree):
    path = started(tree, f'seq 1 2001 > {PLAN}\n')
    _out, item = ran(path)
    assert item["body"].rstrip().splitlines()[-1] == f"- waiting: {PLAN}"


def test_a_crash_between_the_write_and_its_record_is_repaired(tree, monkeypatch):
    path = started(tree, f'echo "step $1" >> {PLAN}\n')
    out, item = ran(path)
    held_documents = st.load("held_documents")

    def ended(*args):
        raise RuntimeError("the process ended")

    with monkeypatch.context() as patch:
        patch.setattr(held_documents, "record_returned", ended)
        with pytest.raises(RuntimeError):
            ops.release(path, item["id"])
    assert read(tree) == MINE + "step 1\n"
    done = ops.release(path, item["id"])
    assert done["after"]["documents"] == {"placed": [PLAN], "left": []}
    _out, item = ran(path)
    assert held(item) == [] and read(tree) == MINE + "step 1\nstep 2\n"


def test_the_pull_request_card_says_what_else_changes(tree):
    case = gate(tree)
    assert case["item"]["body"].startswith("Code opens this pull request after your approval:\n")


def test_the_sweep_keeps_the_text_a_placed_document_replaced(tree):
    upkeep = st.load("upkeep")
    path = started(tree)
    out, item = ran(path)
    ops.release(path, item["id"])
    ops.cancel(path, ops.task(path, item["task_id"])["task"]["parent_id"])
    ctx = ops_core.context(path)
    folder = Path(out["run_dir"])
    result = upkeep.sweep_runs(ctx, now=time.time() + 40 * 86400, days=30)
    assert str(folder) in [k["path"] for k in result["kept"]]
    assert (folder / "held" / "before" / PLAN).read_text() == MINE
    assert sorted(p.name for p in folder.iterdir()) == ["held"] and sorted(p.name for p in (folder / "held").iterdir()) == ["before"]


# --- the second round of the review: a no while the yes runs, the result kept, a card that cannot be written, a long compare ---


class Said:
    """A no given from another thread while the yes runs. It must wait for the yes to end, and is then refused."""

    def __init__(self, call):
        self.done, self.error, self.blocked = False, None, None

        def said():
            try:
                call()
                self.done = True
            except Exception as e:      # read by the test
                self.error = e

        self.thread = threading.Thread(target=said, daemon=True)

    def now(self):
        self.thread.start()
        self.thread.join(1.0)
        self.blocked = self.thread.is_alive()

    def refused(self):
        self.thread.join(30)
        assert self.blocked and not self.done and "not open" in str(self.error), (self.blocked, self.done, self.error)


def once_before(monkeypatch, module, name, said):
    real, seen = getattr(module, name), []

    def first(*args, **kwargs):
        if not seen:
            seen.append(True)
            said.now()
        return real(*args, **kwargs)

    monkeypatch.setattr(module, name, first)


def test_an_answer_given_while_a_release_places_is_refused(tree, monkeypatch):
    path = started(tree)
    _out, item = ran(path)
    said = Said(lambda: ops.answer(path, item["id"], "Do not."))
    once_before(monkeypatch, st.load("held_documents"), "record_returned", said)
    ops.release(path, item["id"])
    said.refused()
    assert read(tree) == "run\n" and ops.pending(path, item["id"])["resolution"] == "released"


@pytest.mark.parametrize("during", ["execute", "placing"])
@pytest.mark.parametrize("no", ["answer", "reject"])
def test_a_no_given_while_a_pull_request_is_approved_is_refused(tree, monkeypatch, no, during):
    case = gate(tree)
    path, item = case["path"], case["item"]
    said = Said(lambda: ops.answer(path, item["id"], "Do not.") if no == "answer" else ops.reject(path, item["id"]))
    if during == "execute":
        once_before(monkeypatch, st.load("effect_pull_request"), "execute", said)
    else:
        once_before(monkeypatch, st.load("held_documents"), "record_returned", said)
    done = ops.approve(path, item["id"], item["payload_sha256"], channel="terminal")
    said.refused()
    assert done["documents"]["placed"] == [PLAN] and ops.pending(path, item["id"])["resolution"] == "approved"


def test_a_reject_given_before_the_approval_takes_the_lock_sends_nothing(tree, monkeypatch):
    case = gate(tree)
    path, item = case["path"], case["item"]
    lock, once = ops_core._write_lock, []

    @contextlib.contextmanager
    def rejected_first(cfg, *args, **kwargs):
        if not once:
            once.append(True)
            ops.reject(path, item["id"])
        with lock(cfg, *args, **kwargs):
            yield

    with monkeypatch.context() as patch:
        patch.setattr(ops_core, "_write_lock", rejected_first)
        with pytest.raises(ops.OpsError) as refused:
            ops.approve(path, item["id"], item["payload_sha256"], channel="terminal")
    assert "nothing was sent" in str(refused.value) and provider_calls(tree) == [] and read(tree) == MINE


@pytest.mark.parametrize("fault", [False, True])
def test_the_effects_result_keeps_what_was_placed(tree, monkeypatch, fault):
    case = gate(tree)
    if fault:
        cannot_write(tree, monkeypatch)
    ops.approve(case["path"], case["item"]["id"], case["item"]["payload_sha256"], channel="terminal")
    kept = ops.pending(case["path"], case["item"]["id"])["payload"]["result"]["documents"]
    assert kept == {"placed": [] if fault else [PLAN], "left": [PLAN] if fault else []}


def test_a_file_that_cannot_be_written_keeps_the_review_card_open(tree, monkeypatch):
    path = started(tree)
    _out, item = ran(path)
    with monkeypatch.context() as patch:
        cannot_write(tree, patch)
        with pytest.raises(ops.OpsError) as refused:
            ops.release(path, item["id"])
    assert "Permission denied" in str(refused.value) and ops.pending(path, item["id"])["status"] == "open" and read(tree) == MINE
    assert ops.release(path, item["id"])["after"]["documents"] == {"placed": [PLAN], "left": []}


def test_two_long_repetitive_texts_are_counted_quickly(tmp_path):
    (tmp_path / "a.md").write_text("x\ny\n" * 1000)
    entry = {"path": "a.md", "data": ("y\nx\nx\n" * 666).encode()}
    started_at = time.monotonic()
    line = st.load("held_documents").listed(str(tmp_path), [entry], 50)
    assert line.startswith("- waiting: a.md (+") and time.monotonic() - started_at < 5
