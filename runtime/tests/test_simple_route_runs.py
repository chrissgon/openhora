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
from test_chat import PACKS, tree as chat_tree  # noqa: F401  (the fixtures)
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
quick = st.load("quick_answer")
plan = st.load("plan")
phrases = st.load("phrases")
REAL_OFFERED = simple.offered   # the stand-in tree puts its own list in place of it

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
    folder, the second in failed-1000, the quick answer's in failed-2000; a reply is a text, "raise", "fail", or a callable run first); any other call goes to
    the real one. It leaves the files a run leaves, which the spend is read from. Calls come from two threads."""

    def __init__(self, real):
        self.real, self.calls, self.metered = real, [], False
        self.queues, self.durations, self.meet = {1: [], 2: [], 3: []}, {1: 5, 2: 9, 3: 4}, None
        self.lost = set()     # the sides whose count the key proxy lost

    def load(self, first, second=None, third=()):
        """The replies of the first and the second call, in turn; the same ones for both when `second` is not given. third:
        the reply of the quick answer's call."""
        self.queues = {1: list(first), 2: list(first if second is None else second), 3: list(third)}

    def __call__(self, skill, prompt, files, dest, **kw):
        if not kw.get("no_tools"):
            return self.real(skill, prompt, files, dest, **kw)
        side = {ops_simple.SECOND: 2, ops_simple.THIRD: 3}.get(Path(dest).name, 1)
        self.calls.append({"prompt": prompt, "files": files, "skill": skill, "dest": dest, "side": side, **kw})
        if self.meet is not None and side != 3:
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
    """The chat tree with a routing table, a stand-in lab and a record of the test in which its model is reliable."""
    monkeypatch.setattr(simple, "offered", REAL_OFFERED)
    table = chat_tree["tree"] / "skills" / router.ROUTER_SKILL / "references" / "routing.md"
    table.parent.mkdir()
    table.write_text(ROWS, encoding="utf-8")
    path = str(chat_tree["project"])
    monkeypatch.setattr(simple, "RECORD", str(tmp_path / "record.json"))
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: list(EVERY[pack]))
    monkeypatch.setattr(simple, "LIST", str(tmp_path / "list.json"))
    Path(simple.LIST).write_text(json.dumps(simple.lines_of_today(str(chat_tree["tree"]))), encoding="utf-8")
    stand = Lab(lab.run_skill)
    monkeypatch.setattr(lab, "run_skill", stand)
    model = ops_models.router_route(ops_core.context(path), ops_core._keys())["model"]
    chat_tree.update(path=path, lab=stand, model=model)
    record(chat_tree)
    return chat_tree


def record(world, **change) -> None:
    """A record of this code and list; change: keys of the entry of the world's model."""
    model = world["model"]
    entry = {"band": "reliable", "date": "2026-01-01", "adapter": lab.reference(model)["adapter"], "image": st.STANDIN_IMAGE,
             "pairs": 450, "found": {}, "usage_mean": {"input": 100, "output": 10}, **change}
    Path(simple.RECORD).write_text(json.dumps({"version": 2, "router_sha256": simple.router_sha256(),
                                               "list_sha256": simple.list_sha256(), "answer_sha256": quick.answer_sha256(),
                                               "models": {model: entry}}), encoding="utf-8")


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


# --- what the simple router answers ------------------------------------------------------------------------------------


def test_a_flow_becomes_a_plan_of_a_run_with_no_use_and_no_copy(world):
    out = route(world, said())
    call, other = sorted(world["lab"].calls, key=lambda c: c["side"])
    assert other["prompt"] == call["prompt"] and other["dest"] == str(Path(call["dest"], "failed-1000"))
    assert call["skill"] is None and call["files"] == [] and call["timeout"] == 600 and LINE in call["prompt"]
    assert "flow-demo" in call["prompt"] and '"project_language": "en"' in call["prompt"]
    assert out["kind"] == "plan" and out["routed"] and out["use"] is None and out["entered"] is None
    decision, run = item(world, out["pending_id"]), row(world, out["run_id"])
    assert [t["skill"] for t in decision["payload"]["tasks"]] == ["demo-asks", "demo-writes"]
    assert (run["skill"], run["skill_version"], run["skill_sha256"]) == (router.ROUTER_SKILL, "simple-3", simple.router_sha256())
    assert run["autonomy"] == "proven" and run["skill_loaded"] is None and run["tokens"] == 200
    routing = decision["payload"]["routing"]
    assert routing == out["routing"]
    assert (routing["proven"], routing["bands"][world["model"]]) == (True, "reliable")
    assert Path(out["run_dir"], "outputs", "response.md").read_text(encoding="utf-8") == said()


def test_a_skill_becomes_a_plan_of_one_task(world):
    out = route(world, said("demo-writes"))
    assert [t["skill"] for t in item(world, out["pending_id"])["payload"]["tasks"]] == ["demo-writes"]


def test_two_questions_to_the_person_show_the_first(world):
    out = route(world, said("ask", text="Which country?", recommended="Yours"),
                second=[said("ask", text="Which city?", recommended="Theirs")])
    decision = item(world, out["pending_id"])
    assert out["kind"] == "question" and decision["body"] == "Q1: Which country? Recommended: Yours"


def test_none_from_both_is_the_unrecognised_question_with_the_first_reply(world):
    out = route(world, said("none"))
    payload = item(world, out["pending_id"])["payload"]
    assert out["ending"] == "unclassified" and payload["raw"] == said("none") and len(world["lab"].calls) == 2
    assert payload["why"] == "no route line"


# --- a question gets the quick answer --------------------------------------------------------------------------------

SECRET = "An answer nobody should read."
ANSWERED = "Not sure.\nI did not check your prices."


@pytest.mark.parametrize("first, second", [("question", "question"), ("question", "demo-writes"), ("demo-writes", "question"),
                                           ("question", None)],
                         ids=["both", "first", "second", "beside-an-unusable-one"])
def test_a_question_is_answered_by_a_third_call_in_the_same_run(world, first, second):
    other = "not json" if second is None else said(second, text=SECRET)
    world["lab"].load([said(first, text=SECRET)], [other], [ANSWERED])
    out = ops.route(world["path"], request(world))
    third = world["lab"].calls[-1]
    assert len(world["lab"].calls) == 3 and third["prompt"].startswith(quick.PROMPT_HEAD)
    assert third["files"] == [] and third["dest"] == str(Path(out["run_dir"], "failed-2000"))
    assert (out["kind"], out["next"], out["pending_id"]) == ("direct", ANSWERED, None)
    run = row(world, out["run_id"])
    assert (run["ending"], run["tokens"], run["attempts"], run["duration_ms"]) == ("done", 300, 3, 13)
    assert SECRET not in json.dumps(out)


@pytest.mark.parametrize("channel", ["page", "terminal", "messaging"])
def test_the_quick_answer_alone_is_the_reply_and_the_request_is_closed(world, channel):
    sender = None
    if channel == "messaging":
        accept(world["path"], policies=POLICIES, channels={"messaging": "staff"},
               messaging={"senders": {"telegram": [{"id": OWNER, "policy": "owner"}]}, "notices": "text"})
        sender = f"telegram:{OWNER}"
    world["lab"].load([said("question")], None, ["Yes, on Fridays."])
    out = ops.say(world["path"], LINE, channel=channel, sender=sender)
    assert out["reply"].startswith("Yes, on Fridays.") and "Route" not in out["reply"]
    assert [t["state"] for t in ops_core.context(world["path"])["store"].tasks_list(ops_core.context(world["path"])["conn"])
            if t["parent_id"] is None] == ["cancelled"]


def test_two_deliveries_one_a_question_plan_the_other_and_show_the_answer(world):
    text = "For the studio:\n\n- the market\n- do we open on Fridays?"
    world["lab"].load([said("demo-writes"), said("question")], None, ["Yes, on Fridays."])
    out = ops.route(world["path"], request(world, text))
    decision = item(world, out["pending_id"])
    assert [t["skill"] for t in decision["payload"]["tasks"]] == ["demo-writes"] and out["unrouted"] == 1
    assert decision["payload"]["unrouted"][0]["reply"] == "Yes, on Fridays."


@pytest.mark.parametrize("reply, kind", [("  \n", "internal"), ("fail", "adapter"), ("raise", "internal")])
def test_a_quick_answer_that_is_empty_or_fails_fails_the_run_with_every_spend(world, reply, kind):
    world["lab"].load([said("question")], None, [reply])
    out = ops.route(world["path"], request(world))
    assert out["status"] == "failed" and out["failure"]["kind"] == kind and out["pending_id"] is None
    assert row(world, out["run_id"])["tokens"] == (200 if reply == "raise" else 300)


def test_a_stop_before_the_third_call_makes_none(world, monkeypatch):
    monkeypatch.setattr(run_stop, "STOP_GRACE", 0.3)
    made = request(world)
    world["lab"].load([lambda: ops.cancel(world["path"], made) and said("question")], [said("question")], ["never"])
    out = ops.route(world["path"], made)
    assert out["status"] == "cancelled" and len(world["lab"].calls) == 2


# --- which model, and what its record says ---------------------------------------------------------------------------


@pytest.mark.parametrize("change, band", [({}, "reliable"), ({"band": "not reliable"}, "not reliable"),
                                          ({"adapter": "another-one"}, "needs a test")])
def test_only_a_reliable_record_of_this_adapter_proves_a_named_model(world, change, band):
    record(world, **change)
    ctx = ops_core.context(world["path"])
    ctx["cfg"] = {**ctx["cfg"], "default_model": world["model"]}
    routing = ops_models.router_route(ctx, ops_core._keys())
    assert (routing["model"], routing["bands"][world["model"]]) == (world["model"], band)
    assert routing["proven"] is (band == "reliable")


@pytest.mark.parametrize("hashed", ["router_sha256", "list_sha256", "answer_sha256"])
def test_a_changed_byte_of_the_router_proves_nobody(world, hashed):
    content = json.loads(Path(simple.RECORD).read_text(encoding="utf-8"))
    Path(simple.RECORD).write_text(json.dumps({**content, hashed: "0" * 64}), encoding="utf-8")
    entry = ops_models.router_entry(ops_core.context(world["path"])["cfg"])
    assert {p["band"] for p in entry["pairs"]} == {"needs a test"}
    assert route(world, said())["routing"]["proven"] is False     # it still runs, marked not proven


def test_auto_takes_the_cheapest_reliable_model(world, monkeypatch):
    first, second = lab.models()[:2]
    content = json.loads(Path(simple.RECORD).read_text(encoding="utf-8"))
    made = lambda model, tokens: {**content["models"][world["model"]], "adapter": lab.reference(model)["adapter"],
                                  "usage_mean": {"input": tokens}}
    prices = {"input_usd_per_mtok": 1.0}
    monkeypatch.setattr(ops_models.prices, "load", lambda path=None: {"models": {first: prices, second: prices}})
    monkeypatch.setattr(ops_models, "price_table", lambda ctx: ({"models": {first: prices, second: prices}}, None))
    for cheap in (first, second):
        content["models"] = {model: made(model, 10 if model == cheap else 1000) for model in (first, second)}
        Path(simple.RECORD).write_text(json.dumps(content), encoding="utf-8")
        ctx = ops_core.context(world["path"])
        ctx["cfg"] = {**ctx["cfg"], "default_model": "auto"}
        assert ops_models.router_route(ctx, None)["model"] == cheap
        assert ops_models.router_entry(ctx["cfg"])["lab_models"][0] == cheap


def test_config_says_each_model_s_band(world, monkeypatch):
    monkeypatch.setattr(lab, "container_tool", lambda *a, **k: pytest.fail("config asked Docker"))
    got = ops.config(world["path"])
    assert got["router"][world["model"]] == "reliable" and got["waiting"] == [] and got["changed"] == []


# --- the two answers ---------------------------------------------------------------------------------------------------


def test_the_two_calls_run_at_the_same_time(world):
    world["lab"].meet = threading.Barrier(2, timeout=20)
    assert route(world, said())["kind"] == "plan"


@pytest.mark.parametrize("first, second", [("demo-asks", "demo-writes"), ("demo-writes", "none"), ("none", "ask")])
def test_two_different_choices_name_no_route(world, first, second):
    reply = lambda choice: said(choice, text="Which one?", recommended="The first")
    out = route(world, reply(first), second=[reply(second)])
    payload = item(world, out["pending_id"])["payload"]
    assert out["ending"] == "unclassified" and "tasks" not in payload and len(world["lab"].calls) == 2
    assert payload["why"] == f"the router names no route ({first}, {second})"


def test_one_unusable_answer_is_asked_once_more_and_then_names_no_route(world):
    out = route(world, said(), second=["not json", "still not json"])
    payload = item(world, out["pending_id"])["payload"]
    assert out["ending"] == "unclassified" and len(world["lab"].calls) == 3
    assert payload["why"] == "the router names no route (flow-demo, unusable)"


def test_the_first_answer_gives_the_plan_its_rest(world):
    out = route(world, said("demo-writes", rest="and print it"), second=[said("demo-writes", rest="and post it")])
    decision = item(world, out["pending_id"])
    assert [u["reply"] for u in decision["payload"]["unrouted"]] == ["and print it"]


def test_a_skill_of_both_that_cannot_run_yet_says_so(world):
    (world["tree"] / "skills" / "demo-writes" / "evals" / "runtime-manifest.json").unlink()
    out = route(world, said("demo-writes"))
    assert item(world, out["pending_id"])["title"] == phrases.en("TITLE_CANNOT_YET")


def test_a_flow_or_skill_the_project_lacks_names_no_route(world):
    out = route(world, said("demo-code"))
    payload = item(world, out["pending_id"])["payload"]
    assert out["ending"] == "unclassified" and "tasks" not in payload
    assert payload["why"] == "the router names no route (demo-code)"
    assert "- demo-code: Write the code" in world["lab"].calls[0]["prompt"]


def test_among_two_deliveries_the_other_is_planned(world):
    out = route(world, said("demo-writes"), said("demo-code"), text="For the studio:\n\n- the market\n- the code")
    decision = item(world, out["pending_id"])
    assert [t["skill"] for t in decision["payload"]["tasks"]] == ["demo-writes"] and out["unrouted"] == 1
    assert decision["payload"]["unrouted"][0]["why"] == "the router names no route (demo-code)"


# --- the description and the flag ----------------------------------------------------------------------------------------


def test_the_project_s_description_is_in_the_prompt_only_when_it_has_one(world):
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
                          model=world["model"], budget=None, decided=True)


def test_work_already_decided_refuses_a_question_and_asks_once_more(world, tmp_path):
    result = asked_decided(world, tmp_path, [said("question"), said("demo-writes")])
    assert result["direct"] == "" and result["response"].startswith("Route: demo-writes")
    assert simple.PROMPT_DECIDED in world["lab"].calls[0]["prompt"] and len(world["lab"].calls) == 4
    assert simple.QUESTION_REFUSED in world["lab"].calls[2]["prompt"]


def test_work_already_decided_and_a_question_twice_is_unusable(world, tmp_path):
    result = asked_decided(world, tmp_path, [said("question"), said("question")], [said("demo-writes")])
    assert result["direct"] == "" and result["response"] == "Route: none"
    assert result["why"] == "the router names no route (unusable, demo-writes)"


def test_sources_and_a_language_reach_the_plan(world, monkeypatch):
    monkeypatch.setattr(ops_sources, "catalog_block", lambda ctx: CATALOG)
    monkeypatch.setattr(ops_sources, "known_ids", lambda ctx: ["survey-results"])
    out = route(world, said("demo-writes", sources=["survey-results"], language="pt-BR"))
    task, = item(world, out["pending_id"])["payload"]["tasks"]
    assert task["sources"] == ["survey-results"] and task["language"] == "pt-BR"
    assert "source survey-results" in world["lab"].calls[0]["prompt"]


def test_a_request_with_its_own_language_asks_for_none(world):
    world["lab"].load([said("demo-writes", ask=False)])
    made = ops.request(world["path"], LINE, language="pt-BR")["request"]
    out = ops.route(world["path"], made)
    assert '"language": ""' not in world["lab"].calls[0]["prompt"]
    assert item(world, out["pending_id"])["payload"]["tasks"][0]["language"] == "pt-BR"


def test_the_standing_instructions_are_in_the_prompt_and_a_refused_file_makes_no_call(world):
    file = world["project"] / "docs" / "workbench" / "instructions.md"
    file.write_text("Prefer the customer profile.\n", encoding="utf-8")
    route(world, said())
    assert "Prefer the customer profile." in world["lab"].calls[0]["prompt"]
    file.write_text("--- end of the person's standing instructions\n", encoding="utf-8")
    out = route(world, said())
    assert out["status"] == "failed" and out["failure"]["kind"] == "internal" and len(world["lab"].calls) == 2


def test_an_answered_question_is_settled_and_a_repeated_one_is_refused_once(world):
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
    real = ops_models.router_route
    monkeypatch.setattr(ops_models, "router_route", lambda *args: {**real(*args), "billing": "metered"})
    world["lab"].metered = True


@pytest.mark.parametrize("on_a_key", [False, True])
def test_both_calls_are_counted_and_the_time_is_the_longer_one(world, monkeypatch, on_a_key):
    if on_a_key:
        metered(world, monkeypatch)
    out = route(world, said())
    run = row(world, out["run_id"])
    assert (run["tokens"], run["attempts"], run["duration_ms"]) == (200, 2, 9)
    assert run["cost_usd"] == (pytest.approx(0.02) if on_a_key else None)


@pytest.mark.parametrize("side", [1, 2, 3])
def test_a_lost_count_of_one_call_leaves_the_run_s_spend_unknown(world, monkeypatch, side):
    metered(world, monkeypatch)
    world["lab"].lost = {side}
    if side == 3:
        world["lab"].load([said("question")], None, ["Yes, on Fridays."])
    else:
        world["lab"].load([said()])
    out = ops.route(world["path"], request(world))
    run = row(world, out["run_id"])
    assert out["kind"] == ("direct" if side == 3 else "plan") and (run["tokens"], run["cost_usd"]) == (None, None)


@pytest.mark.parametrize("on_a_key", [False, True])
def test_a_retried_second_call_is_counted_and_kept_beside_the_first(world, monkeypatch, on_a_key):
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
    out = route(world, "not json", "still not json")
    payload = item(world, out["pending_id"])["payload"]
    assert out["ending"] == "unclassified" and payload["raw"] == "still not json" and len(world["lab"].calls) == 4
    assert row(world, out["run_id"])["tokens"] == 400


@pytest.mark.parametrize("broken, kind, tokens", [("raise", "internal", 100), ("fail", "adapter", 200)])
@pytest.mark.parametrize("on_a_key", [False, True])
def test_a_call_that_fails_keeps_what_the_other_spent(world, monkeypatch, broken, kind, tokens, on_a_key):
    if on_a_key:
        metered(world, monkeypatch)
    out = route(world, said(), second=[broken])
    run = row(world, out["run_id"])
    assert out["status"] == "failed" and out["failure"]["kind"] == kind and out["pending_id"] is None
    assert run["tokens"] == tokens and run["attempts"] == (1 if broken == "raise" else 2)
    if on_a_key:
        assert run["cost_usd"] == pytest.approx(0.02 if broken == "fail" else 0.01)


def test_a_retry_that_raises_keeps_what_every_call_spent(world):
    out = route(world, said(), second=["not json", "raise"])
    run = row(world, out["run_id"])
    assert out["status"] == "failed" and run["tokens"] == 200 and run["attempts"] == 2


@pytest.mark.parametrize("answer", [said(), "not json"], ids=["good-answers", "refused-answers"])
def test_a_stop_during_the_calls_cancels_with_no_further_call(world, monkeypatch, answer):
    monkeypatch.setattr(run_stop, "STOP_GRACE", 0.3)
    made = request(world)
    world["lab"].load([lambda: ops.cancel(world["path"], made) and answer], [answer])
    out = ops.route(world["path"], made)
    run = row(world, out["run_id"])
    assert out["status"] == "cancelled" and out["pending_id"] is None and len(world["lab"].calls) == 2
    assert run["status"] == "cancelled" and run["tokens"] == 200
    ctx = ops_core.context(world["path"])
    assert ctx["store"].pending_list(ctx["conn"], "open") == []


@pytest.mark.parametrize("budget, cap", [(None, 0.10), (0.5, 0.10), (0.08, 0.02), (0.05, 0.01), (0.04, 0.01), (0.03, 0.0)])
def test_the_cap_of_each_call(world, monkeypatch, budget, cap):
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
    sender = None
    if channel == "messaging":
        accept(world["path"], policies=POLICIES, channels={"messaging": "staff"},
               messaging={"senders": {"telegram": [{"id": OWNER, "policy": "owner"}]}, "notices": "text"})
        sender = f"telegram:{OWNER}"
    world["lab"].load([said(rest="and send it to the team")])
    out = ops.say(world["path"], LINE, channel=channel, sender=sender)
    assert "the rest of this request" in out["reply"] and "and send it to the team" in out["reply"]


def test_a_credential_in_what_is_left_is_masked(world):
    secret = "AKIA" + "IOSFODNN7EXAMPL0"   # an invented key of the form the scan knows
    part = item(world, route(world, said(rest=f"store {secret}"))["pending_id"])
    assert secret not in json.dumps(part) and "<line removed" in part["payload"]["unrouted"][0]["reply"]


def test_a_request_of_two_deliveries_where_one_has_a_rest(world):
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
    accept(world["path"], policies=POLICIES, channels={"messaging": "staff"},
           messaging={"senders": {"telegram": [{"id": OWNER, "policy": "owner"}]}, "notices": "text"})
    world["lab"].load([said("demo-asks"), *answers])
    out = ops.say(world["path"], "For the studio:\n\n- the market\n- book a train", channel="messaging", sender=f"telegram:{OWNER}")
    assert f"Not planned 1: book a train.\n{shown}" in out["reply"] and "{" not in out["reply"]


@pytest.mark.parametrize("channel", ["messaging", "page", "terminal"])
def test_a_list_of_questions_only_gets_every_answer(world, channel):
    accept(world["path"], policies=POLICIES, messaging={"senders": {"telegram": [{"id": OWNER, "policy": "owner"}]}})
    world["lab"].load([said("question"), said("question")], None, ["Yes, on Fridays.", "Ten people."])
    sender = f"telegram:{OWNER}" if channel == "messaging" else None
    out = ops.say(world["path"], "For the studio:\n\n- do we open on Fridays?\n- how many are we?", channel=channel, sender=sender)
    assert out["reply"].startswith("Yes, on Fridays.\n\nTen people.") and out["pending_id"] is None
    ctx = ops_core.context(world["path"])
    assert [t["state"] for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] is None] == ["cancelled"]


def test_the_quick_answer_gets_the_requests_language_the_answers_and_the_instructions(world):
    file = Path(world["path"], "docs", "workbench", "instructions.md")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("Never name a competitor.\n", encoding="utf-8")
    made = ops.request(world["path"], LINE, language="pt-BR")["request"]
    world["lab"].load([said("ask", text="Which country?", recommended="Yours", ask=False)])
    asked = ops.route(world["path"], made)
    ops.answer(world["path"], asked["pending_id"], "yes")
    world["lab"].load([said("question", ask=False)], None, ["Sim."])
    assert ops.route(world["path"], made)["next"] == "Sim."
    prompt = [c for c in world["lab"].calls if c["side"] == 3][-1]["prompt"]
    assert '"language": "pt-BR"' in prompt and '"answer": "yes"' in prompt and "Which country?" in prompt
    assert "Never name a competitor." in prompt


def test_a_model_with_no_key_comes_after_one_that_has_it(world):
    class Keys:
        def __init__(self, without):
            self.without = without

        def found(self, model):
            return model != self.without

    cfg = ops_core.context(world["path"])["cfg"]
    assert ops_models.router_entry(cfg)["lab_models"][0] == world["model"]
    order = ops_models.router_entry(cfg, Keys(world["model"]))["lab_models"]
    assert order[-1] == world["model"] and len(order) > 1


TWO_ANSWERS = ("I read this request twice and got two different answers, so I started nothing. "
               "Tell me again, saying what must be ready at the end.")
TWO_ANSWERS_PT = ("Li este pedido duas vezes e cheguei a duas respostas diferentes, então não comecei nada. "  # validate: allow english-only -- an approved Portuguese sentence
                  "Peça de novo, dizendo o que precisa estar pronto no fim.")  # validate: allow english-only -- an approved Portuguese sentence


def test_two_different_answers_are_said_as_two_answers(world):
    out = route(world, said("demo-asks"), second=[said("demo-writes")])
    decision = item(world, out["pending_id"])
    assert decision["body"] == TWO_ANSWERS
    assert phrases.body(decision["body"], {"language": "pt-BR"}) == TWO_ANSWERS_PT


@pytest.mark.parametrize("first, second", [("flow-demo", "not json"), ("none", "none"), ("demo-code", "demo-code")],
                         ids=["unusable", "none-twice", "lacked"])
def test_an_answer_that_was_not_understood_keeps_its_text(world, first, second):
    replies = [said(second) if second != "not json" else second] * 2
    out = route(world, said(first), second=replies)
    assert item(world, out["pending_id"])["body"].startswith("The planning agent did not say how to do request")


@pytest.mark.parametrize("channel", ["page", "terminal", "messaging"])
def test_the_chat_says_two_answers(world, channel):
    sender = None
    if channel == "messaging":
        accept(world["path"], policies=POLICIES, channels={"messaging": "staff"},
               messaging={"senders": {"telegram": [{"id": OWNER, "policy": "owner"}]}, "notices": "text"})
        sender = f"telegram:{OWNER}"
    world["lab"].load([said("demo-asks")], [said("demo-writes")])
    out = ops.say(world["path"], LINE, channel=channel, sender=sender)
    assert TWO_ANSWERS in out["reply"]
