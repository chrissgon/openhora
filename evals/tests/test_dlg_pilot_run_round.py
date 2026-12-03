"""Tests for the pure helpers of the pilot's runner (evals/pilots/dlg/run_round.py). Offline, no model call."""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "evals/pilots/dlg/run_round.py"
PROTOCOL = ROOT / "evals/pilots/dlg/PROTOCOL.md"


def load():
    spec = importlib.util.spec_from_file_location("dlg_run_round", RUNNER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_tree_changes(tmp_path):
    mod = load()
    a, b = tmp_path / "a", tmp_path / "b"
    for root in (a, b):
        (root / "src").mkdir(parents=True)
        (root / ".git").mkdir()
        (root / "src" / "same.py").write_text("x = 1\n")
        (root / "src" / "mod.py").write_text("y = 1\n")
    assert mod.tree_changes(str(a), str(b)) == []
    (b / "src" / "mod.py").write_text("y = 2\n")
    (b / "new.txt").write_text("n\n")
    (a / "gone.txt").write_text("g\n")
    (b / ".git" / "ignored").write_text("i\n")
    (b / "src" / "x.pyc").write_bytes(b"\0")
    assert mod.tree_changes(str(a), str(b)) == ["gone.txt", "new.txt", str(Path("src") / "mod.py")]


def test_allowed_matches_protocol():
    text = PROTOCOL.read_text(encoding="utf-8")
    m = re.search(r'--allowedTools "([^"]+)"', text)
    assert m, "PROTOCOL.md must give the --allowedTools list"
    assert load().ALLOWED == m.group(1)
