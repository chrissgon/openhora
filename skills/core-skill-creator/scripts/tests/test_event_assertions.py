"""Tests for skills/core-skill-creator/scripts/event_assertions.py. Offline; every name is fictional.

Run: uv run --with pytest pytest skills/core-skill-creator/scripts/tests/test_event_assertions.py
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SCRIPT = ROOT / "skills/core-skill-creator/scripts/event_assertions.py"

spec = importlib.util.spec_from_file_location("event_assertions", SCRIPT)
event_assertions = importlib.util.module_from_spec(spec)
spec.loader.exec_module(event_assertions)


def _grading(folder: Path, second_passes: bool) -> None:
    folder.mkdir(parents=True)
    results = [
        {"id": 1, "text": "a", "passed": True},
        {"id": 2, "text": "b", "passed": second_passes},
    ]
    (folder / "grading.json").write_text(json.dumps({"assertion_results": results}), encoding="utf-8")


def test_passed_everywhere_and_failed(tmp_path, capsys):
    _grading(tmp_path / "eval-1" / "with_skill" / "run-1", True)
    _grading(tmp_path / "eval-1" / "without_skill.m2" / "run-1", False)
    assert event_assertions.main(["--event", str(tmp_path)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert [r["assertion"] for r in out["passed_everywhere"]] == [1]
    assert len(out["failed"]) == 1
    assert out["failed"][0]["assertion"] == 2
    assert out["failed"][0]["failed_in"] == ["without_skill.m2/run-1"]
    assert out["configurations"] == ["with_skill", "without_skill.m2"]


def test_empty_folder_exits_2(tmp_path, capsys):
    assert event_assertions.main(["--event", str(tmp_path)]) == 2
    assert "no grading.json" in capsys.readouterr().err
