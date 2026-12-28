"""Tests for the skill-list check of scripts/doctor.py: which adapters it asks, how it prints, and that it never
changes the exit code. The homes are made up under the test's temporary folder.

Run: uv run --with pytest pytest scripts/tests
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "doctor.py"
spec = importlib.util.spec_from_file_location("doctor_listing", SCRIPT)
doctor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(doctor)

VAR = "SLASH_COMMAND_TOOL_CHAR_BUDGET"
PLANTED = "planted-marker-in-a-file"


@pytest.fixture
def home(tmp_path, monkeypatch):
    home = tmp_path.resolve() / "home"
    skill = home / ".claude" / "skills" / "one"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\ndescription: Invented work.\n---\n", encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    for name in ("CLAUDE_CONFIG_DIR", "CLAUDE_SKILLS_DIR", VAR):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(doctor, "image_state", lambda: {"state": "published-present", "detail": "x"})
    monkeypatch.setattr(doctor, "secrets_report", lambda classes: [])
    monkeypatch.setattr(doctor, "collect_requires", lambda: {})
    return home


def run(capsys, *args):
    code = doctor.main(list(args))
    out, err = capsys.readouterr()
    return code, out, err


def test_the_json_the_summary_and_the_text(home, capsys):
    _, out, _ = run(capsys, "--json")
    listing = json.loads(out)["listing"]
    assert sorted(listing) == ["agents-dir", "claude-code"]
    assert listing["claude-code"]["state"] == "not-set"
    assert listing["agents-dir"]["state"] == "not-known" and "Codex, Cursor" in listing["agents-dir"]["detail"]
    assert "does not know how much room" in listing["agents-dir"]["detail"]
    assert listing["agents-dir"]["detail"].endswith("see adapters/agents-dir/README.md")
    _, out, err = run(capsys)
    assert json.loads(out.splitlines()[-1])["listing"] == {"agents-dir": "not-known", "claude-code": "not-set"}
    rows = err.splitlines()
    at = next(i for i, row in enumerate(rows) if row.startswith(f"{'not-set':<9} {'skill list: claude-code':<28} "))
    assert rows[at + 1].startswith(f"{'':<9} {'':<28} fix: ")
    assert all(rows[at + n].startswith(f"{'':<9} {'':<28} note: ") for n in (2, 3))
    assert at > next(i for i, row in enumerate(rows) if row.startswith("image"))


def test_the_harness_filter(home, capsys, tmp_path, monkeypatch):
    assert list(doctor.listing_report("claude-code", None)) == ["claude-code"]
    (tmp_path / "adapters" / "no-installer").mkdir(parents=True)
    monkeypatch.setattr(doctor, "ADAPTERS", str(tmp_path / "adapters"))
    assert doctor.listing_report("no-installer", None) == {}
    _, out, _ = run(capsys, "--harness", "no-installer", "--json")
    assert json.loads(out)["listing"] == {}


def test_short_never_changes_the_exit_code(home, capsys, monkeypatch):
    monkeypatch.setenv(VAR, "1")
    for args in (("--json",), ("--json", "--strict")):
        code, out, _ = run(capsys, *args)
        assert code == 0 and json.loads(out)["listing"]["claude-code"]["state"] == "short"


def test_the_project_is_looked_at_without_unattended(home, capsys, tmp_path):
    proj = tmp_path / "proj"
    (proj / ".claude").mkdir(parents=True)
    (proj / ".claude" / "settings.json").write_text(json.dumps({"env": {VAR: "200000"}}), encoding="utf-8")
    code, out, _ = run(capsys, "--project", str(proj), "--json")
    assert code == 0 and json.loads(out)["listing"]["claude-code"]["state"] == "fits"
    code, out, _ = run(capsys, "--project", str(tmp_path / "missing"), "--json")
    assert code == 0 and json.loads(out)["listing"]["claude-code"]["state"] == "not-known"


def test_no_content_of_a_file_reaches_the_output(home, capsys):
    (home / ".claude" / "settings.json").write_text(f'{{"env": "{PLANTED}"}}', encoding="utf-8")
    (home / ".claude" / "skills" / "one" / "SKILL.md").write_text(f"---\n{PLANTED}\n---\n", encoding="utf-8")
    for args in (("--json",), ()):
        _, out, err = run(capsys, *args)
        assert PLANTED not in out + err


def test_an_adapter_whose_check_raises_or_has_no_rule(home, monkeypatch, tmp_path):
    for name, code in (("raising", f"def check(project=None):\n    raise KeyError('{PLANTED}')\n"),
                       ("silent", "x = 1\n"), ("uninstallable", None)):
        folder = tmp_path / "adapters" / name
        folder.mkdir(parents=True)
        if code:
            (folder / "listing_budget.py").write_text(code, encoding="utf-8")
            (folder / "install.sh").write_text("", encoding="utf-8")
    monkeypatch.setattr(doctor, "ADAPTERS", str(tmp_path / "adapters"))
    out = doctor.listing_report(None, None)
    assert sorted(out) == ["raising", "silent"]
    assert out["raising"]["state"] == "not-known" and "KeyError" in out["raising"]["detail"]
    assert PLANTED not in json.dumps(out)
    assert out["silent"]["state"] == "not-known" and "does not know" in out["silent"]["detail"]
    assert doctor.listing_report("uninstallable", None) == {}


def test_the_help_says_what_the_check_is(capsys):
    assert doctor.main(["--help"]) == 0
    helped = capsys.readouterr().out
    assert "skill list" in helped and "not-known" in helped and "never changes the exit code" in helped
