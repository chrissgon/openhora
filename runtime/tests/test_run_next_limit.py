"""Tests of the daily limits for a run the person starts by hand (`run-next`, and `run-task` typed in a terminal): at the limit nothing
starts, the answer says which limit, and `--past-the-limit` starts that one run. A round of the service is as it was. Offline, on the
stand-in tree of test_caps_by_billing.py (no model, no container). Invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_run_next_limit.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
from test_caps_by_billing import AGENTS, API_KEY, PACKS, configure, credentials, plan_single, runs_of, seed, tree, watch_budget  # noqa: F401

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_runs = st.load("ops_runs")
daily_limit = st.load("daily_limit")
phrases = st.load("phrases")
cli = st.load("cli")

SPENT_RUNS = [("m", "subscription", None)] * 5
SPENT_USD = [("fm", "metered", 1.0)]


def business(**keys) -> dict:
    return {"business": {**AGENTS["business"], **keys}}


def the_task(tree) -> dict:
    ctx = ops_core.context(str(tree["project"]))
    return next(t for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] is not None)


def at_the_runs_limit(tree, monkeypatch) -> str:
    credentials(monkeypatch)
    plan_single(tree)
    seed(tree, SPENT_RUNS)
    return str(tree["project"])


def at_the_dollar_limit(tree, monkeypatch) -> str:
    credentials(monkeypatch, strong=[API_KEY])
    monkeypatch.setenv(API_KEY, "invented-value-never-shown")
    plan_single(tree)
    seed(tree, SPENT_USD)
    return str(tree["project"])


def start(path, verb, task_id, **keys):
    return ops.run_next(path, **keys) if verb == "run-next" else ops.run_task(path, task_id, **keys)


@pytest.mark.parametrize("verb", ["run-next", "run-task"])
@pytest.mark.parametrize("arrange, word, sentence, seeded", [
    (at_the_runs_limit, "cap: runs per day", "business has used its 5 runs of today. Nothing was started.", 5),
    (at_the_dollar_limit, "cap: usd per day", "business has used its 1.00 dollars of today. Nothing was started.", 1),
])
def test_at_a_daily_limit_a_start_by_hand_starts_nothing_and_says_which(tree, monkeypatch, verb, arrange, word, sentence, seeded):
    path = arrange(tree, monkeypatch)
    task = the_task(tree)
    out = start(path, verb, task["id"])
    assert out["ran"] is None and out["held"] is True and out["task"] == task["id"]
    assert word in out["reason"]
    key = "max_runs_per_day" if "runs" in word else "max_usd_per_day"
    assert out["said"] == f"{sentence} ({key} in docs/workbench/runtime.json; --past-the-limit)", "the way out, after the approved sentence"
    [command] = out["commands"]
    assert f" {verb} " in command and command.endswith("--past-the-limit")
    assert the_task(tree)["state"] == "ready" and len(runs_of(tree)) == seeded


@pytest.mark.parametrize("verb", ["run-next", "run-task"])
@pytest.mark.parametrize("arrange, seeded", [(at_the_runs_limit, 5), (at_the_dollar_limit, 1)])
def test_past_the_limit_starts_that_one_run_and_it_is_counted(tree, monkeypatch, verb, arrange, seeded):
    path = arrange(tree, monkeypatch)
    given = watch_budget(monkeypatch)
    out = start(path, verb, the_task(tree)["id"], past_the_limit=True)
    assert out["status"] == "ok" and len(runs_of(tree)) == seeded + 1
    assert given == [None if seeded == 5 else ops.PER_RUN_USD], "a paid run past the limit still carries the limit of one run"
    [got] = ops.agents(path)["agents"]
    assert got["runs_today"] == 6 if seeded == 5 else got["usd_today"] > 1.0


@pytest.mark.parametrize("key, strong", [("max_runs_per_day", []), ("max_usd_per_day", [API_KEY])])
def test_a_limit_of_zero_holds_a_start_by_hand(tree, monkeypatch, key, strong):
    credentials(monkeypatch, strong=strong)
    monkeypatch.setenv(API_KEY, "invented-value-never-shown")
    configure(tree, business(**{key: 0}))
    plan_single(tree)
    path = str(tree["project"])
    assert ops.run_next(path)["ran"] is None and runs_of(tree) == []
    assert ops.run_next(path, past_the_limit=True)["status"] == "ok"


def test_a_project_with_no_agents_starts_by_hand_as_before(tree, monkeypatch):
    credentials(monkeypatch)
    plan_single(tree)
    configure(tree, {})
    assert ops.run_next(str(tree["project"]))["status"] == "ok"


def test_a_stopped_agent_under_its_limit_still_runs_by_run_next(tree, monkeypatch):
    credentials(monkeypatch)
    plan_single(tree)
    configure(tree, business(enabled=False))
    assert ops.run_next(str(tree["project"]))["status"] == "ok"


def test_a_stopped_agent_at_its_limit_is_held_by_the_limit(tree, monkeypatch):
    path = at_the_runs_limit(tree, monkeypatch)
    configure(tree, business(enabled=False))
    assert "cap: runs per day" in ops.run_next(path)["reason"]


def test_past_the_limit_does_not_start_a_stopped_agent_by_run_task(tree, monkeypatch):
    path = at_the_runs_limit(tree, monkeypatch)
    configure(tree, business(enabled=False))
    out = ops.run_task(path, the_task(tree)["id"], past_the_limit=True)
    assert out["ran"] is None and out["reason"] == "stopped" and "said" not in out


def test_a_route_no_manifest_bills_starts_by_hand_as_before(tree, monkeypatch):
    credentials(monkeypatch, strong=["EXAMPLE_UNLISTED"])
    monkeypatch.setenv("EXAMPLE_UNLISTED", "invented-value-never-shown")
    configure(tree, business(max_runs_per_day=0, max_usd_per_day=0))
    plan_single(tree)
    assert ops.run_next(str(tree["project"]))["status"] == "ok"


def test_a_round_holds_the_task_as_before(tree, monkeypatch):
    path = at_the_runs_limit(tree, monkeypatch)
    out = ops.dispatch(path, wait=True)
    assert out["started"] == [] and [h["why"] for h in out["held"]] == ["cap: runs per day"]
    assert "said" not in out


def test_run_next_takes_the_next_task_of_an_agent_that_is_not_at_its_limit(tree, monkeypatch):
    other = {"pack": "other", "mode": "autonomous", "max_runs_per_day": 5, "max_usd_per_day": 1.0}
    monkeypatch.setitem(PACKS, "biz", ["demo-writes"])
    monkeypatch.setitem(PACKS, "other", ["demo-other"])
    st.skill(tree["tree"], "demo-other", "docs/workbench/state.md", "docs/business/other.md")
    configure(tree, {**AGENTS, "operations": other})
    (tree["tree"] / "flows" / "single.json").write_text(json.dumps({"flow": "single", "title": "Single", "tasks": [
        {"key": "profile", "skill": "demo-writes", "title": "Profile", "text": "write the profile."},
        {"key": "other", "skill": "demo-other", "title": "Other", "text": "write the other."}]}), encoding="utf-8")
    credentials(monkeypatch)
    plan_single(tree)
    seed(tree, SPENT_RUNS)
    ctx = ops_core.context(str(tree["project"]))
    second = [t for t in ctx["store"].tasks_list(ctx["conn"]) if t["skill"] == "demo-other"][0]
    out = ops.run_next(str(tree["project"]))
    assert out["status"] == "ok" and out["ran"] == second["id"]
    first = [t for t in ctx["store"].tasks_list(ctx["conn"]) if t["skill"] == "demo-writes"][0]
    assert out["passed_over"] == {"task": first["id"], "reason": "cap: runs per day"} and "said" not in out


def test_the_sentences_are_in_the_language_of_the_project(tree):
    cfg = {"language": "pt-BR"}
    assert phrases.text("RUN_CAP_RUNS", cfg, agent="a", limit=4) == "a já usou as 4 execuções de hoje. Nada foi iniciado."      # validate: allow english-only -- the approved Portuguese sentence
    assert phrases.text("RUN_CAP_USD", cfg, agent="a", limit="1,00") == "a já usou os 1,00 dólares de hoje. Nada foi iniciado."


@pytest.mark.parametrize("verb, more", [("run-next", []), ("run-task", ["--task", "1"])])
def test_the_terminal_takes_past_the_limit(verb, more):
    assert cli.build_parser().parse_args([verb, "--project", "p", *more, "--past-the-limit"]).f_past_the_limit is True


def test_of_two_starts_at_the_same_moment_with_one_run_left_the_second_is_told_the_limit(tree, monkeypatch):
    """The second run-next has chosen its task when the first takes the last run of the day: the check under the claim lock holds it."""
    monkeypatch.setitem(PACKS, "biz", ["demo-writes", "demo-other"])
    st.skill(tree["tree"], "demo-other", "docs/workbench/state.md", "docs/business/other.md")
    configure(tree, business(max_runs_per_day=1, max_parallel=2))
    (tree["tree"] / "flows" / "single.json").write_text(json.dumps({"flow": "single", "title": "Single", "tasks": [
        {"key": "profile", "skill": "demo-writes", "title": "Profile", "text": "write the profile."},
        {"key": "other", "skill": "demo-other", "title": "Other", "text": "write the other."}]}), encoding="utf-8")
    credentials(monkeypatch)
    plan_single(tree)
    path = str(tree["project"])
    real, first = daily_limit.of_next, []

    def of_next(ctx, requested, read_day):
        look = real(ctx, requested, read_day)

        def looked(task):
            found = look(task)
            if not first:      # the other run-next claims the other task between this one's look and its claim
                other = next(t for t in ctx["store"].tasks_list(ctx["conn"]) if t["skill"] == "demo-other")
                assert ops_core._try_lock(ctx["cfg"], f"task-{other['id']}.lock") is not None
                first.append(ops_runs._start(ops_core.context(path), other["id"], None, False))
            return found
        return looked

    monkeypatch.setattr(daily_limit, "of_next", of_next)
    second = ops.run_next(path)
    assert first[0]["run_id"], "the first runs"
    assert second["ran"] is None and second["reason"] == "cap: runs per day" and second["said"].startswith("business has used its 1 runs")
    assert len(runs_of(tree)) == 1


def test_run_next_reads_the_day_once_for_all_the_ready_tasks(tree, monkeypatch):
    monkeypatch.setitem(PACKS, "biz", ["demo-writes", "demo-other"])
    st.skill(tree["tree"], "demo-other", "docs/workbench/state.md", "docs/business/other.md")
    configure(tree, business(max_runs_per_day=0))
    (tree["tree"] / "flows" / "single.json").write_text(json.dumps({"flow": "single", "title": "Single", "tasks": [
        {"key": "profile", "skill": "demo-writes", "title": "Profile", "text": "write the profile."},
        {"key": "other", "skill": "demo-other", "title": "Other", "text": "write the other."}]}), encoding="utf-8")
    credentials(monkeypatch)
    plan_single(tree)
    read, real = [], ops_runs._agents_of_the_day
    monkeypatch.setattr(ops_runs, "_agents_of_the_day", lambda *a: read.append(1) or real(*a))
    assert ops.run_next(str(tree["project"]))["ran"] is None and len(read) == 1


NONE_SET = [("max_runs_per_day", [], "business has no runs a day in the settings. Nothing was started.",
             "business não tem execuções por dia nas configurações. Nada foi iniciado."),  # validate: allow english-only -- an approved Portuguese sentence
            ("max_usd_per_day", [API_KEY], "business has no dollars a day in the settings. Nothing was started.",
             "business não tem dólares por dia nas configurações. Nada foi iniciado.")]  # validate: allow english-only -- an approved Portuguese sentence


@pytest.mark.parametrize("written", [True, False], ids=["written-zero", "not-written"])
@pytest.mark.parametrize("key, strong, english, portuguese", NONE_SET, ids=["runs", "dollars"])
def test_a_limit_of_zero_is_said_as_none_in_the_settings(tree, monkeypatch, written, key, strong, english, portuguese):
    credentials(monkeypatch, strong=strong)
    monkeypatch.setenv(API_KEY, "invented-value-never-shown")
    entry = business(**{key: 0})
    if not written:
        del entry["business"][key]
    configure(tree, entry)
    plan_single(tree)
    out = ops.run_next(str(tree["project"]))
    assert out["said"] == f"{english} ({key} in docs/workbench/runtime.json; --past-the-limit)"
    word = "RUN_CAP_RUNS_NONE" if "runs" in key else "RUN_CAP_USD_NONE"
    assert phrases.text(word, {"language": "pt-BR"}, agent="business") == portuguese
