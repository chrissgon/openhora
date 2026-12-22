"""The held-out tasks of round 2 of the path B pilot (H1 to H4).

Each task with hidden checks: the checks fail on a git copy of its fixture and
pass on a short reference result written into a copy. Each task with code: the
fixture's own tests pass. No file of an H task names the round-1 fixtures.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TASKS = ROOT / "evals" / "pilots" / "path-b" / "round-2" / "tasks"
HELD_OUT = sorted(p.name for p in TASKS.glob("H*") if p.is_dir())
WITH_HIDDEN = [t for t in HELD_OUT if (TASKS / t / "hidden").is_dir()]
WITH_CODE = [t for t in HELD_OUT if (TASKS / t / "fixture" / "tests").is_dir()]
FORBIDDEN = ("Crumb", "crumbandco", "Fernleaf", "fernleaf")
GIT_ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def _git_copy(task, tmp_path):
    project = tmp_path / "project"
    shutil.copytree(TASKS / task / "fixture", project)
    env = dict(os.environ, **GIT_ENV)
    for args in (
        ["init", "-q"],
        ["add", "-A"],
        ["-c", "user.name=Pilot Person", "-c", "user.email=pilot@example.example",
         "-c", "commit.gpgsign=false", "commit", "-q", "-m", "fixture"],
    ):
        subprocess.run(["git", *args], cwd=project, env=env, check=True)
    return project


def _unittest(project, folder):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", folder, "-t", "."],
        cwd=project, env=env, capture_output=True, text=True,
    )


def _run_hidden(task, project):
    shutil.copytree(TASKS / task / "hidden", project / "hidden")
    return _unittest(project, "hidden")


def _h1(project):
    checkout = project / "rental" / "checkout.py"
    checkout.write_text(checkout.read_text(encoding="utf-8") + '''

_close_booked = close_rental


def close_rental(rental, returned_at):
    receipt = _close_booked(rental, returned_at)
    late = started_hours((returned_at - rental.due).total_seconds())
    if late:
        fee = min(300 * late, PRICES[rental.bike_type]["day"])
        receipt.lines.append(("Late return, {} h".format(late), fee))
    return receipt
''', encoding="utf-8")


def _h4(project):
    docs = project / "docs"
    (docs / "business" / "pricing.md").write_text("Free trial: 30 days for sign-ups from 1 February 2027.\n")
    (docs / "business" / "gtm.md").write_text("Try every Team feature free for 30 days.\n")
    (docs / "marketing" / "messaging.md").write_text("Try Larkspur free for 30 days. No card needed.\n")
    (docs / "product" / "specs" / "free-trial.md").write_text(
        "REQ-1: a 30-day trial for sign-ups from 2027-02-01.\nREQ-3: a reminder on day 27.\n"
    )


REFERENCE = {"H1": _h1, "H4": _h4}


def test_the_four_held_out_tasks_exist():
    assert HELD_OUT == ["H1", "H2", "H3", "H4"]


@pytest.mark.parametrize("task", WITH_HIDDEN)
def test_hidden_checks_fail_on_the_fixture(task, tmp_path):
    result = _run_hidden(task, _git_copy(task, tmp_path))
    assert result.returncode != 0, result.stdout + result.stderr
    assert "Ran 0 tests" not in result.stderr, result.stderr


@pytest.mark.parametrize("task", WITH_HIDDEN)
def test_hidden_checks_pass_on_a_reference_result(task, tmp_path):
    project = _git_copy(task, tmp_path)
    REFERENCE[task](project)
    result = _run_hidden(task, project)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Ran 0 tests" not in result.stderr, result.stderr


@pytest.mark.parametrize("task", WITH_CODE)
def test_the_fixture_tests_pass_on_the_fixture(task, tmp_path):
    result = _unittest(_git_copy(task, tmp_path), "tests")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Ran 0 tests" not in result.stderr, result.stderr


@pytest.mark.parametrize("task", HELD_OUT)
def test_no_file_names_the_round_one_fixtures(task):
    for path in sorted((TASKS / task).rglob("*")):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            for word in FORBIDDEN:
                assert word not in text, "{} names {}".format(path.relative_to(ROOT), word)
