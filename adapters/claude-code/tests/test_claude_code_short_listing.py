"""Tests for `--listing full|short` of the Claude Code build and installer. Offline, no model and no harness.

Every build runs in a small copy of the workbench under the test's temporary folder: no test writes into this
checkout.

Run: uv run --with pytest pytest adapters/claude-code/tests/test_claude_code_short_listing.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
ORCH = "core-orchestrator"


def skill(root: Path, name: str) -> None:
    folder = root / "skills" / name
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: >\n  An invented skill, used for {name}.\n"
                                     "metadata:\n  area: engineering\n  kind: capability\n---\n\n# Demo\n",
                                     encoding="utf-8")


@pytest.fixture
def wb(tmp_path):
    wb = tmp_path / "wb"
    for rel in ("adapters/claude-code/install.sh", "adapters/claude-code/build.py",
                "adapters/claude-code/listing_budget.py", "adapters/claude-code/plugin.json",
                "adapters/claude-code/hooks/hooks.json",
                "scripts/select_skills.py", "scripts/validate.py", "shared/references/security.md"):
        (wb / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, wb / rel)
    (wb / "adapters/claude-code/overrides").mkdir()
    (wb / "agents").mkdir()
    (wb / "agents" / "helper.md").write_text("---\nname: helper\ndescription: An invented agent.\n---\n\nBody.\n",
                                             encoding="utf-8")
    for name in (ORCH, "eng-alpha", "eng-beta"):
        skill(wb, name)
    (wb / "packs").mkdir()
    (wb / "packs" / "default.txt").write_text("*\n", encoding="utf-8")
    (wb / "packs" / "bare.txt").write_text("eng-*\n", encoding="utf-8")
    return wb


def build(wb: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(wb / "adapters/claude-code/build.py"), *args],
                          capture_output=True, text=True, timeout=120)


def entries(wb: Path, pack: str, folder: str) -> list[str]:
    path = wb / "adapters/claude-code/build" / pack / folder
    return sorted(os.listdir(path))


def test_short_lists_only_the_orchestrator_and_builds_the_rest_as_before(wb):
    r = build(wb, "--pack", "default", "--listing", "short")
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["listing"] == "short" and out["listed"] == 1 and out["skills"] == 3
    assert entries(wb, "default", "skills") == [ORCH]
    assert (wb / "adapters/claude-code/build/default/skills" / ORCH / "SKILL.md").is_file()
    assert entries(wb, "default", "agents") == ["helper.md"]
    refs = wb / "adapters/claude-code/build/default/shared/references"
    assert refs.is_symlink() and (refs / "security.md").is_file()
    assert (wb / "adapters/claude-code/build/default/hooks").is_symlink()


def test_full_is_the_default_and_lists_every_skill(wb):
    r = build(wb, "--pack", "default")
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["listing"] == "full" and out["listed"] == 3
    default_entries = entries(wb, "default", "skills")
    assert default_entries == sorted([ORCH, "eng-alpha", "eng-beta"])
    r = build(wb, "--pack", "default", "--listing", "full")
    assert r.returncode == 0 and json.loads(r.stdout)["listing"] == "full"
    assert entries(wb, "default", "skills") == default_entries
    assert (wb / "adapters/claude-code/build/default/hooks").is_symlink()


def test_an_unknown_value_exits_2(wb):
    r = build(wb, "--listing", "tiny")
    assert r.returncode == 2 and "--listing takes full or short" in r.stderr
    r = build(wb, "--listing")
    assert r.returncode == 2 and "needs a value" in r.stderr


def test_short_needs_the_orchestrator_in_the_pack(wb):
    r = build(wb, "--pack", "bare", "--listing", "short")
    assert r.returncode == 2
    assert "Error: --listing short needs core-orchestrator in pack bare" in r.stderr
    assert not (wb / "adapters/claude-code/build/bare").exists()
    assert build(wb, "--pack", "bare", "--listing", "full").returncode == 0


def test_the_installer_passes_the_option_on(wb, tmp_path):
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home"), "CLAUDE_SKILLS_DIR": str(tmp_path / "cc")}
    (tmp_path / "home").mkdir()

    def dry(*args):
        return subprocess.run(["bash", str(wb / "adapters/claude-code/install.sh"), "--dry-run",
                               "--listing-budget", "skip", *args], env=env, capture_output=True, text=True, timeout=120)

    r = dry("--listing", "short")
    assert r.returncode == 0, r.stderr
    first = json.loads(r.stdout.splitlines()[0])
    assert first["listing"] == "short" and first["listed"] == 1 and first["dry_run"] is True
    first = json.loads(dry().stdout.splitlines()[0])
    assert first["listing"] == "full" and first["listed"] == 3
    r = dry("--listing", "tiny")
    assert r.returncode == 2 and "--listing takes full or short" in r.stderr
    r = subprocess.run(["bash", str(wb / "adapters/claude-code/install.sh"), "--listing", "short",
                        "--listing-budget", "skip"], env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    assert entries(wb, "default", "skills") == [ORCH]
