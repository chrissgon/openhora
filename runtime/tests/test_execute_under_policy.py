"""Tests of limit L15 for policy effects (WP-R.1 of the architecture-fix plan): an effect inside a standing approval is
executed only by the operations layer, ops.execute_under_policy, and only inside the approval's bounds. A handler
prepares the effect document and hands it over; the operation checks the approval (autonomy.covers, the policy file's
hash now, today's count under the write lock), makes the provider's dry run and its confirmed call, and records the
action. Offline: the stand-in tree and its stand-in code provider of runtime/tests/standin_tree.py; no network, no
push. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_execute_under_policy.py
"""
from __future__ import annotations

import contextlib
import datetime
import hashlib
import json
import os
import shutil
import signal
import subprocess
from pathlib import Path

import pytest

import standin_tree as st

autonomy = st.load("autonomy")
effects = st.load("effects")
effect_commit = st.load("effect_commit")
lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
cli = st.load("cli")

POLICY = "docs/workbench/policies/published-posts.json"
TARGET = "example-owner/example-profile@main"
BOUNDS = {"policy": "published-posts", "agent": "marketing", "effects": ["push"], "targets": [TARGET],
          "files": ["data/posts.json", "assets/posts/*"], "max_per_day": 1, "max_items_per_run": 10}
CODE = {"provider": "github", "repo": "example-owner/example-profile", "base": "main"}


def ahead(days: int) -> str:
    return (datetime.date.today() + datetime.timedelta(days=days)).isoformat()


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    (built["tree"] / "scripts").mkdir(exist_ok=True)  # the one source of the vocabulary of side effects
    shutil.copyfile(st.REPO / "scripts" / "validate.py", built["tree"] / "scripts" / "validate.py")
    project = built["project"]
    config = project / "docs" / "workbench" / "runtime.json"
    data = json.loads(config.read_text())
    data["area_agents"] = {"planning": {"pack": "planning"},
                           "marketing": {"pack": "brand", "mode": "autonomous-with-policy"}}
    data["code"] = CODE
    config.write_text(json.dumps(data))
    (project / "docs" / "workbench" / "policies").mkdir()
    write_bounds(built, BOUNDS)
    ops.accept_config(str(project), ops.project_config.load(str(project))["sha256"])
    return built


def write_bounds(tree, bounds: dict) -> None:
    (tree["project"] / POLICY).write_text(json.dumps(bounds, indent=2) + "\n")


def project_of(tree) -> str:
    return str(tree["project"])


def approve(tree, days: int = 30) -> dict:
    digest = hashlib.sha256((tree["project"] / POLICY).read_bytes()).hexdigest()
    return ops.approve_policy(project_of(tree), POLICY, "marketing", digest, ahead(days), channel="terminal")


def calls(tree) -> list:
    path = tree["tree"] / "providers" / "vcs" / "calls.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []


def recorded(local: dict, message) -> dict:
    """The three hashes a push document records, from the files' own bytes, with hashlib and not the code under test."""
    sha = lambda data: hashlib.sha256(data).hexdigest()
    files, about = {path: sha(Path(file).read_bytes()) for path, file in local.items()}, sha(Path(message).read_bytes())
    whole = json.dumps({"files": files, "message": about}, sort_keys=True, separators=(",", ":"))
    return {"files_sha256": files, "message_sha256": about, "payload_sha256": sha(whole.encode("ascii"))}


def effect_file(tree, name="effect.json", **changes) -> str:
    """An effect document as the handler writes it, with one local file for each of its `files` and the hashes of them all;
    `changes` replace keys of the finished document. A kind other than push has no key but the common ones."""
    folder = tree["project"].parent / "handed"
    folder.mkdir(exist_ok=True)
    (folder / "message.txt").write_text("Add a post\n")
    files = changes.get("files", ["data/posts.json"])
    local = {path: folder / f"local-{n}" for n, path in enumerate(files)}
    for path, file in local.items():
        file.write_text(f"the bytes of {path}\n")
    doc = {"policy": "published-posts", "kind": "push", "target": TARGET, "files": files, "items": 1,
           "idempotency_key": "published-posts-2026-W42", **recorded(local, folder / "message.txt"),
           "args": ["--repo", "example-owner/example-profile", "--branch", "main", "--message-file", str(folder / "message.txt"),
                    *[word for path, file in local.items() for word in ("--file", f"{path}={file}")]]}
    doc.update(changes)
    if doc["kind"] != "push":
        doc = {k: v for k, v in doc.items() if k in effects.EFFECT_KEYS}
    doc = {k: v for k, v in doc.items() if v is not None}
    path = folder / name
    path.write_text(json.dumps(doc))
    return str(path)


def execute(tree, **changes) -> dict:
    return ops.execute_under_policy(project_of(tree), "published-posts", effect_file(tree, **changes))


def executed_today(tree) -> int:
    return ops.standing(project_of(tree), "published-posts")["executed_today"]


def test_a_policy_effect_is_executed_by_the_operations_layer_inside_its_bounds_only(tree):
    approved = approve(tree)
    out = execute(tree)
    assert out["executed"] is True and out["policy"] == "published-posts" and out["approval_id"] == approved["id"]
    assert out["action"]["created"] is True and out["result"]["commit"] == "c" * 40
    made = calls(tree)
    assert [c["argv"][0] for c in made] == ["commit-files", "commit-files"]
    dry, real = made[0]["argv"], made[1]["argv"]
    assert "--dry-run" in dry and "--confirmed" not in dry and "--confirmed" in real and "--dry-run" not in real
    assert dry[:-1] == real[:-1] and (dry[-1], real[-1]) == ("--dry-run", "--confirmed")  # the same call, then confirmed
    assert [real[i + 1] for i, a in enumerate(real) if a == "--allow"] == BOUNDS["files"]  # exactly the bounds' globs
    assert real[real.index("--idempotency-key") + 1] == "published-posts-2026-W42"
    assert real[real.index("--repo") + 1] == "example-owner/example-profile"
    assert executed_today(tree) == 1  # the action row exists and counts against the day


@pytest.mark.parametrize("bounds, changes, words", [
    ({"effects": ["publish"]}, {}, "effects"),
    ({"targets": ["example-owner/another@main"]}, {}, "targets"),
    ({}, {"files": ["data/posts.json", "secrets/key.json"]}, "files"),
    ({"max_items_per_run": 1}, {"items": 2}, "per run"),
    ({"max_per_day": 1}, {}, "per day"),
])
def test_a_change_outside_one_of_the_five_bounds_runs_nothing_and_names_the_bound(tree, bounds, changes, words):
    write_bounds(tree, {**BOUNDS, **bounds})
    approve(tree)
    if words == "per day":
        assert execute(tree)["executed"] is True
        before = calls(tree)
        changes = {"idempotency_key": "published-posts-2026-W43"}
    else:
        before = []
    out = execute(tree, **changes)
    assert out["executed"] is False and words in out["why"], out
    assert calls(tree) == before
    assert executed_today(tree) == (1 if words == "per day" else 0)


def test_no_active_approval_covers_nothing(tree):
    out = execute(tree)
    assert out["executed"] is False and "no active standing approval" in out["why"] and calls(tree) == []


def test_an_expired_approval_covers_nothing(tree):
    approved = approve(tree)
    store = ops_core.store_module()
    later = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=31)).isoformat()
    assert store.approvals_expire(store.open_db(str(tree["db"])), later) == 1
    out = execute(tree)
    assert approved["status"] == "active" and out["executed"] is False and calls(tree) == []


def test_a_changed_policy_file_covers_nothing(tree):
    approve(tree)
    write_bounds(tree, {**BOUNDS, "max_per_day": 5})
    out = execute(tree)
    assert out["executed"] is False and "changed" in out["why"] and calls(tree) == []


def test_an_agent_outside_the_policy_mode_covers_nothing(tree):
    approve(tree)
    changed = ops.set_mode(project_of(tree), "marketing", "autonomous")
    ops.accept_config(project_of(tree), changed["config_sha256"])
    out = execute(tree)
    assert out["executed"] is False and "autonomous" in out["why"] and calls(tree) == []


@pytest.mark.parametrize("flag", ["--confirmed", "--dry-run", "--allow", "--idempotency-key"])
def test_args_holding_a_reserved_flag_are_refused_and_nothing_runs(tree, flag):
    approve(tree)
    doc = json.loads(open(effect_file(tree)).read())
    with pytest.raises(ops.OpsError) as refused:
        execute(tree, args=doc["args"] + [flag, "x"])
    assert refused.value.code == 2 and flag in str(refused.value)
    assert calls(tree) == [] and executed_today(tree) == 0


@pytest.mark.parametrize("changes", [
    {"idempotency_key": None},           # a missing key
    {"colour": "red"},                   # an extra key
    {"kind": "publish"},                 # a kind of effect (a reply) whose document this one is not
    {"kind": "schedule"},                # a word of the vocabulary with no kind of effect
    {"kind": "teleport"},                # not a word of the vocabulary
    {"policy": "another-policy"},        # not the policy the call is for
    {"items": "1"},                      # a wrong type
    {"payload_sha256": "not-a-hash"},    # a hash the store would refuse after the provider ran
])
def test_a_malformed_effect_document_is_refused_and_nothing_runs(tree, changes):
    approve(tree)
    with pytest.raises(ops.OpsError) as refused:
        execute(tree, **changes)
    assert refused.value.code == 2 and calls(tree) == [] and executed_today(tree) == 0


def test_the_dry_run_failing_confirms_nothing_and_records_nothing(tree, monkeypatch):
    approve(tree)
    real = effects._subprocess
    monkeypatch.setattr(effects, "_subprocess", lambda argv: subprocess.CompletedProcess(argv, 1, "", "the branch is protected")
                        if "--dry-run" in argv else real(argv))
    with pytest.raises(ops.OpsError) as refused:
        execute(tree)
    assert refused.value.code == 1 and "nothing was executed" in str(refused.value) and "protected" in str(refused.value)
    assert calls(tree) == [] and executed_today(tree) == 0


def test_the_confirmed_call_failing_records_nothing_and_the_error_names_the_replay(tree, monkeypatch):
    approve(tree)
    real = effects._subprocess
    monkeypatch.setattr(effects, "_subprocess", lambda argv: subprocess.CompletedProcess(argv, 1, "", "the remote refused")
                        if "--confirmed" in argv else real(argv))
    with pytest.raises(ops.OpsError) as refused:
        execute(tree)
    assert refused.value.code == 1 and "after the dry run" in str(refused.value) and "replay" in str(refused.value)
    assert [c["argv"][0] for c in calls(tree)] == ["commit-files"] and executed_today(tree) == 0


def test_the_shell_answers_with_one_json_object_and_exit_0_whether_or_not_the_approval_covers(tree, capsys):
    approve(tree)
    path = effect_file(tree)
    argv = ["execute-under-policy", "--project", project_of(tree), "--policy", "published-posts", "--effect-file", path]
    assert cli.main(argv) == 0
    first = json.loads(capsys.readouterr().out)
    assert first["executed"] is True and first["action"]["created"] is True
    write_bounds(tree, {**BOUNDS, "max_per_day": 1})  # the file as approved: the day's cap of 1 is now reached
    assert cli.main(argv) == 0
    second = json.loads(capsys.readouterr().out)
    assert second["executed"] is False and "per day" in second["why"]
    assert cli.main(argv[:-2]) != 0  # the flag is needed


# --- the generic operation (CONS-3): the kind module answers what the operation needs ------------------------------


def published_posts_document(folder, **changes) -> dict:
    """The effect document as runtime/handlers/published_posts.py writes it for a week with two posts and one image,
    with its files beside it: effect `push`, target <repo>@<branch>, the paths, the number of posts, the key of the
    week, the hash of each file and of the message, and the flags of commit-files."""
    folder.mkdir(exist_ok=True)
    (folder / "target.json").write_text("[]\n")
    (folder / "message.txt").write_text("Add the posts published in the week before 2026-W42\n")
    (folder / "image.png").write_bytes(b"png")
    doc = {"policy": "published-posts", "kind": "push", "target": TARGET,
           "files": ["data/posts.json", "assets/posts/example-one.png"], "items": 2,
           "idempotency_key": "published-posts-2026-W42",
           **recorded({"data/posts.json": folder / "target.json", "assets/posts/example-one.png": folder / "image.png"},
                      folder / "message.txt"),
           "args": ["--repo", "example-owner/example-profile", "--branch", "main", "--message-file",
                    str(folder / "message.txt"), "--file", f"data/posts.json={folder / 'target.json'}",
                    "--file", f"assets/posts/example-one.png={folder / 'image.png'}"]}
    doc.update(changes)
    (folder / "effect.json").write_text(json.dumps(doc))
    return doc


def test_the_document_of_the_published_posts_handler_runs_through_the_generic_operation_with_the_same_argv(tree):
    approve(tree)
    folder = tree["project"].parent / "handed-posts"
    doc = published_posts_document(folder)
    out = ops.execute_under_policy(project_of(tree), "published-posts", str(folder / "effect.json"))
    assert out["executed"] is True and out["action"]["created"] is True
    base = ["commit-files", *doc["args"], "--allow", "data/posts.json", "--allow", "assets/posts/*",
            "--idempotency-key", "published-posts-2026-W42"]
    made = [c["argv"] for c in calls(tree)]
    named = lambda argv: [word.split("=")[0] if argv[i - 1] == "--file" else "" if argv[i - 1] == "--message-file" else word
                          for i, word in enumerate(argv)]  # all but the local paths, which are the operation's copies
    assert [named(argv) for argv in made] == [named(base + ["--dry-run"]), named(base + ["--confirmed"])]
    assert made[0][:-1] == made[1][:-1] and not [word for word in made[0] if str(folder) in word]
    assert executed_today(tree) == 1


def test_a_kind_of_the_gate_path_cannot_run_under_a_policy_and_the_refusal_names_the_kinds_that_can(tree):
    write_bounds(tree, {**BOUNDS, "effects": ["push", "create"]})
    approve(tree)
    with pytest.raises(ops.OpsError) as refused:
        execute(tree, kind="create")
    assert refused.value.code == 2
    assert str(refused.value) == "the effect kind 'create' cannot run under a policy (it can: publish, push)"
    assert calls(tree) == [] and executed_today(tree) == 0


def test_a_word_outside_the_vocabulary_is_refused_with_the_vocabulary_named(tree):
    approve(tree)
    with pytest.raises(ops.OpsError) as refused:
        execute(tree, kind="teleport")
    assert refused.value.code == 2 and "kind of the effect file is one of publish, send, schedule" in str(refused.value)
    assert calls(tree) == []


def standin_kind(monkeypatch, word: str, **names):
    """A kind module registered under a word of the vocabulary that has no real kind, as a later package adds one: a module and a row. (The tests use
    `deploy`: `send` is a real kind since EMAIL-SEND, and a STEP kind that no standing approval can name.)"""
    import sys
    import types
    kind = types.ModuleType("standin_policy_kind")
    kind.POLICY, kind.PROVIDER_CLASS = True, "integration:vcs"
    kind.policy_platform = lambda doc: None
    kind.policy_effect = lambda doc: {key: doc[key] for key in ("kind", "target", "files", "items")}
    kind.policy_argv = lambda doc: ["commit-files", *doc["args"]]
    kind.describe = lambda doc: "a stand-in"
    for name, value in names.items():
        setattr(kind, name, value)
    monkeypatch.setitem(sys.modules, "standin_policy_kind", kind)
    monkeypatch.setitem(effects.KINDS, word, "standin_policy_kind")
    return kind


def test_the_operation_asks_the_kind_module_for_the_effect_and_the_argv_it_checks_and_runs(tree, monkeypatch):
    write_bounds(tree, {**BOUNDS, "effects": ["deploy"]})
    approve(tree)
    standin_kind(monkeypatch, "deploy",
                 policy_effect=lambda doc: {"kind": "deploy", "target": TARGET, "files": ["data/posts.json"], "items": 1},
                 policy_argv=lambda doc: ["commit-files", "--repo", "example-owner/example-profile", "--branch", "main"])
    out = execute(tree, kind="deploy", target="an-alias-the-module-resolves")  # the bounds name the resolved target
    assert out["executed"] is True
    real = calls(tree)[1]["argv"]
    assert real[:5] == ["commit-files", "--repo", "example-owner/example-profile", "--branch", "main"]
    assert real[5:] == ["--allow", "data/posts.json", "--allow", "assets/posts/*", "--idempotency-key",
                        "published-posts-2026-W42", "--confirmed"]  # the document's own args were not used
    import sqlite3
    with sqlite3.connect(str(tree["db"])) as db:  # the action records the target the module resolved, not the document's
        assert db.execute("SELECT target FROM actions").fetchall() == [(TARGET,)]


def test_a_kind_whose_module_says_it_may_not_run_under_a_policy_is_refused_before_anything_is_checked(tree, monkeypatch):
    write_bounds(tree, {**BOUNDS, "effects": ["deploy"]})
    approve(tree)
    standin_kind(monkeypatch, "deploy", POLICY=False)
    with pytest.raises(ops.OpsError) as refused:
        execute(tree, kind="deploy")
    assert refused.value.code == 2 and "the effect kind 'deploy' cannot run under a policy" in str(refused.value)
    assert calls(tree) == []


def publisher_tree(tree, platforms=("standin",)) -> None:
    """A stand-in publisher provider that records its arguments, in the tree's providers/publisher/."""
    folder = tree["tree"] / "providers" / "publisher"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "standin.py").write_text(
        "# /// script\n# requires-python = \">=3.9\"\n# dependencies = []\n# ///\n"
        f"PLATFORMS = {tuple(platforms)!r}\n"
        "import json, os, sys\n"
        "with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'calls.jsonl'), 'a') as f:\n"
        "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
        "print(json.dumps({'posted': '--confirmed' in sys.argv}))\n", encoding="utf-8")


def test_a_kind_on_a_publisher_is_resolved_with_the_platform_its_module_names(tree, monkeypatch):
    publisher_tree(tree)
    write_bounds(tree, {**BOUNDS, "effects": ["deploy"]})
    approve(tree)
    standin_kind(monkeypatch, "deploy", PROVIDER_CLASS="publisher:<platform>", policy_platform=lambda doc: "standin",
                 policy_argv=lambda doc: ["post", "--platform", "standin", *doc["args"]])
    out = execute(tree, kind="deploy")
    assert out["executed"] is True and out["result"] == {"posted": True}
    made = [json.loads(line) for line in (tree["tree"] / "providers" / "publisher" / "calls.jsonl").read_text().splitlines()]
    assert [m[0] for m in made] == ["post", "post"] and made[0][-1] == "--dry-run" and made[1][-1] == "--confirmed"
    assert calls(tree) == []  # not the code provider


def test_the_provider_path_takes_the_platform_in_the_class_and_refuses_a_class_and_a_platform_that_do_not_fit(tree):
    publisher_tree(tree)
    cfg = ops_core.context(project_of(tree))["cfg"]
    found = ops._provider_path(cfg, "publisher:<platform>", platform="standin")
    assert found == str(tree["tree"] / "providers" / "publisher" / "standin.py")
    for cls, platform in (("publisher:<platform>", "elsewhere"),   # no provider serves it
                          ("publisher:<platform>", "<x>"),         # would read back as the placeholder: any provider
                          ("publisher:<platform>", "a:b"),         # not one name
                          ("publisher:<platform>", ""),            # not a name
                          ("publisher:<platform>", 7),             # not a text
                          ("publisher:<platform>", None),          # the class names a platform and none was given
                          ("integration:vcs", "standin")):         # a platform for a class that takes none
        with pytest.raises(ops.OpsError) as refused:
            ops._provider_path(cfg, cls, platform=platform)
        assert refused.value.code == 3, (cls, platform)
    assert ops._provider_path(cfg, "integration:vcs").endswith("providers/vcs/github.py")  # the code.provider rule stays


def test_a_kind_module_whose_argv_holds_a_flag_only_the_operation_adds_runs_nothing(tree, monkeypatch):
    write_bounds(tree, {**BOUNDS, "effects": ["deploy"]})
    approve(tree)
    standin_kind(monkeypatch, "deploy", policy_argv=lambda doc: ["commit-files", "--allow", "**"])
    with pytest.raises(ops.OpsError) as refused:
        execute(tree, kind="deploy")
    assert refused.value.code == 1 and "--allow" in str(refused.value)
    assert calls(tree) == [] and executed_today(tree) == 0


# --- the tie of limit L15 for a push: every file has the bytes the document recorded (PUSH-PAYLOAD-TIE) -------------

IMAGE = "assets/posts/example-one.png"
LOCAL = {"data/posts.json": "target.json", IMAGE: "image.png", "the commit message": "message.txt"}
DIFFERS = "is not the file the document recorded (its sha256 differs)"


def handed(tree) -> Path:
    """An approved policy and the document of published_posts_document, handed over; the folder that holds them."""
    approve(tree)
    folder = tree["project"].parent / "handed-posts"
    published_posts_document(folder)
    return folder


def hand_over(tree, folder) -> dict:
    return ops.execute_under_policy(project_of(tree), "published-posts", str(folder / "effect.json"))


def stopped(tree, folder, *words) -> None:
    """The operation refuses: the reason holds the words and no local path, no provider was called, no action recorded."""
    out = hand_over(tree, folder)
    assert out["executed"] is False and all(word in out["why"] for word in (*words, "nothing was committed")), out
    assert str(folder) not in out["why"] and "wb-policy-" not in out["why"]
    assert calls(tree) == [] and executed_today(tree) == 0


def edit(file: Path) -> None:
    file.write_bytes(file.read_bytes() + b" ")


def link_to_the_same_bytes(file: Path) -> None:
    file.rename(file.with_name("moved"))
    file.symlink_to(file.with_name("moved"))


def folder_in_place(file: Path) -> None:
    file.unlink()
    file.mkdir()


def pipe_in_place(file: Path) -> None:
    file.unlink()
    os.mkfifo(file)


@contextlib.contextmanager
def deadline(seconds: int):
    """Fail, and do not hang, when the block still runs after `seconds`: opening a named pipe blocks without O_NONBLOCK."""
    previous = signal.signal(signal.SIGALRM, lambda *_: pytest.fail(f"still running after {seconds} s", pytrace=False))
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


@pytest.mark.parametrize("which", sorted(LOCAL))
def test_a_file_edited_after_the_document_was_written_is_refused_by_name_before_any_provider_call(tree, which):
    folder = handed(tree)
    edit(folder / LOCAL[which])
    stopped(tree, folder, "commit message" if which not in ("data/posts.json", IMAGE) else which, DIFFERS)


@pytest.mark.parametrize("which", ["data/posts.json", IMAGE])
def test_vacuity_without_the_judgement_the_edited_file_is_committed(tree, monkeypatch, which):
    folder = handed(tree)
    edit(folder / LOCAL[which])
    monkeypatch.delattr(effect_commit, "policy_judgement")
    assert hand_over(tree, folder)["executed"] is True
    sent = calls(tree)[-1]
    assert "--confirmed" in sent["argv"] and executed_today(tree) == 1
    assert sent["files"][which] == hashlib.sha256((folder / LOCAL[which]).read_bytes()).hexdigest()
    assert sent["files"][which] != json.loads((folder / "effect.json").read_text())["files_sha256"][which]


@pytest.mark.parametrize("spoil, words", [
    (lambda file: file.unlink(), "is missing"), (link_to_the_same_bytes, "is not a regular file"),
    (folder_in_place, "is not a regular file"), (pipe_in_place, "is not a regular file"),
], ids=["missing", "link", "folder", "pipe"])
def test_a_file_that_is_missing_or_not_a_regular_file_is_refused_and_a_pipe_does_not_hold_the_operation(tree, spoil, words):
    folder = handed(tree)
    spoil(folder / "image.png")
    with deadline(10):
        stopped(tree, folder, IMAGE, words)


def test_a_file_over_the_providers_limit_is_refused_and_the_limits_are_the_providers(tree):
    source = (st.REPO / "providers" / "vcs" / "github.py").read_text(encoding="utf-8")
    assert f"\nMAX_FILES = {effect_commit.FILES_MAX}\n" in source and "\nMAX_FILE_BYTES = 5 * 1024 * 1024\n" in source
    assert effect_commit.FILE_BYTES_MAX == 5 * 1024 * 1024
    folder = handed(tree)
    with open(folder / "image.png", "wb") as f:
        f.truncate(effect_commit.FILE_BYTES_MAX + 1)
    stopped(tree, folder, IMAGE, "over 5 MB")


def test_a_file_is_copied_in_chunks_and_never_read_whole(tree, monkeypatch):
    folder = handed(tree)
    (folder / "image.png").write_bytes(b"0123456789abcdef" * (3 * 65536))  # 3 MiB
    published = json.loads((folder / "effect.json").read_text())
    published.update(recorded({path: folder / LOCAL[path] for path in published["files"]}, folder / "message.txt"))
    (folder / "effect.json").write_text(json.dumps(published))
    asked, real = [], os.read
    monkeypatch.setattr(effect_commit.os, "read", lambda fd, size: asked.append(size) or real(fd, size))
    assert hand_over(tree, folder)["executed"] is True
    assert max(asked) <= 1 << 20 and len(asked) > 3


def test_the_provider_is_given_the_bytes_that_were_checked_when_the_files_change_during_the_operation(tree, monkeypatch):
    folder = handed(tree)
    document = json.loads((folder / "effect.json").read_text())
    real, seen = effects._subprocess, []

    def edits_then_calls(argv):  # the originals change after the check, before the dry run and before the confirmed call
        for name in LOCAL.values():
            edit(folder / name)
        message = Path(argv[argv.index("--message-file") + 1])
        seen.append((hashlib.sha256(message.read_bytes()).hexdigest(), oct(message.stat().st_mode & 0o777),
                     oct(message.parent.stat().st_mode & 0o777), message.parent))
        return real(argv)
    monkeypatch.setattr(effects, "_subprocess", edits_then_calls)
    assert hand_over(tree, folder)["executed"] is True
    assert [c["files"] for c in calls(tree)] == [document["files_sha256"]] * 2
    assert [s[:3] for s in seen] == [(document["message_sha256"], "0o600", "0o700")] * 2
    assert not seen[0][3].exists()  # the operation removed its copies


def test_the_action_records_the_one_hash_of_the_whole_content(tree):
    folder = handed(tree)
    hand_over(tree, folder)
    import sqlite3
    with sqlite3.connect(str(tree["db"])) as db:
        rows = db.execute("SELECT payload_sha256 FROM actions").fetchall()
    assert rows == [(json.loads((folder / "effect.json").read_text())["payload_sha256"],)]


def test_a_document_in_the_old_form_is_refused_and_nothing_runs(tree):
    approve(tree)
    old = {"files_sha256": None, "message_sha256": None, "payload_sha256": "ab" * 32}  # None: the key is left out
    with pytest.raises(ops.OpsError) as refused:
        execute(tree, **old)
    assert refused.value.code == 2 and "lacks the key files_sha256" in str(refused.value)
    assert calls(tree) == [] and executed_today(tree) == 0


@pytest.mark.parametrize("extra", [["--allow=**"], ["--confirm", "x"], ["--delete", "data/posts.json"], ["--file=a=/b", "x"]])
def test_args_with_any_flag_or_form_but_the_four_of_a_commit_are_refused_and_nothing_runs(tree, extra):
    approve(tree)
    doc = json.loads(open(effect_file(tree)).read())
    with pytest.raises(ops.OpsError) as refused:
        execute(tree, args=doc["args"] + extra)
    assert refused.value.code == 2 and "the arguments of a commit are" in str(refused.value)
    assert calls(tree) == [] and executed_today(tree) == 0
