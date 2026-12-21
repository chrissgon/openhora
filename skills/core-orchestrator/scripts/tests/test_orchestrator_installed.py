"""Tests for `frontmatter.py installed <name>` of core-orchestrator. Offline.

Run: python3 -m pytest skills/core-orchestrator/scripts/tests/test_orchestrator_installed.py
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "frontmatter.py"
REPO_ROOT = HERE.parents[3]


def run(*args, script=SCRIPT, pack=None):
    env = {k: v for k, v in os.environ.items() if k != "WORKBENCH_PACK"}
    if pack:
        env["WORKBENCH_PACK"] = pack
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, env=env, timeout=60)


def test_a_skill_of_the_default_pack_is_installed():
    r = run("installed", "eng-implement")
    assert r.returncode == 0, r.stderr
    line = r.stdout.strip()
    assert line.startswith("installed: ") and line.endswith("/eng-implement/SKILL.md")
    assert Path(line[len("installed: "):]).is_file()


def test_a_missing_skill_is_not_installed():
    r = run("installed", "eng-no-such-skill")
    assert r.returncode == 1 and r.stdout.strip() == "not installed: eng-no-such-skill"


def test_an_optional_area_skill_is_installed_only_under_the_all_pack():
    asst = next(p.name for p in sorted((REPO_ROOT / "skills").glob("asst-*")) if (p / "SKILL.md").is_file())
    r = run("installed", asst)
    assert r.returncode == 1 and r.stdout.strip() == f"not installed: {asst}"
    r = run("installed", asst, pack="all")
    assert r.returncode == 0 and r.stdout.strip().endswith(f"/{asst}/SKILL.md")


def test_outside_a_checkout_every_sibling_counts(tmp_path):
    for name in ("core-orchestrator", "asst-demo"):
        folder = tmp_path / "skills" / name
        (folder / "scripts").mkdir(parents=True)
        (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Demo.\n---\n", encoding="utf-8")
    copy = tmp_path / "skills" / "core-orchestrator" / "scripts" / "frontmatter.py"
    shutil.copy(SCRIPT, copy)
    r = run("installed", "asst-demo", script=copy)
    assert r.returncode == 0 and r.stdout.strip().endswith("/skills/asst-demo/SKILL.md")
    r = run("installed", "eng-missing", script=copy)
    assert r.returncode == 1


def test_help_and_unknown_arguments():
    r = run("--help")
    assert r.returncode == 0 and "installed" in r.stdout
    assert run("frobnicate").returncode == 2
    assert run().returncode == 2
