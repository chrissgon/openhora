"""Offline tests of commit-files --from-commit (issue #1455): the branch starts at the commit the change was made on, and
both calls check that the base still allows it. A local bare repository, the fixtures of test_github_files.py, and the
table the runtime's rule runs through too (runtime/tests/older_base_table.py). Every name is invented.

Run: uv run --with pytest pytest providers/vcs/tests/test_github_older_base.py
"""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path

import pytest

from test_github_files import REPO, Remote, commit_args, git, ledger, needs_tools, refs, run, sha256  # noqa: F401
from test_github_files import out_files, remote  # noqa: F401  (fixtures)

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "runtime" / "tests"))
from older_base_table import ROWS, commit  # noqa: E402

FILES = ["src/app.py", "src/old.py", "src/new.py"]
BRANCH = "wb/request-1"


def mover(remote):
    """git in the second clone, whose commits are what others push to the base."""
    env = remote.provider_env()
    return lambda folder, *args: git(env, folder, *args)


def push_base(remote, *commits) -> str:
    for operations in commits:
        commit(mover(remote), remote.mover, operations)
    git(remote.env, remote.mover, "push", "-q", "origin", "HEAD:refs/heads/main")
    return remote.head()


@pytest.fixture()
def made(remote, tmp_path):
    """The base commit B of a change that changes src/app.py, removes src/old.py and creates src/new.py."""
    base = push_base(remote, [("write", "src/app.py", "v1\n"), ("write", "src/old.py", "old\n")])
    (tmp_path / "app.py").write_text("v2\n")
    (tmp_path / "new.py").write_text("ours\n")
    (tmp_path / "message.txt").write_text("Change the app\n")
    return {"base": base, "tmp": tmp_path}


def args(made, *extra, key="k1", base=None, branch=BRANCH):
    tmp = made["tmp"]
    out = ["commit-files", "--repo", REPO, "--branch", branch, "--from-branch", "main", "--message-file", str(tmp / "message.txt"),
           "--file", f"src/app.py={tmp / 'app.py'}", "--file", f"src/new.py={tmp / 'new.py'}", "--delete", "src/old.py",
           "--idempotency-key", key, *[part for path in FILES for part in ("--allow", path)]]
    return out + ["--from-commit", base or made["base"], *extra]


def answered(remote, made, *extra, **kwargs) -> dict:
    proc = run(args(made, *extra, **kwargs), remote.provider_env())
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def branch_head(remote, ref=BRANCH) -> str:
    return git(remote.env, remote.bare, "rev-parse", f"refs/heads/{ref}").strip()


@needs_tools
def test_from_commit_starts_the_branch_there(remote, made):
    tip = push_base(remote, [("write", "other.txt", "unrelated\n")])
    dry = answered(remote, made, "--dry-run")
    assert (dry["base_commit"], dry["base_tip"], dry["on_base"], dry["moved_paths"]) == (made["base"], tip, True, [])
    assert dry["branch_exists"] is False and "other.txt" not in dry["diff_stat"]
    out = answered(remote, made, "--confirmed")
    assert out["pushed"] is True and branch_head(remote) == out["commit"]
    assert branch_head(remote, f"{BRANCH}~1") == made["base"] and remote.head() == tip
    assert remote.changed(f"refs/heads/{BRANCH}") == sorted(FILES)
    for path, local in (("src/app.py", "app.py"), ("src/new.py", "new.py")):
        assert git(remote.env, remote.bare, "show", f"{out['commit']}:{path}") == (made["tmp"] / local).read_text()
    assert ledger(remote.provider_env())["k1"]["from_commit"] == made["base"]
    assert answered(remote, made, "--confirmed")["replayed"] is True


@needs_tools
@pytest.mark.parametrize("row", ROWS)
def test_each_later_commit_on_the_base_is_answered_as_the_runtime_answers_it(remote, made, row):
    commits, stops = ROWS[row]
    tip = push_base(remote, *commits)
    before = refs(remote)
    dry = answered(remote, made, "--dry-run")
    assert dry["on_base"] is True and dry["moved_paths"] == stops and dry["base_tip"] == tip
    proc = run(args(made, "--confirmed"), remote.provider_env())
    if stops:
        assert proc.returncode == 1 and all(path in proc.stderr for path in stops), proc.stderr
        assert refs(remote) == before and ledger(remote.provider_env()) == {}
    else:
        assert proc.returncode == 0, proc.stderr
        assert branch_head(remote, f"{BRANCH}~1") == made["base"]


@needs_tools
def test_the_base_moving_between_the_dry_run_and_the_commit_never_reaches_the_push(remote, made):
    assert answered(remote, made, "--dry-run")["moved_paths"] == []
    push_base(remote, [("write", "src/app.py", "the other person's version\n")])
    before = refs(remote)
    proc = run(args(made, "--confirmed"), remote.provider_env())
    assert proc.returncode == 1 and "src/app.py" in proc.stderr, proc.stderr
    assert refs(remote) == before and ledger(remote.provider_env()) == {}


@needs_tools
@pytest.mark.parametrize("how", ["never-sent", "other-branch", "rewritten"])
def test_a_commit_outside_the_base_history_is_refused(remote, made, how):
    env = remote.provider_env()
    base = "d" * 40
    if how == "other-branch":
        commit(mover(remote), remote.mover, [("write", "side.txt", "x\n")])
        git(env, remote.mover, "push", "-q", "origin", "HEAD:refs/heads/side")
        base = branch_head(remote, "side")
    if how == "rewritten":
        base = made["base"]
        git(env, remote.mover, "commit", "-q", "--amend", "-m", "written again")
        git(env, remote.mover, "push", "-q", "--force", "origin", "HEAD:refs/heads/main")
    before = refs(remote)
    dry = answered(remote, made, "--dry-run", base=base)
    assert dry["on_base"] is False and dry["base_commit"] == base
    proc = run(args(made, "--confirmed", base=base), env)
    assert proc.returncode == 1 and "history" in proc.stderr, proc.stderr
    assert refs(remote) == before and ledger(env) == {}


@needs_tools
@pytest.mark.parametrize("filters", ["true", "false"])
def test_a_server_without_filters_gives_the_same_answer(remote, made, filters):
    git(remote.env, remote.bare, "config", "uploadpack.allowFilter", filters)
    push_base(remote, [("write", "other.txt", "unrelated\n")])
    out = answered(remote, made, "--confirmed")
    assert branch_head(remote, f"{BRANCH}~1") == made["base"] and branch_head(remote) == out["commit"]
    assert remote.changed(f"refs/heads/{BRANCH}") == sorted(FILES)


@needs_tools
def test_a_submodule_added_where_the_change_has_a_file_stops_it_whatever_git_is_set_to_show(remote, made):
    env = remote.provider_env()
    with open(remote.gitconfig, "a", encoding="utf-8") as f:
        f.write("[diff]\n\tignoreSubmodules = all\n")
    (remote.mover / "src" / "new.py").mkdir()
    git(env, remote.mover, "update-index", "--add", "--cacheinfo", f"160000,{made['base']},src/new.py")
    git(env, remote.mover, "commit", "-q", "-m", "a submodule")
    git(env, remote.mover, "push", "-q", "origin", "HEAD:refs/heads/main")
    assert answered(remote, made, "--dry-run")["moved_paths"] == ["src/new.py"]


@needs_tools
def test_a_resolved_key_keeps_the_commit_it_started_from(remote, made):
    env = remote.provider_env()
    tmp = made["tmp"]
    entry = {"kind": "commit", "repo": REPO, "branch": BRANCH, "from_branch": "main", "from_commit": made["base"], "deletes": ["src/old.py"],
             "files": [{"path": "src/app.py", "sha256": sha256(tmp / "app.py")}, {"path": "src/new.py", "sha256": sha256(tmp / "new.py")}],
             "message_sha256": sha256(tmp / "message.txt"), "status": "pending", "started_at": "2026-12-26T00:00:00Z"}
    path = Path(env["VCS_GITHUB_LEDGER"])
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"version": 1, "entries": {"k1": entry}}))
    proc = run(["resolve", "--idempotency-key", "k1", "--commit", "c" * 40, "--confirmed"], env)
    assert proc.returncode == 0, proc.stderr
    assert ledger(env)["k1"]["from_commit"] == made["base"]
    assert answered(remote, made, "--confirmed")["replayed"] is True
    other = run(args(made, "--confirmed", base="e" * 40), env)
    assert other.returncode == 2 and "new key" in other.stderr


@needs_tools
def test_a_branch_that_already_exists_is_never_committed_to(remote, made):
    git(remote.env, remote.bare, "branch", BRANCH, "refs/heads/main")
    before = refs(remote)
    assert answered(remote, made, "--dry-run")["branch_exists"] is True
    proc = run(args(made, "--confirmed"), remote.provider_env())
    assert proc.returncode == 1 and "already exists" in proc.stderr, proc.stderr
    assert refs(remote) == before


@needs_tools
def test_a_key_recorded_before_from_commit_still_replays(remote, made):
    env = remote.provider_env()
    tmp = made["tmp"]
    entry = {"kind": "commit", "repo": REPO, "branch": BRANCH, "from_branch": "main", "deletes": ["src/old.py"],
             "files": [{"path": "src/app.py", "sha256": sha256(tmp / "app.py")}, {"path": "src/new.py", "sha256": sha256(tmp / "new.py")}],
             "message_sha256": sha256(tmp / "message.txt"), "status": "committed", "commit": "c" * 40, "pushed": True}
    path = Path(env["VCS_GITHUB_LEDGER"])
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"version": 1, "entries": {"old": entry}}))
    out = answered(remote, made, "--confirmed", key="old")
    assert out["replayed"] is True and out["commit"] == "c" * 40
    entry["from_commit"] = "e" * 40
    path.write_text(json.dumps({"version": 1, "entries": {"old": entry}}))
    proc = run(args(made, "--confirmed", key="old"), env)
    assert proc.returncode == 2 and "new key" in proc.stderr


@needs_tools
def test_from_commit_needs_from_branch_and_a_full_commit_id(remote, made):
    env = remote.provider_env()
    without = args(made, "--confirmed")
    index = without.index("--from-branch")
    del without[index:index + 2]
    for call in (without, args(made, "--confirmed", base="abc123")):
        proc = run(call, env)
        assert proc.returncode == 2 and "--from-commit" in proc.stderr, proc.stderr
    assert ledger(env) == {}


# --- names with spaces, signs and letters of any script (#1456) --------------------------------------------------------

NAMES = ["docs/relat\u00f3rio (1).txt", "src/D'\u00c1vila, P&D + x@y.md", "\u6587\u6863/\u65e5\u672c.txt"]
OLD = "src/old \u00e7\u00e3o.py"


@needs_tools
def test_names_with_spaces_and_accents_are_committed_and_removed_exactly(remote, tmp_path):
    base = push_base(remote, [("write", OLD, "old\n")])
    (tmp_path / "f").write_text("x\n")
    (tmp_path / "message.txt").write_text("Names\n")
    call = ["commit-files", "--repo", REPO, "--branch", BRANCH, "--from-branch", "main", "--from-commit", base,
            "--message-file", str(tmp_path / "message.txt"), "--idempotency-key", "names", "--delete", OLD, "--allow", OLD]
    for name in NAMES:
        call += ["--file", f"{name}={tmp_path / 'f'}", "--mode", f"{name}=755", "--allow", name]
    for how in ("--dry-run", "--confirmed"):
        proc = run(call + [how], remote.provider_env())
        assert proc.returncode == 0, proc.stderr
    changed = git(remote.env, remote.bare, "diff", "--name-only", "-z", base, BRANCH, "--").split("\0")
    assert sorted(filter(None, changed)) == sorted(NAMES + [OLD])


@needs_tools
def test_the_base_holding_another_spelling_of_a_file_of_the_change_stops_it(remote, tmp_path):
    name = "relat\u00f3rio.txt"
    base = push_base(remote, [("write", "x.txt", "o\n")])
    push_base(remote, [("write", unicodedata.normalize("NFD", name), "theirs\n")])
    (tmp_path / "f").write_text("x\n")
    proc = run(["commit-files", "--repo", REPO, "--branch", BRANCH, "--from-branch", "main", "--from-commit", base,
                "--message-file", str(tmp_path / "f"), "--idempotency-key", "k", "--file", f"{name}={tmp_path / 'f'}",
                "--allow", name, "--dry-run"], remote.provider_env())
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["moved_paths"] == [name]
