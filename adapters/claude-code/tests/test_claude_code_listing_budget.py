"""Tests for the skill-listing budget of the Claude Code installer (install.sh and listing_budget.py).

Offline, no model and no harness. The budget of the real packs is computed from this checkout, which writes
nothing. Every install runs in a small copy of the workbench under the test's temporary folder, with HOME, the
skills directory and the project there too: no test writes into this checkout, a real project or a real home.

Run: uv run --with pytest pytest adapters/claude-code/tests
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "adapters/claude-code/listing_budget.py"
VAR = "SLASH_COMMAND_TOOL_CHAR_BUDGET"
sys.path.insert(0, str(ROOT / "scripts"))
from select_skills import resolve  # noqa: E402
from validate import load_yaml, split_frontmatter  # noqa: E402


def compute(pack: str, root: Path = ROOT) -> dict:
    r = subprocess.run([sys.executable, str(root / "adapters/claude-code/listing_budget.py"), "compute", "--pack", pack],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def listed(names: list[str], root: Path) -> int:
    """The characters of the lines `- openhora:<name>: <description>`, read independently of the script."""
    total = 0
    for name in names:
        fm, _ = split_frontmatter(str(root / "skills" / name / "SKILL.md"))
        description = str(load_yaml(fm)["description"]).strip()
        total += len(f"- openhora:{name}: {description}\n")
    return total


@pytest.mark.parametrize("pack", ["default", "all"])
def test_the_budget_of_a_real_pack_is_the_fixed_value_or_its_need(pack):
    out = compute(pack)
    names = resolve(pack=pack)
    chars = listed(names, ROOT)
    assert out["skills"] == len(names) > 0
    assert out["characters"] == chars
    # The pack's need: its listing plus a quarter of it (at least 10000), rounded up to the next 1000.
    need = math.ceil((chars + max(10000, math.ceil(chars * 0.25))) / 1000) * 1000
    assert out["budget"] % 1000 == 0 and out["budget"] == chars + out["margin"]
    assert out["budget"] == max(200000, need)


def test_a_pack_that_selects_nothing_needs_no_budget(wb):
    # a pack whose pattern matches no skill of the small copy (the real `assistant` pack selects asst-answer since FA-0)
    (wb / "packs" / "assistant.txt").write_text("asst-*\n", encoding="utf-8")
    assert compute("assistant", wb) == {"pack": "assistant", "skills": 0, "characters": 0, "margin": 0, "budget": 0}


# --- the installer, in a small copy of the workbench --------------------------------------------------

def skill(root: Path, name: str, description: str) -> None:
    folder = root / "skills" / name
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: >\n  {description}\nmetadata:\n  area: engineering\n"
                                     "  kind: capability\n---\n\n# Demo\n", encoding="utf-8")


@pytest.fixture
def wb(tmp_path):
    wb = tmp_path / "wb"
    for rel in ("adapters/claude-code/install.sh", "adapters/claude-code/build.py",
                "adapters/claude-code/listing_budget.py", "adapters/claude-code/plugin.json",
                "scripts/select_skills.py", "scripts/validate.py", "shared/references/security.md"):
        (wb / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, wb / rel)
    (wb / "adapters/claude-code/overrides").mkdir()
    (wb / "agents").mkdir()
    skill(wb, "eng-alpha", "An invented skill of the listing tests, used when alpha work is asked for.")
    skill(wb, "eng-beta", "A second invented skill, used when beta work is asked for.")
    (wb / "packs").mkdir()
    (wb / "packs" / "default.txt").write_text("*\n", encoding="utf-8")
    (wb / "packs" / "one.txt").write_text("eng-alpha\n", encoding="utf-8")
    (tmp_path / "home").mkdir()
    (tmp_path / "proj").mkdir()
    return wb


def install(wb: Path, *args: str) -> subprocess.CompletedProcess:
    tmp = wb.parent
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp / "home"), "CLAUDE_SKILLS_DIR": str(tmp / "cc" / "skills")}
    return subprocess.run(["bash", str(wb / "adapters/claude-code/install.sh"), *args], env=env,
                          capture_output=True, text=True, timeout=120)


def files(folder: Path) -> list[str]:
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*")) if folder.exists() else []


def backups(folder: Path) -> list[Path]:
    return sorted(folder.glob("*.openhora-*.bak"))


def test_the_fixture_budget_is_exact(wb):
    chars = listed(["eng-alpha", "eng-beta"], wb)
    assert compute("default", wb) == {"pack": "default", "skills": 2, "characters": chars, "margin": 200000 - chars,
                                      "budget": 200000}


def test_by_default_the_budget_is_written_into_the_project_or_the_user_settings(wb, tmp_path):
    settings = tmp_path / "proj" / ".claude" / "settings.json"
    r = install(wb, "--project", str(tmp_path / "proj"))
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)["listing_budget"]
    assert out["budget"] == 200000 and out["setting"] == VAR and out["written"] is True and out["mode"] == "write"
    assert out["file"] == str(settings) and out["scope"] == "project"
    assert json.loads(settings.read_text(encoding="utf-8")) == {"env": {VAR: "200000"}}
    assert files(tmp_path / "home") == [], "the project scope never writes into the home"
    assert install(wb, "--uninstall").returncode == 0
    assert files(tmp_path / "proj") == []
    # Without --project the scope is user: the fake home's settings.
    r = install(wb)
    assert r.returncode == 0, r.stderr
    home_settings = tmp_path / "home" / ".claude" / "settings.json"
    assert json.loads(r.stdout)["listing_budget"]["scope"] == "user"
    assert json.loads(home_settings.read_text(encoding="utf-8")) == {"env": {VAR: "200000"}}
    assert files(tmp_path / "proj") == []


def test_print_prints_the_line_and_its_file_and_writes_nothing(wb, tmp_path):
    r = install(wb, "--listing-budget", "print", "--project", str(tmp_path / "proj"))
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)["listing_budget"]
    settings = tmp_path / "proj" / ".claude" / "settings.json"
    assert out["budget"] == 200000 and out["written"] is False
    assert out["line"] == f'"env": {{"{VAR}": "200000"}}' and out["file"] == str(settings)
    assert out["apply"].endswith(f"--listing-budget write --project {tmp_path / 'proj'}")
    assert out["line"] in r.stderr and str(settings) in r.stderr and "Nothing was written" in r.stderr
    assert files(tmp_path / "proj") == [] and files(tmp_path / "home") == []
    assert not (wb / "adapters/claude-code/installed").exists()


def test_print_without_a_project_names_the_user_file_or_a_project_placeholder(wb, tmp_path):
    r = install(wb, "--listing-budget", "print")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["listing_budget"]["file"] == str(tmp_path / "home" / ".claude" / "settings.json")
    assert files(tmp_path / "home") == []
    r = install(wb, "--listing-budget", "print", "--settings-scope", "project")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["listing_budget"]["file"] == "<project>/.claude/settings.json"


def test_a_skill_under_the_home_does_not_change_the_budget(wb, tmp_path):
    before = compute("default", wb)
    other = tmp_path / "home" / ".claude" / "skills" / "someone-elses"
    other.mkdir(parents=True)
    (other / "SKILL.md").write_text("---\nname: someone-elses\ndescription: " + "y" * 90000 + "\n---\n", encoding="utf-8")
    assert compute("default", wb) == before
    r = install(wb, "--listing-budget", "print", "--project", str(tmp_path / "proj"))
    assert json.loads(r.stdout)["listing_budget"]["budget"] == before["budget"]


def test_a_default_install_then_uninstall_leaves_the_homes_settings_as_they_were(wb, tmp_path):
    folder = tmp_path / "home" / ".claude"
    folder.mkdir()
    original = '{"model": "x", "env": {"KEEP": "1"}}\n'
    (folder / "settings.json").write_text(original, encoding="utf-8")
    r = install(wb)
    assert r.returncode == 0, r.stderr
    assert json.loads((folder / "settings.json").read_text())["env"] == {"KEEP": "1", VAR: "200000"}
    [backup] = backups(folder)
    assert backup.read_text(encoding="utf-8") == original
    assert install(wb, "--uninstall").returncode == 0
    assert json.loads((folder / "settings.json").read_text()) == json.loads(original)
    assert not (wb / "adapters/claude-code/installed").exists()


def test_skip_leaves_the_budget_out(wb):
    r = install(wb, "--listing-budget", "skip")
    assert r.returncode == 0 and "listing_budget" not in json.loads(r.stdout)
    assert VAR not in r.stderr


def test_write_merges_keeps_every_key_backs_up_and_uninstall_puts_it_back(wb, tmp_path):
    folder = tmp_path / "proj" / ".claude"
    folder.mkdir()
    settings = folder / "settings.json"
    original = '{"permissions": {"allow": ["Bash(ls)"]}, "env": {"OTHER": "1"}, "model": "x"}\n'
    settings.write_text(original, encoding="utf-8")

    r = install(wb, "--listing-budget", "write", "--project", str(tmp_path / "proj"))
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)["listing_budget"]
    data = json.loads(settings.read_text(encoding="utf-8"))
    assert data == {"permissions": {"allow": ["Bash(ls)"]}, "env": {"OTHER": "1", VAR: "200000"}, "model": "x"}
    assert out["written"] is True and out["file"] == str(settings)
    [backup] = backups(folder)
    assert out["backup"] == str(backup) and backup.read_text(encoding="utf-8") == original
    assert (tmp_path / "cc" / "skills" / "openhora").is_symlink(), "the plugin is installed as well"
    assert files(tmp_path / "home") == [], "the project scope never writes into the home"

    r = install(wb, "--uninstall")
    assert r.returncode == 0, r.stderr
    undone = json.loads(r.stdout)["listing_budget"]["undone"]
    assert undone[0]["file"] == str(settings) and undone[0]["restored"] is None
    assert json.loads(settings.read_text(encoding="utf-8")) == json.loads(original)
    assert not (wb / "adapters/claude-code/installed").exists()


def test_write_into_no_file_creates_it_and_uninstall_removes_it(wb, tmp_path):
    proj = tmp_path / "proj"
    r = install(wb, "--listing-budget", "write", "--project", str(proj))
    assert r.returncode == 0, r.stderr
    assert json.loads((proj / ".claude" / "settings.json").read_text(encoding="utf-8")) == {"env": {VAR: "200000"}}
    assert json.loads(r.stdout)["listing_budget"]["backup"] is None
    assert install(wb, "--uninstall").returncode == 0
    assert files(proj) == []


def test_a_broken_settings_file_is_refused_and_nothing_changes(wb, tmp_path):
    folder = tmp_path / "proj" / ".claude"
    folder.mkdir()
    for text in ('{"env": {', '["a list"]', '{"env": "not an object"}'):
        (folder / "settings.json").write_text(text, encoding="utf-8")
        r = install(wb, "--listing-budget", "write", "--project", str(tmp_path / "proj"))
        assert r.returncode == 1 and r.stderr.startswith("Error:") and "nothing was written" in r.stderr, text
        assert r.stdout == ""
        assert (folder / "settings.json").read_text(encoding="utf-8") == text
        assert backups(folder) == []
        assert not (tmp_path / "cc").exists() and not (wb / "adapters/claude-code/build").exists()


def test_a_larger_value_the_person_set_is_kept(wb, tmp_path):
    folder = tmp_path / "proj" / ".claude"
    folder.mkdir()
    text = json.dumps({"env": {VAR: "300000"}})
    (folder / "settings.local.json").write_text(text, encoding="utf-8")
    r = install(wb, "--listing-budget", "write", "--settings-scope", "local", "--project", str(tmp_path / "proj"))
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["listing_budget"]["kept"] == "300000" and "left as it is" in r.stderr
    assert (folder / "settings.local.json").read_text(encoding="utf-8") == text and backups(folder) == []
    assert not (wb / "adapters/claude-code/installed").exists()


def test_a_smaller_value_is_raised_and_put_back_on_uninstall(wb, tmp_path):
    folder = tmp_path / "proj" / ".claude"
    folder.mkdir()
    (folder / "settings.json").write_text(json.dumps({"env": {VAR: "5000"}}), encoding="utf-8")
    assert install(wb, "--listing-budget", "write", "--project", str(tmp_path / "proj")).returncode == 0
    assert json.loads((folder / "settings.json").read_text())["env"][VAR] == "200000"
    assert install(wb, "--uninstall").returncode == 0
    assert json.loads((folder / "settings.json").read_text()) == {"env": {VAR: "5000"}}


def test_uninstall_leaves_a_value_changed_since(wb, tmp_path):
    proj = tmp_path / "proj"
    assert install(wb, "--listing-budget", "write", "--project", str(proj)).returncode == 0
    settings = proj / ".claude" / "settings.json"
    settings.write_text(json.dumps({"env": {VAR: "77000"}}), encoding="utf-8")
    r = install(wb, "--uninstall")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["listing_budget"]["left"][0]["file"] == str(settings)
    assert json.loads(settings.read_text()) == {"env": {VAR: "77000"}}
    assert not (wb / "adapters/claude-code/installed").exists(), "a value that is not ours is not ours to track"


def test_a_pack_change_rewrites_its_own_value_and_keeps_what_was_there_first(wb, tmp_path):
    skill(wb, "eng-gamma", "x" * 170000)  # a pack whose need passes the fixed value
    proj = tmp_path / "proj"
    settings = proj / ".claude" / "settings.json"
    assert install(wb, "--listing-budget", "write", "--project", str(proj)).returncode == 0
    assert json.loads(settings.read_text())["env"][VAR] == str(compute("default", wb)["budget"]) == "213000"
    r = install(wb, "--pack", "one", "--listing-budget", "write", "--project", str(proj))
    assert r.returncode == 0, r.stderr
    assert json.loads(settings.read_text())["env"][VAR] == str(compute("one", wb)["budget"]) == "200000"
    assert install(wb, "--uninstall").returncode == 0
    assert files(proj) == [], "the file the first write created is removed, not kept as a backup's leftover"


def test_the_user_scope_is_written_by_default_without_a_project(wb, tmp_path):
    home_settings = tmp_path / "home" / ".claude" / "settings.json"
    r = install(wb, "--listing-budget", "write", "--settings-scope", "user")
    assert r.returncode == 0, r.stderr
    assert json.loads(home_settings.read_text()) == {"env": {VAR: "200000"}}
    assert files(tmp_path / "proj") == []
    assert install(wb, "--uninstall").returncode == 0
    assert not home_settings.exists()


def test_an_explicit_project_scope_needs_a_project_and_a_dry_run_writes_nothing(wb, tmp_path):
    for scope in ("project", "local"):
        r = install(wb, "--listing-budget", "write", "--settings-scope", scope)
        assert r.returncode == 2 and "--project" in r.stderr and r.stdout == "", scope
    for args in (["--listing-budget", "maybe"], ["--settings-scope", "global"]):
        r = install(wb, *args)
        assert r.returncode == 2 and r.stderr.startswith("Error:"), args
    r = install(wb, "--dry-run", "--project", str(tmp_path / "proj"))
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout.splitlines()[1])["listing_budget"]["would_write"] == "200000"
    r = install(wb, "--dry-run")
    assert r.returncode == 0, r.stderr
    assert files(tmp_path / "proj") == [] and files(tmp_path / "home") == []
    assert not (tmp_path / "cc").exists() and not (wb / "adapters/claude-code/installed").exists()


def test_the_script_refuses_usage_errors_without_a_traceback():
    for args in (["apply", "--mode"], ["nope"], ["apply", "--mode", "write"], ["compute", "--pack", "../x"]):
        r = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)
        assert r.returncode == 2 and r.stderr.startswith("Error:") and "Traceback" not in r.stderr, args
        assert r.stdout == ""
    r = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and VAR in r.stdout


def test_a_linked_settings_file_stays_a_link_after_install_and_uninstall(wb, tmp_path):
    folder = tmp_path / "home" / ".claude"
    folder.mkdir()
    target = tmp_path / "dotfiles" / "settings.json"
    target.parent.mkdir()
    target.write_text('{"model": "x"}\n', encoding="utf-8")
    link = folder / "settings.json"
    link.symlink_to(target)
    assert install(wb).returncode == 0
    assert link.is_symlink() and json.loads(target.read_text())["env"] == {VAR: "200000"}
    assert install(wb, "--uninstall").returncode == 0
    assert link.is_symlink() and json.loads(target.read_text()) == {"model": "x"}


def test_non_ascii_is_kept_and_a_previous_number_is_restored_as_a_number(wb, tmp_path):
    folder = tmp_path / "home" / ".claude"
    folder.mkdir()
    settings = folder / "settings.json"
    settings.write_text('{"hook": "echo café", "env": {"%s": 50000}}\n' % VAR, encoding="utf-8")
    assert install(wb).returncode == 0
    assert "café" in settings.read_text(encoding="utf-8")
    assert json.loads(settings.read_text())["env"][VAR] == "200000"
    assert install(wb, "--uninstall").returncode == 0
    data = json.loads(settings.read_text(encoding="utf-8"))
    assert data["env"][VAR] == 50000 and isinstance(data["env"][VAR], int) and data["hook"] == "echo café"


def test_a_refusal_names_the_way_around_and_an_unwritable_home_is_not_a_traceback(wb, tmp_path):
    folder = tmp_path / "proj" / ".claude"
    folder.mkdir(parents=True)
    (folder / "settings.json").write_text('{"env": {"%s": "lots"}}' % VAR, encoding="utf-8")
    r = install(wb, "--listing-budget", "write", "--project", str(tmp_path / "proj"))
    assert r.returncode == 1 and "--listing-budget skip" in r.stderr
    if os.geteuid() != 0:
        (tmp_path / "home" / ".claude").mkdir()
        (tmp_path / "home" / ".claude").chmod(0o500)
        r = install(wb)
        assert r.returncode == 1 and "Traceback" not in r.stderr
