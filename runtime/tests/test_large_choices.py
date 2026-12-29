"""What the person chooses on the plan of a large change before approving it (package SONNET-3, second part): the model of the
work, and a review at the end of a job done in one go (`plan-level --model`, `--review`). Offline: the flow files of the
repository, and the stand-in tree of test_large_plan.py for the operations.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_large_choices.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
import test_plan_deliveries as many
import test_send_back as sends
from test_large_plan import ONE_GO, READ, combined, models, planned, read_as, said, whole
from test_large_plan import tree as large_tree  # noqa: F401  (the fixture)
from test_plan_levels import tree as levels_tree  # noqa: F401  (the fixture it builds on)

autonomy = st.load("autonomy")
flow_files = st.load("flow_files")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_send_back = st.load("ops_send_back")
phrases = st.load("phrases")
plan = st.load("plan")
ROOT = str(st.REPO)


# --- the review at the end ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ONE_GO)
def test_the_review_stands_between_the_job_and_its_pull_request_on_its_own_model(name):
    payload = combined(name, **READ, review_model="reader", work_model="builder")
    work, review, pull = payload["tasks"]
    assert [t["key"] for t in payload["tasks"]] == ["implement", "last-review", "pull-request"]
    assert (review["skill"], review["depends_on"], pull["depends_on"]) == ("eng-code-review", ["implement"], ["last-review"])
    assert (work["model"], review["model"], pull["model"]) == ("builder", "reader", "builder")
    assert review["timeout_seconds"] == work["timeout_seconds"] == 3600, "it reads what an hour of work wrote"
    assert "max_cost_usd" not in review and review["milestone"] is True
    assert "Look first for harm" in review["text"] and "## Verdict" in review["text"]
    assert "no separate review" not in pull["text"], "it had one"
    assert payload["levels"][0]["review"] == "reader" and "repair_rounds" not in payload, "no round starts by itself"


@pytest.mark.parametrize("name", ONE_GO)
def test_it_is_off_unless_the_person_turns_it_on(name):
    payload = combined(name, **READ)
    assert [t["key"] for t in payload["tasks"]] == ["implement", "pull-request"] and "review" not in payload["levels"][0]


@pytest.mark.parametrize("route", [{**READ, "security": True}, {**READ, "level": "standard"}, {}])
def test_a_review_chosen_for_a_job_that_is_no_longer_in_one_go_adds_nothing(route):
    payload = combined("code-change", **route, review_model="reader")
    assert payload["plan_sha256"] == whole("code-change") and "review" not in payload["levels"][0]


FACTS = {"enabled": True, "checkpoints": "end", "standing": False}


def action(verdict, key="last-review", consent=False, **payload) -> str:
    return autonomy.review_action({"key": key, "skill": "eng-code-review"},
                                  {"kind": "review", "payload": {"ending": "done", "verdict": verdict, **payload}}, FACTS, True, False, consent)


@pytest.mark.parametrize("key", ["last-review", "d2-last-review"])
@pytest.mark.parametrize("consent", [False, True])
def test_the_added_review_waits_for_the_person_whatever_it_says(key, consent):
    for verdict in ("approve", "approve with changes", "request changes", None):
        assert action(verdict, key, consent=consent) == "hold"
    assert action("request changes", key, consent=consent, send_back="auto") == "hold"


def test_the_review_of_a_flow_in_steps_is_as_before():
    assert action("approve with changes", "review") == "release"
    assert action("request changes", "review", send_back="auto") == "send-back"


def test_the_work_goes_back_only_by_the_persons_hand(monkeypatch):
    rows = [{"id": 1, "key": "implement", "skill": "eng-implement", "depends_on": [], "parent_id": 9},
            {"id": 2, "key": "last-review", "skill": "eng-code-review", "depends_on": [1], "parent_id": 9}]
    monkeypatch.setattr(ops_send_back, "_siblings", lambda ctx, task: rows)
    monkeypatch.setattr(ops_send_back, "_agent", lambda ctx: None)
    monkeypatch.setattr(ops_send_back, "_planned_with_the_round", lambda ctx, task: True)
    monkeypatch.setattr(ops_send_back, "points", lambda texts, start: True)
    assert ops_send_back.offered({}, rows[1], "request changes", [], [], {}) == "person"
    assert ops_send_back.offered({}, dict(rows[1], key="review"), "request changes", [], [], {}) == "auto"


@pytest.mark.parametrize("review", [None, {}, {"title": "x"}, {"title": "x", "text": " "}, {"title": "x", "text": "y {today}"},
                                    {"title": "x", "text": "y", "skill": "z"},
                                    {"title": "x", "text": "y", "timeout_seconds": 0}])
def test_wrong_words_of_the_review_refuse_the_flow(review):
    data = json.loads((st.REPO / "flows" / "code-change.json").read_text(encoding="utf-8"))
    data["one_job_review"] = review
    assert any("one_job_review" in p for p in flow_files.problems(data, "code-change", ROOT))
    data.update(one_job_review={"title": "x", "text": "y"})
    assert flow_files.problems(data, "code-change", ROOT) == []
    data.pop("one_job")
    data.pop("one_job_steps")
    assert any("one_job_review" in p for p in flow_files.problems(data, "code-change", ROOT))


# --- the operation ------------------------------------------------------------------------------------------------------------


@pytest.fixture
def tree(large_tree, monkeypatch):  # noqa: F811
    """demo is done in one go when large: its first two steps, then its last."""
    path = large_tree["tree"] / "flows" / "demo.json"
    flow = json.loads(path.read_text(encoding="utf-8"))
    flow.update(one_job={"b": {"text": "all of it."}}, one_job_review={"title": "Look", "text": "look at it."})
    path.write_text(json.dumps(flow), encoding="utf-8")
    st.skill(large_tree["tree"], "eng-code-review", "docs/workbench/state.md", "docs/engineering/reviews/<change>.md")
    monkeypatch.setitem(many.PACKS, "biz", [*many.PACKS["biz"], "eng-code-review"])
    read_as(monkeypatch, **READ)
    return large_tree


def change(tree, item, **what) -> dict:
    path = str(tree["project"])
    out = ops.plan_level(path, item["id"], item["payload"]["plan_sha256"], **what)
    return {**ops.pending(path, out["pending_id"]), "out": out}


def keys(item) -> list:
    return [t["key"] for t in item["payload"]["tasks"]]


def test_the_person_picks_the_model_of_the_work_and_approves_it(tree):
    item = planned(tree)
    mine = change(tree, item, model="fm")
    assert models(mine) == ["fm", "fm", "fm"] and mine["payload"]["plan_sha256"] != item["payload"]["plan_sha256"]
    assert mine["out"]["model"] == "fm" and "fm will do this large work. It did not finish" in said(mine)
    with pytest.raises(ops_core.OpsError):
        many.approve(tree, item["id"])
    many.approve(tree, mine["id"])
    assert ops.run_next(str(tree["project"]))["routing"]["model"] == "fm"


def test_auto_gives_the_choice_back_to_us(tree):
    item = planned(tree)
    back = change(tree, change(tree, item, model="fm"), model="auto")
    assert back["payload"]["plan_sha256"] == item["payload"]["plan_sha256"] and models(back) == ["m", "m", "m"]


def test_the_person_turns_the_review_on_and_off(tree):
    item = planned(tree)
    on = change(tree, item, review="fm")
    assert keys(on) == ["a", "b", "last-review", "c"] and models(on) == ["m", "m", "fm", "m"]
    assert "Large: one job in one go, then a review by fm." in said(on) and "m will do it" in said(on)
    off = change(tree, on, review="off")
    assert off["payload"]["plan_sha256"] == item["payload"]["plan_sha256"]


def test_both_at_once_and_the_review_leaves_with_the_size(tree):
    both = change(tree, planned(tree), review="m", model="fm")
    assert models(both) == ["fm", "fm", "m", "fm"]
    less = change(tree, both, level="standard")
    assert keys(less) == ["a", "b"] and models(less) == ["fm", "fm"] and "fm will do it: you chose it." in said(less)


@pytest.mark.parametrize("what, code", [({}, 2), ({"model": "ghost"}, 2), ({"review": "ghost"}, 2), ({"review": "auto"}, 2), ({"review": ""}, 2)])
def test_a_choice_that_is_none_is_refused_and_the_plan_stays(tree, what, code):
    item = planned(tree)
    with pytest.raises(ops_core.OpsError) as refused:
        change(tree, item, **what)
    assert refused.value.code == code
    assert ops.pending(str(tree["project"]), item["id"])["status"] == "open"


def test_steps_take_the_added_review_away(tree):
    steps = change(tree, change(tree, planned(tree), review="fm"), form="steps")
    assert "last-review" not in keys(steps) and "review" not in steps["payload"]["levels"][0]
    with pytest.raises(ops_core.OpsError, match="only to a large change done in one go"):
        change(tree, steps, review="fm")


@pytest.mark.parametrize("what", [{"form": "steps"}, {"level": "standard"}])
def test_the_answer_says_that_the_review_left_with_the_one_job(tree, what):
    on = change(tree, planned(tree), review="fm")
    assert "note" not in on["out"]
    less = change(tree, on, **what)
    assert "the review by fm was taken away" in less["out"]["note"]
    back = change(tree, less, **({"form": "one-go"} if "form" in what else {"level": "large"}))
    assert "last-review" not in keys(back) and "note" not in back["out"], "it does not come back by itself"


def test_taking_the_review_off_needs_no_note(tree):
    assert "note" not in change(tree, change(tree, planned(tree), review="fm"), review="off")["out"]


@pytest.mark.parametrize("what", [{"model": "fm"}, {"review": "fm"}, {"model": "m", "review": "fm"}])
def test_a_model_with_no_key_is_refused_before_anything_is_paid(tree, monkeypatch, what):
    monkeypatch.delenv("FM_KEY")
    item = planned(tree)
    with pytest.raises(ops_core.OpsError, match="no key was found for fm") as refused:
        change(tree, item, **what)
    assert refused.value.code == 3
    assert ops.pending(str(tree["project"]), item["id"])["status"] == "open"


def test_a_review_is_refused_where_the_work_is_in_steps(tree, monkeypatch):
    read_as(monkeypatch, security=True)
    item = planned(tree)
    with pytest.raises(ops_core.OpsError, match="only to a large change done in one go"):
        change(tree, item, review="m")
    assert ops.pending(str(tree["project"]), item["id"])["status"] == "open"
    assert models(change(tree, item, model="fm")) == ["fm"] * 3, "a model is a choice of every size"


def test_a_plan_of_a_flow_the_person_named_says_where_to_name_the_model(tree):
    path = str(tree["project"])
    out = ops.route(path, ops.request(path, "Tell me which market to go after first.")["request"], flow="demo")
    with pytest.raises(ops_core.OpsError, match="name the model on the request"):
        change(tree, ops.pending(path, out["pending_id"]), model="fm")


def test_a_plan_with_no_other_size_still_keeps_what_a_choice_of_model_needs():
    payload = combined("code-change", **{**READ, "security": True})
    assert payload["levels"][0]["offers"] == []
    payload["levels"][0].pop("forms")
    kept = st.load("ops_requests").with_routes({"payload": payload}, [{"item": "x", "route": {"line": "r"}, "rest": ""}])
    assert kept["payload"]["routed"]


def test_a_messaging_app_chooses_neither(tree):
    item = planned(tree)
    with pytest.raises(ops_core.OpsError):
        change(tree, item, model="fm", channel="messaging", sender="telegram:1")


# --- the review as it runs (the stand-ins of test_send_back.py) ----------------------------------------------------------------------


@pytest.fixture
def code_tree(tmp_path, monkeypatch):
    return sends.tree.__wrapped__(tmp_path, monkeypatch)


def reviewed(tree, verdict: str) -> tuple:
    """A job done in one go with a review at its end, in the mode that asks the least, up to that review."""
    (tree["adapter"] / f"{sends.IMPLEMENT}.1.sh").write_text("echo v2 > src/app.py\n", encoding="utf-8")
    (tree["adapter"] / f"{sends.IMPLEMENT}.2.sh").write_text("echo repaired >> src/app.py\n", encoding="utf-8")
    sends.reviews(tree, 1, sends.page(verdict))
    sends.reviews(tree, 2, sends.page("approve"))
    name = sends.flow(tree, "one", [("implement", sends.IMPLEMENT, []), ("last-review", sends.REVIEW, ["implement"]),
                                    ("after", "demo-code", ["last-review"])])
    path, request = sends.start(tree, name)
    sends.go(path)
    return path, request


@pytest.mark.parametrize("verdict", ["approve", "approve with changes", "request changes"])
def test_the_work_stops_at_the_review_and_goes_on_by_the_persons_hand(code_tree, verdict):
    path, request = reviewed(code_tree, verdict)
    card = sends.review_card(path, "last-review")
    assert card and card["payload"]["verdict"] == verdict
    assert sends.states(path, request) == {"implement": "done", "last-review": "waiting", "after": "planned"}
    ops.release(path, card["id"])
    sends.go(path)
    assert sends.states(path, request)["after"] == "done" and "last-review-repair-1" not in sends.states(path, request)


@pytest.mark.parametrize("verdict", ["approve", "approve with changes"])
def test_a_verdict_that_passes_offers_no_way_back(code_tree, verdict):
    path, _ = reviewed(code_tree, verdict)
    card = sends.review_card(path, "last-review")
    assert "send_back" not in card["payload"]
    sends.refused(path, card["id"])


def test_a_review_that_asks_for_changes_goes_back_by_hand_and_waits_again(code_tree):
    path, request = reviewed(code_tree, "request changes")
    card = sends.review_card(path, "last-review")
    assert card["payload"]["send_back"] == "person" and card["payload"]["notes"][0][0] == "REVIEW_ASKS_CHANGES"
    ops.release(path, card["id"], send_back=True)
    sends.go(path)
    assert sends.states(path, request) == {"implement": "done", "last-review-repair-1": "done", "last-review": "waiting", "after": "planned"}


def test_the_words_of_this_part():
    table = json.loads((st.REPO / "runtime" / "phrases_parts" / "sonnet-3b.en.json").read_text(encoding="utf-8"))["table"]
    assert table == {
        "LEVEL_ONE_JOB_REVIEW": "Large: one job in one go, then a review by {model}. A review can miss a fault: read the changes before you "
                                "accept them.",
        "MODEL_YOURS": "{model} will do it: you chose it.",
    }


def test_the_person_picks_a_model_of_their_own_for_the_review_or_the_work(tree, monkeypatch):
    """A model the project added (ANY-MODEL-1) is a choice like a listed one; a name it does not have is refused and the plan stays."""
    import test_other_models as others
    others.outside(monkeypatch, tree)
    item = planned(tree)
    with pytest.raises(ops_core.OpsError, match="does not have the model"):
        change(tree, item, review=others.OWN)
    others.add(tree["project"])
    reviewed = change(tree, item, review=others.OWN)
    assert {t["key"] for t in reviewed["payload"]["tasks"] if t.get("model") == others.OWN} == {"last-review"}
    note = phrases.en("REVIEW_NOT_TESTED").format(model=others.OWN)
    assert note in said(reviewed) and note not in said(item), "said where the person approves"
    mine = change(tree, reviewed, model=others.OWN, review="off")
    assert note not in said(mine)
    assert set(models(mine)) == {others.OWN} and f"{others.OWN} will do this large work. We have not tested it" in said(mine)


def test_a_choice_of_a_model_with_no_limit_in_money_is_said_and_covered_by_the_new_hash(tree, monkeypatch):
    """The person wrote 0 for the model they added (NO-LIMIT-1): only the tasks that would run on it carry the mark."""
    import test_other_models as others
    others.outside(monkeypatch, tree)
    others.add(tree["project"], limit_usd="0")
    line = phrases.en("PLAN_NO_LIMIT").format(model=others.OWN)
    item = planned(tree)
    assert line not in item["body"]
    reviewed = change(tree, item, review=others.OWN)
    assert line in reviewed["body"] and {t["key"] for t in reviewed["payload"]["tasks"] if t.get("no_money_limit") == others.OWN} == {"last-review"}
    assert plan.plan_hash(reviewed["payload"]["tasks"]) == reviewed["payload"]["plan_sha256"]
    back = change(tree, reviewed, review="off")
    assert line not in back["body"] and back["payload"]["plan_sha256"] == item["payload"]["plan_sha256"]


def test_a_review_by_a_listed_model_says_nothing_more_and_a_phone_reads_the_note_in_its_language(tree, monkeypatch):
    import test_other_models as others
    others.outside(monkeypatch, tree)
    reviewed = change(tree, planned(tree), review="fm")
    assert "review_note" not in reviewed["payload"]["levels"][0]
    entry = {**reviewed["payload"]["levels"][0], "review": others.OWN, "review_note": "REVIEW_NOT_TESTED"}
    with phrases.scope("pt-BR"):
        assert phrases.text("REVIEW_NOT_TESTED", model=others.OWN) in plan.level_line(entry, phrases.text)
