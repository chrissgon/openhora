"""The Claude Code build writes the instruction import into its copy of core-project-init. Offline."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "evals"))
import eval_status  # noqa: E402

_spec = importlib.util.spec_from_file_location("cc_build", ROOT / "adapters/claude-code/build.py")
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

EXPECTED = [{"file": "CLAUDE.md", "line": "@AGENTS.md"}]


def test_adapter_json_names_the_import():
    data = json.loads((ROOT / "adapters/claude-code/adapter.json").read_text(encoding="utf-8"))
    assert data["instruction_imports"] == EXPECTED


def test_place_skill_copies_core_project_init(tmp_path):
    data = build.harness_data()
    assert build.place_skill("core-project-init", str(tmp_path), data) is True
    copy = tmp_path / "core-project-init"
    assert copy.is_dir() and not copy.is_symlink()
    assert json.loads((copy / "harness.json").read_text(encoding="utf-8")) == data
    assert not (copy / "evals").exists() and not (copy / "scripts/tests").exists()
    src = ROOT / "skills/core-project-init"
    assert eval_status.content_hash(str(copy)) == eval_status.content_hash(str(src))


def test_other_skills_stay_links(tmp_path):
    assert build.place_skill("eng-implement", str(tmp_path), build.harness_data()) is False
    assert (tmp_path / "eng-implement").is_symlink()


def test_the_copy_creates_claude_md(tmp_path):
    build.place_skill("core-project-init", str(tmp_path), build.harness_data())
    proj = tmp_path / "proj"
    (proj / ".git").mkdir(parents=True)
    r = subprocess.run([sys.executable, str(tmp_path / "core-project-init/scripts/init_project.py"), "--root",
                        str(proj), "--apply", "--name", "demo", "--autonomy", "every-phase", "--docs", "code"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert (proj / "CLAUDE.md").read_text(encoding="utf-8") == "@AGENTS.md\n"


def test_harness_data_none_and_errors(tmp_path):
    assert build.harness_data(str(tmp_path / "missing.json")) is None
    p = tmp_path / "adapter.json"
    p.write_text("{}", encoding="utf-8")
    assert build.harness_data(str(p)) is None
    for bad in ({"file": "../x.md", "line": "@AGENTS.md"}, {"file": "CLAUDE.md", "line": "@README.md"}):
        p.write_text(json.dumps({"instruction_imports": [bad]}), encoding="utf-8")
        with pytest.raises(ValueError):
            build.harness_data(str(p))
