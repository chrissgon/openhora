"""Tests for skills/ops-pull-request/scripts/pr-context.sh. Offline; every name and number below is fictional.

Run: uv run --with pytest pytest skills/ops-pull-request/scripts/tests
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@localhost",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


def repo_with_change(tmp_path: Path, text: str) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
    git(repo, "add", "app.py")
    git(repo, "commit", "-q", "-m", "base")
    (repo / "app.py").write_text("x = 1\n" + text, encoding="utf-8")
    return repo


# ---------- ops-pull-request/pr-context.sh (M22) ----------

PR_CONTEXT = ROOT / "skills/ops-pull-request/scripts/pr-context.sh"
BASH = __import__("shutil").which("bash")


def only_tools(tmp_path: Path, *names: str) -> dict:
    """An environment whose PATH holds only the named tools, so no host CLI or network tool is reachable."""
    import os
    import shutil
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    for n in names:
        (bin_dir / n).symlink_to(shutil.which(n))
    return {**os.environ, "PATH": str(bin_dir)}


def test_pr_context_refuses_option_like_base(tmp_path):
    repo = repo_with_change(tmp_path, "y = 2\n")
    env = only_tools(tmp_path, "git", "python3", "sed", "dirname")
    for base in ("--upload-pack=touch pwned", "-x", "main..evil", "a b"):
        r = subprocess.run([BASH, str(PR_CONTEXT), "--base", base], cwd=repo, env=env,
                           capture_output=True, text=True, timeout=60)
        assert r.returncode == 2, (base, r.stderr)
        assert "is not a branch name" in r.stderr
    assert not (repo / "pwned").exists()
    git(repo, "branch", "-q", "-M", "main")
    git(repo, "switch", "-q", "-c", "feature")
    git(repo, "commit", "-q", "-am", "feature work")
    r = subprocess.run([BASH, str(PR_CONTEXT), "--base", "main"], cwd=repo, env=env,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["compared_with"] == "main" and len(out["commits"]) == 1


def run_pr_context(repo: Path, env: dict, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([BASH, str(PR_CONTEXT), *args], cwd=repo, env=env,
                          capture_output=True, text=True, timeout=60)


def test_pr_context_help_exits_0_and_prints_usage(tmp_path):
    repo = repo_with_change(tmp_path, "")
    r = run_pr_context(repo, only_tools(tmp_path, "git", "python3", "sed", "dirname"), "--help")
    assert r.returncode == 0
    assert "Usage: bash pr-context.sh" in r.stdout and r.stderr == ""


def test_pr_context_usage_errors_exit_2_with_a_message_on_stderr(tmp_path):
    repo = repo_with_change(tmp_path, "")
    env = only_tools(tmp_path, "git", "python3", "sed", "dirname")
    r = run_pr_context(repo, env, "--base")
    assert r.returncode == 2 and "--base needs a value" in r.stderr and r.stdout == ""
    r = run_pr_context(repo, env, "--head", "feature")
    assert r.returncode == 2 and "unknown option '--head'" in r.stderr and r.stdout == ""
    assert "Traceback" not in r.stderr


def test_pr_context_reports_the_origin_address(tmp_path):
    repo = repo_with_change(tmp_path, "y = 2\n")
    git(repo, "branch", "-q", "-M", "main")
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True, capture_output=True)
    git(repo, "remote", "add", "origin", str(origin))
    git(repo, "switch", "-q", "-c", "feature")
    git(repo, "commit", "-q", "-am", "feature work")
    r = run_pr_context(repo, only_tools(tmp_path, "git", "python3", "sed", "dirname"))
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["remote"] == str(origin)


def test_pr_context_finds_the_template_and_works_without_a_remote_or_host_tool(tmp_path):
    repo = repo_with_change(tmp_path, "y = 2\n")
    git(repo, "branch", "-q", "-M", "main")
    (repo / ".github").mkdir()
    (repo / ".github" / "pull_request_template.md").write_text("## Summary\n", encoding="utf-8")
    (repo / "AGENTS.md").write_text("- Merges are squash merges.\n- Unrelated line.\n", encoding="utf-8")
    git(repo, "add", ".github", "AGENTS.md")
    git(repo, "commit", "-q", "-m", "docs: template")
    git(repo, "switch", "-q", "-c", "feature")
    git(repo, "commit", "-q", "-am", "feature work")
    r = run_pr_context(repo, only_tools(tmp_path, "git", "python3", "sed", "dirname"))
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["base"] == "main" and out["compared_with"] == "main"
    assert out["template"] == {"path": ".github/pull_request_template.md", "content": "## Summary\n"}
    assert out["pushed"] is False and out["open_pull_request"] is None
    assert out["remote"] is None
    assert out["merge_rules"] == ["AGENTS.md: - Merges are squash merges."]
    assert out["docs_decision"] == []
    assert out["commits"][0]["subject"] == "feature work" and out["files"] == ["M\tapp.py"]


def test_pr_context_reports_the_docs_decision(tmp_path):
    repo = repo_with_change(tmp_path, "y = 2\n")
    git(repo, "branch", "-q", "-M", "main")
    (repo / "docs" / "workbench").mkdir(parents=True)
    (repo / "AGENTS.md").write_text(
        "- Merges are squash merges.\n- `docs/` is versioned with the code, work data included.\n", encoding="utf-8")
    (repo / "docs" / "workbench" / "state.md").write_text(
        "- docs/: code-related documents versioned, work data local\n", encoding="utf-8")
    git(repo, "add", "AGENTS.md", "docs")
    git(repo, "commit", "-q", "-m", "docs: rules")
    git(repo, "switch", "-q", "-c", "feature")
    git(repo, "commit", "-q", "-am", "feature work", "--allow-empty")
    r = run_pr_context(repo, only_tools(tmp_path, "git", "python3", "sed", "dirname"))
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["docs_decision"] == [
        "AGENTS.md: - `docs/` is versioned with the code, work data included.",
        "docs/workbench/state.md: - docs/: code-related documents versioned, work data local",
    ]
    assert out["merge_rules"] == ["AGENTS.md: - Merges are squash merges."]


# ---------- the recorded decision and what git does with docs/ (#1451) ----------


def docs_context(tmp_path: Path, files: dict, track: tuple = ()) -> dict:
    """The script's output in a repository with these files written and only `track` added to git."""
    repo = repo_with_change(tmp_path, "")
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text, encoding="utf-8")
    if track:
        git(repo, "add", *track)
    r = run_pr_context(repo, only_tools(tmp_path, "git", "python3", "sed", "dirname"))
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pytest.mark.parametrize("value", ["all", "code", "none"])
def test_pr_context_reads_the_recorded_documents_in_git_line(tmp_path, value):
    out = docs_context(tmp_path, {"AGENTS.md": f"9. Documents in git: `{value}`. With `code`, only some.\n",
                                  "docs/workbench/state.md": f"- Docs in git: {value}\n"})
    assert out["docs_decision"] == [f"AGENTS.md: 9. Documents in git: `{value}`. With `code`, only some.",
                                    f"docs/workbench/state.md: - Docs in git: {value}"]
    assert out["docs_undecided"] is False


def test_pr_context_reports_undecided_apart_from_a_decision(tmp_path):
    out = docs_context(tmp_path, {"AGENTS.md": "9. Documents in git: `undecided`. With `code`, only some.\n",
                                  "docs/workbench/state.md": "- Docs in git: <all | code | none | undecided>\n"})
    assert out["docs_decision"] == [] and out["docs_undecided"] is True


def test_pr_context_reports_what_git_tracks_under_docs(tmp_path):
    files = {"docs/workbench/state.md": "s\n", "docs/engineering/plans/a plan é.md": "p\n", "docs/loose.md": "l\n"}
    out = docs_context(tmp_path, files, track=("docs/workbench/state.md", "docs/engineering"))
    assert out["docs_git"] == {"tracked": ["docs/engineering/plans/a plan é.md", "docs/workbench/state.md"],
                               "state_file": "tracked"}
    assert out["docs_undecided"] is False


@pytest.mark.parametrize("ignore, expected", [("docs/workbench/\n", "ignored"), ("", "neither")])
def test_pr_context_reports_an_ignored_or_untracked_state_file(tmp_path, ignore, expected):
    out = docs_context(tmp_path, {".gitignore": ignore, "docs/workbench/state.md": "s\n"})
    assert out["docs_git"] == {"tracked": [], "state_file": expected}


# ---------- each commit's body (#1451) ----------


def commits_of(tmp_path: Path, *messages: tuple) -> list:
    """The commits of the script's output for a branch with one commit per message (each a tuple of -m paragraphs)."""
    repo = repo_with_change(tmp_path, "")
    git(repo, "branch", "-q", "-M", "main")
    git(repo, "switch", "-q", "-c", "feature")
    for paragraphs in messages:
        git(repo, "commit", "-q", "--allow-empty", "--cleanup=verbatim", *[a for p in paragraphs for a in ("-m", p)])
    r = run_pr_context(repo, only_tools(tmp_path, "git", "python3", "sed", "dirname"))
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["commits"]


def test_pr_context_prints_each_commit_with_its_body(tmp_path):
    commits = commits_of(tmp_path, ("feat: first", "Finance asked for it."), ("feat: no body",))
    assert [(c["subject"], c["body"]) for c in commits] == [("feat: no body", ""), ("feat: first", "Finance asked for it.")]
    assert all(len(c["hash"]) >= 7 for c in commits)


def test_pr_context_cuts_a_long_body_and_says_so(tmp_path):
    body = commits_of(tmp_path, ("feat: long", "a" * 2000 + "TAIL"))[0]["body"]
    assert body == "a" * 2000 + " [cut at 2,000 characters]"


def test_pr_context_keeps_the_odd_characters_of_a_body(tmp_path):
    odd = 'Quotes "a" and \'b\', $(touch pwned), back\\slash, é ← 名\n\n- a list\n\ttab'
    commits = commits_of(tmp_path, ("feat: odd", odd), ("feat: next", "after"))
    assert [c["body"] for c in commits] == ["after", odd]
    assert not (tmp_path / "repo" / "pwned").exists()


def test_pr_context_prints_the_bodies_of_the_30_newest_commits_only(tmp_path):
    commits = commits_of(tmp_path, *[(f"feat: {n}", f"why {n}") for n in range(31)])
    assert len(commits) == 31
    assert commits[0]["body"] == "why 30" and commits[29]["body"] == "why 1"
    assert commits[30]["body"] == "[body not printed: only the 30 newest commits carry one]"


def test_pr_context_reads_the_undecided_line_of_a_project_instruction_file(tmp_path):
    line = "9. Documents in git: `undecided`. With `code`, only `docs/product/`, `docs/design/`, `docs/engineering/`, `docs/ai/` and `docs/delivery/` are committed; `docs/workbench/`, `docs/business/`, `docs/brand/`, `docs/marketing/` and `docs/security/` are work data, listed in `.gitignore`, and never committed. With `all`, all of them are; with `none`, none. With `undecided`, the decision is not taken yet: before the first commit that would include one of those folders, ask the user which (recommended: `code`), and have `core-project-init` record the answer. Never open a pull request only to record work data."
    out = docs_context(tmp_path, {"AGENTS.md": line + "\n"})
    assert out["docs_undecided"] is True and out["docs_decision"] == []
