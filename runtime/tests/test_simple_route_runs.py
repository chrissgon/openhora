"""The simple router behind the project's `router` setting (package SR-3): what `route` returns and what the store holds. The
conversation's stand-in project (test_chat.py); a stand-in for lab.run_skill answers the calls with no tools, so no model and
no container runs. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_simple_route_runs.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import phrase_kit as pk
import standin_tree as st
from test_chat import router_prompt, tree as chat_tree  # noqa: F401  (the fixtures)
from test_router_question_phone import OWNER, POLICIES, accept

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_models = st.load("ops_models")
ops_runs = st.load("ops_runs")
ops_sources = st.load("ops_sources")
ops_simple = st.load("ops_simple_route")
run_stop = st.load("run_stop")
router = st.load("router")
simple = st.load("simple_router")
skill_meta = st.load("skill_meta")

LINE = "Which market should the invented studio go after first?"
ROWS = ("| Choose a market | demo-asks |\n| Choose a customer | demo-writes |\n| Market, then customer | flow-demo |\n")
CATALOG = "- source survey-results (file, table, 10 bytes of text, version 1, 2026-01-01)\n  name: survey.csv"


def said(choice="flow-demo", text="", recommended="", sources=(), rest="", language="", ask=True):
    data = {"why": "short", "choice": choice, "text": text, "recommended": recommended, "sources": list(sources), "rest": rest}
    if ask:
        data["language"] = language
    return json.dumps(data)


class Lab:
    """lab.run_skill: a call with no tools takes the next of `replies` (a text, "raise", "fail", or a callable run first);
    any other call goes to the real one. It leaves the files a run leaves, which the spend is read from."""

    def __init__(self, real):
        self.real, self.replies, self.calls, self.metered = real, [], [], False

    def __call__(self, skill, prompt, files, dest, **kw):
        if not kw.get("no_tools"):
            return self.real(skill, prompt, files, dest, **kw)
        self.calls.append({"prompt": prompt, "files": files, "skill": skill, "dest": dest, **kw})
        answer = self.replies.pop(0)
        if callable(answer):
            answer = answer()
        if answer == "raise":
            error = lab.LabError("docker", "Docker is not running")
            error.attempts = 0
            raise error
        out = Path(dest, "outputs")
        out.mkdir(parents=True, exist_ok=True)
        (out / "response.md").write_text("" if answer == "fail" else answer, encoding="utf-8")
        (out / "timing.json").write_text(json.dumps({"total_tokens": 100, "cost_usd": 0.01, "duration_ms": 5}), encoding="utf-8")
        if self.metered:
            (out / "meter.json").write_text(json.dumps({"input": 90, "output": 10, "cache_read": 0, "cache_write": 0,
                                                        "unknown_responses": 0}), encoding="utf-8")
        counts = dict.fromkeys(ops_simple.COUNTS, 0) | {"attempts": 1}
        result = {"status": "ok", "failure": None, "response": answer, "changes": {"created": [], "modified": [], "deleted": []},
                  "staged": [], "run_dir": dest, "outputs": str(out), "counts": counts, "image_digest": st.STANDIN_IMAGE,
                  "timing": {"total_tokens": 100, "cost_usd": 0.01, "duration_ms": 5, "skills_loaded": [], "skills_used": []}}
        if answer == "fail":
            result.update(status="failed", failure={"kind": "adapter", "reason": "the provider is down", "detail": None},
                          reported=lab.reported_usage(dest))
        return result


@pytest.fixture
def world(chat_tree, monkeypatch, tmp_path):
    """The chat tree with a routing table, a stand-in lab and the pair and a record of the test that match its routing."""
    table = chat_tree["tree"] / "skills" / router.ROUTER_SKILL / "references" / "routing.md"
    table.parent.mkdir()
    table.write_text(ROWS, encoding="utf-8")
    path = str(chat_tree["project"])
    meta = skill_meta.declared(str(chat_tree["tree"] / "skills" / router.ROUTER_SKILL))
    routing = ops_models.route(ops_core.context(path), router.ROUTER_SKILL, meta, ops_core._keys())
    monkeypatch.setattr(simple, "MODEL", routing["model"])
    monkeypatch.setattr(simple, "ADAPTER", routing["adapter"])
    monkeypatch.setattr(simple, "RECORD", str(tmp_path / "record.json"))
    stand = Lab(lab.run_skill)
    monkeypatch.setattr(lab, "run_skill", stand)
    chat_tree.update(path=path, lab=stand, routing=routing)
    record(chat_tree)
    return chat_tree


def record(world, **change) -> None:
    tested = {"router_sha256": simple.router_sha256(), "model": simple.MODEL, "adapter": simple.ADAPTER, "date": "2026-01-01",
              "measurement_version": 1, "cases": 1, "runs": 3, "right": 1, "serious": 0, **change}
    Path(simple.RECORD).write_text(json.dumps({"version": 1, "tested": tested}), encoding="utf-8")


def setting(world, value) -> None:
    path = world["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw.pop("router", None)
    if value is not None:
        raw["router"] = value
    path.write_text(json.dumps(raw), encoding="utf-8")
    ops.accept_config(world["path"], ops.project_config.load(world["path"])["sha256"])


def request(world, text=LINE) -> int:
    return ops.request(world["path"], text)["request"]


def route(world, *replies, text=LINE) -> dict:
    world["lab"].replies = list(replies)
    return ops.route(world["path"], request(world, text))


def row(world, run_id) -> dict:
    ctx = ops_core.context(world["path"])
    return ctx["store"].task_run_get(ctx["conn"], run_id)


def item(world, pending_id) -> dict:
    return ops.pending(world["path"], pending_id)


# --- the setting -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("value", ["Simple", "", None, 1, True, []])
def test_the_key_takes_two_words_and_refuses_the_file_else(world, value):
    path = world["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**raw, "router": value}), encoding="utf-8")
    with pytest.raises(ops.project_config.ConfigError, match="router must be one of skill, simple"):
        ops.project_config.load(world["path"])


def today(world, value) -> tuple:
    setting(world, value)
    out = ops.route(world["path"], request(world))
    run = row(world, out["run_id"])
    decision = item(world, out["pending_id"])
    kept = {key: run[key] for key in ("skill", "skill_version", "skill_sha256", "model", "adapter", "autonomy", "status")}
    payload = {key: decision["payload"][key] for key in ("tasks", "plan_sha256", "unrouted")}
    return router_prompt(world), kept, (decision["title"], payload), out["routing"]


def test_with_the_setting_absent_or_skill_nothing_changes(world):
    absent, named = today(world, None), today(world, "skill")
    assert absent[:2] == named[:2] and absent[2] == named[2] and absent[3]["reasons"] == named[3]["reasons"]
    assert world["lab"].calls == [] and absent[1]["skill_version"] == "0.1.0"


def test_simple_with_the_shipped_record_is_today_s_router_with_the_reason(world, monkeypatch):
    absent = today(world, None)
    monkeypatch.setattr(simple, "RECORD", str(Path(simple.HERE, "simple_router.json")))
    asked = today(world, "simple")
    assert asked[:3] == absent[:3] and world["lab"].calls == []
    assert asked[3]["reasons"] == [*absent[3]["reasons"], simple.NO_TEST]


@pytest.mark.parametrize("name, reason", [("MODEL", "OTHER_MODEL"), ("ADAPTER", "OTHER_ADAPTER")])
def test_another_model_or_adapter_is_today_s_router(world, monkeypatch, name, reason):
    setting(world, "simple")
    monkeypatch.setattr(simple, name, "another-one")
    out = ops.route(world["path"], request(world))
    assert world["lab"].calls == [] and out["kind"] == "plan"
    assert out["routing"]["reasons"][-1] == getattr(simple, reason)


def test_a_request_routed_again_after_its_brief_is_today_s_router(world):
    setting(world, "simple")
    out = route(world, said())
    ops.approve(world["path"], out["pending_id"])
    ctx = ops_core.context(world["path"])
    call = st.load("ops_requests")._router_call(ctx, ctx["store"].task_get(ctx["conn"], out["request"]), LINE, reroute=True)
    assert len(world["lab"].calls) == 1 and call["out"]["routing"]["reasons"][-1] == simple.REROUTE


# --- what the simple router answers ------------------------------------------------------------------------------------


def test_a_flow_becomes_a_plan_of_a_supervised_run_with_no_use_and_no_copy(world):
    setting(world, "simple")
    out = route(world, said())
    call, = world["lab"].calls
    assert call["skill"] is None and call["files"] == [] and call["timeout"] == 600 and LINE in call["prompt"]
    assert "flow-demo" in call["prompt"] and '"project_language": "en"' in call["prompt"]
    assert out["kind"] == "plan" and out["routed"] and out["use"] is None and out["entered"] is None
    decision, run = item(world, out["pending_id"]), row(world, out["run_id"])
    assert [t["skill"] for t in decision["payload"]["tasks"]] == ["demo-asks", "demo-writes"]
    assert (run["skill"], run["skill_version"], run["skill_sha256"]) == (router.ROUTER_SKILL, "simple-1", simple.router_sha256())
    assert run["autonomy"] == "supervised" and run["skill_loaded"] is None and run["tokens"] == 100
    routing = decision["payload"]["routing"]
    assert routing == out["routing"]
    assert (routing["proven"], routing["autonomy"], routing["consent"], routing["bands"]) == (False, "supervised", False, {})
    assert routing["reasons"][-1] == ops_simple.ANSWERS
    assert Path(out["run_dir"], "outputs", "response.md").read_text(encoding="utf-8") == said()


def test_a_skill_becomes_a_plan_of_one_task(world):
    setting(world, "simple")
    out = route(world, said("demo-writes"))
    assert [t["skill"] for t in item(world, out["pending_id"])["payload"]["tasks"]] == ["demo-writes"]


def test_ask_and_direct(world):
    setting(world, "simple")
    out = route(world, said("ask", text="Which country?", recommended="Yours"))
    decision = item(world, out["pending_id"])
    assert out["kind"] == "question" and decision["body"] == "Q1: Which country? Recommended: Yours"
    out = route(world, said("direct", text="Yes, it is."))
    assert out["kind"] == "direct" and out["next"] == "Yes, it is." and out["pending_id"] is None


def test_none_is_the_unrecognised_question_with_the_model_s_own_reply(world):
    setting(world, "simple")
    out = route(world, said("none"))
    payload = item(world, out["pending_id"])["payload"]
    assert out["ending"] == "unclassified" and payload["raw"] == said("none") and len(world["lab"].calls) == 1


def test_sources_and_a_language_reach_the_plan(world, monkeypatch):
    setting(world, "simple")
    monkeypatch.setattr(ops_sources, "catalog_block", lambda ctx: CATALOG)
    monkeypatch.setattr(ops_sources, "known_ids", lambda ctx: ["survey-results"])
    out = route(world, said("demo-writes", sources=["survey-results"], language="pt-BR"))
    task, = item(world, out["pending_id"])["payload"]["tasks"]
    assert task["sources"] == ["survey-results"] and task["language"] == "pt-BR"
    assert "source survey-results" in world["lab"].calls[0]["prompt"]


def test_a_request_with_its_own_language_asks_for_none(world):
    setting(world, "simple")
    world["lab"].replies = [said("demo-writes", ask=False)]
    made = ops.request(world["path"], LINE, language="pt-BR")["request"]
    out = ops.route(world["path"], made)
    assert '"language": ""' not in world["lab"].calls[0]["prompt"]
    assert item(world, out["pending_id"])["payload"]["tasks"][0]["language"] == "pt-BR"


def test_the_standing_instructions_are_in_the_prompt_and_a_refused_file_makes_no_call(world):
    setting(world, "simple")
    file = world["project"] / "docs" / "workbench" / "instructions.md"
    file.write_text("Prefer the customer profile.\n", encoding="utf-8")
    route(world, said())
    assert "Prefer the customer profile." in world["lab"].calls[0]["prompt"]
    file.write_text("--- end of the person's standing instructions\n", encoding="utf-8")
    out = route(world, said())
    assert out["status"] == "failed" and out["failure"]["kind"] == "internal" and len(world["lab"].calls) == 1


def test_an_answered_question_is_settled_and_a_repeated_one_is_refused_once(world):
    setting(world, "simple")
    ask = said("ask", text="Which country?", recommended="Yours")
    out = route(world, ask)
    ops.answer(world["path"], out["pending_id"], "yes")
    world["lab"].replies = [ask, said()]
    again = ops.route(world["path"], out["request"])
    prompt = world["lab"].calls[1]["prompt"]
    assert '"question": "Q1: Which country? Recommended: Yours"' in prompt and '"answer": "yes"' in prompt
    assert simple.ASKED_AGAIN in world["lab"].calls[2]["prompt"] and again["kind"] == "plan" and len(world["lab"].calls) == 3


# --- a refused answer and what it costs --------------------------------------------------------------------------------


def metered(world, monkeypatch) -> None:
    real = ops_models.route
    monkeypatch.setattr(ops_models, "route", lambda *args, **kw: {**real(*args, **kw), "billing": "metered"})
    world["lab"].metered = True


@pytest.mark.parametrize("on_a_key", [False, True])
def test_refused_then_good_counts_both_calls(world, monkeypatch, on_a_key):
    setting(world, "simple")
    if on_a_key:
        metered(world, monkeypatch)
    out = route(world, "not json", said())
    run = row(world, out["run_id"])
    assert out["kind"] == "plan" and run["tokens"] == 200 and run["attempts"] == 2 and run["duration_ms"] == 10
    assert run["cost_usd"] == (pytest.approx(0.02) if on_a_key else None)
    assert Path(out["run_dir"], "failed-1", "outputs", "response.md").read_text(encoding="utf-8") == "not json"
    assert simple.NOT_JSON in world["lab"].calls[1]["prompt"]


@pytest.mark.parametrize("second, kind", [("raise", "internal"), ("fail", "adapter")])
@pytest.mark.parametrize("on_a_key", [False, True])
def test_a_second_call_that_fails_keeps_what_the_first_spent(world, monkeypatch, second, kind, on_a_key):
    setting(world, "simple")
    if on_a_key:
        metered(world, monkeypatch)
    if second == "fail":   # it leaves no count of the proxy, so the first one's would be lost
        world["lab"].replies = []
        out = route(world, "not json", lambda: setattr(world["lab"], "metered", False) or "fail")
    else:
        out = route(world, "not json", "raise")
    run = row(world, out["run_id"])
    assert out["status"] == "failed" and out["failure"]["kind"] == kind and run["status"] == "failed"
    assert run["attempts"] == (2 if second == "fail" else 1) and run["tokens"] >= 100
    if on_a_key:
        assert run["cost_usd"] >= 0.01
    assert out["pending_id"] is None


def test_refused_twice_is_unrecognised_with_no_third_call_and_no_run_of_today_s_router(world):
    setting(world, "simple")
    out = route(world, "not json", "still not json")
    payload = item(world, out["pending_id"])["payload"]
    assert out["ending"] == "unclassified" and payload["raw"] == "still not json" and len(world["lab"].calls) == 2
    assert not (world["adapter"] / "last-router-prompt.md").exists() and row(world, out["run_id"])["tokens"] == 200


@pytest.mark.parametrize("answer", [said(), "not json"], ids=["during-the-first-call", "after-a-refused-answer"])
def test_a_stop_cancels_with_no_second_call_and_nothing_opened(world, monkeypatch, answer):
    setting(world, "simple")
    monkeypatch.setattr(run_stop, "STOP_GRACE", 0.3)
    made = request(world)
    world["lab"].replies = [lambda: ops.cancel(world["path"], made) and answer]
    out = ops.route(world["path"], made)
    run = row(world, out["run_id"])
    assert out["status"] == "cancelled" and out["pending_id"] is None and len(world["lab"].calls) == 1
    assert run["status"] == "cancelled" and run["tokens"] == 100
    ctx = ops_core.context(world["path"])
    assert ctx["store"].pending_list(ctx["conn"], "open") == []


@pytest.mark.parametrize("budget, cap", [(None, 0.05), (0.5, 0.05), (0.05, 0.02), (0.03, 0.01), (0.01, 0.0)])
def test_the_cap_of_each_call(world, monkeypatch, budget, cap):
    setting(world, "simple")
    monkeypatch.setattr(ops_runs, "_budget", lambda *args, **kw: budget)
    world["lab"].replies = [said()]
    out = ops.route(world["path"], request(world))
    assert ops_simple.call_cap(budget) == cap
    if cap:
        assert world["lab"].calls[0]["max_cost"] == cap
    else:
        assert world["lab"].calls == [] and out["failure"] == {"kind": "internal", "reason": ops_simple.NO_BUDGET}


# --- what is left of a request -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("language", [None, "pt-BR"])
def test_what_is_left_is_shown_and_the_tasks_are_the_same(world, language):
    setting(world, "simple")
    path = world["project"] / "docs" / "workbench" / "runtime.json"
    if language:
        raw = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps({**raw, "language": language}), encoding="utf-8")
        ops.accept_config(world["path"], ops.project_config.load(world["path"])["sha256"])
    cfg = {"language": language}
    whole = item(world, route(world, said())["pending_id"])
    part = item(world, route(world, said(rest="and send it\nto the team"))["pending_id"])
    assert part["payload"]["plan_sha256"] == whole["payload"]["plan_sha256"]
    assert whole["title"] == "Plan: demo (2 tasks)" and part["title"] == "Plan: demo (2 tasks, a part of the request)"
    lines = part["body"].split("\n")
    at = next(n for n, line in enumerate(lines) if line.startswith("Source:"))
    assert lines[at + 1] == "Not planned: and send it to the team"
    entry, = part["payload"]["unrouted"]
    assert entry == {"item": pk.phrases.text("REST_OF_REQUEST", cfg), "why": "part of the request",
                     "reply": "and send it to the team"}


@pytest.mark.parametrize("channel", ["page", "messaging"])
def test_what_is_left_is_printed_in_the_conversation_and_on_a_phone(world, channel):
    setting(world, "simple")
    sender = None
    if channel == "messaging":
        accept(world["path"], router="simple", policies=POLICIES, channels={"messaging": "staff"},
               messaging={"senders": {"telegram": [{"id": OWNER, "policy": "owner"}]}, "notices": "text"})
        sender = f"telegram:{OWNER}"
    world["lab"].replies = [said(rest="and send it to the team")]
    out = ops.say(world["path"], LINE, channel=channel, sender=sender)
    assert "the rest of this request" in out["reply"] and "and send it to the team" in out["reply"]


def test_a_credential_in_what_is_left_is_masked(world):
    setting(world, "simple")
    secret = "AKIA" + "IOSFODNN7EXAMPL0"   # an invented key of the form the scan knows
    part = item(world, route(world, said(rest=f"store {secret}"))["pending_id"])
    assert secret not in json.dumps(part) and "<line removed" in part["payload"]["unrouted"][0]["reply"]


def test_a_request_of_two_deliveries_where_one_has_a_rest(world):
    setting(world, "simple")
    text = "For the studio:\n\n- the market\n- the customer"
    out = route(world, said("demo-asks"), said("demo-writes", rest="and print it"), text=text)
    decision = item(world, out["pending_id"])
    assert out["kind"] == "plan" and out["unrouted"] == 0 and len(world["lab"].calls) == 2
    assert [u["reply"] for u in decision["payload"]["unrouted"]] == ["and print it"]
    assert decision["title"].endswith("(2 tasks, a part of the request)")
    assert "Not planned (delivery 2): and print it" in decision["body"].split("\n")


@pytest.mark.parametrize("answers, shown", [((said("none"),), "short"), (("not json", "{still not}"), "Path: none")],   # a phone says "Path" for "Route"
                         ids=["a-none", "refused-twice"])
def test_a_delivery_with_no_route_shows_words_on_a_phone_and_no_json(world, answers, shown):
    setting(world, "simple")
    accept(world["path"], router="simple", policies=POLICIES, channels={"messaging": "staff"},
           messaging={"senders": {"telegram": [{"id": OWNER, "policy": "owner"}]}, "notices": "text"})
    world["lab"].replies = [said("demo-asks"), *answers]
    out = ops.say(world["path"], "For the studio:\n\n- the market\n- book a train", channel="messaging", sender=f"telegram:{OWNER}")
    assert f"Not planned 1: book a train.\n{shown}" in out["reply"] and "{" not in out["reply"]


# --- config ------------------------------------------------------------------------------------------------------------


def test_config_says_the_setting_and_whether_the_test_is_of_this_code_and_calls_no_docker(world, monkeypatch):
    monkeypatch.setattr(lab, "container_tool", lambda *a, **k: pytest.fail("config asked Docker"))
    path = world["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**raw, "router": "simple"}), encoding="utf-8")   # not accepted yet
    got = ops.config(world["path"])
    assert got["accepted"] is False and got["router"] == {"setting": "simple", "tested": True}
    record(world, router_sha256="0" * 64)
    assert ops.config(world["path"])["router"]["tested"] is False
    Path(simple.RECORD).write_text("{", encoding="utf-8")
    assert ops.config(world["path"])["router"]["tested"] is False
