"""Tests of the sentence a person reads when a task reached the most one task may use (issue 1590, package 4): in English and Portuguese, with
the amount at a stop in dollars and without one at a stop in tokens, and with the number of files its last start had written. The run is the
lab's own with a stand-in adapter; offline (no model, no container). Invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_limit_sentence.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
from test_money_stop import boxes, count  # noqa: F401  (the fixture of a stand-in model with a price and a ceiling)
from test_ops_flows import world  # noqa: F401  (the fixture of the flows' tests)
from test_token_budget_stop import REACHED, meters, plan_starts, run_task, starts

lab = st.load("lab")
ops_runs = st.load("ops_runs")
phrases = st.load("phrases")
refusal_note = st.load("refusal_note")

# The maintainer's words of 2026-12-28: the text, and the amount in brackets; the two are never changed without a new yes.
EN = ("This task stopped because it reached the most that one task may use{amount}. It did not finish, and nothing entered your project.{files} "
      "If you start it again as it is, it will probably stop at the same point. Try asking for a smaller part of the work.")
PT = ("Esta tarefa parou porque chegou ao máximo que uma tarefa pode usar{amount}. Ela não terminou, e nada entrou no seu projeto.{files} "  # validate: allow english-only -- the approved Portuguese sentence, compared word for word
      "Se você começar de novo do mesmo jeito, ela provavelmente vai parar no mesmo ponto. Tente pedir uma parte menor do trabalho.")  # validate: allow english-only -- the approved Portuguese sentence, compared word for word
FILES_EN, FILES_PT = " Unfinished files it had written, kept apart: 2.", " Arquivos incompletos que ela tinha escrito, guardados à parte: 2."  # validate: allow english-only -- the approved Portuguese sentence, compared word for word


def writes(world, *files):
    """The stand-in adapter also leaves these files in the copy: a folder of the copy is its --cwd."""
    path = world["adapter"] / "run-prompt.sh"
    lines = "".join(f'mkdir -p "$4/$(dirname {f})"; echo made > "$4/{f}"\n' for f in files)
    path.write_text(path.read_text(encoding="utf-8").replace("echo start >>", lines + "echo start >>", 1), encoding="utf-8")


def both(out):
    """What is stored, and what a Portuguese reader is told."""
    stored = out["failure"]["reason"]
    row = {"id": 1, "state": "failed", "note": stored}
    said = refusal_note.note(row, tag="pt-BR")
    with phrases.scope("pt-BR"):
        assert refusal_note.whole([{**row, "note": said}]) == {1: said.rstrip(".")}      # the short answer about the state says it whole
    assert refusal_note.whole([row]) == {1: stored.rstrip(".")}
    return stored, said


def test_a_stop_in_dollars_says_the_amount_and_the_files(world, monkeypatch, boxes):  # noqa: F811
    plan_starts(world, "429", "ok")
    writes(world, "docs/one.md", "docs/new/two.md", "__pycache__/three.pyc")
    meters(monkeypatch, count(1.0, refused=1, cache_write=260_000))
    assert both(run_task(world)) == (EN.format(amount=" (1.00 USD)", files=FILES_EN), PT.format(amount=" (US$ 1,00)", files=FILES_PT))
    assert not (world["project"] / "docs" / "one.md").exists()


def test_a_stop_in_dollars_with_no_file_says_nothing_of_files(world, monkeypatch, boxes):  # noqa: F811
    plan_starts(world, "none", "ok")
    meters(monkeypatch, count(1.0, refused=1, cache_write=260_000))
    assert both(run_task(world)) == (EN.format(amount=" (1.00 USD)", files=""), PT.format(amount=" (US$ 1,00)", files=""))


@pytest.mark.parametrize("files", [(), ("a.md", "b.md")])
def test_a_stop_in_tokens_has_no_amount(world, monkeypatch, boxes, files):  # noqa: F811
    monkeypatch.setattr(lab, "upstream_prices", lambda model: None)
    plan_starts(world, "429", "ok")
    writes(world, *files)
    meters(monkeypatch, REACHED)
    assert both(run_task(world)) == (EN.format(amount="", files=FILES_EN if files else ""), PT.format(amount="", files=FILES_PT if files else ""))


MARK = {"type": "result", "subtype": "error_max_budget_usd", "is_error": True, "errors": ["Reached maximum budget ($1.00)"]}      # what claude 2.1.309 leaves
BELOW = {"cache_write": 240_000}      # 0.96 dollars: 96% of the ceiling


def stops_itself(world, monkeypatch, raw=MARK):
    """The adapter's manifest names the mark of the tool, as the committed one does, and its result file holds `raw`."""
    manifest = json.loads((st.REPO / "adapters" / "claude-code" / "adapter.json").read_text(encoding="utf-8"))
    (world["adapter"] / "adapter.json").write_text(json.dumps({"cost_stop_marker": manifest["cost_stop_marker"]}), encoding="utf-8")
    (world["adapter"] / "raw.json").write_text(json.dumps(raw), encoding="utf-8")


@pytest.mark.parametrize("word", ["none", "timeout"])
def test_a_crash_or_a_timeout_near_the_limit_does_not_read_as_the_limit(world, monkeypatch, boxes, word):  # noqa: F811
    plan_starts(world, word, "ok")
    meters(monkeypatch, count(1.0, **BELOW))
    stored = run_task(world, timeout_seconds=1 if word == "timeout" else 60)["failure"]["reason"]
    assert "the most that one task may use" not in stored and (stored.endswith(lab.NOT_ALLOWED) or stored == phrases.en("TASK_TIME_STOPPED"))


@pytest.mark.parametrize("earlier", [0, 1])
def test_a_tool_that_says_it_stopped_at_its_amount_ends_the_run_with_the_sentence(world, monkeypatch, boxes, earlier):  # noqa: F811
    plan_starts(world, *["none"] * earlier, "429", "ok")
    stops_itself(world, monkeypatch)
    meters(monkeypatch, *[count(1.0, cache_write=10_000)] * earlier, count(1.0, **({"cache_write": 230_000} if earlier else BELOW)))
    out = run_task(world)
    assert both(out)[0] == EN.format(amount=" (1.00 USD)", files="") and starts(world) == earlier + 1


def test_a_tool_that_stops_itself_on_the_last_start_gives_the_sentence_too(world, monkeypatch, boxes):  # noqa: F811
    """The retries are spent, so no new start is asked for and no rule about what is left is met."""
    plan_starts(world, "none", "none", "429")
    stops_itself(world, monkeypatch)
    meters(monkeypatch, *[count(1.0, cache_write=1000)] * 2, count(1.0, cache_write=1000))
    assert run_task(world)["failure"]["reason"] == EN.format(amount=" (1.00 USD)", files="") and starts(world) == 3


def test_the_words_of_the_tool_inside_a_reply_are_no_stop(world, monkeypatch, boxes):  # noqa: F811
    plan_starts(world, "429", "ok")
    stops_itself(world, monkeypatch, {"type": "result", "subtype": "success", "result": json.dumps(MARK)})
    meters(monkeypatch, count(1.0, cache_write=1000))
    assert run_task(world)["status"] == "ok" and starts(world) == 2


def test_the_mark_is_the_one_of_the_pinned_tool():
    manifest = json.loads((st.REPO / "adapters" / "claude-code" / "adapter.json").read_text(encoding="utf-8"))
    assert manifest["cost_stop_marker"] in json.dumps(MARK)


@pytest.mark.parametrize("own", [None, 1])
def test_the_dollars_come_before_the_time_limit_that_ended_the_run_after_them(world, monkeypatch, boxes, own):  # noqa: F811
    plan_starts(world, "timeout", "ok")
    meters(monkeypatch, count(1.0, refused=4, cache_write=260_000))
    out = run_task(world, timeout_seconds=1, **({"max_cost_usd": own} if own else {}))
    assert out["failure"]["kind"] == "timeout"
    assert out["failure"]["reason"] == (phrases.en("TASK_COST_STOPPED").format(spent="1.04", limit="1.00") if own else EN.format(amount=" (1.00 USD)", files=""))


@pytest.mark.parametrize("own", [None, 1])
def test_the_dollars_are_the_reason_also_when_one_answer_could_not_be_counted(world, monkeypatch, boxes, own):  # noqa: F811
    plan_starts(world, "none", "ok")
    meters(monkeypatch, {**count(1.0, refused=1, cache_write=260_000), "unknown_responses": 1})
    reason = run_task(world, **({"max_cost_usd": own} if own else {"timeout_seconds": 60}))["failure"]["reason"]
    assert reason == (phrases.en("TASK_COST_STOPPED").format(spent="1.00", limit="1.00") if own else EN.format(amount=" (1.00 USD)", files=""))


@pytest.mark.parametrize("budget, said", [(0.37, False), (0.5, True)])
def test_what_is_left_of_a_day_is_not_the_most_one_task_may_use(world, monkeypatch, boxes, budget, said):  # noqa: F811
    """0.50 is the limit of any run on a paid key; less than that is what is left of the agent's day, which has a sentence of its own (leftovers-4)."""
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: budget)
    plan_starts(world, "none", "ok")
    meters(monkeypatch, count(budget, refused=1, cache_write=130_000))
    stored, told = both(run_task(world))
    assert stored == (EN.format(amount=" (0.50 USD)", files="") if said else phrases.en("TASK_DAY_MONEY")) and starts(world) == 1
    assert said or told == phrases.text("TASK_DAY_MONEY", {"language": "pt-BR"}) != stored


def test_the_tasks_own_limit_is_named_when_what_is_left_of_the_day_is_the_same_amount(world, monkeypatch, boxes):  # noqa: F811
    """Else the person raises the amount of the day and the task stops at the same point."""
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: 0.37)
    plan_starts(world, "none", "ok")
    meters(monkeypatch, count(0.37, refused=1, cache_write=100_000))
    assert run_task(world, max_cost_usd=0.37)["failure"]["reason"] == phrases.en("TASK_COST_STOPPED").format(spent="0.40", limit="0.37")


@pytest.mark.parametrize("own, budget, ceiling, per_run, day", [
    (None, 0.37, 2.0, 0.5, True), (None, 0.5, 2.0, 0.5, False), (None, 0.5, 0.5, 0.6, False), (None, None, 2.0, 0.5, False), (None, 3.0, 2.0, 5.0, False), (0.2, 0.37, 2.0, 0.5, False), (1.0, 0.37, 2.0, 0.5, True)])
def test_which_limit_is_what_is_left_of_a_day(own, budget, ceiling, per_run, day):
    assert ops_runs.task_limits({"max_cost_usd": own}, budget, ceiling, per_run)["day"] is day


def test_a_text_that_is_not_exactly_the_sentence_is_shown_as_it_is():
    stored = EN.format(amount=" (2.00 USD)", files=FILES_EN)
    for other in (stored.replace("2.00", "much"), stored.replace(": 2.", ": -2."), stored.replace(": 2.", ": 0."), stored + " And more."):
        assert refusal_note.note({"id": 1, "state": "failed", "note": other}, tag="pt-BR") == other
