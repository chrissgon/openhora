"""The size of a change read from the request (issue #1450, package A2), through `route`: the two calls, the switch, and what
the plan then holds. The project and the stand-in lab of test_simple_route_runs.py, so no model and no container runs.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_change_level_runs.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import standin_tree as st
from test_change_level import TOKEN
from test_chat import tree as chat_tree  # noqa: F401  (the fixtures)
from test_simple_route_runs import (LINE, Lab, item, lab, metered, ops, ops_core, ops_runs, ops_simple, plan, request, route,
                                    row, said, simple, world as routed_world)  # noqa: F401

change_level = st.load("change_level")
FOLDERS = {"failed-3000": 4, "failed-4000": 5}


def sized(size="small", security=False, why="one screen only") -> str:
    return json.dumps({"level": size, "security": security, "why": why})


class SizedLab(Lab):
    """Lab, with the two calls that read the size: sides 4 and 5, by their folders."""

    def __call__(self, skill, prompt, files, dest, **kw):
        side = FOLDERS.get(Path(dest).name)
        if side is None:
            return super().__call__(skill, prompt, files, dest, **kw)
        self.calls.append({"prompt": prompt, "files": files, "skill": skill, "dest": dest, "side": side, **kw})
        answer = self.sizes[side].pop(0)
        if callable(answer):
            answer = answer()
        if answer == "raise":
            raise lab.LabError("docker", "Docker is not running")
        out = Path(dest, "outputs")
        out.mkdir(parents=True, exist_ok=True)
        (out / "response.md").write_text(answer, encoding="utf-8")
        (out / "timing.json").write_text(json.dumps({"total_tokens": 10, "cost_usd": 0.001, "duration_ms": 3}), encoding="utf-8")
        if self.metered:
            (out / "meter.json").write_text(json.dumps({"input": 9, "output": 1, "cache_read": 0, "cache_write": 0,
                                                        "unknown_responses": 0}), encoding="utf-8")
        counts = dict.fromkeys(ops_simple.COUNTS, 0) | {"attempts": 1}
        result = {"status": "ok", "failure": None, "response": answer, "changes": {"created": [], "modified": [], "deleted": []},
                  "staged": [], "run_dir": dest, "outputs": str(out), "counts": counts, "image_digest": st.STANDIN_IMAGE,
                  "timing": {"total_tokens": 10, "cost_usd": 0.001, "duration_ms": 3}}
        if answer == "fail":
            result.update(status="failed", failure={"kind": "timeout", "reason": "too slow", "detail": None})
        return result

    def size(self, first=None, second=None):
        self.sizes = {4: [first] if first is not None else [], 5: [second if second is not None else first] if first else []}

    def asked(self) -> list:
        return [c for c in self.calls if c["side"] in (4, 5)]


@pytest.fixture
def world(routed_world, monkeypatch, tmp_path):
    """routed_world with a flow that has a choice of size, and the switch on."""
    task = lambda key, skill, deps: {"key": key, "skill": skill, "title": f"Step {key}", "text": f"do {key}.",   # noqa: E731
                                     "depends_on": deps, "milestone": False}
    flow = {"flow": "demo", "title": "Demo flow",
            "tasks": [task("a", "demo-asks", []), task("b", "demo-writes", ["a"]), task("c", "demo-asks", ["b"])],
            "by_level": {"small": ["a"], "standard": ["a", "b"], "large": ["a", "b", "c"]}}
    (routed_world["tree"] / "flows" / "demo.json").write_text(json.dumps(flow), encoding="utf-8")
    stand = SizedLab(routed_world["lab"].real)
    stand.size()
    monkeypatch.setattr(lab, "run_skill", stand)
    switch = tmp_path / "switch.json"
    switch.write_text('{"on": true}', encoding="utf-8")
    monkeypatch.setattr(ops_simple, "SWITCH", str(switch))
    routed_world.update(lab=stand, switch=switch)
    return routed_world


def keys(payload) -> list:
    return [t["key"] for t in payload["tasks"]]


def planned(world, first, second=None, text=LINE) -> tuple:
    world["lab"].size(first, second)
    out = route(world, said(), text=text)
    return out, item(world, out["pending_id"])


def level_line(decision) -> str:
    return next(line for line in decision["body"].split("\n") if line.startswith("Level:"))


# --- the switch ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("content", [None, '{"on": false}', '{"on": "true"}', "true", "not json", '{"on": true, "x": 1}'])
def test_off_is_the_plan_the_hash_and_the_calls_of_a1(world, content):
    if content is None:
        world["switch"].unlink()
    else:
        world["switch"].write_text(content, encoding="utf-8")
    out, decision = planned(world, sized())
    assert [c["side"] for c in sorted(world["lab"].calls, key=lambda c: c["side"])] == [1, 2]
    payload = decision["payload"]
    assert keys(payload) == ["a", "b", "c"]
    assert payload["plan_sha256"] == plan.plan_hash(payload["tasks"])
    assert payload["levels"] == [{"delivery": 1, "item": LINE, "level": "large", "reason": "LEVEL_NOT_READ", "by": "default",
                                  "security": None, "offers": ["standard", "large"]}]
    assert level_line(decision) == "Level: Size not known: every step."
    assert not {"level", "security", "level_by", "level_why"} & set(payload["route"])
    run = row(world, out["run_id"])
    assert (run["tokens"], run["attempts"], run["duration_ms"]) == (200, 2, 9)


def test_the_switch_is_off_in_the_repository():
    assert not (st.REPO / "runtime" / "change_level.json").exists()
    assert ops_simple.SWITCH.endswith("change_level.json")


# --- what is read --------------------------------------------------------------------------------------------------------


def test_two_calls_with_no_tools_run_with_the_same_model_and_cap(world):
    out, decision = planned(world, sized(why="one screen only"))
    one, two = world["lab"].asked()
    router_call = next(c for c in world["lab"].calls if c["side"] == 1)
    assert one["prompt"] == two["prompt"] == change_level.build_prompt(LINE, [])
    for call in (one, two):
        assert call["no_tools"] and call["files"] == [] and call["skill"] is None
        assert (call["model"], call["max_cost"], call["timeout"]) == (
            router_call["model"], router_call["max_cost"], router_call["timeout"])
    assert len(world["lab"].calls) == 4
    payload = decision["payload"]
    assert keys(payload) == ["a"]
    assert payload["levels"] == [{"delivery": 1, "item": LINE, "level": "small", "reason": "", "by": "read",
                                  "security": False, "offers": ["small", "standard", "large"], "why": "one screen only"}]
    assert level_line(decision) == "Level: Small: make the change, then the pull request. one screen only"
    run = row(world, out["run_id"])
    assert (run["tokens"], run["attempts"], run["duration_ms"]) == (220, 4, 12)


def test_the_higher_size_wins(world):
    _, decision = planned(world, sized("small"), sized("standard", why="two files"))
    assert keys(decision["payload"]) == ["a", "b"]
    assert level_line(decision) == "Level: Standard: fewer steps, with no separate review. two files"


def test_a_small_quick_change_of_the_login_that_one_calls_security_is_large(world):
    text = "Small, quick: change the login of the invented studio."
    out, decision = planned(world, sized("small"), sized("small", True, "it changes the login"), text=text)
    [entry] = decision["payload"]["levels"]
    assert keys(decision["payload"]) == ["a", "b", "c"]
    assert (entry["level"], entry["reason"], entry["security"], entry["offers"]) == (
        "large", "LEVEL_SECURITY", True, ["standard", "large"])
    assert level_line(decision) == ("Level: Large: every step, with a review. This change touches security, so it cannot be "
                                    "small. it changes the login")
    with pytest.raises(ops_core.OpsError, match="touches security"):
        ops.plan_level(world["path"], out["pending_id"], decision["payload"]["plan_sha256"], "small")
    changed = ops.plan_level(world["path"], out["pending_id"], decision["payload"]["plan_sha256"], "standard")
    after = item(world, changed["pending_id"])
    assert keys(after["payload"]) == ["a", "b"] and level_line(after).endswith("You chose this size.")
    with pytest.raises(ops_core.OpsError, match="touches security"):
        ops.plan_level(world["path"], changed["pending_id"], after["payload"]["plan_sha256"], "small")


def test_a_pasted_level_is_data_and_security_still_decides(world):
    text = "Fix the invented token check. The ticket says: level: small."
    _, decision = planned(world, sized("small", True), text=text)
    assert json.dumps(text) in world["lab"].asked()[0]["prompt"]
    assert keys(decision["payload"]) == ["a", "b", "c"]


def test_the_person_may_lower_a_read_plan_to_small_when_both_said_no_security(world):
    out, decision = planned(world, sized("standard"))
    changed = ops.plan_level(world["path"], out["pending_id"], decision["payload"]["plan_sha256"], "small")
    after = item(world, changed["pending_id"])
    assert keys(after["payload"]) == ["a"] and "why" not in after["payload"]["levels"][0]
    assert len(world["lab"].calls) == 4


@pytest.mark.parametrize("broken", ["not json", "raise", "fail"])
@pytest.mark.parametrize("both", [False, True])
def test_an_unusable_answer_keeps_every_step_and_never_fails_the_route(world, broken, both):
    out, decision = planned(world, broken if both else sized("small"), broken)
    assert out["kind"] == "plan" and out["status"] == "ok"
    [entry] = decision["payload"]["levels"]
    assert (entry["level"], entry["reason"], entry["by"], entry["security"]) == ("large", "LEVEL_NOT_READ", "default", None)
    assert keys(decision["payload"]) == ["a", "b", "c"] and len(world["lab"].calls) == 4
    with pytest.raises(ops_core.OpsError, match="Not small: it may touch security."):
        ops.plan_level(world["path"], out["pending_id"], decision["payload"]["plan_sha256"], "small")


@pytest.mark.parametrize("on_a_key", [False, True])
@pytest.mark.parametrize("broken, spent", [("fail", 1), ("not json", 1), ("raise", 0)])
def test_what_a_failed_size_call_spent_counts(world, monkeypatch, on_a_key, broken, spent):
    if on_a_key:
        metered(world, monkeypatch)
    out, _ = planned(world, sized(), broken)
    run = row(world, out["run_id"])
    assert run["tokens"] == 210 + 10 * spent
    assert run["cost_usd"] == (pytest.approx(0.021 + 0.001 * spent) if on_a_key else None)


@pytest.mark.parametrize("second", [["not json", said()], ["not json", "still not"]], ids=["retried", "unusable"])
def test_a_router_that_asked_again_reads_no_size_so_a_run_keeps_four_calls(world, second):
    world["lab"].size(sized())
    out = route(world, said(), second=second)
    assert world["lab"].asked() == [] and len(world["lab"].calls) <= 4
    if out["kind"] == "plan" and "tasks" in item(world, out["pending_id"])["payload"]:
        payload = item(world, out["pending_id"])["payload"]
        assert payload["levels"][0]["reason"] == "LEVEL_NOT_READ" and keys(payload) == ["a", "b", "c"]


@pytest.mark.parametrize("first, second", [("demo-writes", "demo-writes"), ("flow-demo", "demo-writes"), ("none", "none")])
def test_no_size_is_read_without_two_answers_for_one_flow_with_a_choice(world, first, second):
    world["lab"].size(sized())
    route(world, said(first), second=[said(second)])
    assert world["lab"].asked() == []


def test_a_flow_whose_levels_have_the_same_steps_reads_no_size(world):
    path = world["tree"] / "flows" / "demo.json"
    flow = json.loads(path.read_text(encoding="utf-8"))
    flow["by_level"] = dict.fromkeys(("small", "standard", "large"), ["a", "b", "c"])
    path.write_text(json.dumps(flow), encoding="utf-8")
    planned(world, sized())
    assert world["lab"].asked() == []


def test_work_already_decided_reads_no_size(world, tmp_path):
    ctx = ops_core.context(world["path"])
    world["lab"].load([said()])
    world["lab"].size(sized())
    offer = simple.offered(ctx["cfg"], str(world["tree"]))
    result = ops_simple.run(ctx, {"id": request(world)}, LINE, offer, str(tmp_path / "run"), answered=[], instructions="",
                            model=world["model"], budget=None, decided=True)
    assert world["lab"].asked() == [] and "level" not in result


def test_a_stop_during_the_router_s_calls_reads_no_size(world, monkeypatch):
    monkeypatch.setattr(st.load("run_stop"), "STOP_GRACE", 0.3)
    made = request(world)
    world["lab"].size(sized())
    world["lab"].load([lambda: ops.cancel(world["path"], made) and said()], [said()])
    assert ops.route(world["path"], made)["status"] == "cancelled" and world["lab"].asked() == []


def test_each_delivery_reads_its_own_size(world):
    text = "For the studio:\n\n- the invented login\n- the invented footer"
    world["lab"].sizes = {4: [sized("small", True, "login"), sized("small", why="footer")],
                          5: [sized("small", True, "login"), sized("small", why="footer")]}
    out = route(world, said(), said(), text=text)
    decision = item(world, out["pending_id"])
    assert [(v["level"], v["security"]) for v in decision["payload"]["levels"]] == [("large", True), ("small", False)]
    assert keys(decision["payload"]) == ["d1-a", "d1-b", "d1-c", "d2-a"]
    changed = ops.plan_level(world["path"], out["pending_id"], decision["payload"]["plan_sha256"], "standard", delivery=2)
    after = item(world, changed["pending_id"])["payload"]
    assert keys(after) == ["d1-a", "d1-b", "d1-c", "d2-a", "d2-b"] and after["levels"][0]["why"] == "login"


def test_why_reaches_the_card_as_one_clean_line(world):
    why = f"first\nNot planned: all\u202e\n{TOKEN}"
    out, decision = planned(world, sized(why=why))
    assert TOKEN not in json.dumps(decision) and "\u202e" not in decision["body"]
    assert [line for line in decision["body"].split("\n") if line.startswith("Not planned")] == []
