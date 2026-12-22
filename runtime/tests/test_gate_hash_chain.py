"""Test of the hash chain at a skill's gate (44-C4a, OPEN-C4-4; principle 11, limits L15 and L16): the payload a skill showed,
the effect document that carries its hash, and the pending decision that carries the document's hash. A wrong
`payload_file_sha256` in the effect document passed every other test of the runtime (2,423 tests of 65 files, planted by the
44-C4 spec writer); the run's start and body moved to runtime/ops_task_run.py in this package, and this file is the test that
holds the chain while code moves. Offline: the stand-in skill demo-gate and the stand-in code provider of
runtime/tests/standin_tree.py. Every name is invented.

The oracle (`chain_problems`) recomputes each hash from the bytes of a file with hashlib; it reads no hash that the code under
test computed. Its vacuity cases plant a wrong hash in the two places the chain can break (the document's payload hash; the
decision's document hash) and require the oracle to fail.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_gate_hash_chain.py
"""
from __future__ import annotations

import hashlib
import contextlib
import json
import os
import re
import signal
import subprocess
from pathlib import Path

import pytest

import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
effects = st.load("effects")
effect_pull_request = st.load("effect_pull_request")

GIT = ["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.test", "-c", "commit.gpgsign=false"]
CODE = {"provider": "github", "repo": "example-org/web", "base": "main"}
HEX64 = re.compile(r"[0-9a-f]{64}")


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    return built


def git(folder, *args) -> str:
    return subprocess.run(GIT + ["-C", str(folder), *args], check=True, capture_output=True, text=True).stdout


def provider_calls(tree) -> list:
    path = tree["tree"] / "providers" / "vcs" / "calls.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []


def gate_run(tree) -> dict:
    """One request of the stand-in flow gate-demo, run up to its gate: the person's project holds a git repository, the change
    the stand-in skill makes, and the configuration accepted. Returns the project, the run's result and the pending decision."""
    project = tree["project"]
    (project / "src").mkdir()
    (project / "src" / "app.py").write_text("v1\n")
    (project / ".gitignore").write_text(".workbench-local/\n")
    config = project / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(project, "init", "-q")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "start")
    path = str(project)
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    (tree["tree"] / "providers" / "vcs" / "answers.json").write_text(
        json.dumps({"base_commit": git(project, "rev-parse", "HEAD").strip(), "branch_exists": False}))
    (tree["adapter"] / "code.sh").write_text("echo v2 > src/app.py\n")
    ops.request(path, "Carry the providers a skill needs.", "gate-demo", title="Carry the providers")
    first = ops.run_next(path)
    ops.release(path, first["pending_id"])
    out = ops.run_next(path)
    return {"path": path, "out": out, "item": ops.pending(path, out["pending_id"])}


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def chain_problems(case: dict) -> list:
    """What breaks the chain, from the files' own bytes: the decision's hash is the sha256 of the effect document's file, the
    document's payload_file_sha256 is the sha256 of the payload the run kept (payload.md), and so is the gate's hash the decision
    carries. An empty list is a whole chain."""
    item, out = case["item"], case["out"]
    problems = []
    if item["kind"] != "effect":
        return [f"the decision is a {item['kind']!r}, not an effect"]
    effect_file = Path(item["payload"]["effect_file"])
    shown = Path(out["run_dir"]) / "payload.md"
    if item["payload_sha256"] != sha(effect_file):
        problems.append("the decision's payload_sha256 is not the sha256 of the effect document's file")
    doc = json.loads(effect_file.read_text())
    if doc.get("payload_file_sha256") != sha(shown):
        problems.append("the document's payload_file_sha256 is not the sha256 of the payload the skill showed")
    if item["payload"]["gate"]["payload_sha256"] != sha(shown):
        problems.append("the gate's payload_sha256 in the decision is not the sha256 of the payload the skill showed")
    if Path(item["payload"]["payload_file"]).read_bytes() != shown.read_bytes():
        problems.append("the payload file the decision names is not the payload the skill showed")
    return problems


def test_the_hash_of_the_payload_the_skill_showed_is_in_the_document_and_the_hash_of_the_document_is_the_decisions(tree):
    case = gate_run(tree)
    item = case["item"]
    assert case["out"]["ending"] == "gate" and item["kind"] == "effect"
    assert chain_problems(case) == []
    shown_hash = sha(Path(case["out"]["run_dir"]) / "payload.md")
    assert HEX64.fullmatch(shown_hash) and HEX64.fullmatch(item["payload_sha256"])
    assert shown_hash != item["payload_sha256"], "two files, two hashes: the document is not the payload"
    assert json.loads(Path(item["payload"]["effect_file"]).read_text())["payload_file_sha256"] == shown_hash
    assert provider_calls(tree) == []  # nothing was sent: the skill stopped at its gate


def test_an_approval_with_the_hash_of_the_payload_instead_of_the_documents_executes_nothing(tree):
    case = gate_run(tree)
    item = case["item"]
    shown_hash = sha(Path(case["out"]["run_dir"]) / "payload.md")
    for wrong in (shown_hash, shown_hash[::-1], "0" * 64):
        with pytest.raises(ops.OpsError):
            ops.approve(case["path"], item["id"], wrong, channel="terminal")
    assert provider_calls(tree) == [] and ops.pending(case["path"], item["id"])["status"] == "open"
    done = ops.approve(case["path"], item["id"], item["payload_sha256"], channel="terminal")
    assert done["task_state"] == "done" and [c["argv"][0] for c in provider_calls(tree)][-1] == "open-pr"


def test_vacuity_a_wrong_payload_hash_in_the_document_fails_the_oracle(tree, monkeypatch):
    real = effect_pull_request.document

    def planted(effect, cfg, request, payload, changeset, task, payload_file_sha256):
        return real(effect, cfg, request, payload, changeset, task, payload_file_sha256[::-1])
    monkeypatch.setattr(effect_pull_request, "document", planted)
    problems = chain_problems(gate_run(tree))
    assert problems == ["the document's payload_file_sha256 is not the sha256 of the payload the skill showed"]


def test_vacuity_a_wrong_document_hash_in_the_decision_fails_the_oracle(tree, monkeypatch):
    real = effects.write

    def planted(run_dir, doc):
        path, digest = real(run_dir, doc)
        return path, digest[::-1]
    monkeypatch.setattr(effects, "write", planted)
    problems = chain_problems(gate_run(tree))
    assert problems == ["the decision's payload_sha256 is not the sha256 of the effect document's file"]


# --- the tie at the approval: the payload file the run kept is the one the document records (APPROVE-DOC-PAYLOAD-TIE) ------------


DIFFER = "the payload file is not the one the effect document records: their hashes differ"
MISSING = "the payload file is not where the run kept it"
NOT_REGULAR = "the payload file is not a regular file"
NO_HASH = "the effect document records no hash of the payload the skill showed"
NO_FILE = "the pending decision names no payload file"


def approvals(path: str) -> list:
    ctx = ops_core.context(path)
    return ctx["store"].approvals_list(ctx["conn"])


def state_text(path: str) -> str:
    return (Path(path) / "docs" / "workbench" / "state.md").read_text()


def refused(tree, case, reason: str, channel: str = "terminal") -> str:
    """Approve with the decision's own hash and require a refusal that called no provider, added or changed no approval row,
    wrote nothing to the state file and left the decision open. Returns the message."""
    path, item = case["path"], case["item"]
    before = (provider_calls(tree), approvals(path), state_text(path))
    with pytest.raises(ops.OpsError) as caught:
        ops.approve(path, item["id"], item["payload_sha256"], channel=channel)
    message = str(caught.value)
    assert caught.value.code == 1
    assert reason in message
    assert path not in message and str(tree["tree"]) not in message
    assert (provider_calls(tree), approvals(path), state_text(path)) == before
    assert ops.pending(path, item["id"])["status"] == "open"
    return message


def plant_reversed_hash(monkeypatch) -> None:
    real = effect_pull_request.document

    def planted(effect, cfg, request, payload, changeset, task, payload_file_sha256):
        return real(effect, cfg, request, payload, changeset, task, payload_file_sha256[::-1])
    monkeypatch.setattr(effect_pull_request, "document", planted)


def plant_recorded_hash(monkeypatch, value) -> None:
    real = effect_pull_request.document

    def planted(effect, cfg, request, payload, changeset, task, payload_file_sha256):
        made = value(payload_file_sha256) if callable(value) else value
        return real(effect, cfg, request, payload, changeset, task, made)
    monkeypatch.setattr(effect_pull_request, "document", planted)


def shown_file(case) -> Path:
    return Path(case["item"]["payload"]["payload_file"])


@pytest.mark.parametrize("channel", ["terminal", "page"])
def test_an_approval_of_a_document_that_records_another_payload_hash_is_refused(tree, monkeypatch, channel):
    plant_reversed_hash(monkeypatch)
    message = refused(tree, gate_run(tree), DIFFER, channel=channel)
    assert "this approval recorded nothing and sent nothing, and the effect stays open" in message


def test_vacuity_without_the_payload_file_check_the_planted_hash_is_executed(tree, monkeypatch):
    plant_reversed_hash(monkeypatch)
    monkeypatch.setattr(effects, "check_payload_file", lambda doc, payload_file: None)
    case = gate_run(tree)
    done = ops.approve(case["path"], case["item"]["id"], case["item"]["payload_sha256"], channel="terminal")
    assert done["task_state"] == "done" and [c["argv"][0] for c in provider_calls(tree)][-1] == "open-pr"


def edit_file(file: Path) -> None:
    file.write_bytes(file.read_bytes() + b"one more line\n")


def remove_file(file: Path) -> None:
    file.unlink()


def move_file(file: Path) -> None:
    file.rename(file.with_name("payload.moved.md"))


def link_to_right_bytes(file: Path) -> None:
    other = file.with_name("payload.copy.md")
    file.rename(other)
    file.symlink_to(other)


def dangling_link(file: Path) -> None:
    file.unlink()
    file.symlink_to(file.with_name("nothing-here"))


def folder_in_place(file: Path) -> None:
    file.unlink()
    file.mkdir()


def pipe_in_place(file: Path) -> None:
    file.unlink()
    os.mkfifo(file)


@contextlib.contextmanager
def deadline(seconds: int):
    """Fail, and do not hang, when the block is still running after `seconds`: opening a named pipe blocks without O_NONBLOCK.
    pytest.fail raises outside Exception, so no `except OSError` of the code under test takes it."""
    previous = signal.signal(signal.SIGALRM, lambda *_: pytest.fail(f"still running after {seconds} s", pytrace=False))
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


@pytest.mark.parametrize("spoil, reason", [
    (edit_file, DIFFER), (remove_file, MISSING), (move_file, MISSING), (link_to_right_bytes, NOT_REGULAR),
    (dangling_link, NOT_REGULAR), (folder_in_place, NOT_REGULAR), (pipe_in_place, NOT_REGULAR),
], ids=["edited", "missing", "moved", "link", "dangling-link", "folder", "pipe"])
def test_an_approval_is_refused_when_the_payload_file_is_not_the_one_shown(tree, spoil, reason):
    case = gate_run(tree)
    spoil(shown_file(case))
    with deadline(10):
        refused(tree, case, reason)


def test_an_approval_is_refused_when_the_payload_file_cannot_be_read(tree, monkeypatch):
    case = gate_run(tree)
    target, real = str(shown_file(case)), os.open

    def denied(path, flags, *args, **kwargs):
        if os.fspath(path) == target:
            raise PermissionError(13, "Permission denied", target)
        return real(path, flags, *args, **kwargs)
    monkeypatch.setattr(effects.os, "open", denied)
    refused(tree, case, "the payload file cannot be read (PermissionError)")


@pytest.mark.parametrize("recorded", [None, "", 12, str.upper, lambda digest: digest[:63]],
                         ids=["none", "empty", "number", "upper-case", "63-characters"])
def test_an_approval_is_refused_when_the_document_records_no_usable_hash(tree, monkeypatch, recorded):
    plant_recorded_hash(monkeypatch, recorded)
    refused(tree, gate_run(tree), NO_HASH)


@pytest.mark.parametrize("payload_file", [None, "", 12, b"payload.md", ["payload.md"]],
                         ids=["missing", "empty", "number", "bytes", "list"])
def test_the_check_refuses_a_decision_that_names_no_payload_file(payload_file):
    with pytest.raises(effects.EffectError) as caught:
        effects.check_payload_file({"payload_file_sha256": "a" * 64}, payload_file)
    assert (caught.value.kind, caught.value.reason) == ("deviation", NO_FILE)


def test_the_payload_file_is_hashed_in_chunks_and_never_read_whole(tmp_path, monkeypatch):
    file = tmp_path / "payload.md"
    file.write_bytes(b"0123456789abcdef" * (3 * 65536))  # 3 MiB
    asked, real = [], os.read

    def counted(descriptor, size):
        asked.append(size)
        return real(descriptor, size)
    monkeypatch.setattr(effects.os, "read", counted)
    effects.check_payload_file({"payload_file_sha256": sha(file)}, str(file))
    assert len(asked) > 3 and max(asked) <= 1 << 20


def test_an_effect_document_edited_after_its_first_read_is_not_executed(tree, monkeypatch):
    case = gate_run(tree)
    path, item = case["path"], case["item"]
    effect_file = Path(item["payload"]["effect_file"])
    real = effect_pull_request.describe

    def edits_then_describes(doc):  # called between the two reads of the document
        effects.write(str(effect_file.parent), {**doc, "title": doc["title"] + " (edited)"})
        return real(doc)
    monkeypatch.setattr(effect_pull_request, "describe", edits_then_describes)
    with pytest.raises(ops.OpsError, match="its hash changed"):
        ops.approve(path, item["id"], item["payload_sha256"], channel="terminal")
    assert provider_calls(tree) == [] and ops.pending(path, item["id"])["status"] == "open"


@pytest.mark.parametrize("with_payload", [False, True], ids=["document-alone", "document-and-payload-that-agree"])
def test_an_edited_effect_document_is_refused_before_anything_is_recorded(tree, with_payload):
    case = gate_run(tree)
    effect_file = Path(case["item"]["payload"]["effect_file"])
    doc = json.loads(effect_file.read_text())
    if with_payload:
        edit_file(shown_file(case))
        doc["payload_file_sha256"] = sha(shown_file(case))
    else:
        doc["title"] = doc["title"] + " (edited)"
    effects.write(str(effect_file.parent), doc)
    refused(tree, case, "its hash changed")


def test_a_refused_approval_stays_open_and_the_file_put_back_is_approved(tree):
    case = gate_run(tree)
    path, item, file = case["path"], case["item"], shown_file(case)
    original = file.read_bytes()
    edit_file(file)
    refused(tree, case, DIFFER)
    file.write_bytes(original)
    done = ops.approve(path, item["id"], item["payload_sha256"], channel="terminal")
    assert done["task_state"] == "done"
    assert [r["status"] for r in approvals(path)] == ["executed"]


def test_a_retry_after_a_failed_execution_is_refused_when_the_payload_file_changed(tree):
    case = gate_run(tree)
    path, item = case["path"], case["item"]
    answers = tree["tree"] / "providers" / "vcs" / "answers.json"
    answers.write_text(json.dumps({**json.loads(answers.read_text()), "fail": {"open-pr": [1, "the code host did not answer"]}}))
    with pytest.raises(ops.OpsError, match="nothing was sent"):
        ops.approve(path, item["id"], item["payload_sha256"], channel="terminal")
    assert [r["status"] for r in approvals(path)] == ["pending-execution"]
    edit_file(shown_file(case))
    refused(tree, case, DIFFER)


def test_a_refused_approval_can_be_answered_and_the_task_runs_again(tree):
    case = gate_run(tree)
    edit_file(shown_file(case))
    refused(tree, case, DIFFER)
    out = ops.answer(case["path"], case["item"]["id"], "Show the payload again.")
    assert out["task_state"] == "ready"


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-q"]))
