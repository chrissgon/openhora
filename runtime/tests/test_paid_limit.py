"""The account's limit in a paid step (API-B7): one press is one start of the model. The lab's own loop waits for the account and starts
the run again with the whole amount; for the web search, the explanation and the director it must not: a start after a pause ends the step,
and an account already paused is refused with nothing sent. Offline: the real `lab.run_skill` with the stand-in adapter of
runtime/tests/standin_tree.py, driven from each operation.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_paid_limit.py
"""
from __future__ import annotations

import contextlib
import json
import time
from pathlib import Path

import pytest

import standin_tree as st
from media_kit import ops, ops_core, world  # noqa: F401  (the fixture)
from test_confirm_bound import BY_NAME, run_rows
from test_token_budget_stop import REACHED, meters

lab = st.load("lab")
ops_contained = st.load("ops_contained")
ops_runs = st.load("ops_runs")
phrases = st.load("phrases")

REAL_EXECUTE = ops_contained.execute
REAL_REPORTED_USAGE = lab.reported_usage
PAID = ("WebSearch", "ScanExplain", "ExplainRender", "Direct")
# What each step says of a run that failed: it did not finish. None of them speaks of the account's limit.
NOT_FINISHED = {"WebSearch": "VID_WEB_FAILED", "ScanExplain": "VID_SCAN_EXPLAIN_FAILED", "ExplainRender": "VID_SCAN_EXPLAIN_FAILED",
                "Direct": "VID_DIRECT_FAILED"}


def paid(name, world, monkeypatch):
    """The case of test_confirm_bound.py with the run itself put back: the model is the stand-in adapter `h`."""
    case = BY_NAME[name](world, monkeypatch)
    monkeypatch.setattr(ops_contained, "execute", REAL_EXECUTE)
    case.routing.update(model="m", adapter="h")
    case.adapter = Path(world["tree"]) / "adapters" / "h"
    case.pause = Path(world["tmp"]) / "locks" / "pause-h.json"
    looked = []

    monkeypatch.setattr(ops_runs, "_key_in_environment", lambda routing, keys: contextlib.nullcontext())

    def sleep(seconds):      # a wait that would hold the step ends the test, not the machine
        looked.append(seconds)
        assert len(looked) < 500, "the step waits for the account"
        time.sleep(0.01)
    monkeypatch.setattr(lab.load(), "PAUSE_SLEEP", sleep)
    return case


def rows(case) -> list:
    ctx = ops_core.context(case.world["path"])
    return ctx["store"].runs_since(ctx["conn"], "2000-01-01T00:00:00Z")


def slow_trial(monkeypatch, delay, after=None):
    """The lab's trial call of a paused account as a container makes it: its process starts only after a while."""
    kit = lab.load()
    real = kit.probe_call

    def probe(*args):
        time.sleep(delay)
        answered = real(*args)
        if after is not None:
            after()
        return answered
    monkeypatch.setattr(kit, "probe_call", probe)
    monkeypatch.setattr(lab, "PAUSE_LOOK_SECONDS", 0.05)


def pause_now(case):
    """The account paused by some other run, as the kit writes it."""
    path = Path(lab.load().pause_path("h"))
    assert path == case.pause
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"key": "h", "since": time.time(), "until": None, "what": "a test"}), encoding="utf-8")


def sentence(case, key):
    return phrases.text(key, ops_core.context(case.world["path"])["cfg"])


def refusal(case, hash):      # noqa: A002
    with pytest.raises(ops_core.OpsError) as caught:
        case.press(hash)
    return str(caught.value)


def free(case):
    with ops_core._route_lock(ops_core.context(case.world["path"])["cfg"]):
        return True


@pytest.mark.parametrize("name", PAID)
def test_a_limit_met_in_a_paid_run_ends_the_step_after_one_start(world, monkeypatch, name):
    case = paid(name, world, monkeypatch)
    shown = case.call()["sha256"]
    st.fail(case.adapter, "limit", 9)
    said = refusal(case, shown)
    assert len(st.calls(case.adapter)) == 1, ("one start, one amount", said)
    assert sentence(case, "VID_LIMIT_SPENT") in said, said
    assert case.pause.is_file(), "the pause stays set for everybody else"
    assert free(case) and run_rows(world) == 1
    assert [row["attempts"] for row in rows(case)] == [1], "a limit met after the start is one attempt: it is not proof that nothing was spent"


@pytest.mark.parametrize("name", PAID)
def test_a_paid_run_stopped_at_the_token_budget_is_started_once(world, monkeypatch, name):
    """Issue 1572: the same 429 as an exhausted account, with the key proxy's count at the budget: an ordinary failure, not tried again."""
    case = paid(name, world, monkeypatch)
    shown = case.call()["sha256"]
    st.fail(case.adapter, "limit", 9)
    meters(monkeypatch, *[REACHED] * 9)
    said = refusal(case, shown)
    assert len(st.calls(case.adapter)) == 1, ("one start, one amount", said)
    assert sentence(case, NOT_FINISHED[name]) in said, said
    assert not case.pause.exists() and not (case.adapter / "probes.txt").exists()
    assert free(case) and run_rows(world) == 1


@pytest.mark.parametrize("name", PAID)
def test_a_run_ended_by_the_limit_keeps_the_count_of_what_it_spent(world, monkeypatch, name):
    """The attempt that met the limit was set aside with its own figures (100 tokens, 0.01 dollars, the stand-in's): they are recorded."""
    case = paid(name, world, monkeypatch)
    monkeypatch.setattr(lab, "reported_usage", REAL_REPORTED_USAGE)      # the cases' worlds replace it
    case.routing.update(billing="metered")
    shown = case.call()["sha256"]
    st.fail(case.adapter, "limit", 9)
    refusal(case, shown)
    assert [(row["tokens"], row["cost_usd"]) for row in rows(case)] == [(100, 0.01)]


@pytest.mark.parametrize("name", PAID)
def test_an_account_already_paused_is_refused_at_once_with_nothing_sent(world, monkeypatch, name):
    case = paid(name, world, monkeypatch)
    shown = case.call()["sha256"]
    monkeypatch.setattr(lab.load(), "PROBE_SECONDS", 600)
    pause_now(case)
    began = time.monotonic()
    said = refusal(case, shown)
    assert time.monotonic() - began < 20
    assert st.calls(case.adapter) == [] and not (case.adapter / "probes.txt").exists()
    assert sentence(case, "VID_LIMIT_BEFORE") in said, said
    assert case.pause.is_file() and free(case) and not lab.LAB.STOPPING.is_set()


def test_a_paused_account_whose_trial_is_due_and_succeeds_runs_the_step(world, monkeypatch):
    """The pause ends the way it always did (one small trial call), so that a paid step does not stay refused for ever."""
    case = paid("WebSearch", world, monkeypatch)
    shown = case.call()["sha256"]
    pause_now(case)
    with pytest.raises(ops_core.OpsError):      # the stand-in writes no answer file: the run is made and its answer refused
        case.press(shown)
    assert len(st.calls(case.adapter)) == 1 and (case.adapter / "probes.txt").is_file() and not case.pause.exists()


def test_a_trial_that_takes_longer_than_the_look_is_let_end_and_lifts_the_pause(world, monkeypatch):
    """The trial's process starts after the run's network and key proxy are up: the look never stops the lab while it runs."""
    case = paid("WebSearch", world, monkeypatch)
    shown = case.call()["sha256"]
    pause_now(case)
    slow_trial(monkeypatch, 0.4)
    with pytest.raises(ops_core.OpsError):      # the stand-in writes no answer file: the run is made and its answer refused
        case.press(shown)
    assert (case.adapter / "probes.txt").is_file() and not case.pause.exists()
    assert len(st.calls(case.adapter)) == 1


def test_a_stop_that_arrives_during_the_look_is_not_wiped_out(world, monkeypatch):
    case = paid("WebSearch", world, monkeypatch)
    shown = case.call()["sha256"]
    pause_now(case)
    slow_trial(monkeypatch, 0.4, after=lab.load().STOPPING.set)      # the person stops it while the trial runs
    with pytest.raises(ops_core.OpsError):
        case.press(shown)
    assert st.calls(case.adapter) == []


def test_a_stop_while_the_look_waits_on_a_pause_that_another_process_lifts_starts_nothing(world, monkeypatch):
    case = paid("WebSearch", world, monkeypatch)
    shown = case.call()["sha256"]
    monkeypatch.setattr(lab.load(), "PROBE_SECONDS", 600)
    monkeypatch.setattr(lab, "PAUSE_LOOK_SECONDS", 0.05)
    pause_now(case)

    def sleep(seconds):      # while the wait sleeps: the person stops the step and another process lifts the pause
        time.sleep(0.3)
        lab.load().STOPPING.set()
        case.pause.unlink(missing_ok=True)
    monkeypatch.setattr(lab.load(), "PAUSE_SLEEP", sleep)
    with pytest.raises(ops_core.OpsError):
        case.press(shown)
    assert st.calls(case.adapter) == []


def test_a_look_that_ends_by_something_that_is_no_exception_starts_nothing(world, monkeypatch):
    case = paid("WebSearch", world, monkeypatch)
    shown = case.call()["sha256"]

    def ends(key, probe=None):
        raise SystemExit(3)
    monkeypatch.setattr(lab.load(), "wait_while_paused", ends)
    said = refusal(case, shown)
    assert st.calls(case.adapter) == [] and sentence(case, "VID_LIMIT_BEFORE") in said, said


def test_a_refusal_for_a_paused_account_uses_none_of_the_days_searches(world, monkeypatch):
    case = paid("WebSearch", world, monkeypatch)
    monkeypatch.setattr(lab.load(), "PROBE_SECONDS", 600)
    pause_now(case)
    before = case.call()["message"]
    refusal(case, case.call()["sha256"])
    assert case.call()["message"] == before, "the searches left today"
    assert run_rows(world) == 1, "the run row is kept: its confirm is spent"


def test_a_limit_met_after_the_start_uses_one_of_the_days_searches(world, monkeypatch):
    case = paid("WebSearch", world, monkeypatch)
    before = case.call()["message"]
    st.fail(case.adapter, "limit", 9)
    refusal(case, case.call()["sha256"])
    assert case.call()["message"] != before


@pytest.mark.parametrize("language, parts", [("en", ("did not start", "nothing of yours was sent")),
                                             ("pt-BR", ("não começou", "nada seu foi enviado"))])      # validate: allow english-only -- the pt-BR sentence a paused account must say
def test_the_sentence_of_a_paused_account_stays_true_after_the_trial_call(language, parts):
    said = phrases.text("VID_LIMIT_BEFORE", {"language": language})
    assert all(part in said for part in parts), said
    assert "Nothing was sent" not in said and "spent" not in said and "gasto" not in said, said


def test_a_paused_account_met_on_the_directors_second_run_says_that_money_may_be_spent(world, monkeypatch):
    case = BY_NAME["Direct"](world, monkeypatch)
    calls = []

    def execute(*args, **kw):
        calls.append(1)
        if len(calls) == 1:      # a run that was made and failed: the press goes on to the next
            return {"status": "failed", "failure": {"kind": "adapter"}, "counts": {"attempts": 1}, "timing": {}, "image_digest": None}
        refused = ops_core.OpsError("limit_before: paused", 3)
        refused.lab_kind = "limit_before"
        raise refused
    monkeypatch.setattr(ops_contained, "execute", execute)
    said = refusal(case, case.call()["sha256"])
    assert len(calls) == 2 and sentence(case, "VID_LIMIT_SPENT") in said, said
