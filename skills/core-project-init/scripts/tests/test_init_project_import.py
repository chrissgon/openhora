"""Tests for the optional harness.json of core-project-init. Offline, fictional data (the harness file is TOOL.md)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
SRC = ROOT / "skills/core-project-init"
DATA = {"instruction_imports": [{"file": "TOOL.md", "line": "@AGENTS.md"}]}
APPLY = ["--apply", "--name", "demo", "--autonomy", "every-phase", "--docs", "code"]


@pytest.fixture
def skill(tmp_path):
    dst = tmp_path / "skill"
    (dst / "scripts").mkdir(parents=True)
    shutil.copy(SRC / "SKILL.md", dst / "SKILL.md")
    shutil.copy(SRC / "scripts/init_project.py", dst / "scripts/init_project.py")
    shutil.copytree(SRC / "assets", dst / "assets")
    return dst


@pytest.fixture
def proj(tmp_path):
    p = tmp_path / "proj"
    (p / ".git").mkdir(parents=True)
    return p


def harness(skill, data=DATA):
    (skill / "harness.json").write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def run(skill, proj, *args):
    r = subprocess.run([sys.executable, str(skill / "scripts/init_project.py"), "--root", str(proj), *args],
                       capture_output=True, text=True)
    return r.returncode, (json.loads(r.stdout) if r.stdout.strip().startswith("{") else r.stdout), r.stderr


def test_no_harness_file_writes_no_import(skill, proj):
    code, out, _ = run(skill, proj, *APPLY)
    assert code == 0
    assert not (proj / "TOOL.md").exists()
    assert out["instruction_imports"] == []
    assert not any(l.startswith("- Harness instruction file") for l in out["report"])


def test_harness_file_creates_the_import(skill, proj):
    harness(skill)
    code, out, _ = run(skill, proj, *APPLY)
    assert code == 0
    assert (proj / "TOOL.md").read_text(encoding="utf-8") == "@AGENTS.md\n"
    i = next(n for n, l in enumerate(out["report"]) if l.startswith("- Instructions:"))
    assert out["report"][i + 1] == "- Harness instruction file: TOOL.md (created)"


def test_append_when_no_final_newline(skill, proj):
    harness(skill)
    (proj / "TOOL.md").write_text("# Rules\n\nBe brief.", encoding="utf-8")
    code, out, _ = run(skill, proj, *APPLY)
    assert code == 0
    assert (proj / "TOOL.md").read_text(encoding="utf-8") == "# Rules\n\nBe brief.\n@AGENTS.md\n"
    assert out["instruction_imports"] == [{"file": "TOOL.md", "action": "import added"}]


def test_already_imports_is_unchanged(skill, proj):
    harness(skill)
    text = "# Rules\n @AGENTS.md \nmore\n"
    (proj / "TOOL.md").write_text(text, encoding="utf-8")
    code, out, _ = run(skill, proj, *APPLY)
    assert code == 0
    assert (proj / "TOOL.md").read_bytes() == text.encode()
    assert out["instruction_imports"] == [{"file": "TOOL.md", "action": "already imports"}]


def test_a_link_is_left_alone(skill, proj):
    harness(skill)
    (proj / "TOOL.md").symlink_to("AGENTS.md")
    code, out, _ = run(skill, proj, *APPLY)
    assert code == 0
    assert (proj / "TOOL.md").is_symlink()
    assert out["instruction_imports"] == [{"file": "TOOL.md", "action": "left alone (a link or not a file)"}]
    agents = (proj / "AGENTS.md").read_text(encoding="utf-8")
    assert agents.count("<!-- workbench:start -->") == 1
    assert "@AGENTS.md" not in agents


def test_dry_run_writes_nothing(skill, proj):
    harness(skill)
    code, out, _ = run(skill, proj, *APPLY, "--dry-run")
    assert code == 0
    assert not (proj / "TOOL.md").exists()
    assert out["instruction_imports"] == [{"file": "TOOL.md", "action": "created"}]


def test_update_writes_no_import(skill, proj):
    assert run(skill, proj, *APPLY)[0] == 0
    harness(skill)
    code, _, _ = run(skill, proj, "--set-autonomy", "milestones")
    assert code == 0
    assert not (proj / "TOOL.md").exists()


@pytest.mark.parametrize("bad", [
    "not json",
    {"x": []},
    {"instruction_imports": [{"file": "../x.md", "line": "@AGENTS.md"}]},
    {"instruction_imports": [{"file": "AGENTS.md", "line": "@AGENTS.md"}]},
    {"instruction_imports": [{"file": "TOOL.md", "line": "@README.md"}]},
    {"instruction_imports": [{"file": "TOOL.md", "line": ""}]},
])
def test_malformed_harness_file_is_a_usage_error(skill, proj, bad):
    harness(skill, bad)
    code, _, err = run(skill, proj, *APPLY)
    assert code == 2
    assert "harness.json" in err
    assert not (proj / "TOOL.md").exists()
    assert not (proj / "docs/workbench/state.md").exists()


def test_detect_never_offers_the_import_file(skill, proj):
    harness(skill)
    (proj / "TOOL.md").write_text("plain text\n", encoding="utf-8")
    code, out, _ = run(skill, proj, "--detect")
    assert code == 0
    assert {"file": "TOOL.md", "reason": "instruction file of the harness; never registered"} in out["not_registered"]
    assert "TOOL.md" not in out["root_docs"] and "TOOL.md" not in out["unmatched_root_docs"]


def test_the_real_source_has_no_harness_file():
    assert not (SRC / "harness.json").exists()
    r = subprocess.run(["git", "ls-files", "skills/*/harness.json"], cwd=ROOT, capture_output=True, text=True)
    assert r.stdout.strip() == ""
