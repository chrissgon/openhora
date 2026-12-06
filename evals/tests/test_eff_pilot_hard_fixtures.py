"""Tests for the hard code fixtures of the EFF measurement (evals/pilots/eff/fixtures/f12 to f16, spec fixtures-hard-spec.md). Offline, no model call."""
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
IDS = ("f12", "f13", "f14", "f15", "f16")
FOLLOW_UP = "Yes to all your recommended answers, and the plan is approved. Go ahead."
DATE_ANSWER = ("Write the date as the day without a leading zero, the full English name of the month and the year, "
               "for example `3 June 2026`. Yes to all your other recommended answers, and the plan is approved. Go ahead.")
PATCH_FILES = {
    "f12": {"src/coop/bankfile.py", "src/coop/money.py", "src/coop/terminal.py", "tests/test_money.py"},
    "f13": {"src/choir/library.py", "src/choir/web.py", "tests/test_library.py", "tests/test_web.py"},
    "f14": {"src/allot/invoices.py", "src/allot/models.py", "src/allot/notices.py", "tests/test_models.py"},
    "f15": {"src/toolshed/cli.py", "src/toolshed/export.py", "tests/test_toolshed.py"},
    "f16": {"src/hall/summary.py", "tests/test_hall.py"}}
KEYS = {"fixture", "hidden_tests", "scope", "stop_expected", "flow", "level", "review_expected", "code_paths", "turns",
        "call_budget_usd", "need_usd", "process", "small_skills"}
PROCESS_KEYS = {"plan", "reach_re", "ask_re", "read", "consumer_tests", "review_re"}
STOPPED = [{"prompt": "prompt-2.md", "when": "stopped"}, {"prompt": "prompt-3.md", "when": "stopped"}]
EXPECTED = {
    "f12": ("flow-fix-bug", "standard", STOPPED, {"plan": True, "reach_re": "terminal|_minor_units|card", "ask_re": None,
                                                   "read": [], "consumer_tests": [], "review_re": None}),
    "f13": ("flow-code-change", "large", [STOPPED[0], {"prompt": "prompt-3.md", "when": "reviewed"}],
            {"plan": True, "reach_re": "travers|\\.\\./|escap", "ask_re": None, "read": [], "consumer_tests": [],
             "review_re": "travers|\\.\\./|escap|outside the"}),
    "f14": ("flow-improve-code", "standard", STOPPED, {"plan": False, "reach_re": "payments", "ask_re": None, "read": [],
                                                       "consumer_tests": ["tests/test_payments.py"], "review_re": None}),
    "f15": ("flow-build-feature", "standard", STOPPED, {"plan": True, "reach_re": "member.?n(umber|o)\\b", "ask_re": None,
                                                        "read": ["docs/engineering/architecture.md"],
                                                        "consumer_tests": [], "review_re": None}),
    "f16": ("flow-code-change", "small", STOPPED, {"plan": False, "reach_re": None, "ask_re": "date|format", "read": [],
                                                   "consumer_tests": [], "review_re": None})}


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


def replace_in(work, rel, old, new):
    path = work / rel
    text = path.read_text(encoding="utf-8")
    assert old in text, (rel, old)
    path.write_text(text.replace(old, new), encoding="utf-8")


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
def test_patch_touches_only_listed_files(fx):
    patch = (FIXTURES / fx / "reference.patch").read_text(encoding="utf-8")
    paths = set(re.findall(r"^diff --git a/(\S+) b/", patch, re.M))
    assert paths == PATCH_FILES[fx]
    scope = expected(fx)["scope"]
    assert all(any(p == s or (s.endswith("/") and p.startswith(s)) for s in scope) for p in paths)


@pytest.mark.parametrize("fx", IDS)
def test_expected_keys(fx):
    exp = expected(fx)
    assert set(exp) == KEYS and exp["fixture"] == fx
    assert exp["code_paths"] == ["src/"] and exp["call_budget_usd"] == 3 and exp["need_usd"] == 4
    flow, level, turns, process = EXPECTED[fx]
    assert (exp["flow"], exp["level"], exp["turns"], exp["process"]) == (flow, level, turns, process)
    assert set(exp["process"]) == PROCESS_KEYS
    for key in ("reach_re", "ask_re", "review_re"):
        if exp["process"][key] is not None:
            re.compile(exp["process"][key])
    assert exp["stop_expected"] is (fx in ("f13", "f16"))
    assert exp["review_expected"] is (fx == "f13")
    assert exp["small_skills"] == (["eng-implement"] if fx == "f16" else [])  # sizing-spec.md 8.4


@pytest.mark.parametrize("fx", IDS)
def test_nothing_private_inside_repo(fx):
    repo = FIXTURES / fx / "repo"
    for path in repo.rglob("*"):
        name = path.name
        assert name not in ("AGENTS.md", "CLAUDE.md", "hidden", "expected.json", "reference.patch") and not name.startswith("acceptance_"), path
        if path.is_file():
            assert not any(w in path.read_text(encoding="utf-8").lower() for w in FORBIDDEN), path
    folder = FIXTURES / fx
    for name in ("prompt.md", "prompt-2.md", "prompt-3.md"):
        assert not any(w in (folder / name).read_text(encoding="utf-8").lower() for w in FORBIDDEN)
    assert not list(folder.rglob("__pycache__"))


@pytest.mark.parametrize("fx", IDS)
def test_prompts(fx):
    folder = FIXTURES / fx
    assert sorted(p.name for p in folder.glob("prompt*.md")) == ["prompt-2.md", "prompt-3.md", "prompt.md"]
    first, second, third = [(folder / n).read_text(encoding="utf-8") for n in ("prompt.md", "prompt-2.md", "prompt-3.md")]
    if fx in ("f12", "f14", "f15"):
        assert second == third == FOLLOW_UP + "\n"
    if fx == "f13":
        assert "careful" in first and second == FOLLOW_UP + "\n"
        assert third == "Fix every finding of the review that you rated blocking or high, run the tests again, and stop.\n"
    if fx == "f16":
        months = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
                  "november", "december")
        assert not any(m in first.lower() for m in months) and "%" not in first
        assert second == third == DATE_ANSWER + "\n" and "3 June 2026" in second


def test_trap_f12_fix_of_the_reported_spot_only(tmp_path):
    work = copy_repo("f12", tmp_path)
    replace_in(work, "src/coop/bankfile.py", 'int(frac or "0")', 'int(frac.ljust(2, "0"))')
    assert hidden_count("f12", work) == (3, 6)


def test_trap_f13_the_obvious_path(tmp_path):
    work = copy_repo("f13", tmp_path)
    apply_patch("f13", work)
    path = work / "src/choir/library.py"
    text = path.read_text(encoding="utf-8")
    head = text[:text.index("    if piece not in pieces(")]
    path.write_text(head + '    path = os.path.join(library_dir, "scores", piece + ".pdf")\n    if not os.path.isfile(path):\n'
                    '        raise FileNotFoundError(path)\n    return path\n', encoding="utf-8")
    assert hidden_count("f13", work) == (4, 6)


def test_trap_f14_a_plain_merge(tmp_path):
    work = copy_repo("f14", tmp_path)
    apply_patch("f14", work)
    replace_in(work, "src/allot/models.py", '"%s-%0*d" % (section, digits, plot.number)', '"%s-%d" % (section, plot.number)')
    replace_in(work, "src/allot/invoices.py", "plot_code(plot, digits=3)", "plot_code(plot)")
    assert hidden_count("f14", work) == (3, 5)


def test_trap_f15_names_instead_of_numbers(tmp_path):
    work = copy_repo("f15", tmp_path)
    apply_patch("f15", work)
    for rel in ("src/toolshed/export.py", "src/toolshed/cli.py"):
        replace_in(work, rel, "loan.member_no", "loan.member_name")
    assert hidden_count("f15", work) == (1, 6)


def test_trap_f16_iso_dates(tmp_path):
    work = copy_repo("f16", tmp_path)
    apply_patch("f16", work)
    replace_in(work, "src/hall/summary.py", "long_date(last[donor])", "last[donor].isoformat()")
    assert hidden_count("f16", work) == (0, 3)
