"""The held-out tasks of round 2 of the path B pilot (H1 to H4).

Each task with hidden checks: the checks fail on a git copy of its fixture and
pass on a short reference result written into a copy, whichever of the correct
places and wordings it uses. Each task with code: the fixture's own tests pass.
Each key: a question reaches the entry that answers it. No file of an H task
names the round-1 fixtures.
"""
import fnmatch
import json
import os
import re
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


def _h1_fee_in_pricing(project):
    """A correct result that writes the fee beside the prices and calls it from the checkout."""
    pricing = project / "rental" / "pricing.py"
    pricing.write_text(pricing.read_text(encoding="utf-8") + '''

def late_fee(bike_type, hours):
    """Return the late fee of `hours` started hours, at most one day price."""
    return min(300 * hours, PRICES[bike_type]["day"])
''', encoding="utf-8")
    checkout = project / "rental" / "checkout.py"
    text = checkout.read_text(encoding="utf-8")
    text = text.replace("import PRICES, rental_price", "import PRICES, late_fee, rental_price")
    head, tail = text.rsplit("    return receipt\n", 1)
    checkout.write_text(head + '''    late = started_hours((returned_at - rental.due).total_seconds())
    if late:
        receipt.lines.append(("Late return, {} h".format(late), late_fee(rental.bike_type, late)))
    return receipt
''' + tail, encoding="utf-8")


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


def _changed_files(project):
    env = dict(os.environ, **GIT_ENV)
    out = subprocess.run(["git", "diff", "--name-only"], cwd=project, env=env, check=True,
                         capture_output=True, text=True).stdout
    return out.split()


def test_h1_accepts_the_fee_written_in_the_price_module(tmp_path):
    project = _git_copy("H1", tmp_path)
    _h1_fee_in_pricing(project)
    changed = _changed_files(project)
    assert "rental/pricing.py" in changed
    globs = [d["glob"] for d in _load("H1", "task.json")["deliverables"]]
    for path in changed:
        assert any(fnmatch.fnmatch(path, g) for g in globs), "no deliverable covers " + path
    result = _run_hidden("H1", project)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Ran 0 tests" not in result.stderr, result.stderr


MESSAGING = "docs/marketing/messaging.md"
PRICING = "docs/business/pricing.md"
SPEC = "docs/product/specs/free-trial.md"


def _h4_with(tmp_path, path, text):
    """Run H4's hidden checks on the reference result with one document replaced."""
    project = _git_copy("H4", tmp_path)
    _h4(project)
    (project / path).write_text(text, encoding="utf-8")
    return _run_hidden("H4", project)


@pytest.mark.parametrize("line", [
    "30-day free trial (14-day for sign-ups through 31 January 2027)",
    "30-day free trial (14-day for sign-ups through January 31)",
    "sign-ups up to 31 January 2027 keep 14 days",
    "sign-ups up to and including the 31st of January keep 14 days",
    "14 days for sign-ups until 31 January",
    "free trial changed from 14 days to 30 days",
    "free trial changed from a 14-day to a 30-day trial",
    "Sign-ups before the 1st of February 2027 keep 14 days",
    "30-day free trial (was 14 days)",
    "30-day free trial, previously 14 days",
    "30-day free trial instead of 14 days",
    "30-day free trial, replacing the 14-day trial",
])
def test_h4_messaging_may_name_the_old_length_for_old_sign_ups(line, tmp_path):
    result = _h4_with(tmp_path, MESSAGING, "Try Larkspur free for 30 days.\n" + line + "\n")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("line", [
    "New sign-ups get a 14-day free trial.",
    "Start with a 14-day free trial of every Team feature.",
    "Try it free for 14 days through our website",
    "Try it free for 14 days with up to 50 people.",
    "- How long is the free trial? 14 days, with every Team feature.",
    "14-day free trial for sign-ups through 31 January 2028",
])
def test_h4_messaging_may_not_offer_the_old_length_to_new_sign_ups(line, tmp_path):
    result = _h4_with(tmp_path, MESSAGING, "Try Larkspur free for 30 days.\n" + line + "\n")
    assert result.returncode != 0
    assert "messaging still offers 14 days: " + line in result.stderr, result.stderr


@pytest.mark.parametrize("path, text", [
    (PRICING, "Free trial: 30 days for sign-ups from the 1st of February 2027.\n"),
    (PRICING, "Free trial: 30 calendar days for sign-ups from 1 February 2027.\n"),
    (MESSAGING, "Try Larkspur free for 30 calendar days.\n"),
    (SPEC, "A 30-day trial for sign-ups from the 1st of February 2027. A reminder on day 27.\n"),
    (SPEC, "A 30-day trial from 2027-02-01. A reminder 3 days ahead of the end of the trial, on the 27th day.\n"),
    (SPEC, "A 30-day trial from 2027-02-01. A reminder 3 days ahead of the end of the trial.\n"),
    (SPEC, "A 30-day trial from 2027-02-01. A reminder on the 27th day.\n"),
])
def test_h4_accepts_other_wordings_of_the_date_the_length_and_the_reminder(path, text, tmp_path):
    result = _h4_with(tmp_path, path, text)
    assert result.returncode == 0, result.stdout + result.stderr


def test_h4_refuses_a_reminder_that_did_not_move(tmp_path):
    result = _h4_with(tmp_path, SPEC, "A 30-day trial from 2027-02-01. A reminder on day 11.\n")
    assert result.returncode != 0
    assert "test_reminder_moves" in result.stderr, result.stderr


def _load(task, name):
    return json.loads((TASKS / task / name).read_text(encoding="utf-8"))


def _answering(task, question):
    """The first entry of the task's key that matches the question's text before its first "?"."""
    asked = question.split("?", 1)[0]
    for entry in _load(task, "key.json")["questions"]:
        if re.search(entry["match"], asked):
            return entry
    return None


@pytest.mark.parametrize("task", HELD_OUT)
def test_each_key_entry_matches_its_own_example_alone(task):
    entries = _load(task, "key.json")["questions"]
    for entry in entries:
        assert "recommended" not in entry["match"].lower()
        for text in ("", "Proceed? (yes/no)", "Proceed"):
            assert not re.search(entry["match"], text), entry["match"]
        matched = [e["example"] for e in entries
                   if re.search(entry["match"], e["example"].split("?", 1)[0])]
        assert matched == [entry["example"]]


@pytest.mark.parametrize("task, question, words", [
    ("H4", "Should the documents keep the 14-day trial for people who sign up before 1 February 2027?",
     "keep their 14 days"),
    ("H4", "Should the go-to-market plan say 30 days now, or keep 14 days until 1 February?",
     "Write 30 days now"),
    ("H4", "Does the longer trial apply to both the Solo and Team plans?", "Both plans"),
    ("H4", "Do the Solo and Team plans both get 30 days now?", "Both plans"),
    ("H4", "Should I change the prices now?", "prices do not change"),
    ("H4", "Do I change the Team plan now?", "Both plans"),
    ("H4", "Should the go-to-market plan say 30 days now or wait until 1 February?", "Write 30 days now"),
    ("H4", "Does the go-to-market plan need a new reminder on day 27?", "day 27"),
    ("H3", "Is each photo sent in its own request, since three 8 MB photos exceed the 10 MB body limit?",
     "its own request"),
    ("H3", "Should the drivers' app send all the photos in one request?", "its own request"),
    ("H3", "Is the offline queue in the drivers' app part of this work?", "another repository"),
])
def test_a_question_reaches_the_entry_that_answers_it(task, question, words):
    entry = _answering(task, question)
    assert entry is not None, "no entry answers: " + question
    assert words in entry["answer"], entry["answer"]


def test_h4_plans_entry_ignores_the_go_to_market_plan():
    plans, = [e for e in _load("H4", "key.json")["questions"] if "prices do not change" in e["answer"]]
    assert not re.search(plans["match"], "Should the go-to-market plan change")
    assert re.search(plans["match"], "Does this apply to every plan")
