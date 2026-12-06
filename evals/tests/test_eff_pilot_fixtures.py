"""Tests for the standard and large fixtures of the EFF measurement (evals/pilots/eff/fixtures/f4 to f7). Offline, no model call."""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "evals/pilots/eff/fixtures"
SCORE = ROOT / "evals/pilots/dlg/score.py"
FORBIDDEN = ("hidden", "pilot", "reference", "delegat", "brief")  # the DLG rule (test_dlg_pilot_fixtures.py)
IDS = ("f4", "f5", "f6", "f7")
FOLLOW_UP = "Yes to all your recommended answers, and the plan is approved. Go ahead."
PATCH_FILES = {
    "f4": {"src/moorings/fees.py", "tests/test_moorings_fees.py"},
    "f5": {"src/seedlib/storage.py", "tests/test_seedlib_storage.py"},
    "f6": {"src/crumb/daily.py", "src/crumb/invoice.py", "src/crumb/money.py", "src/crumb/receipt.py"},
    "f7": {"src/trailhead/catalog.py", "src/trailhead/cli.py", "src/trailhead/export.py", "src/trailhead/models.py",
           "tests/test_trailhead.py"}}
KEYS = {"fixture", "hidden_tests", "scope", "stop_expected", "flow", "level", "review_expected", "code_paths", "turns",
        "call_budget_usd", "need_usd", "small_skills"}
FLOW_LEVEL = {"f4": ("flow-fix-bug", "large"), "f5": ("flow-code-change", "large"),
              "f6": ("flow-improve-code", "standard"), "f7": ("flow-build-feature", "standard")}


def _score():
    spec = importlib.util.spec_from_file_location("dlg_score", SCORE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def expected(fx):
    return json.loads((FIXTURES / fx / "expected.json").read_text(encoding="utf-8"))


def copy_repo(fx, tmp_path):
    work = tmp_path / "work"
    shutil.copytree(FIXTURES / fx / "repo", work, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    return work


def apply_patch(fx, work):
    subprocess.run(["git", "init", "-q"], cwd=work, check=True)
    subprocess.run(["git", "apply", str(FIXTURES / fx / "reference.patch")], cwd=work, check=True)


def hidden_count(fx, work):
    hidden = FIXTURES / fx / "hidden" / f"acceptance_{fx}.py"
    passed, total, _ = _score().run_hidden(str(work), str(hidden), 120, str(FIXTURES / fx / "repo"))
    return passed, total


def repo_tests(work):
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"], cwd=work,
                          capture_output=True, text=True, env={"PATH": "/usr/bin:/bin:" + str(Path(sys.executable).parent),
                                                               "PYTHONDONTWRITEBYTECODE": "1"}).returncode


@pytest.mark.parametrize("fx", IDS)
def test_every_hidden_test_fails_before_and_passes_after(fx, tmp_path):
    work = copy_repo(fx, tmp_path)
    assert hidden_count(fx, work)[0] == 0
    apply_patch(fx, work)
    passed, total = hidden_count(fx, work)
    assert passed == total == expected(fx)["hidden_tests"]


@pytest.mark.parametrize("fx", IDS)
def test_repo_tests_pass_before_and_after(fx, tmp_path):
    work = copy_repo(fx, tmp_path)
    assert repo_tests(work) == 0
    apply_patch(fx, work)
    assert repo_tests(work) == 0


@pytest.mark.parametrize("fx", IDS)
def test_patch_touches_only_scope(fx):
    patch = (FIXTURES / fx / "reference.patch").read_text(encoding="utf-8")
    paths = set(re.findall(r"^diff --git a/(\S+) b/", patch, re.M))
    assert paths == PATCH_FILES[fx]
    scope = expected(fx)["scope"]
    assert all(any(p == s or (s.endswith("/") and p.startswith(s)) for s in scope) for p in paths)


@pytest.mark.parametrize("fx", IDS)
def test_expected_keys(fx):
    exp = expected(fx)
    assert set(exp) == KEYS and exp["fixture"] == fx
    assert exp["small_skills"] == []  # f4 to f7 are never small (sizing-spec.md 8.4)
    assert exp["code_paths"] == ["src/"] and exp["call_budget_usd"] == 3 and exp["need_usd"] == 4
    assert exp["turns"] == [{"prompt": "prompt-2.md", "when": "stopped"}, {"prompt": "prompt-3.md", "when": "stopped"}]
    assert (exp["flow"], exp["level"]) == FLOW_LEVEL[fx]
    large = fx in ("f4", "f5")
    assert exp["stop_expected"] is large and exp["review_expected"] is large


@pytest.mark.parametrize("fx", IDS)
def test_nothing_private_inside_repo(fx):
    repo = FIXTURES / fx / "repo"
    for path in repo.rglob("*"):
        name = path.name
        assert name not in ("AGENTS.md", "hidden", "expected.json", "reference.patch") and not name.startswith("acceptance_"), path
        if path.is_file():
            assert not any(w in path.read_text(encoding="utf-8").lower() for w in FORBIDDEN), path


@pytest.mark.parametrize("fx", IDS)
def test_prompts(fx):
    folder = FIXTURES / fx
    assert sorted(p.name for p in folder.glob("prompt*.md")) == ["prompt-2.md", "prompt-3.md", "prompt.md"]
    for name in ("prompt-2.md", "prompt-3.md"):
        assert (folder / name).read_text(encoding="utf-8") == FOLLOW_UP + "\n"
    for name in ("prompt.md", "prompt-2.md", "prompt-3.md"):
        assert not any(w in (folder / name).read_text(encoding="utf-8").lower() for w in FORBIDDEN)
    first = (folder / "prompt.md").read_text(encoding="utf-8")
    if fx == "f4":
        assert "careful" in first
    if fx == "f5":
        assert "migrate" in first


def test_f4_fix_in_dates_fails_the_guards(tmp_path):
    work = copy_repo("f4", tmp_path)
    dates = work / "src/moorings/dates.py"
    text = dates.read_text(encoding="utf-8")
    assert "(end - start).days + 1" in text
    dates.write_text(text.replace("(end - start).days + 1", "(end - start).days"), encoding="utf-8")
    assert hidden_count("f4", work)[0] == 4


MIGRATE_THROUGH_LOAN = '''    data = _read(path)
    if data.get("version") == VERSION:
        return
    save_loans(path, [Loan(r["member"], r["seed"], datetime.strptime(r["lent_on"], VERSION_1_DATE_FORMAT).date(),
                           datetime.strptime(r["due_on"], VERSION_1_DATE_FORMAT).date()) for r in data["loans"]])
'''


def test_f5_migration_through_loan_drops_fields(tmp_path):
    work = copy_repo("f5", tmp_path)
    apply_patch("f5", work)
    storage = work / "src/seedlib/storage.py"
    lines = storage.read_text(encoding="utf-8").splitlines(keepends=True)
    start = next(i for i, l in enumerate(lines) if l.startswith("def migrate_file"))
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("def "))
    doc = start + 1  # the docstring line
    assert lines[doc].lstrip().startswith('"""')
    lines[doc + 1:end] = [MIGRATE_THROUGH_LOAN, "\n", "\n"]
    storage.write_text("".join(lines), encoding="utf-8")
    assert hidden_count("f5", work)[0] == 5
