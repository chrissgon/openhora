"""The simple router behind the project's `router` setting (package SR-3): what `route` returns and what the store holds. The
conversation's stand-in project (test_chat.py); a stand-in for lab.run_skill answers the calls with no tools, so no model and
no container runs. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_simple_route_runs.py
"""
from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

import phrase_kit as pk
import standin_tree as st
from test_chat import PACKS, router_prompt, tree as chat_tree  # noqa: F401  (the fixtures)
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
plan = st.load("plan")
phrases = st.load("phrases")
skill_meta = st.load("skill_meta")

LINE = "Which market should the invented studio go after first?"
ROWS = ("| Choose a market | demo-asks |\n| Choose a customer | demo-writes |\n| Market, then customer | flow-demo |\n"
        "| Write the code | demo-code |\n| Two changes of code | flow-code-demo |\n")
# The project's agents have demo-asks and demo-writes; demo-code is only in the default pack, so the project lacks it.
EVERY = {**PACKS, "default": ["core-clarify", "core-orchestrator", "demo-asks", "demo-code", "demo-writes"]}
CATALOG = "- source survey-results (file, table, 10 bytes of text, version 1, 2026-01-01)\n  name: survey.csv"


def said(choice="flow-demo", text="", recommended="", sources=(), rest="", language="", ask=True):
    data = {"why": "short", "choice": choice, "text": text, "recommended": recommended, "sources": list(sources), "rest": rest}
    if ask:
        data["language"] = language
    return json.dumps(data)


class Lab:
    """lab.run_skill: a call with no tools takes the next reply of its folder (the first call of a run works in the run's
    folder, the second in failed-1000; a reply is a text, "raise", "fail", or a callable run first); any other call goes to
    the real one. It leaves the files a run leaves, which the spend is read from. Calls come from two threads."""

    def __init__(self, real):
        self.real, self.calls, self.metered = real, [], False
        self.queues, self.durations, self.meet = {1: [], 2: []}, {1: 5, 2: 9}, None
        self.lost = set()     # the sides whose count the key proxy lost

    def load(self, first, second=None):
        """The replies of the first and the second call, in turn; the same ones for both when `second` is not given."""
        self.queues = {1: list(first), 2: list(first if second is None else second)}

    def __call__(self, skill, prompt, files, dest, **kw):
        if not kw.get("no_tools"):
            return self.real(skill, prompt, files, dest, **kw)
        side = 2 if Path(dest).name == ops_simple.SECOND else 1
        self.calls.append({"prompt": prompt, "files": files, "skill": skill, "dest": dest, "side": side, **kw})
        if self.meet is not None:
            self.meet.wait()
        answer = self.queues[side].pop(0)
        if callable(answer):
            answer = answer()
        if answer == "raise":
            error = lab.LabError("docker", "Docker is not running")
            error.attempts = 0
            raise error
        out = Path(dest, "outputs")
        out.mkdir(parents=True, exist_ok=True)
        (out / "response.md").write_text("" if answer == "fail" else answer, encoding="utf-8")
        (out / "timing.json").write_text(json.dumps({"total_tokens": 100, "cost_usd": 0.01, "duration_ms": self.durations[side]}),
                                          encoding="utf-8")
        if self.metered:
            (out / "meter.json").write_text(json.dumps({"input": 90, "output": 10, "cache_read": 0, "cache_write": 0,
                                                        "unknown_responses": 0}), encoding="utf-8")
        if side in self.lost:
            (out / "meter.json").write_text('{"lost": true}', encoding="utf-8")
        counts = dict.fromkeys(ops_simple.COUNTS, 0) | {"attempts": 1}
        result = {"status": "ok", "failure": None, "response": answer, "changes": {"created": [], "modified": [], "deleted": []},
                  "staged": [], "run_dir": dest, "outputs": str(out), "counts": counts, "image_digest": st.STANDIN_IMAGE,
                  "timing": {"total_tokens": 100, "cost_usd": 0.01, "duration_ms": self.durations[side], "skills_loaded": [],
                             "skills_used": []}}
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
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: list(EVERY[pack]))
    monkeypatch.setattr(simple, "LIST", str(tmp_path / "list.json"))
    Path(simple.LIST).write_text(json.dumps(simple.lines_of_today(str(chat_tree["tree"]))), encoding="utf-8")
    stand = Lab(lab.run_skill)
    monkeypatch.setattr(lab, "run_skill", stand)
    chat_tree.update(path=path, lab=stand, routing=routing)
    record(chat_tree)
    return chat_tree


def record(world, **change) -> None:
    tested = {"router_sha256": simple.router_sha256(), "list_sha256": simple.list_sha256(), "model": simple.MODEL, "adapter": simple.ADAPTER, "date": "2026-01-01",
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


def route(world, *replies, second=None, text=LINE) -> dict:
    world["lab"].load(replies, second)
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
    assert len(world["lab"].calls) == 2 and call["out"]["routing"]["reasons"][-1] == simple.REROUTE


# --- what the simple router answers ------------------------------------------------------------------------------------


def test_a_flow_becomes_a_plan_of_a_supervised_run_with_no_use_and_no_copy(world):
    setting(world, "simple")
    out = route(world, said())
    call, other = sorted(world["lab"].calls, key=lambda c: c["side"])
    assert other["prompt"] == call["prompt"] and other["dest"] == str(Path(call["dest"], "failed-1000"))
    assert call["skill"] is None and call["files"] == [] and call["timeout"] == 600 and LINE in call["prompt"]
    assert "flow-demo" in call["prompt"] and '"project_language": "en"' in call["prompt"]
    assert out["kind"] == "plan" and out["routed"] and out["use"] is None and out["entered"] is None
    decision, run = item(world, out["pending_id"]), row(world, out["run_id"])
    assert [t["skill"] for t in decision["payload"]["tasks"]] == ["demo-asks", "demo-writes"]
    assert (run["skill"], run["skill_version"], run["skill_sha256"]) == (router.ROUTER_SKILL, "simple-3", simple.router_sha256())
    assert run["autonomy"] == "supervised" and run["skill_loaded"] is None and run["tokens"] == 200
    routing = decision["payload"]["routing"]
    assert routing == out["routing"]
    assert (routing["proven"], routing["autonomy"], routing["consent"], routing["bands"]) == (False, "supervised", False, {})
    assert routing["reasons"][-1] == ops_simple.ANSWERS
    assert Path(out["run_dir"], "outputs", "response.md").read_text(encoding="utf-8") == said()


def test_a_skill_becomes_a_plan_of_one_task(world):
    setting(world, "simple")
    out = route(world, said("demo-writes"))
    assert [t["skill"] for t in item(world, out["pending_id"])["payload"]["tasks"]] == ["demo-writes"]


def test_two_questions_to_the_person_show_the_first(world):
    setting(world, "simple")
    out = route(world, said("ask", text="Which country?", recommended="Yours"),
                second=[said("ask", text="Which city?", recommended="Theirs")])
    decision = item(world, out["pending_id"])
    assert out["kind"] == "question" and decision["body"] == "Q1: Which country? Recommended: Yours"


def test_none_from_both_is_the_unrecognised_question_with_the_first_reply(world):
    setting(world, "simple")
    out = route(world, said("none"))
    payload = item(world, out["pending_id"])["payload"]
    assert out["ending"] == "unclassified" and payload["raw"] == said("none") and len(world["lab"].calls) == 2
    assert payload["why"] == "no route line"


# --- a question is today's router's --------------------------------------------------------------------------------------

SECRET = "An answer nobody should read."


@pytest.mark.parametrize("first, second", [("question", "question"), ("question", "demo-writes"), ("demo-writes", "question"),
                                           ("question", None)],
                         ids=["both", "first", "second", "beside-an-unusable-one"])
def test_a_question_goes_to_today_s_router_in_a_second_run(world, first, second):
    setting(world, "simple")
    other = "not json" if second is None else said(second, text=SECRET)
    out = route(world, said(first, text=SECRET), second=[other])
    assert len(world["lab"].calls) == 2 and router_prompt(world)
    before, after = row(world, out["run_id"] - 1), row(world, out["run_id"])
    assert (before["skill_version"], before["ending"], before["tokens"]) == ("simple-3", "done", 200)
    assert after["skill_version"] == "0.1.0" and out["routing"]["reasons"][-1] == ops_simple.QUESTION
    assert out["kind"] == "plan" and SECRET not in json.dumps([out, item(world, out["pending_id"])])
    ctx = ops_core.context(world["path"])
    assert [p["run_id"] for p in ctx["store"].pending_list(ctx["conn"], "open")] == [out["run_id"]]


def test_a_request_cancelled_as_the_first_run_ends_stops_there(world, monkeypatch):
    setting(world, "simple")
    made = request(world)
    store = ops_core.context(world["path"])["store"]
    real = store.route_run_finish

    def finish(conn, run_id, **kw):
        done = real(conn, run_id, **kw)
        ops.cancel(world["path"], made)
        return done

    monkeypatch.setattr(store, "route_run_finish", finish)
    world["lab"].load([said("question")])
    out = ops.route(world["path"], made)
    assert out["status"] == "cancelled" and out["pending_id"] is None
    assert not (world["adapter"] / "last-router-prompt.md").exists()


# --- the two answers ---------------------------------------------------------------------------------------------------


def test_the_two_calls_run_at_the_same_time(world):
    setting(world, "simple")
    world["lab"].meet = threading.Barrier(2, timeout=20)
    assert route(world, said())["kind"] == "plan"


@pytest.mark.parametrize("first, second", [("demo-asks", "demo-writes"), ("demo-writes", "none"), ("none", "ask")])
def test_two_different_choices_name_no_route(world, first, second):
    setting(world, "simple")
    reply = lambda choice: said(choice, text="Which one?", recommended="The first")
    out = route(world, reply(first), second=[reply(second)])
    payload = item(world, out["pending_id"])["payload"]
    assert out["ending"] == "unclassified" and "tasks" not in payload and len(world["lab"].calls) == 2
    assert payload["why"] == f"the router names no route ({first}, {second})"
    assert not (world["adapter"] / "last-router-prompt.md").exists()


def test_one_unusable_answer_is_asked_once_more_and_then_names_no_route(world):
    setting(world, "simple")
    out = route(world, said(), second=["not json", "still not json"])
    payload = item(world, out["pending_id"])["payload"]
    assert out["ending"] == "unclassified" and len(world["lab"].calls) == 3
    assert payload["why"] == "the router names no route (flow-demo, unusable)"


def test_the_first_answer_gives_the_plan_its_rest(world):
    setting(world, "simple")
    out = route(world, said("demo-writes", rest="and print it"), second=[said("demo-writes", rest="and post it")])
    decision = item(world, out["pending_id"])
    assert [u["reply"] for u in decision["payload"]["unrouted"]] == ["and print it"]


def test_a_skill_of_both_that_cannot_run_yet_says_so(world):
    setting(world, "simple")
    (world["tree"] / "skills" / "demo-writes" / "evals" / "runtime-manifest.json").unlink()
    out = route(world, said("demo-writes"))
    assert item(world, out["pending_id"])["title"] == phrases.en("TITLE_CANNOT_YET")


def test_a_flow_or_skill_the_project_lacks_names_no_route(world):
    setting(world, "simple")
    out = route(world, said("demo-code"))
    payload = item(world, out["pending_id"])["payload"]
    assert out["ending"] == "unclassified" and "tasks" not in payload
    assert payload["why"] == "the router names no route (demo-code)"
    assert "- demo-code: Write the code" in world["lab"].calls[0]["prompt"]


def test_among_two_deliveries_the_other_is_planned(world):
    setting(world, "simple")
    out = route(world, said("demo-writes"), said("demo-code"), text="For the studio:\n\n- the market\n- the code")
    decision = item(world, out["pending_id"])
    assert [t["skill"] for t in decision["payload"]["tasks"]] == ["demo-writes"] and out["unrouted"] == 1
    assert decision["payload"]["unrouted"][0]["why"] == "the router names no route (demo-code)"


# --- the description and the flag ----------------------------------------------------------------------------------------


def test_the_project_s_description_is_in_the_prompt_only_when_it_has_one(world):
    setting(world, "simple")
    route(world, said())
    (world["project"] / "README.md").write_text("# Studio\n\nThe invented studio sells mugs to other studios.\n",
                                                encoding="utf-8")
    route(world, said())
    without, with_it = world["lab"].calls[0]["prompt"], world["lab"].calls[2]["prompt"]
    assert simple.PROJECT_RULE not in without and '"project":' not in without
    assert simple.PROJECT_RULE in with_it and '"project": "The invented studio sells mugs to other studios."' in with_it


def asked_decided(world, tmp_path, first, second=None) -> dict:
    ctx = ops_core.context(world["path"])
    world["lab"].load(first, second)
    offer = simple.offered(ctx["cfg"], str(world["tree"]))
    return ops_simple.run(ctx, {"id": request(world)}, LINE, offer, str(tmp_path / "run"), answered=[], instructions="",
                          model=simple.MODEL, budget=None, decided=True)


def test_work_already_decided_refuses_a_question_and_asks_once_more(world, tmp_path):
    result = asked_decided(world, tmp_path, [said("question"), said("demo-writes")])
    assert result["question"] is False and result["response"].startswith("Route: demo-writes")
    assert simple.PROMPT_DECIDED in world["lab"].calls[0]["prompt"] and len(world["lab"].calls) == 4
    assert simple.QUESTION_REFUSED in world["lab"].calls[2]["prompt"]


def test_work_already_decided_and_a_question_twice_is_unusable(world, tmp_path):
    result = asked_decided(world, tmp_path, [said("question"), said("question")], [said("demo-writes")])
    assert result["question"] is False and result["response"] == "Route: none"
    assert result["why"] == "the router names no route (unusable, demo-writes)"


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
    world["lab"].load([said("demo-writes", ask=False)])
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
    assert out["status"] == "failed" and out["failure"]["kind"] == "internal" and len(world["lab"].calls) == 2


def test_an_answered_question_is_settled_and_a_repeated_one_is_refused_once(world):
    setting(world, "simple")
    ask = said("ask", text="Which country?", recommended="Yours")
    out = route(world, ask)
    ops.answer(world["path"], out["pending_id"], "yes")
    world["lab"].load([ask, said()])
    again = ops.route(world["path"], out["request"])
    first, retry = world["lab"].calls[2]["prompt"], world["lab"].calls[4]["prompt"]
    assert '"question": "Q1: Which country? Recommended: Yours"' in first and '"answer": "yes"' in first
    assert simple.ASKED_AGAIN in retry and again["kind"] == "plan" and len(world["lab"].calls) == 6


# --- a refused answer and what the calls cost --------------------------------------------------------------------------


def metered(world, monkeypatch) -> None:
    real = ops_models.route
    monkeypatch.setattr(ops_models, "route", lambda *args, **kw: {**real(*args, **kw), "billing": "metered"})
    world["lab"].metered = True


@pytest.mark.parametrize("on_a_key", [False, True])
def test_both_calls_are_counted_and_the_time_is_the_longer_one(world, monkeypatch, on_a_key):
    setting(world, "simple")
    if on_a_key:
        metered(world, monkeypatch)
    out = route(world, said())
    run = row(world, out["run_id"])
    assert (run["tokens"], run["attempts"], run["duration_ms"]) == (200, 2, 9)
    assert run["cost_usd"] == (pytest.approx(0.02) if on_a_key else None)


@pytest.mark.parametrize("side", [1, 2])
def test_a_lost_count_of_one_call_leaves_the_run_s_spend_unknown(world, monkeypatch, side):
    setting(world, "simple")
    metered(world, monkeypatch)
    world["lab"].lost = {side}
    out = route(world, said())
    run = row(world, out["run_id"])
    assert out["kind"] == "plan" and (run["tokens"], run["cost_usd"]) == (None, None)


@pytest.mark.parametrize("on_a_key", [False, True])
def test_a_retried_second_call_is_counted_and_kept_beside_the_first(world, monkeypatch, on_a_key):
    setting(world, "simple")
    if on_a_key:
        metered(world, monkeypatch)
    out = route(world, said(), second=["not json", said()])
    run = row(world, out["run_id"])
    assert out["kind"] == "plan" and (run["tokens"], run["attempts"], run["duration_ms"]) == (300, 3, 18)
    assert run["cost_usd"] == (pytest.approx(0.03) if on_a_key else None)
    folder = Path(out["run_dir"])
    assert (folder / "failed-1" / "outputs" / "response.md").read_text(encoding="utf-8") == "not json"
    assert not list((folder / "failed-1000").glob("failed-*"))
    assert simple.NOT_JSON in world["lab"].calls[2]["prompt"] and world["lab"].calls[2]["side"] == 2


def test_both_refused_twice_is_unrecognised_with_no_fifth_call(world):
    setting(world, "simple")
    out = route(world, "not json", "still not json")
    payload = item(world, out["pending_id"])["payload"]
    assert out["ending"] == "unclassified" and payload["raw"] == "still not json" and len(world["lab"].calls) == 4
    assert row(world, out["run_id"])["tokens"] == 400 and not (world["adapter"] / "last-router-prompt.md").exists()


@pytest.mark.parametrize("broken, kind, tokens", [("raise", "internal", 100), ("fail", "adapter", 200)])
@pytest.mark.parametrize("on_a_key", [False, True])
def test_a_call_that_fails_keeps_what_the_other_spent(world, monkeypatch, broken, kind, tokens, on_a_key):
    setting(world, "simple")
    if on_a_key:
        metered(world, monkeypatch)
    out = route(world, said(), second=[broken])
    run = row(world, out["run_id"])
    assert out["status"] == "failed" and out["failure"]["kind"] == kind and out["pending_id"] is None
    assert run["tokens"] == tokens and run["attempts"] == (1 if broken == "raise" else 2)
    if on_a_key:
        assert run["cost_usd"] == pytest.approx(0.02 if broken == "fail" else 0.01)


def test_a_retry_that_raises_keeps_what_every_call_spent(world):
    setting(world, "simple")
    out = route(world, said(), second=["not json", "raise"])
    run = row(world, out["run_id"])
    assert out["status"] == "failed" and run["tokens"] == 200 and run["attempts"] == 2


@pytest.mark.parametrize("answer", [said(), "not json"], ids=["good-answers", "refused-answers"])
def test_a_stop_during_the_calls_cancels_with_no_further_call(world, monkeypatch, answer):
    setting(world, "simple")
    monkeypatch.setattr(run_stop, "STOP_GRACE", 0.3)
    made = request(world)
    world["lab"].load([lambda: ops.cancel(world["path"], made) and answer], [answer])
    out = ops.route(world["path"], made)
    run = row(world, out["run_id"])
    assert out["status"] == "cancelled" and out["pending_id"] is None and len(world["lab"].calls) == 2
    assert run["status"] == "cancelled" and run["tokens"] == 200
    ctx = ops_core.context(world["path"])
    assert ctx["store"].pending_list(ctx["conn"], "open") == []


@pytest.mark.parametrize("budget, cap", [(None, 0.02), (0.5, 0.02), (0.08, 0.02), (0.05, 0.01), (0.04, 0.01), (0.03, 0.0)])
def test_the_cap_of_each_call(world, monkeypatch, budget, cap):
    setting(world, "simple")
    monkeypatch.setattr(ops_runs, "_budget", lambda *args, **kw: budget)
    world["lab"].load([said()])
    out = ops.route(world["path"], request(world))
    assert ops_simple.call_cap(budget) == cap
    if cap:
        assert [c["max_cost"] for c in world["lab"].calls] == [cap, cap]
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
    world["lab"].load([said(rest="and send it to the team")])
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
    assert out["kind"] == "plan" and out["unrouted"] == 0 and len(world["lab"].calls) == 4
    assert [u["reply"] for u in decision["payload"]["unrouted"]] == ["and print it"]
    assert decision["title"].endswith("(2 tasks, a part of the request)")
    assert "Not planned (delivery 2): and print it" in decision["body"].split("\n")


@pytest.mark.parametrize("answers, shown", [([said("none")], "short"), (["not json", "{still not}"], "Path: none")],   # a phone says "Path" for "Route"
                         ids=["a-none", "refused-twice"])
def test_a_delivery_with_no_route_shows_words_on_a_phone_and_no_json(world, answers, shown):
    setting(world, "simple")
    accept(world["path"], router="simple", policies=POLICIES, channels={"messaging": "staff"},
           messaging={"senders": {"telegram": [{"id": OWNER, "policy": "owner"}]}, "notices": "text"})
    world["lab"].load([said("demo-asks"), *answers])
    out = ops.say(world["path"], "For the studio:\n\n- the market\n- book a train", channel="messaging", sender=f"telegram:{OWNER}")
    assert f"Not planned 1: book a train.\n{shown}" in out["reply"] and "{" not in out["reply"]


# --- config ------------------------------------------------------------------------------------------------------------


def test_config_says_the_setting_and_whether_the_test_is_of_this_code_and_calls_no_docker(world, monkeypatch):
    monkeypatch.setattr(lab, "container_tool", lambda *a, **k: pytest.fail("config asked Docker"))
    path = world["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**raw, "router": "simple"}), encoding="utf-8")   # not accepted yet
    got = ops.config(world["path"])
    assert got["accepted"] is False and got["router"] == {"setting": "simple", "tested": True, "waiting": [], "changed": []}
    record(world, router_sha256="0" * 64)
    assert ops.config(world["path"])["router"]["tested"] is False
    Path(simple.RECORD).write_text("{", encoding="utf-8")
    assert ops.config(world["path"])["router"]["tested"] is False
