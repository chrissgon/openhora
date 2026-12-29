"""Tests of a model the person added to their project that the gate file does not list (package ANY-MODEL-1): the form of the key, the
command that adds it, who may name it, what its runs are released by, the limit in money with a price from the table, a typed one and none,
and the sentences. The runs are the lab's own with a stand-in adapter; offline (no model, no container). Invented names and prices.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_other_models.py
"""
from __future__ import annotations

import hashlib
import json
import os

import pytest

import standin_tree as st
import test_older_base as older_base
from test_changeset import tree as code_tree  # noqa: F401  (a fixture)
from test_flow_task_limits import approved_task, with_limit
from test_model_choice import BUSINESS, agent_of, config_path, configure, open_reviews, planned, runs, tree  # noqa: F401  (a fixture)
from test_ops_flows import world  # noqa: F401  (the fixture of the flows' tests)
from test_task_cost_total import given, plan_starts
from test_token_budget_stop import meters

autonomy = st.load("autonomy")
changeset = st.load("changeset")
lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_models = st.load("ops_models")
ops_routines = st.load("ops_routines")
ops_task_run = st.load("ops_task_run")
other_models = st.load("other_models")
phrases = st.load("phrases")
prices = st.load("prices")
project_config = st.load("project_config")
refusal_note = st.load("refusal_note")

ROOT = str(st.REPO)
RULE = other_models.rules(ROOT)["claude-code"]  # the one adapter that takes a model today
OWN = RULE["example"]
NEXT = OWN[:-1] + "9"      # a model of the same form that no price table knows
TYPED = "input=4 output=20 cache-read=0.2 cache-write=5 cache-write-1h=8 long=none"
PAGE = "https://prices.example/models"
GATE = {"m": {"aliases": [], "adapter": "h", "pass_env": [], "route": "r", "upstream_models": ["m", "small-haiku"], "price_source": PAGE,
              "run_token_budget": 5_000_000}}


def outside(monkeypatch, built):
    """The stand-in adapter takes the person's own models, and the gate file is GATE."""
    manifest = built["adapter"] / "adapter.json"
    manifest.write_text(json.dumps({**json.loads(manifest.read_text()), "other_models": RULE}), encoding="utf-8")
    monkeypatch.setattr(lab, "outside_entry", lambda model: other_models.entry(str(built["tree"]), GATE, model))
    listed, table = lab.reference, prices.load()
    table["models"][OWN] = table["models"]["small-haiku"] = other_models.price_entry({"price": other_models.parse_price(TYPED, PAGE, "2026-01-02")})
    monkeypatch.setattr(prices, "load", lambda path=None: table)

    def reference(model=None):
        entry = lab.outside_entry(model)
        return {**listed("m"), "outside": True, "model": model, "route": "r", "task_ceiling_usd": entry["task_ceiling_usd"]} if entry else {**listed(model), "route": "r"}
    monkeypatch.setattr(lab, "reference", reference)
    return built


def tokens(count: int) -> dict:
    """What the key proxy leaves after answers of so many tokens."""
    return {"input": count, "output": 0, "cache_read": 0, "cache_write": 0, "unknown_responses": 0, "in_flight": 0, "refused": {}}


@pytest.fixture
def own(tree, monkeypatch):  # noqa: F811
    return outside(monkeypatch, tree)


@pytest.fixture
def boxes(world, monkeypatch):  # noqa: F811
    """What each start hands to the kit beside the prompt; the world's project has the two models of the person."""
    outside(monkeypatch, world)
    seen, kit = [], lab.load()
    real = kit.run_failure

    def run_failure(*args, **kwargs):
        box = kwargs["box"]
        seen.append({"money": box.get("money"), "tokens": box["other"].get("tokens"), "gate": json.load(open(box["other"]["gate"], encoding="utf-8")), "path": box["other"]["gate"],
                     "route_model": box["other"]["route_model"]})
        return real(*args, **kwargs)
    monkeypatch.setattr(kit, "run_failure", run_failure)
    return seen


def add(project, model=OWN, accept=True, **more):
    return ops.other_model(str(project), model, accept=accept, channel="terminal", **more)


def listed(project) -> dict:
    return json.loads((project / "docs" / "workbench" / "runtime.json").read_text(encoding="utf-8")).get("other_models")


# --- the key and the command ------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["opus", OWN + "[1m]", OWN + ":online", OWN + "/../x", OWN + "\n", " " + OWN, OWN.upper(), "openrouter/x/y", "", 3])
def test_only_the_full_id_of_a_model_can_be_added(name):
    assert not other_models.takes(ROOT, name)
    with pytest.raises(ValueError):
        other_models.checked(ROOT, {name: {}})


@pytest.mark.parametrize("settings", [
    [], {"adapter": "x"}, {"route": "x"}, {"price": 4}, {"price": "free"}, {"limit_usd": 0.001}, {"limit_usd": True}, {"limit_usd": float("nan")},
    {"limit_usd": float("inf")}, {"limit_tokens": 5}, {"limit_tokens": 2e6}, {"web": "yes"}])
def test_a_setting_out_of_its_form_is_refused(settings):
    with pytest.raises(ValueError):
        other_models.checked(ROOT, {OWN: settings})
    assert other_models.checked(ROOT, None) == {} and other_models.checked(ROOT, {OWN: {}}) == {OWN: {}}


def test_a_typed_price_says_every_kind_and_whether_a_long_request_costs_more():
    price = other_models.parse_price(TYPED, PAGE, "2026-01-02")
    assert other_models.price_entry({"price": price}) == {
        "input_usd_per_mtok": 4, "output_usd_per_mtok": 20, "cache_read_usd_per_mtok": 0.2, "cache_write_usd_per_mtok": 5,
        "cache_write_1h_usd_per_mtok": 8, "source": PAGE, "accessed": "2026-01-02"}
    long = TYPED.replace("long=none", "long-over=100000 long-input=8 long-output=40 long-cache-read=0.4 long-cache-write=10 long-cache-write-1h=16")
    entry = other_models.price_entry({"price": other_models.parse_price(long, PAGE, "2026-01-02")})
    assert entry["long_over_prompt_tokens"] == 100000 and entry["long_output_usd_per_mtok"] == 40
    for bad in (TYPED.replace(" long=none", ""), TYPED.replace("output=20 ", ""), TYPED + " input=5", TYPED.replace("20", "x"),
                TYPED.replace("output=20", "output=0"), TYPED + " tax=1"):
        with pytest.raises(ValueError):
            other_models.parse_price(bad, PAGE, "2026-01-02")
    with pytest.raises(ValueError):
        other_models.parse_price(TYPED, None, "2026-01-02")      # the page it was read on


def test_the_command_shows_everything_and_writes_only_when_accepted(own):
    project = own["project"]
    shown = add(project, accept=False, limit_usd="8")
    assert shown["written"] is False and listed(project) is None and "--accept" in shown["next"] and f"--model {OWN}" in shown["next"]
    assert shown["price"]["output_usd_per_mtok"] == 20 and shown["price_from"] == "runtime/prices.json" and shown["limit_usd"] == 8
    assert shown["notice"] == phrases.en("MODEL_ADD_NOTICE").format(model=OWN)
    done = add(project, limit_usd="8")
    assert (done["accepted"], done["by"]) == (True, "person") and listed(project) == {OWN: {"limit_usd": 8.0}}
    assert add(project, remove=True)["accepted"] is True and listed(project) == {}
    for channel in ("page", "messaging", "mcp", "chat", None):      # a caller that does not say it is the terminal is not
        for more in ({"accept": True}, {}, {"remove": True}):
            with pytest.raises(ops.OpsError, match="in the terminal"):
                ops.other_model(str(project), OWN, channel=channel, **more)
    assert listed(project) == {}


def test_a_model_with_no_price_asks_for_one_or_for_the_word_unknown(own):
    with pytest.raises(ops.OpsError) as refused:
        add(own["project"], NEXT)
    assert str(refused.value).startswith(phrases.en("MODEL_NO_PRICE").format(model=NEXT)) and listed(own["project"]) is None
    typed = add(own["project"], NEXT, price=TYPED, price_source=PAGE)
    assert typed["price_from"] == "you" and typed["limit_usd"] == RULE["limit_usd"]
    with pytest.raises(ops.OpsError, match="no limit in dollars"):
        add(own["project"], NEXT, price="unknown", limit_usd="8")
    bare = add(own["project"], NEXT, price="unknown")
    assert (bare["price"], bare["limit_usd"], bare["limit_tokens"]) == ("unknown", None, 5_000_000)


def test_a_wrong_number_of_tokens_is_said_with_the_name_the_person_typed_and_its_unit(own):
    with pytest.raises(ops.OpsError, match=r"--limit-use \(limit_tokens\) is a whole number of tokens from 100000 "):
        add(own["project"], limit_use=5)


def test_a_file_that_waits_for_its_acceptance_is_not_accepted_by_the_way(own):
    raw = json.loads(config_path(own).read_text(encoding="utf-8"))
    config_path(own).write_text(json.dumps({**raw, "max_running": 2}), encoding="utf-8")
    with pytest.raises(ops.OpsError):
        add(own["project"])


# --- who may name it, and what releases its runs ------------------------------------------------------------------------------------------


def test_a_name_that_is_not_on_the_list_is_refused_and_a_short_name_is_no_model(own):
    path = str(own["project"])
    with pytest.raises(ops.OpsError) as refused:
        ops.request(path, "Invented request.", model=OWN)
    assert str(refused.value) == phrases.en("MODEL_NOT_ADDED").format(model=OWN)
    with pytest.raises(ops.OpsError):
        ops.request(path, "Invented request.", model="opus")
    add(own["project"])
    planned(own, model=OWN)
    add(own["project"], remove=True)      # taken out after the request: the run is refused
    for _round in range(2):      # a plain reason, at every round: never "tried again shortly"
        assert ops.dispatch(path)["ran"] == [] and runs(own) == []
        [held] = ops.status(path)["held"]
        assert held["reason"] == "the chosen model cannot be used here" and held["next"] == phrases.en("MODEL_NOT_ADDED").format(model=OWN)
    add(own["project"])
    assert len(ops.dispatch(path)["ran"]) == 1, "added again, it runs"


def test_named_on_a_request_it_runs_supervised_whatever_the_mode_and_the_card_says_it(own):
    path = str(own["project"])
    add(own["project"])
    planned(own, model=OWN)
    result = ops.dispatch(path)
    assert [(r["model"], r["autonomy"]) for r in runs(own)] == [(OWN, "supervised")] and result["released"] == []
    [review] = open_reviews(own)
    item = ops.pending(path, review["id"])
    assert item["payload"]["notes"] == [["MODEL_UNTESTED", {}]] and item["body"].startswith(phrases.en("MODEL_UNTESTED"))
    assert not refusal_note.asks(item), "the note only tells"


def test_on_an_agent_the_persons_consent_releases_it_and_only_for_that_model_and_mode(own):
    path = str(own["project"])
    add(own["project"])
    with pytest.raises(ops.OpsError) as refused:
        ops.set_model(path, "business", OWN, channel="terminal")
    assert autonomy.CONSENT_WARNING in str(refused.value)
    ops.set_model(path, "business", OWN, consent=True, accept=True, channel="terminal")
    assert agent_of(own)["consent"] == {"model": OWN, "mode": "autonomous"}
    planned(own)
    result = ops.dispatch(path)
    assert [(r["model"], r["autonomy"]) for r in runs(own)] == [(OWN, "consent")]      # never "proven"
    assert [r["by"] for r in result["released"]] == ["mode:autonomous"]
    ctx = ops_core.context(path)
    for wrong in ({"model": NEXT, "mode": "autonomous"}, {"model": OWN, "mode": "autonomous-with-policy"}, None):
        ctx["cfg"]["area_agents"]["business"]["consent"] = wrong
        routing = ops_models.route(ctx, "demo-writes", {}, None, {"agent": "business"})
        assert (routing["model"], routing["autonomy"], routing["proven"]) == (OWN, "supervised", False)
    ctx["cfg"]["area_agents"]["business"]["consent"] = {"model": OWN, "mode": "autonomous"}
    assert ops_models.route(ctx, "demo-writes", {}, None, {"agent": "business"}, OWN)["autonomy"] == "supervised", "a word on one run gives no consent"


def test_a_routines_own_consent_covers_that_model_and_no_other():
    record = {"state": "active", "consent": 1, "model": OWN}
    assert ops_routines.consent_in_force(record, OWN) and not ops_routines.consent_in_force(record, NEXT)
    assert not ops_routines.consent_in_force({**record, "consent": 0}, OWN) and not ops_routines.consent_in_force({**record, "state": "paused"}, OWN)


def test_a_routine_may_name_it_and_a_routine_that_follows_the_default_never_gets_it(own):
    add(own["project"])
    ctx = ops_core.context(str(own["project"]))
    assert ops_routines.effective_model(ctx, {"model": OWN}) == OWN
    ctx["cfg"]["default_model"] = OWN
    with pytest.raises(ops_core.OpsError):
        ops_routines.effective_model(ctx, {"model": None})


def test_auto_never_takes_it_and_it_is_never_the_default(own):
    add(own["project"])
    ctx = ops_core.context(str(own["project"]))
    assert ops_models.route(ctx, "demo-writes", {}, None, None, "auto")["model"] == "m"
    assert OWN not in [p["model"] for p in ops_models.router_entry(ctx["cfg"])["pairs"]]
    ctx["cfg"]["default_model"] = OWN
    with pytest.raises(ops_core.OpsError):
        ops_models.route(ctx, "demo-writes", {}, None)
    assert ops_models.route(ctx, "demo-writes", {}, None, None, "auto")["model"] == "m"


def test_a_contained_run_which_the_social_handlers_make_refuses_it_as_the_default(own):
    add(own["project"])
    before = config_path(own).read_text(encoding="utf-8")
    config_path(own).write_text(json.dumps({**json.loads(before), "default_model": OWN}), encoding="utf-8")
    with pytest.raises(project_config.ConfigError, match="never the default"):      # the file itself is refused
        project_config.load(str(own["project"]))
    config_path(own).write_text(before, encoding="utf-8")
    ctx = ops_core.context(str(own["project"]))
    ctx["cfg"]["default_model"] = OWN
    with pytest.raises(ops_core.OpsError, match="never the project's default_model"):
        st.load("ops_contained").routed(ctx, "demo-writes")


def test_the_web_is_off_until_the_person_turns_it_on(own):
    for web in (False, True):
        add(own["project"], web=web)
        ctx = ops_core.context(str(own["project"]))
        assert ops_models.route(ctx, "demo-writes", {"web": True}, None, None, OWN)["web"] is web


def test_once_the_gate_file_lists_it_the_persons_entry_is_not_read(own, monkeypatch):
    add(own["project"])
    monkeypatch.setitem(GATE, OWN, {**GATE["m"], "aliases": []})
    assert lab.outside_entry(OWN) is None
    monkeypatch.setattr(lab, "resolve_model", lambda model=None: model or "m")
    assert ops_models.check_word(OWN, {"other_models": {OWN: {"web": True}}}) == OWN


def test_the_agents_read_offers_it_beside_the_listed_models(own):
    add(own["project"])
    [agent] = ops.agents(str(own["project"]))["agents"]
    assert OWN in json.dumps(agent)


# --- a run: the key proxy's entry and the limits -------------------------------------------------------------------------------------------


def go(world, *starts, model=OWN, settings=None, **limits):  # noqa: F811
    more = dict(settings or {})
    add(world["project"], model, **more)
    approved_task(world, with_limit(**(limits or {"timeout_seconds": 60})))
    plan_starts(world, *starts)
    return ops.run_next(world["path"], model=model)


def test_every_start_gets_its_entry_and_what_is_left_of_its_limit(world, boxes):  # noqa: F811
    out = go(world, "limit 1.00", "early 1.00", "ok 0.01")
    assert out["status"] == "ok" and given(world) == ["5.00", "4.00", "3.00"] and len(boxes) >= 3      # a pause (and its trial call), a retry
    for box in boxes:
        assert box["route_model"] == "m" and list(box["gate"]["models"]) == [OWN]
        assert box["gate"]["models"][OWN]["upstream_models"] == [OWN, "small-haiku"] and not os.path.exists(box["path"])
    assert boxes[0]["money"]["prices"][OWN]["output_usd_per_mtok"] == 20 and boxes[0]["money"]["tokens"] >= 25_000_000


@pytest.mark.parametrize("own_limit, amount", [({}, "8.00"), ({"max_cost_usd": 12}, "12.00")])
def test_the_persons_amount_for_the_model_holds_and_the_tasks_own_replaces_it(world, boxes, own_limit, amount):  # noqa: F811
    assert go(world, "ok 0.01", settings={"limit_usd": "8"}, timeout_seconds=60, **own_limit)["status"] == "ok" and given(world) == [amount]


def test_a_typed_price_ten_times_too_low_is_caught_by_the_lower_stop_in_tokens(world, boxes):  # noqa: F811
    low = "input=0.4 output=2 cache-read=0.02 cache-write=0.5 cache-write-1h=0.8 long=none"
    assert go(world, "ok 0.01", model=NEXT, settings={"price": low, "price_source": PAGE})["status"] == "ok"
    assert boxes[0]["money"]["tokens"] == other_models.TYPED_TOKENS == 20_000_000 and boxes[0]["money"]["prices"][NEXT]["input_usd_per_mtok"] == 0.4


def test_with_the_word_unknown_the_tool_gets_no_amount_and_the_tokens_are_for_all_the_starts(world, boxes, monkeypatch):  # noqa: F811
    meters(monkeypatch, tokens(300_000), tokens(1000))
    assert go(world, "early 9.99", "ok 0.01", model=NEXT, settings={"price": "unknown", "limit_use": 700_000})["status"] == "ok"
    assert given(world) == ["none", "none"] and [b["tokens"] for b in boxes] == [700_000, 400_000] and {b["money"] for b in boxes} == {None}


@pytest.mark.parametrize("count, reason", [({"input": 400_000}, lab.NOT_ALLOWED), ({"input": 5, "unknown_responses": 1}, lab.NOT_KNOWN)])
def test_no_new_start_when_too_few_tokens_are_left_or_the_count_is_not_whole(world, boxes, monkeypatch, count, reason):  # noqa: F811
    meters(monkeypatch, {**tokens(0), **count})
    out = go(world, "early 0.01", "ok 0.01", model=NEXT, settings={"price": "unknown", "limit_use": 700_000})
    assert len(boxes) == 1 and out["status"] == "failed" and out["failure"]["reason"].endswith(reason)


def test_the_lower_stop_beside_a_typed_price_is_for_all_the_starts(world, boxes, monkeypatch):  # noqa: F811
    meters(monkeypatch, {**tokens(6_000_000), "usd": 0.5}, tokens(1000))
    assert go(world, "early 0.50", "ok 0.01", model=NEXT, settings={"price": TYPED, "price_source": PAGE})["status"] == "ok"
    assert [b["money"]["tokens"] for b in boxes] == [20_000_000, 14_000_000] and given(world) == ["5.00", "4.50"]


def test_a_task_with_an_amount_of_its_own_is_held_with_the_reason_when_the_price_is_unknown(world, boxes):  # noqa: F811
    with pytest.raises(ops.OpsError) as refused:
        go(world, "ok 0.01", model=NEXT, settings={"price": "unknown"}, max_cost_usd=2)
    assert str(refused.value).endswith(phrases.en("MODEL_NO_PRICE").format(model=NEXT)) and boxes == []


def test_a_small_model_with_no_price_is_named(own, monkeypatch):
    table = prices.load()
    del table["models"]["small-haiku"]
    with pytest.raises(ops.OpsError, match="the price of small-haiku, a small model that "):
        add(own["project"])
    assert add(own["project"], price="unknown")["accepted"] is True


def test_the_lab_facade_starts_none_without_the_projects_settings_or_a_limit(world, boxes, tmp_path):  # noqa: F811
    for settings in ({}, {"other": {}}):
        with pytest.raises(lab.LabError):
            lab.run_skill("demo-writes", "Write.", [], str(tmp_path / "run"), model=NEXT, **settings)
    assert boxes == []


@pytest.mark.parametrize("reply", RULE["gone"])
def test_a_model_the_provider_does_not_offer_is_said_plainly_and_nothing_takes_its_place(world, boxes, reply):  # noqa: F811
    plan_kind = "adapter 0.00"
    add(world["project"])
    approved_task(world, with_limit(timeout_seconds=60))
    plan_starts(world, *[plan_kind] * 3)
    script = world["adapter"] / "run-prompt.sh"
    script.write_text(script.read_text(encoding="utf-8").replace('adapter) echo', f'adapter) echo "{reply} ({OWN})." > "$out/response.md"; echo'), encoding="utf-8")
    out = ops.run_next(world["path"], model=OWN)
    assert out["failure"]["reason"] == phrases.en("MODEL_GONE") and {b["route_model"] for b in boxes} == {"m"}
    said = refusal_note.note({"id": 1, "state": "failed", "note": phrases.en("MODEL_GONE")}, tag="pt-BR")
    with phrases.scope("pt-BR"):
        assert said == phrases.text("MODEL_GONE")


# --- a consent never outlives what it was given for, and every card says it ------------------------------------------------------------------


@pytest.mark.parametrize("change", ["remove", "web"])
def test_a_consent_ends_when_the_model_is_taken_out_or_gets_the_web(own, change):
    path = str(own["project"])
    add(own["project"])
    ops.set_model(path, "business", OWN, consent=True, accept=True, channel="terminal")
    ctx = ops_core.context(path)
    made = ctx["store"].routine_add(ctx["conn"], name="mine", flow="single", params={}, schedule={"every": "day", "at": "08:00"}, model=OWN, consent=True)
    other = ctx["store"].routine_add(ctx["conn"], name="another", flow="single", params={}, schedule={"every": "day", "at": "08:00"}, model="fm", consent=True)
    same = add(own["project"], limit_usd="9")
    assert same["consents"] == {"agents": ["business"], "routines": ["mine"]} and same["consents_cleared"] is False and "consent" in agent_of(own)
    shown = add(own["project"], accept=False, web=True)
    assert shown["consents_cleared"] is True and "consent" in agent_of(own), "a preview clears nothing"
    if change == "remove":
        assert add(own["project"], remove=True)["consents_cleared"]["agents"] == ["business"]
        assert "consent" not in agent_of(own), "at once, not only when it is added again"
        add(own["project"], web=True)
    else:
        add(own["project"], web=True)
    assert "consent" not in agent_of(own) and agent_of(own)["model"] == OWN
    assert shown["routines_stopped"].endswith("such a routine starts nothing until routine-approve") and "mine" in shown["routines_stopped"]
    assert same["routines_stopped"] is None
    ctx = ops_core.context(path)
    rows = {r["name"]: r["consent"] for r in ctx["store"].routines_list(ctx["conn"])}
    assert rows == {"mine": 0, "another": 1} and made["id"] != other["id"]
    planned(own)
    assert ops.dispatch(path)["released"] == [] and runs(own)[0]["autonomy"] == "supervised"


def test_taking_out_a_name_that_is_not_there_says_so_and_nothing_else(own):
    for name in ("opus", "m", OWN):
        with pytest.raises(ops.OpsError, match="there is nothing to take out"):
            add(own["project"], name, remove=True)


def test_an_approval_card_says_it_above_what_is_approved_and_in_the_persons_language():
    body = "Code opens this pull request after your approval:\n"
    item = {"kind": "effect", "body": refusal_note.noted([["MODEL_UNTESTED", {}]], body), "payload": {"notes": [["MODEL_UNTESTED", {}]]}, "payload_sha256": "x"}
    with phrases.scope("pt-BR"):
        said = phrases.text("MODEL_UNTESTED")
    assert refusal_note.decision(item, tag="pt-BR")["body"] == said + "\n\n" + body
    for notes in ([["RUN_FILES_NOT_SEEN", {}]], [["MODEL_UNTESTED", {}], ["RUN_FILES_NOT_SEEN", {}]]):      # no other note is ever put on such a card
        assert refusal_note.decision({**item, "payload": {"notes": notes}}, tag="pt-BR")["body"] == item["body"]


@pytest.mark.parametrize("opened", [True, False])
def test_the_card_of_a_pull_request_this_model_made_says_it_and_the_approved_document_does_not(code_tree, monkeypatch, opened):
    real = ops_models.route
    monkeypatch.setattr(ops_models, "route", lambda *a, **k: {**real(*a, **k), "other": {}})
    item = older_base.gate_after(code_tree, gate=None if opened else lambda t: older_base.shown_gate(t, "T\u200bitle"))["item"]
    assert item["kind"] == ("effect" if opened else "review") and item["payload"]["notes"] == [["MODEL_UNTESTED", {}]]
    assert item["body"].count(phrases.en("MODEL_UNTESTED")) == 1
    said = refusal_note.decision(item, {}, "pt-BR")["body"]
    with phrases.scope("pt-BR"):
        assert phrases.text("MODEL_UNTESTED") in said and phrases.en("MODEL_UNTESTED") not in said
    if opened:
        assert item["body"].startswith(phrases.en("MODEL_UNTESTED") + "\n\n")
        with open(item["payload"]["effect_file"], encoding="utf-8") as f:
            assert "MODEL_UNTESTED" not in f.read(), "it is no part of what the hash covers"
        older_base.answers(code_tree, branch_exists=False, on_base=True, moved_paths=[])
        with pytest.raises(ops.OpsError):
            ops.approve(str(code_tree["project"]), item["id"], "0" * 64, channel="terminal")


def test_a_refusal_of_the_key_proxy_is_not_read_as_a_model_that_is_gone():
    assert other_models.gone(ROOT, "claude-code", RULE["gone"][0] + " (x).")
    assert not other_models.gone(ROOT, "claude-code", "Failed to authenticate. API Error: 403 the key proxy of this run serves one model")
    assert not other_models.gone(ROOT, "claude-code", "I read: " + RULE["gone"][0])


def test_a_card_prepared_by_another_model_says_whose_code_it_sends(code_tree, monkeypatch):
    """`run-next --model` on the code step, `auto` on the step of the pull request."""
    outside(monkeypatch, code_tree)
    first = ops.run_next

    def run_next(path, **more):
        out = first(path, **more)
        if out["skill"] != "demo-gate":
            with ops_core.context(path)["conn"] as conn:
                conn.execute("UPDATE task_runs SET model = ? WHERE id = ?", (OWN, out["run_id"]))
        return out
    monkeypatch.setattr(ops, "run_next", run_next)
    item = older_base.gate_after(code_tree)["item"]
    assert item["kind"] == "effect" and item["payload"]["notes"] == [["MODEL_UNTESTED", {}]] and item["body"].startswith(phrases.en("MODEL_UNTESTED"))


@pytest.mark.parametrize("model, status, left, state, counts", [
    (OWN, "ok", "code", "done", True), (OWN, "ok", "document", "done", True), (OWN, "ok", "gone", "done", True),      # its work is in what is sent, or nobody can tell
    (OWN, "ok", "nothing", "done", False),      # it only read: a review of another model's code
    ("m", "ok", "code", "done", False), (OWN, "failed", "code", "done", False), (OWN, "ok", "code", "cancelled", False)])
def test_whose_work_a_pull_request_holds(own, tmp_path, monkeypatch, model, status, left, state, counts):
    folder, held = tmp_path / "run", ops_task_run.held_documents
    names = {"code": (changeset.FOLDER, changeset.JSON_FILE), "document": (held.FOLDER, held.LIST)}
    if left != "gone":
        (folder / names.get(left, ("outputs", ""))[0]).mkdir(parents=True)
    if left in names:
        folder.joinpath(*names[left]).write_text("{}", encoding="utf-8")
    ctx = ops_core.context(str(own["project"]))
    rows = [{"id": 1, "parent_id": None, "state": "ready"}, {"id": 2, "parent_id": 1, "state": state}, {"id": 3, "parent_id": 1, "state": "running"}]
    monkeypatch.setattr(ctx["store"], "tasks_list", lambda conn, request_id: rows)
    monkeypatch.setattr(ctx["store"], "task_runs_list", lambda conn, task_id: [{"model": model, "status": status, "run_dir": str(folder)}] if task_id == 2 else [])
    assert ops_task_run._untested_work(ctx, rows[2]) is counts


REVIEW_FILE = "docs/engineering/reviews/change.md"


@pytest.mark.parametrize("more, waits, counts", [
    ({}, [], False), ({"src/app.py": "v3\n"}, [], True), ({"src/own.py": "x\n"}, [], True),
    ({}, [REVIEW_FILE], False), ({}, [REVIEW_FILE, "docs/product/prd.md"], True), ({}, None, True)])      # None: what waits cannot be read
def test_a_reviewer_that_wrote_its_review_alone_did_not_do_the_work(own, tmp_path, monkeypatch, more, waits, counts):
    """The code by a tested model; the review, whose file goes into the pull request, by one the person added."""
    work = {"src/app.py": "v2\n"}
    review = {**work, REVIEW_FILE: "# Review\n", **more}
    for run_id, (task, files) in enumerate([(2, work), (3, review)], 1):
        folder = tmp_path / str(run_id)
        made = []
        for rel, text in files.items():
            (folder / "cwd" / rel).parent.mkdir(parents=True, exist_ok=True)
            (folder / "cwd" / rel).write_text(text, encoding="utf-8")
            made.append({"path": rel, "sha256": changeset._sha(text.encode()), "executable": False})
        changeset.store(str(folder), {"files": made, "removed": [], "sha256": changeset.canonical_sha256(made, []), "blocked": False, "task": task})
    held = ops_task_run.held_documents
    held.keep(str(tmp_path / "2"), [{"path": rel, "class": "document", "before": None, "after": hashlib.sha256(b"t").hexdigest(), "data": b"t"} for rel in waits or []])
    if waits is None:
        (tmp_path / "2" / held.FOLDER / held.LIST).write_text("not a list", encoding="utf-8")
    ctx = ops_core.context(str(own["project"]))
    monkeypatch.setattr(ops_core, "ROOT", ROOT)      # the real review skill, for its outputs
    rows = [{"id": 1, "parent_id": None, "state": "ready"}, {"id": 2, "parent_id": 1, "state": "done", "skill": "eng-implement"},
            {"id": 3, "parent_id": 1, "state": "done", "skill": "eng-code-review"}, {"id": 4, "parent_id": 1, "state": "running", "skill": "ops-pull-request"}]
    runs_of = {2: [{"id": 1, "model": "m", "status": "ok", "run_dir": str(tmp_path / "1")}], 3: [{"id": 2, "model": OWN, "status": "ok", "run_dir": str(tmp_path / "2")}]}
    monkeypatch.setattr(ctx["store"], "tasks_list", lambda conn, request_id: rows)
    monkeypatch.setattr(ctx["store"], "task_runs_list", lambda conn, task_id: runs_of.get(task_id, []))
    monkeypatch.setattr(ops_task_run, "_request_run_dirs", lambda c, request_id: [str(tmp_path / "2"), str(tmp_path / "1")])
    assert ops_task_run._untested_work(ctx, rows[3]) is counts


def test_once_the_gate_file_lists_it_an_old_entry_does_not_keep_it_from_being_the_default(own, monkeypatch):
    raw = json.loads(config_path(own).read_text(encoding="utf-8"))
    config_path(own).write_text(json.dumps({**raw, "default_model": OWN, "other_models": {OWN: {}}}), encoding="utf-8")
    with pytest.raises(project_config.ConfigError, match="never the default"):
        project_config.load(str(own["project"]))
    real = other_models.is_listed
    monkeypatch.setattr(other_models, "is_listed", lambda root, name: name == OWN or real(root, name))
    assert project_config.load(str(own["project"]))["default_model"] == OWN
    listed_now = next(iter(json.loads((st.REPO / "evals" / "eval-gate.json").read_text(encoding="utf-8"))["models"]))
    assert real(ROOT, listed_now) and not real(ROOT, OWN) and not real(str(own["project"]), listed_now)
