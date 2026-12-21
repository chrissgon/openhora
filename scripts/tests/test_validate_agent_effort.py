"""Offline tests of the agent-effort rule of scripts/validate.py: metadata.effort is light, standard or deep, or absent.

Run: uv run --with pytest==9.1.1 pytest scripts/tests/test_validate_agent_effort.py
"""
import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("validate_agent_effort_under_test", REPO / "scripts" / "validate.py")
validate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validate)


def findings(tmp_path, monkeypatch, effort_line):
    monkeypatch.setattr(validate, "AGENTS", str(tmp_path))
    (tmp_path / "helper.md").write_text(
        f"---\nname: helper\ndescription: >\n  A helper. Delegate to it.\nmetadata:\n  skills: []\n  version: \"0.1.0\"\n{effort_line}---\n\n# Helper\n",
        encoding="utf-8")
    report = validate.Report()
    validate.check_agent("helper.md", report)
    return [e["message"] for e in report.errors]


@pytest.mark.parametrize("line", ["", "  effort: light\n", "  effort: standard\n", "  effort: deep\n"])
def test_valid_or_absent_passes(tmp_path, monkeypatch, line):
    assert findings(tmp_path, monkeypatch, line) == []


@pytest.mark.parametrize("line,shown", [("  effort: high\n", "high"), ("  effort: max\n", "max"),
                                         ('  effort: ""\n', ""), ("  effort: [light]\n", "['light']")])
def test_other_values_are_errors(tmp_path, monkeypatch, line, shown):
    assert findings(tmp_path, monkeypatch, line) == [f"metadata.effort must be light, standard or deep, not {shown}"]
