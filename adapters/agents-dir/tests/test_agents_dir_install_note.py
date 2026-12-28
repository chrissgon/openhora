"""adapters/agents-dir/install.sh says which tool gets the names of the skills only, on stderr, after an install.

Run: uv run --with pytest pytest adapters/agents-dir/tests
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ADAPTER = Path(__file__).resolve().parents[1]
README = ADAPTER / "README.md"
NOTE = ("If you use Codex CLI: by default it shows its model only the names of the skills, not when to use each one. "
        "To change that, see "
        f"\"The list of skills\" in {README}.")


def install(tmp_path, *args):
    return subprocess.run([shutil.which("bash"), str(ADAPTER / "install.sh"), "--project", str(tmp_path / "proj"),
                           *args], env={"PATH": __import__("os").environ["PATH"], "HOME": str(tmp_path / "home")},
                          capture_output=True, text=True, timeout=120)


@pytest.mark.parametrize("mode", [[], ["--copy"]])
def test_an_install_says_it_on_stderr_and_stdout_stays_one_object(tmp_path, mode):
    r = install(tmp_path, *mode)
    assert r.returncode == 0, r.stderr
    assert r.stderr.splitlines().count(NOTE) == 1
    assert len(r.stdout.splitlines()) == 1 and json.loads(r.stdout)["uninstall"] == 0


@pytest.mark.parametrize("args", [["--uninstall"], ["--dry-run"]])
def test_no_note_where_nothing_is_installed(tmp_path, args):
    assert install(tmp_path).returncode == 0
    r = install(tmp_path, *args)
    assert r.returncode == 0 and "Codex" not in r.stderr + r.stdout


def test_no_note_when_no_skill_was_installed(tmp_path):
    (tmp_path / "proj/.agents/skills/asst-answer").mkdir(parents=True)  # not the installer's: it is skipped
    r = install(tmp_path, "--pack", "assistant")
    assert r.returncode == 1 and json.loads(r.stdout)["installed"] == 0, r.stdout + r.stderr
    assert "Codex" not in r.stderr


def test_the_section_the_note_names_exists():
    assert "\n## The list of skills\n" in README.read_text(encoding="utf-8")
