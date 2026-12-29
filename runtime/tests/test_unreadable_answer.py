"""Tests of a run whose key proxy could not read an answer of the provider and refused every later request of it (issue 1573): that refusal
is a 429 of the proxy's own, never an exhausted account. It pauses nothing and counts as one try, on every adapter, in the task runtime and
in the lab's own test of a skill, while an account that is really exhausted still pauses. The run is the lab's own (evals/run_attempts.py)
with a stand-in adapter; the count is the one the real key proxy classes write. Offline (no model, no container). Invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_unreadable_answer.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
from test_money_stop import PRICE, boxes  # noqa: F401
from test_ops_flows import world  # noqa: F401  (the fixture of the flows' tests)
from test_token_budget_stop import BELOW, BUDGET, key_proxy, meters, paused, plan_starts, run_task, starts

lab = st.load("lab")
ops = st.load("ops")
phrases = st.load("phrases")


def unread(refused: int = 11, usd=None) -> dict:
    """What the real key proxy writes when it could not read one answer and then turned away `refused` requests, as forward() does."""
    proxy = key_proxy()
    given = {"run": "r", "model": "m", "budget": BUDGET}
    meter = proxy.Meter(**given) if usd is None else proxy.MoneyMeter(**given, usd=usd, prices={"m": PRICE})
    ticket = meter.admit(1, "/v1/messages", "m")
    meter.add_unknown("/v1/messages", "the stream carried an error event", ticket)
    meter.release(1, ticket)
    for _ in range(refused):
        assert meter.uncountable()
        meter.refuse("uncountable")
    return meter.snapshot()


def markers(adapter: str) -> list:
    return json.loads((st.REPO / "adapters" / adapter / "eval.json").read_text(encoding="utf-8"))["account_limit"]


ADAPTERS = pytest.mark.parametrize("adapter, word", [("claude-code", "429"), ("agents-dir", "none")])


@ADAPTERS
def test_a_refusal_for_an_answer_that_cannot_be_read_pauses_nothing_and_counts_as_one_try(world, tmp_path, monkeypatch, adapter, word):  # noqa: F811
    plan_starts(world, word, "ok", markers=markers(adapter))
    meters(monkeypatch, unread(), BELOW)
    with lab.session():
        out = lab.run_skill("demo-asks", "please\n", [], str(tmp_path / "data" / "run"))
    assert out["status"] == "ok" and starts(world) == 2 and not paused(world, tmp_path)
    assert (out["counts"]["attempts"], out["counts"]["adapter_failures"], out["counts"]["pauses"]) == (2, 1, 0)


@ADAPTERS
def test_it_is_tried_no_more_often_than_any_other_failure_of_the_adapter(world, tmp_path, monkeypatch, adapter, word):  # noqa: F811
    plan_starts(world, *[word] * 6, "ok", markers=markers(adapter))
    meters(monkeypatch, *[unread()] * 6)
    with lab.session():
        out = lab.run_skill("demo-asks", "please\n", [], str(tmp_path / "data" / "run"), retries=2)
    assert out["failure"]["kind"] == "adapter" and starts(world) == 3 and not paused(world, tmp_path) and "budget_stop" not in out


@pytest.mark.parametrize("found", [BELOW, unread(refused=0), {**unread(), "refused": {"uncountable": True}}, {**unread(), "refused": 3}, {"refused": {"uncountable": 2}}, None],
                         ids=["every answer read", "the proxy refused nothing", "damaged", "damaged too", "not a count", "missing"])
def test_a_429_the_key_proxy_did_not_give_still_pauses_the_account(world, tmp_path, monkeypatch, found):  # noqa: F811
    """An answer that could not be read is not enough: until the proxy has refused a request for it, a 429 is the provider's own."""
    plan_starts(world, "429", "ok", markers=markers("claude-code"))
    meters(monkeypatch, found)
    with lab.session():
        out = lab.run_skill("demo-asks", "please\n", [], str(tmp_path / "data" / "run"))
    assert out["status"] == "ok" and out["counts"]["pauses"] == 1 and out["counts"]["attempts"] == 1 and paused(world, tmp_path)


def test_an_account_exhausted_behind_it_pauses_at_the_next_start(world, tmp_path, monkeypatch):  # noqa: F811
    plan_starts(world, "429", "429", "ok", markers=markers("claude-code"))
    meters(monkeypatch, unread(), BELOW)
    with lab.session():
        out = lab.run_skill("demo-asks", "please\n", [], str(tmp_path / "data" / "run"))
    assert out["status"] == "ok" and starts(world) == 3 and out["counts"]["pauses"] == 1 and out["counts"]["adapter_failures"] == 1


@pytest.mark.parametrize("adapter, words", [("claude-code", "Credit balance is too low"), ("agents-dir", "Insufficient credits")])
def test_the_accounts_own_words_pause_it_also_when_the_answer_that_said_them_could_not_be_read(world, tmp_path, monkeypatch, adapter, words):  # noqa: F811
    """The provider said it inside an answer: every new start would meet the same, and the proxy's refusal does not explain the words."""
    plan_starts(world, "none", "ok", markers=markers(adapter))
    script = world["adapter"] / "run-prompt.sh"
    script.write_text(script.read_text(encoding="utf-8").replace("the call was refused", f"error: {words}"), encoding="utf-8")
    meters(monkeypatch, unread(), BELOW)
    with lab.session():
        out = lab.run_skill("demo-asks", "please\n", [], str(tmp_path / "data" / "run"))
    assert out["status"] == "ok" and paused(world, tmp_path)
    assert (out["counts"]["attempts"], out["counts"]["adapter_failures"], out["counts"]["pauses"]) == (1, 0, 1)


def test_a_paid_step_with_one_start_says_the_run_failed_and_not_that_the_account_is_exhausted(world, tmp_path, monkeypatch):  # noqa: F811
    plan_starts(world, "429", "ok", markers=markers("claude-code"))
    meters(monkeypatch, unread())
    with lab.session():
        out = lab.run_skill("demo-asks", "please\n", [], str(tmp_path / "data" / "paid"), one_start=True, retries=0)
    assert out["failure"]["kind"] == "adapter" and starts(world) == 1 and not paused(world, tmp_path)


def test_a_task_with_a_limit_in_money_is_still_not_started_again_when_what_it_spent_is_not_known(world, tmp_path, monkeypatch, boxes):  # noqa: F811
    """The limit is for all the starts together (#1590), so a new one would need the amount nobody knows. What changes is the account: no pause."""
    plan_starts(world, "429", "ok", markers=markers("claude-code"))
    meters(monkeypatch, unread(usd=1.0))
    out = run_task(world)
    assert starts(world) == 1 and not paused(world, tmp_path) and out["status"] == "failed"
    assert out["failure"]["kind"] == "adapter" and out["failure"]["reason"].endswith("; " + lab.NOT_KNOWN)


@ADAPTERS
def test_the_labs_own_test_of_a_skill_does_the_same_on_every_adapter(tmp_path, monkeypatch, capsys, adapter, word):
    tree = st.build(tmp_path, monkeypatch, lab)
    (tree["tree"] / "skills" / "demo-asks" / "evals" / "evals.json").write_text(
        json.dumps({"evals": [{"id": 1, "prompt": "please\n", "assertions": ["a"]}]}), encoding="utf-8")
    plan_starts(tree, word, "ok", markers=markers(adapter))
    meters(monkeypatch, unread(), BELOW)
    st.load_runner().main(["--skill", "demo-asks", "--harness", "h", "--model", "m", "--runs", "1", "--only", "with", "--no-grade", "--retries", "2"])
    capsys.readouterr()
    bench = json.loads((tree["tree"] / "evals-workspace" / "demo-asks" / "iteration-1" / "benchmark.json").read_text(encoding="utf-8"))
    counts = bench["counts"]["m"]["with_skill"]
    assert not bench["infra_failures"] and starts(tree) == 2 and not paused(tree, tmp_path) and (counts["pauses"], counts["adapter_failures"]) == (0, 1)
