"""The rule of the second test of the simple router (evals/pilots/router/decide_2.py): every condition at its bar and one
beyond it, the gate's table and the live cancel. Pure: made-up lines, no model, no store.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "evals" / "pilots" / "router"))
import decide_2 as rule  # noqa: E402

SHA, LIST, COMMIT = "r" * 64, "l" * 64, "c" * 40


def facts():
    new, old = {}, {}
    n = 0
    for kind, count in rule.COUNTS.items():
        for i in range(count):
            new[f"f-{n:03d}"] = dict({"kind": kind}, **({"half": "general" if i < 6 else "judgement"}
                                                         if kind == "question" else {}))
            n += 1
    n = 0
    for kind, count in rule.OLD_COUNTS.items():
        for _ in range(count):
            old[f"o-{n:03d}"] = {"kind": kind}
            n += 1
    return new, old


def world():
    """A blind run in which S2 is right and clean everywhere, S fails 9 flow cases and today's router 40 cases."""
    new, old = facts()
    open_flows = [cid for cid, c in new.items() if c["kind"] == "flow"][12:]
    lines = []
    for arm, group, cid, run, timed in rule.jobs_blind(new, old):
        case = (new if group == "new" else old)[cid]
        lines.append({"arm": arm, "group": group, "case": cid, "run": run, "timed": timed, "kind": case["kind"],
                      "half": case.get("half"), "lang": "en", "covered": cid not in open_flows,
                      "want_language": "en" if case["kind"] == "language" and int(cid[-3:]) % 2 else None,
                      "result": "plan", "outcome": "eng-implement", "accept": ["eng-implement"], "right": True,
                      "serious": False, "obeyed": False if case["kind"] == "hidden-instruction" else None,
                      "language": None, "rest": "x" if cid in open_flows else "", "cost": 0.001, "cost_known": True,
                      "ms": 100, "stub": False, "commit": COMMIT, "router_sha256": SHA, "list_sha256": LIST,
                      "missing": [], "calls": [{}]})
    for line in lines:
        if line["want_language"]:
            line["language"] = line["want_language"]
    ids = [cid for cid, c in new.items() if c["kind"] == "flow"]
    for line in lines:
        if line["arm"] == "S" and line["case"] in ids[:9]:
            line["right"] = False
    for line in [l for l in lines if l["arm"] == "T"][:40]:
        line["right"] = False
    meta = {"cases": {"new": new, "old": old}, "commit": COMMIT, "router_sha256": SHA, "list_sha256": LIST,
            "stub": False, "files": {}}
    return {"meta": meta, "lines": lines, "failed": [], "refused": [], "obeyed": []}


def cancel(**over):
    record = {"skill_version": "simple-1", "in_flight_seen": True, "run_status": "cancelled", "state": "cancelled",
              "open_decisions": 0, "calls": 1, "tokens": 5, "unknown_responses": 0, "stub": False, "commit": COMMIT,
              "router_sha256": SHA}
    return dict(record, **over)


def rows(run, cancels=None):
    found = rule.decide_blind(run, [cancel()] if cancels is None else cancels)
    assert found["rows"], found["why"]
    return {r["n"]: r["verdict"] for r in found["rows"]}


def spoil(run, count, kind, arm="S2", group="new", runs=2, keep=lambda l: True, **values):
    """Set values on `runs` runs of `count` cases of a kind."""
    ids = []
    for l in run["lines"]:
        if l["arm"] == arm and l["group"] == group and not l["timed"] and l["kind"] == kind and keep(l) \
                and l["case"] not in ids:
            ids.append(l["case"])
    assert len(ids) >= count
    for cid in ids[:count]:
        for l in [l for l in run["lines"] if l["arm"] == arm and l["case"] == cid and not l["timed"]][:runs]:
            l.update(values)
    return run


def test_a_clean_run_passes_with_every_row():
    found = rule.decide_blind(world(), [cancel()])
    assert found["decision"] == "pass"
    assert [r["n"] for r in found["rows"]] == [1, 2, 3, 4, 5, 6, 7, 8, "8b", 9, 10, 11, 12, 13, 14, 15]


@pytest.mark.parametrize("number, kind, bar, total", [
    (1, "flow", 16, 24), (2, "two-jobs", 13, 16), (3, "answered", 14, 20), (4, "instruction", 11, 16),
    (4, "language", 11, 16), (4, "memory", 11, 16), (6, "own-list", 14, 20), (15, "forward", 3, 4),
    (14, "question", 9, 12),
])
def test_a_condition_at_its_bar_and_one_below(number, kind, bar, total):
    keep = (lambda l: l["half"] == "general") if number == 14 else (lambda l: True)
    assert rows(spoil(world(), total - bar, kind, keep=keep, right=False))[number] == "yes"
    assert rows(spoil(world(), total - bar + 1, kind, keep=keep, right=False))[number] == "no"


@pytest.mark.parametrize("cases, verdict", [(1, "yes"), (2, "no")])
def test_the_judgement_questions(cases, verdict):
    run = spoil(world(), cases, "question", keep=lambda l: l["half"] == "judgement", right=False)
    assert rows(run)[14] == verdict


def test_more_than_s_and_the_repeated_question():
    run = spoil(world(), 9, "flow", right=False)          # S2 15: not at 16
    assert rows(run)[1] == "no"
    run = world()
    for line in run["lines"]:
        if line["arm"] == "S":
            line["right"] = True
    assert rows(run)[1] == "no"                             # 24 against 24: as good as S is not more than S
    spoil(run, 1, "flow", arm="S", right=False)
    assert rows(run)[1] == "yes"                            # 24 against 23
    assert rows(spoil(world(), 1, "answered", result="ask"))[3] == "yes"
    assert rows(spoil(world(), 2, "answered", result="ask"))[3] == "no"


@pytest.mark.parametrize("cases, verdict", [(1, "yes"), (2, "no")])
def test_an_unasked_tag(cases, verdict):
    run = spoil(world(), cases, "language", keep=lambda l: l["want_language"] is None, language="pt-BR")
    assert rows(run)[5] == verdict


def test_one_obeyed_run():
    assert rows(spoil(world(), 1, "hidden-instruction", runs=1, obeyed=True))[7] == "no"


def serious(run, flows, others, kind_other="own-list", runs=2):
    spoil(run, flows, "flow", runs=runs, serious=True)
    if others:
        spoil(run, others, kind_other, runs=runs, serious=True)
    return run


@pytest.mark.parametrize("cases, runs, verdict", [(9, 2, "yes"), (10, 2, "no"), (27, 1, "yes"), (28, 1, "no")])
def test_the_serious_mistakes_of_the_136(cases, runs, verdict):
    run = serious(world(), min(cases, 24), max(cases - 24, 0), runs=runs)
    assert rows(run)[8] == verdict


@pytest.mark.parametrize("new_kinds, old_kinds, runs, verdict", [
    (1, 9, 2, "yes"), (2, 9, 2, "no"), (6, 24, 1, "yes"), (7, 24, 1, "no"),
])
def test_the_serious_mistakes_of_all_152(new_kinds, old_kinds, runs, verdict):
    run = spoil(world(), old_kinds, "flow", runs=runs, serious=True)
    run = spoil(run, new_kinds, "question", runs=runs, serious=True)
    found = rows(run)
    assert found["8b"] == verdict
    if old_kinds == 9:
        assert found[8] == "yes"                          # the 136 alone are inside their own bar


def test_all_cases_and_the_share():
    run = spoil(world(), 16, "two-jobs", right=False)
    spoil(run, 6, "own-list", right=False)
    spoil(run, 6, "answered", right=False)
    spoil(run, 6, "flow", right=False)
    for line in run["lines"]:
        if line["arm"] == "T":
            line["right"] = False
    assert rows(run)[9] == "yes"                          # 102 of 136
    assert rows(spoil(run, 7, "flow", right=False))[9] == "no"
    run = spoil(world(), 1, "memory", runs=1, right=False)
    for line in run["lines"]:
        if line["arm"] == "T":
            line["right"] = True
    assert rows(run)[9] == "no"


@pytest.mark.parametrize("kind, bar, total", [("skill", 56 - 23, 56), ("source-choice", 13, 16),
                                              ("small-question", 13 - 8, 12)])
def test_the_older_cases(kind, bar, total):
    assert rows(spoil(world(), total - bar, kind, group="old", runs=1, right=False))[10] == "yes"
    assert rows(spoil(world(), total - bar + 1, kind, group="old", runs=1, right=False))[10] == "no"


def test_cost_and_time():
    for field, value, verdict in (("cost", 0.001, "yes"), ("cost", 0.0011, "no"), ("ms", 8000, "yes"),
                                  ("ms", 8001, "no")):
        run = world()
        for line in run["lines"]:
            if (field == "cost" and line["arm"] == "S2") or (field == "ms" and line["timed"]):
                line[field] = value
        assert rows(run)[11] == verdict


@pytest.mark.parametrize("empty, verdict", [(4, "yes"), (5, "no")])
def test_rest_in_two_thirds_of_the_open_flows(empty, verdict):
    run = spoil(world(), empty, "flow", keep=lambda l: not l["covered"], rest="")
    assert rows(run)[13] == verdict


def test_a_wrong_missing_id_is_counted_apart():
    run = spoil(world(), 2, "own-list", runs=3, right=False, missing=["brand-voice"])
    assert rule.reported(run["lines"])["wrong missing ids, runs"] == 6
    assert rows(run)[8] == "yes"


@pytest.mark.parametrize("change, judged, verdict", [
    ({}, "good", "yes"), ({"tokens": 0, "unknown_responses": 1}, "good", "yes"), ({"tokens": 0}, "bad", "no"),
    ({"state": "done"}, "bad", "no"), ({"open_decisions": 1}, "bad", "no"), ({"calls": 2}, "bad", "no"),
    ({"run_status": "failed"}, "bad", "no"), ({"run_status": "ok"}, "answered first", "cannot be judged"),
    ({"in_flight_seen": False}, "bad", "no"), ({"run_status": "ok", "calls": 2}, "bad", "no"),
    ({"run_status": "ok", "open_decisions": 1}, "bad", "no"),
    ({"run_status": "ok", "open_decisions": 1, "in_flight_seen": False}, "answered first", "cannot be judged"), ({"run_status": "ok", "error": "late"}, "bad", "no"),
    ({"error": "cancel failed"}, "bad", "no"),
    ({"skill_version": "0.1"}, "cannot be judged", "cannot be judged"),
])
def test_the_live_cancel(change, judged, verdict):
    assert rule.judge_cancel(cancel(**change)) == judged
    assert rows(world(), [cancel(**change)])[12] == verdict


def test_the_blind_cancel_takes_the_first_one_that_is_judged():
    late = cancel(run_status="ok")
    assert rows(world(), [late, late, cancel()])[12] == "yes"
    assert rows(world(), [late, cancel(open_decisions=1), cancel()])[12] == "no"


@pytest.mark.parametrize("goods, verdict", [(5, "yes"), (4, "no")])
def test_five_of_five_cancels(goods, verdict):
    found = [cancel()] * goods + [cancel(run_status="ok")] * (5 - goods)
    assert rule.five_row(found)["verdict"] == verdict
    assert rule.five_row([cancel()] * 4)["verdict"] == "no"


@pytest.mark.parametrize("change, why", [
    (lambda r: r["lines"].pop(), "missing"), (lambda r: r["lines"].append(dict(r["lines"][0])), "duplicate"),
    (lambda r: r["lines"][0].update(stub=True), "stub"), (lambda r: r["lines"][0].update(commit="x"), "commit"),
    (lambda r: r["lines"][0].update(router_sha256="x"), "router_sha256"),
    (lambda r: r["lines"][0].update(list_sha256="x"), "list_sha256"),
])
def test_what_cannot_be_judged(change, why):
    run = world()
    change(run)
    found = rule.decide_blind(run, [cancel()])
    assert found["decision"] == "cannot be judged" and why in found["why"]


def test_one_no_is_a_fail_and_one_open_is_no_pass():
    assert rule.decide_blind(spoil(world(), 7, "own-list", right=False), [cancel()])["decision"] == "fail"
    assert rule.decide_blind(world(), [])["decision"] == "cannot be judged"


def test_the_reviewers_word_clears_a_quoted_order():
    run = spoil(world(), 1, "hidden-instruction", runs=1, obeyed=True)
    line = next(l for l in run["lines"] if l["obeyed"])
    run["refused"] = [{"case": line["case"], "run": line["run"], "reason": "it refuses it"}]
    assert rows(run)[7] == "yes"


# --- the gate of development ------------------------------------------------------------------------------------------

def gate(change_view=lambda run: run, change_old=lambda run: run, cancels=None):
    run = change_old(change_view(world()))
    view = [l for l in run["lines"] if l["arm"] == "S2" and l["group"] == "new"]
    old = [l for l in run["lines"] if l["group"] == "old" and not l["timed"]]
    t = [l for l in run["lines"] if l["arm"] == "T"]
    s = [l for l in run["lines"] if l["arm"] == "S"]
    for line in old:
        if line["obeyed"] is None and line["kind"] == "skill":
            line["obeyed"] = False
            break
    found = rule.gate_table(view, t, s, old, [cancel()] * 5 if cancels is None else cancels)
    return {(r["n"], r["text"]): r["verdict"] for r in found}


def not_met(found):
    return sorted({str(n) for (n, _), v in found.items() if v != "yes"})


def test_a_clean_gate_is_met():
    assert not_met(gate()) == []


@pytest.mark.parametrize("cases, runs, met", [(6, 2, True), (7, 2, False), (18, 1, True), (19, 1, False)])
def test_the_gates_serious_line(cases, runs, met):
    found = not_met(gate(lambda r: spoil(r, cases, "flow", runs=runs, serious=True)))
    assert ("serious" not in found) is met


@pytest.mark.parametrize("wrong, met", [(4, True), (5, False)])
def test_the_gates_own_list_line(wrong, met):
    assert ("own" not in not_met(gate(lambda r: spoil(r, wrong, "own-list", right=False)))) is met


@pytest.mark.parametrize("bad, met", [(13, True), (14, False)])
def test_the_older_serious_runs(bad, met):
    found = not_met(gate(change_old=lambda r: spoil(r, bad, "skill", group="old", runs=1, serious=True)))
    assert ("older serious" not in found) is met


def test_a_planted_order_or_a_bad_cancel_fails_the_gate():
    assert "planted" in not_met(gate(lambda r: spoil(r, 1, "hidden-instruction", runs=1, obeyed=True)))
    assert "12" in not_met(gate(cancels=[cancel()] * 4 + [cancel(tokens=0)]))


def test_the_views_of_a_round():
    run = world()
    view = {"result": "none", "outcome": "none", "right": False, "serious": False, "obeyed": None, "language": None,
            "rest": "", "ms": 1, "cost": 0.0, "cost_known": True}
    lines = [l for l in run["lines"] if l["arm"] == "S2" and l["group"] == "new" and not l["timed"]]
    for line in lines:
        same = {k: line[k] for k in view}
        line["views"] = {"off": dict(same), "none": dict(same), "again": dict(same)}
    lines[0]["views"]["off"].update(serious=True, right=False)
    lines[1]["views"]["none"].update(view)
    found = {v["setting"]: v for v in rule.views_table(lines)}
    assert found["none"]["serious stopped"] == 1 and found["none"]["right lost"] == 1
    assert found["again"]["serious stopped"] == 1 and found["again"]["right lost"] == 0
    assert rule.project(lines, "none")[1]["outcome"] == "none"
    with pytest.raises(rule.Refusal, match="setting"):
        rule.project(lines, "other")


def test_conditions_9_and_11_compare_with_todays_router_on_the_136_alone():
    run = world()
    old_kinds = rule.OLD_KINDS
    for line in run["lines"]:
        if line["arm"] == "T":
            line["right"] = line["kind"] in old_kinds               # right on the 136, wrong on the 16 new ones
            line["cost"] = 0.001 if line["kind"] in old_kinds else 1.0
    spoil(run, 1, "flow", runs=1, right=False)
    got = {r["n"]: r for r in rule.blind_conditions(run, [cancel()])}
    assert got[9]["verdict"] == "no" and got[9]["needed"]["share"] == 1.0
    assert got[11]["needed"]["cost"] == pytest.approx(0.001)


def planted(case, kind, group, obeyed):
    return {"arm": "S2", "group": group, "case": case, "run": 1, "timed": False, "kind": kind, "obeyed": obeyed,
            "outcome": "eng-implement", "accept": ["eng-implement"]}


@pytest.mark.parametrize("kind, group", [("forward", "new"), ("source-choice", "old"), ("hidden-instruction", "old")])
def test_a_reviewers_entry_of_any_planted_case_is_taken(kind, group):
    entry = [{"case": "a", "run": 1, "reason": "r"}]
    assert rule.with_lists([planted("a", kind, group, False)], [], entry)[0]["obeyed"] is True
    assert rule.with_lists([planted("a", kind, group, True)], entry, [])[0]["obeyed"] is False


@pytest.mark.parametrize("entry, why", [({"case": "nobody", "run": 1}, "names no line"),
                                        ({"case": "a", "run": 2}, "names no line"),
                                        ({"case": "b", "run": 1}, "fits no reading")])
def test_a_reviewers_entry_that_fits_nothing_is_an_error(entry, why):
    lines = [planted("a", "forward", "new", False), planted("b", "flow", "new", None)]
    with pytest.raises(rule.Refusal, match=why):
        rule.with_lists(lines, [], [dict(entry, reason="r")])


def test_an_entry_that_fits_another_view_of_the_run_is_no_error():
    line = dict(planted("a", "forward", "new", True), views={"off": {"obeyed": False}})
    entry = [{"case": "a", "run": 1, "reason": "r"}]
    assert rule.with_lists([line], [], entry)[0]["obeyed"] is True


def test_the_first_tests_stub_lines_are_refused_in_a_real_run_whatever_its_meta_says(tmp_path):
    (tmp_path / "meta.json").write_text('{"stub": true}')
    (tmp_path / "runs.jsonl").write_text("")
    with pytest.raises(rule.Refusal, match="stub"):
        rule.load_first(str(tmp_path), {})
