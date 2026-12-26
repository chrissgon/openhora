"""commit-files sends a file that a rule of the same commit ignores (issue #1479). A local bare repository, the fixtures
of test_github_files.py. Every name is invented.

Run: uv run --with pytest pytest providers/vcs/tests/test_github_ignored.py
"""
from __future__ import annotations

from test_github_files import REPO, git, needs_tools, run  # noqa: F401
from test_github_files import out_files, remote  # noqa: F401  (fixtures)


@needs_tools
def test_a_rule_and_a_file_under_it_are_both_committed(remote, tmp_path):
    (tmp_path / "rules").write_text("docs/\n")
    (tmp_path / "plan.md").write_text("plan\n")
    (tmp_path / "message.txt").write_text("Add the plan\n")
    proc = run(["commit-files", "--repo", REPO, "--branch", "wb/request-2", "--from-branch", "main",
                "--message-file", str(tmp_path / "message.txt"), "--file", f".gitignore={tmp_path / 'rules'}",
                "--file", f"docs/plan.md={tmp_path / 'plan.md'}", "--idempotency-key", "k9",
                "--allow", ".gitignore", "--allow", "docs/plan.md", "--confirmed"], remote.provider_env())
    assert proc.returncode == 0, proc.stderr
    held = git(remote.env, remote.bare, "ls-tree", "-r", "--name-only", "refs/heads/wb/request-2").split()
    assert ".gitignore" in held and "docs/plan.md" in held
