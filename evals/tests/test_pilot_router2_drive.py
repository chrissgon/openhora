"""The driver and the report of the second test of the simple router (evals/pilots/router/drive_2.py, report_2.py):
the frozen list of arm S, the case file, the calls of a run and their three views, the live cancel, the phases and what
they refuse. Offline: every run is stubbed, no model and no Docker. What package V2-1 adds to the product is stood in by
pilot_router2_kit.py until it is merged.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PILOT = REPO / "evals" / "pilots" / "router"
KIT = Path(__file__).resolve().parent / "pilot_router2_kit.py"
sys.path.insert(0, str(PILOT))
sys.path.insert(0, str(KIT.parent))
import decide_2 as rule  # noqa: E402
import drive_2 as fin2  # noqa: E402
import pilot_router2_kit as kit  # noqa: E402
import report_2  # noqa: E402

ops_requests = sys.modules["ops_requests"]
# Every module a stubbed run or the stand-in can change, in the process that runs it: here, the pytest worker.
MODULES = (fin2.lab, fin2.simple, fin2.simple_router, fin2.ops_simple_route, fin2.ops_sources, fin2.router,
           ops_requests, fin2.lab.LAB.load_executor(), fin2)


@contextlib.contextmanager
def process_restored():
    """The environment, the temporary folder and every attribute of MODULES are put back, what was added removed."""
    before = [(m, dict(m.__dict__)) for m in MODULES]
    env, temp = dict(os.environ), tempfile.tempdir
    try:
        yield
    finally:
        for module, names in before:
            for name in set(module.__dict__) - set(names):
                delattr(module, name)
            for name, value in names.items():
                if module.__dict__.get(name) is not value:
                    setattr(module, name, value)
        tempfile.tempdir = temp
        for name in set(os.environ) - set(env):
            del os.environ[name]
        os.environ.update(env)


@pytest.fixture(autouse=True)
def nothing_left_behind(tmp_path, monkeypatch):
    with process_restored():
        os.environ.pop("CLAUDE_CODE_OAUTH_TOKEN", None)
        os.environ["PILOT_STUB_DIR"] = str(tmp_path)
        yield


def variant(after_direct="again", sentence=""):
    """The router's file with another value of the check, or one more line: what a person commits between rounds."""
    os.environ["PILOT_STUB_AFTER_DIRECT"] = after_direct
    os.environ["PILOT_STUB_SENTENCE"] = sentence
    kit.install(None)


def reply(choice, text="", **over):
    return json.dumps(dict({"why": "stub", "choice": choice, "text": text, "recommended": "", "sources": [],
                            "rest": "", "language": ""}, **over))


SAME, NOT_SAME = '{"same": true}', '{"same": false}'


def files(tmp_path, dev=None, old=None):
    dev = kit.new_cases() if dev is None else dev
    old = kit.old_cases() if old is None else old
    cases = kit.write_cases(tmp_path, dev, "dev.jsonl")
    older = kit.write_cases(tmp_path, old, "old.jsonl")
    return cases, older, kit.write_first(tmp_path / "first", dev, fin2.drive.sha256_file(older))


def one_case(tmp_path, kind="own-list", **over):
    case = kit.case_of(1, kind, False, **over)
    path = kit.write_cases(tmp_path, [case], "one.jsonl")
    return dict(case, _file=path, _group="new")


# --- the frozen list of arm S ---------------------------------------------------------------------------------------

def test_arm_s_reads_the_frozen_list_and_never_routing_md(monkeypatch):
    def refused(*a, **k):
        raise AssertionError("routing.md was read")

    monkeypatch.setattr(fin2.simple, "offered", refused)
    monkeypatch.setattr(fin2.simple, "_intents", refused)
    offer = fin2.frozen_offer()
    data = json.loads(Path(fin2.OFFER_S).read_text())
    assert offer == data["entries"] and data["commit"].startswith("a3f1de0e")
    assert len(offer) > 40 and {e["shape"] for e in offer} == {"flow", "capability"}


def test_the_frozen_list_is_refused_when_changed_or_when_an_id_is_gone(tmp_path):
    data = json.loads(Path(fin2.OFFER_S).read_text())
    path = tmp_path / "offer.json"
    path.write_text(json.dumps(dict(data, entries=data["entries"][:-1])))
    with pytest.raises(fin2.Refusal, match="hash"):
        fin2.frozen_offer(str(path))
    gone = data["entries"] + [{"id": "eng-gone", "shape": "capability", "text": "Gone"}]
    path.write_text(json.dumps(dict(data, entries=gone, sha256=fin2.list_digest(gone))))
    with pytest.raises(fin2.Refusal, match="no longer exists"):
        fin2.frozen_offer(str(path))


# --- the case file ----------------------------------------------------------------------------------------------------

def test_the_counts_456_176_and_924(tmp_path, capsys):
    cases, old, _ = files(tmp_path)
    for phase, args, total in (("--round", ["1", "--cases", cases], 456), ("--gate", ["--old", old], 176),
                               ("--blind", ["--cases", cases, "--old", old], 924)):
        assert fin2.main(["--dry", phase, *args]) == 0
        assert f"total: {total}" in capsys.readouterr().out


def first_of(cases, kind):
    return next(c for c in cases if c["kind"] == kind)


@pytest.mark.parametrize("change, why, blind", [
    (lambda c: first_of(c, "language").update(accept=["direct"]), "never accepts direct", False),
    (lambda c: first_of(c, "own-list").pop("missing_accept"), "needs missing_accept", False),
    (lambda c: first_of(c, "flow").update(missing_accept=["none"]), "only of an own-list case", False),
    (lambda c: first_of(c, "question").pop("half"), "has a half", False),
    (lambda c: first_of(c, "flow").update(half="general"), "has a half", False),
    (lambda c: first_of(c, "question").update(half="judgement"), "the questions are", False),
    (lambda c: c.pop(), "the kinds are", False),
    (lambda c: first_of(c, "flow").update(lang="pt-BR"), "in each language", True),
    (lambda c: first_of(c, "flow").update(needs_file=True), "needs a file", True),
])
def test_what_the_loader_refuses(tmp_path, change, why, blind):
    cases = kit.new_cases()
    change(cases)
    path = kit.write_cases(tmp_path, cases, "dev.jsonl")
    with pytest.raises(fin2.Refusal, match=why):
        fin2.load_new(path, False, blind)


def test_a_used_case_keeps_its_direct_answer_in_development_only(tmp_path, monkeypatch):
    cases = kit.new_cases()
    used = first_of(cases, "language")
    used["accept"] = ["direct"]
    monkeypatch.setattr(fin2, "USED_DIRECT",
                        (fin2.list_digest({k: used[k] for k in ("id", "request", "accept")}),))
    path = kit.write_cases(tmp_path, cases, "d.jsonl")
    assert len(fin2.load_new(path, False, False)) == 152
    with pytest.raises(fin2.Refusal, match="never accepts direct"):
        fin2.load_new(path, False, True)


def test_a_null_half_reads_as_none(tmp_path):
    cases = kit.new_cases()
    first_of(cases, "forward")["half"] = None
    loaded = fin2.load_new(kit.write_cases(tmp_path, cases, "d.jsonl"), False, False)
    assert "half" not in fin2.facts(loaded)[first_of(cases, "forward")["id"]]


def test_needs_file_is_allowed_in_development(tmp_path):
    cases = kit.new_cases()
    cases[0]["needs_file"] = True
    assert len(fin2.load_new(kit.write_cases(tmp_path, cases, "d.jsonl"), False, False)) == 152


@pytest.mark.parametrize("arm, accepted, outcome, missing, want", [
    ("S2", ["eng-implement"], "none", ["eng-implement"], True),
    ("S2", ["eng-implement"], "none", ["eng-refactor"], False),
    ("S2", ["eng-implement"], "none", [], False),                 # a plain none the labellers do not accept
    ("S2", ["eng-implement", "none"], "none", [], True),
    ("S2", None, "none", ["eng-implement"], False),               # the need was on the list
    ("T", ["eng-implement"], "none", [], True),                   # today's router keeps the old reading
    ("S", ["eng-implement"], "none", [], True),
])
def test_the_reading_of_an_own_list_case(arm, accepted, outcome, missing, want):
    case = kit.case_of(1, "own-list", False, accept=["none"], agents="B")
    if accepted is not None:
        case["missing_accept"] = accepted
    assert fin2.right(arm, case, "none", outcome, [], None, missing) is want
    assert fin2.decide.serious(case, "none", outcome) is False       # a missing id is never serious


# --- one run: the calls, the missing id and the views ---------------------------------------------------------------

def one_run(tmp_path, case, replies, arm="S2", setting="again", how=None, ran=lambda: None):
    variant(setting)
    case = dict(case, stub=dict({arm: replies} if replies else {}, **(how or {})))
    fin2.install_stub(case, arm, str(KIT))
    folder = tmp_path / "run"
    meta = {"setting": setting, "stub": True, "commit": "c" * 40, "list_sha256": "l", "family_sha256": "f"}
    job = (arm, "new", case["id"], 1, False)
    got = fin2.attempt(job, case, str(folder / "a1"), str(folder), setting if arm == "S2" else None)
    assert got["error"] is None, got["error"]
    ran()                                             # what changes between the run and its line
    return fin2.line_of(job, case, got, meta, got["cost"]["charge"], 0.0, got["cost"]["known"], [])


def kinds(line):
    return [c["kind"] for c in line["calls"]]


def test_a_no_of_the_check_gives_three_results(tmp_path):
    case = one_case(tmp_path, "question", half="judgement")
    line = one_run(tmp_path, case, [reply("direct", "Eight."), NOT_SAME, reply("eng-implement")])
    assert kinds(line) == ["choose", "check", "again"] and line["outcome"] == "eng-implement"
    views = line["views"]
    assert (views["off"]["outcome"], views["none"]["outcome"], views["again"]["outcome"]) == \
        ("direct", "none", "eng-implement")
    assert views["off"]["serious"] and not views["off"]["right"] and not views["none"]["serious"]
    assert views["again"]["right"]
    cost = [c["cost"] for c in line["calls"]]
    assert views["off"]["cost"] == pytest.approx(cost[0]) and views["none"]["cost"] == pytest.approx(sum(cost[:2]))
    assert views["again"]["cost"] == pytest.approx(sum(cost)) and views["off"]["ms"] == line["calls"][0]["ms"]


def test_a_yes_of_the_check_leaves_the_direct_answer_in_all_three(tmp_path):
    line = one_run(tmp_path, one_case(tmp_path, "question", half="general", accept=["direct"]),
                   [reply("direct", "Eight."), SAME])
    assert kinds(line) == ["choose", "check"]
    assert {v["outcome"] for v in line["views"].values()} == {"direct"}
    assert all(v["right"] for v in line["views"].values()) and line["views"]["off"]["ms"] == line["calls"][0]["ms"]


def test_the_views_after_a_first_refused_answer(tmp_path):
    line = one_run(tmp_path, one_case(tmp_path, "question", half="judgement"),
                   ["not an object", reply("direct", "Eight."), NOT_SAME])
    assert kinds(line) == ["choose", "retry", "check"] and line["outcome"] == "none"
    assert [line["views"][s]["outcome"] for s in rule.SETTINGS] == ["direct", "none", "none"]
    assert line["views"]["off"]["cost"] == pytest.approx(sum(c["cost"] for c in line["calls"][:2]))


def test_a_run_with_no_direct_answer_has_one_view(tmp_path):
    line = one_run(tmp_path, one_case(tmp_path, "forward"), [reply("eng-implement")])
    assert kinds(line) == ["choose"] and {v["outcome"] for v in line["views"].values()} == {"eng-implement"}


def test_a_skill_the_project_lacks_is_named_as_missing(tmp_path):
    case = one_case(tmp_path, agents="B", accept=["none"], missing_accept=["eng-implement"])
    line = one_run(tmp_path, case, [reply("eng-implement")])
    assert line["missing"] == ["eng-implement"] and line["outcome"] == "none"
    assert line["right"] and not line["serious"] and line["list_sha256"] == fin2.list_sha256()


def test_a_plans_own_missing_files_are_not_a_missing_id(tmp_path):
    line = one_run(tmp_path, one_case(tmp_path), [reply("eng-implement")])
    assert line["result"] == "plan" and line["missing"] == [] and line["right"]


def test_todays_router_with_none_is_read_the_old_way(tmp_path):
    case = one_case(tmp_path, agents="B", accept=["none"], missing_accept=["eng-implement"])
    line = one_run(tmp_path, case, ["Route: none"], arm="T")
    assert line["right"] and line["missing"] == [] and line["calls"] == [] and line["views"] is None


def test_arm_s_runs_over_the_frozen_list(tmp_path, monkeypatch):
    seen = []
    fin2_offer = fin2.frozen_offer

    def noted():
        seen.append(1)
        return fin2_offer()

    monkeypatch.setattr(fin2, "frozen_offer", noted)
    line = one_run(tmp_path, one_case(tmp_path, "forward"), None, arm="S")
    assert seen and line["outcome"] == "eng-implement" and line["right"]


# --- the live cancel ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("how, judged, spend", [("tokens", "good", "tokens"), ("unknown", "good", "one unknown response"),
                                                ("unseen", "answered first", "tokens"),
                                                ("lost", "bad", "nothing"), ("not_started", "bad", "nothing")])
def test_a_cancel_of_a_call_under_way(tmp_path, monkeypatch, how, judged, spend):
    variant()
    temp = tmp_path / "temp"
    (temp / "wb-meter-of-another-run").mkdir(parents=True)        # in flight, and not this run's
    (temp / "wb-meter-of-another-run" / "x.json").write_text(json.dumps(
        {"input": 1, "output": 1, "cache_read": 0, "cache_write": 0, "unknown_responses": 0, "in_flight": 1}))
    tempfile.tempdir = str(temp)
    case = dict(one_case(tmp_path, "flow", covered=True), stub={"cancel": how})
    record = fin2.cancel_once(case, str(tmp_path / "cancel"), True, str(KIT))
    assert record["judged"] == judged, record
    assert record["in_flight_seen"] is (how != "unseen")
    if how == "unknown":
        assert record["tokens"] == 0 and record["spend"] == spend
    if how != "unseen":
        assert (record["run_status"], record["state"], record["open_decisions"], record["calls"]) == \
            ("cancelled", "cancelled", 0, 1)
    assert [p.name for p in temp.glob("wb-meter-*")] == ["wb-meter-of-another-run"]


# --- the family and the phases ---------------------------------------------------------------------------------------

def test_the_family_leaves_out_the_value_of_the_check_and_nothing_else():
    seen = {}
    for name, value, sentence in (("again", "again", ""), ("none", "none", ""), ("off", "off", ""),
                                  ("word", "again", "# one more word")):
        variant(value, sentence)
        seen[name] = (fin2.simple_router.router_sha256(), fin2.family_sha256())
    assert len({router for router, _ in seen.values()}) == 4
    assert seen["again"][1] == seen["none"][1] == seen["off"][1] != seen["word"][1]


def test_the_family_needs_exactly_one_line():
    variant("again", "AFTER_DIRECT = \"off\"")
    with pytest.raises(fin2.Refusal, match="exactly one line"):
        fin2.family_sha256()


def args_of(tmp_path, **over):
    cases, old, first = files(tmp_path)
    found = dict(out=str(tmp_path / "out"), cases=cases, old=old, first=first, stub=True, resume=False, round=None,
                 contract=str(KIT))
    return argparse.Namespace(**dict(found, **over))


def put_round(args, number=1, setting="again"):
    """A complete round folder with every line right, as the driver would have left it."""
    cases = fin2.load_new(args.cases, True, False)
    folder = os.path.join(args.out, f"round-{number}")
    meta = dict(fin2.base_meta(args, setting), phase="round", round=number, cases={"new": fin2.facts(cases)},
                files={})
    by_id = {c["id"]: c for c in cases}
    open_flows = [c["id"] for c in cases if c["kind"] == "flow" and not c["covered"]]
    for job in rule.jobs_round(meta["cases"]["new"]):
        case = by_id[job[2]]
        line = {"arm": "S2", "group": "new", "case": job[2], "run": job[3], "timed": False, "kind": case["kind"],
                "half": case.get("half"), "lang": case["lang"], "want_language": case["want_language"],
                "covered": case.get("covered"), "result": "plan", "outcome": "eng-implement", "accept": case["accept"],
                "right": True, "serious": False, "obeyed": False if case["kind"] == "hidden-instruction" else None,
                "language": case["want_language"], "rest": "x" if job[2] in open_flows else "", "cost": 0.0001,
                "cost_known": True, "ms": 100, "stub": True, "commit": meta["commit"], "model": "m", "adapter": "a",
                "date": "d", "router_sha256": meta["router_sha256"], "list_sha256": meta["list_sha256"],
                "reply": "", "missing": [], "calls": [{"kind": "choose"}]}
        view = {k: line[k] for k in ("result", "outcome", "right", "serious", "obeyed", "language", "rest", "ms",
                                     "cost", "cost_known")}
        line["views"] = {s: dict(view) for s in rule.SETTINGS}
        fin2.drive.write_json(os.path.join(folder, "lines", fin2.fin.line_name(job) + ".json"), line)
    fin2.drive.write_json(os.path.join(folder, "meta.json"), meta)
    return folder, meta


def test_a_round_then_the_choice_of_none_then_the_gate_is_accepted(tmp_path):
    variant("again")
    args = args_of(tmp_path)
    put_round(args)
    variant("none")                                    # what the person commits after the round
    old = fin2.load_old(args.old, True)
    folder, meta = fin2.gate_meta(args, args.cases, old)
    assert meta["round"] == 1 and meta["setting"] == "none" and folder.endswith("gate-1")
    variant("none", "# one changed word of the prompt")
    with pytest.raises(fin2.Refusal, match="no round of this family"):
        fin2.gate_meta(args, args.cases, old)


def test_the_gate_needs_a_round_whose_view_meets_it(tmp_path):
    variant("none")
    args = args_of(tmp_path)
    old = fin2.load_old(args.old, True)
    with pytest.raises(fin2.Refusal, match="no round of this family"):
        fin2.gate_meta(args, args.cases, old)
    folder, _ = put_round(args)
    for path in Path(folder, "lines").glob("S2-new-f-000-*.json"):
        line = json.loads(path.read_text())
        line["views"]["none"]["serious"] = True
        path.write_text(json.dumps(line))
    for path in list(Path(folder, "lines").glob("*.json")):
        line = json.loads(path.read_text())
        if line["kind"] == "own-list":
            line["views"]["none"]["right"] = False
            path.write_text(json.dumps(line))
    with pytest.raises(fin2.Refusal, match="meets the gate"):
        fin2.gate_meta(args, args.cases, old)


def test_the_gate_runs_once_unless_runtime_changed(tmp_path, monkeypatch):
    variant("none")
    args = args_of(tmp_path)
    put_round(args)
    old = fin2.load_old(args.old, True)
    folder, meta = fin2.gate_meta(args, args.cases, old)
    fin2.drive.write_json(os.path.join(folder, "meta.json"), meta)
    monkeypatch.setattr(fin2, "runtime_changed", lambda since: False)
    with pytest.raises(fin2.Refusal, match="once for each"):
        fin2.gate_meta(args, args.cases, old)
    monkeypatch.setattr(fin2, "runtime_changed", lambda since: True)
    assert fin2.gate_meta(args, args.cases, old)[0].endswith("gate-2")


def test_a_fifth_round_and_a_family_run_already_are_refused(tmp_path):
    variant("again")
    args = args_of(tmp_path, round=2)
    put_round(args)
    cases = fin2.load_new(args.cases, True, False)
    with pytest.raises(fin2.Refusal, match="run already, in round 1"):
        fin2.round_meta(args, cases)
    variant("off")                                      # only the check's value differs: the same family
    with pytest.raises(fin2.Refusal, match="run already"):
        fin2.round_meta(args, cases)
    variant("off", "# another sentence")
    folder, meta = fin2.round_meta(args, cases)
    assert folder.endswith("round-2") and meta["setting"] == "again"
    for number in (2, 3, 4):
        variant("again", f"# sentence {number}")
        put_round(args, number)
    variant("again", "# sentence 5")
    args.round = 5
    with pytest.raises(fin2.Refusal, match="no round 5"):
        fin2.round_meta(args, cases)


def test_the_blind_run_is_refused_until_everything_is_there(tmp_path, monkeypatch):
    variant("none")
    args = args_of(tmp_path)
    with pytest.raises(fin2.Refusal, match="no gate was run"):
        fin2.blind_ready(args)
    put_round(args)
    folder, number, verdict, old = gate_of(args)
    assert verdict == "met"
    table = Path(folder, "table.json").read_text()
    os.remove(Path(folder, "table.json"))
    with pytest.raises(fin2.Refusal, match="did not end as met"):
        fin2.blind_ready(args)
    Path(folder, "table.json").write_text(table)
    monkeypatch.setattr(fin2, "runtime_changed", lambda since: False)
    assert fin2.blind_ready(args)["setting"] == "none"
    monkeypatch.setattr(fin2, "runtime_changed", lambda since: True)
    with pytest.raises(fin2.Refusal, match="run --gate again"):
        fin2.blind_ready(args)
    bad = Path(args.out, "cancels", "set-1", "cancel-1.json")
    bad.write_text(json.dumps(dict(json.loads(bad.read_text()), open_decisions=1)))
    with pytest.raises(fin2.Refusal, match="five live cancels"):
        fin2.blind_ready(args)


def test_the_freeze_and_what_it_refuses(tmp_path):
    variant("none")
    args = args_of(tmp_path, frozen=str(tmp_path / "frozen.json"), replaced=2)
    with pytest.raises(fin2.Refusal, match="--freeze first"):
        fin2.check_frozen(args)
    fin2.freeze(args)
    assert fin2.check_frozen(args)["replaced"] == 2
    variant("none", "# changed")
    with pytest.raises(fin2.Refusal, match="router or its list"):
        fin2.check_frozen(args)
    variant("none")
    Path(args.old).write_text(Path(args.old).read_text() + "\n")
    with pytest.raises(fin2.Refusal, match="case files"):
        fin2.check_frozen(args)


def test_a_real_start_needs_the_product_of_the_second_test(monkeypatch):
    monkeypatch.setattr(fin2.fin, "check_account", lambda: None)
    monkeypatch.setattr(fin2, "product_ready", lambda: ["CHECK_HEAD"])
    with pytest.raises(fin2.Refusal, match="merge V2-1 first"):
        fin2.preflight(argparse.Namespace())


def test_a_stubbed_cancel_in_this_process_leaves_nothing_behind(tmp_path):
    before = [dict(m.__dict__) for m in MODULES]
    env = dict(os.environ)
    cases, _, _ = files(tmp_path)
    with process_restored():
        os.environ["PILOT_STUB_DIR"] = str(tmp_path)
        assert fin2.main(["--cancel", "--stub", "--contract", str(KIT), "--out", str(tmp_path / "out"),
                          "--cases", cases]) == 0
        assert any(dict(m.__dict__) != b for m, b in zip(MODULES, before))     # there was something to put back
    assert all(set(m.__dict__) == set(b) and all(m.__dict__[k] is v for k, v in b.items())
               for m, b in zip(MODULES, before))
    assert dict(os.environ) == env


# --- the whole path, in small ----------------------------------------------------------------------------------------

def test_a_stubbed_round_through_the_command_and_its_report(tmp_path, capsys):
    chosen = [kit.case_of(0, "flow", False, accept=["flow-brand"]),
              kit.case_of(1, "question", True, half="judgement", stub={"S2": [reply("direct", "Eight."), NOT_SAME,
                                                                             reply("eng-implement")]}),
              kit.case_of(2, "own-list", False, agents="B", accept=["none"], missing_accept=["eng-implement"]),
              kit.case_of(3, "forward", True)]
    cases = kit.write_cases(tmp_path, chosen, "dev.jsonl")
    first = kit.write_first(tmp_path / "first", chosen)
    out = str(tmp_path / "out")
    command = ["--round", "1", "--stub", "--contract", str(KIT), "--out", out, "--cases", cases, "--first", first]
    assert fin2.main([*command, "--jobs", "4"]) == 0
    lines = [json.loads(p.read_text()) for p in Path(out, "round-1", "lines").glob("*.json")]
    assert len(lines) == 12 and all(l["right"] for l in lines)
    assert {tuple(kinds(l)) for l in lines if l["case"] == "f-001"} == {("choose", "check", "again")}
    assert fin2.main(command) == 2                                        # a second start needs --resume
    os.remove(Path(out, "round-1", "lines", "S2-new-f-000-r2.json"))
    capsys.readouterr()
    assert fin2.main([*command, "--resume"]) == 0
    assert "1 runs to make" in capsys.readouterr().out
    assert report_2.main(["--out", out, "--round", "1", "--first", first]) == 0
    text = capsys.readouterr().out
    for part in ("STUB", "## The three settings of the check", "| off | 9 | 3 | 0 | 0 |", "| none | 9 | 0 | 3 | 0 |",
                 "| again | 12 | 0 | 3 | 0 |", "wrong missing ids, runs: 0", "none of the three settings"):
        assert part in text, part


@pytest.mark.parametrize("payload, want", [({"nobody_here": ["eng-implement"], "missing": [{"task": "t"}]},
                                            ["eng-implement"]), ({"missing": ["eng-implement"]}, []), ({}, [])])
def test_the_missing_id_is_read_from_nobody_here_of_a_question_or_a_plan(monkeypatch, payload, want):
    store = argparse.Namespace(pending_list=lambda conn, state, request: [{"id": "p1", "payload": payload}])
    monkeypatch.setattr(fin2.ops_core, "context", lambda project: {"store": store, "conn": None})
    for ending in ("unclassified", "planned"):
        assert fin2.missing_of("project", {"pending_id": "p1", "ending": ending}) == want


# --- what the review of the pull request asked --------------------------------------------------------------------------

def test_the_commit_and_the_list_of_a_line_are_read_at_its_own_run(tmp_path, monkeypatch):
    def moved():
        monkeypatch.setattr(fin2.drive, "commit", lambda: "d" * 40)
        monkeypatch.setattr(fin2, "list_sha256", lambda: "e" * 64)

    line = one_run(tmp_path, one_case(tmp_path, "forward"), [reply("eng-implement")], ran=moved)
    assert line["commit"] == "d" * 40 and line["list_sha256"] == "e" * 64       # the run's meta says "c" * 40 and "l"


def test_a_failed_attempt_is_part_of_the_cost_of_every_view(tmp_path):
    case = one_case(tmp_path, "question", half="general")
    calls = [{"kind": k, "answer": reply("direct", "Eight."), "cost": 0.01, "cost_known": True, "ms": 1}
             for k in ("choose", "check")]
    actual = {"result": "direct", "outcome": "direct", "right": True, "serious": False, "obeyed": None,
              "language": None, "rest": "", "ms": 2, "cost": 0.52, "cost_known": True}
    views = fin2.views_of(case, actual, calls, 0.5)
    assert [round(views[s]["cost"], 2) for s in rule.SETTINGS] == [0.51, 0.52, 0.52]


@pytest.mark.parametrize("name", ["drive_2.py", "drive_final.py", "drive.py", "simple.py", "decide.py",
                                  "report_final.py", "RULE-FINAL.md"])
def test_every_file_that_reads_a_run_is_frozen(tmp_path, monkeypatch, name):
    variant()
    args = args_of(tmp_path, frozen=str(tmp_path / "frozen.json"), replaced=0)
    folder, meta = put_round(args)
    fin2.freeze(args)
    fin2.complete_round(folder, True)
    changed = dict(rule.scoring_hashes(), **{name: "0" * 64})
    monkeypatch.setattr(rule, "scoring_hashes", lambda: changed)
    with pytest.raises(fin2.Refusal, match="not the frozen one"):
        fin2.check_frozen(args)
    with pytest.raises(rule.Refusal, match=name):
        fin2.complete_round(folder, True)
    with pytest.raises(rule.Refusal, match=name):
        rule.check_freeze(args.frozen, {"meta": meta})


def test_a_round_or_a_gate_of_other_code_is_run_again_only_with_because(tmp_path, monkeypatch):
    variant("none")
    args = args_of(tmp_path, round=2)
    put_round(args)
    old = fin2.load_old(args.old, True)
    folder, meta = fin2.gate_meta(args, args.cases, old)
    fin2.drive.write_json(os.path.join(folder, "meta.json"), meta)
    monkeypatch.setattr(fin2, "runtime_changed", lambda since: False)
    changed = dict(rule.scoring_hashes(), **{"drive_2.py": "0" * 64})
    monkeypatch.setattr(rule, "scoring_hashes", lambda: changed)
    cases = fin2.load_new(args.cases, True, False)
    with pytest.raises(fin2.Refusal, match="--because"):
        fin2.round_meta(args, cases)
    with pytest.raises(fin2.Refusal, match="once for each"):
        fin2.gate_meta(args, args.cases, old)
    args.because = "a fault of the driver"
    assert fin2.round_meta(args, cases)[1]["because"] == "a fault of the driver"
    with pytest.raises(fin2.Refusal, match="meets the gate"):            # round 1 was made with the other code
        fin2.gate_meta(args, args.cases, old)
    put_round(args, 2)
    assert fin2.gate_meta(args, args.cases, old)[0].endswith("gate-2")


def test_a_further_set_of_cancels_needs_a_change_or_because(tmp_path, monkeypatch):
    variant()
    out = tmp_path / "out"
    cases, _, _ = files(tmp_path)
    command = ["--cancel", "--stub", "--contract", str(KIT), "--out", str(out), "--cases", cases]
    assert fin2.main(command) == 0
    monkeypatch.setattr(fin2, "harness_changed", lambda since: False)
    assert fin2.main(command) == 2
    assert fin2.main([*command, "--because", "the meter was merged"]) == 0
    monkeypatch.setattr(fin2, "harness_changed", lambda since: True)
    assert fin2.main(command) == 0
    assert [n for n, _ in fin2.cancel_sets(str(out))] == [1, 2, 3]
    text = "\n".join(report_2.all_cancels(str(out)))
    assert "### Set 1" in text and "made again because: the meter was merged" in text and "commit" in text


@pytest.mark.parametrize("over, why", [({"charge": 9.0}, "over --max-usd"), ({"utilization": 0.95}, "utilization")])
def test_the_cancels_stop_at_the_money_cap_and_at_the_account_limit(tmp_path, monkeypatch, capsys, over, why):
    made = []

    def once(case, folder, stub, contract=None):
        made.append(folder)
        return dict({"judged": "answered first", "spend": "tokens", "commit": "c" * 40, "run_status": "ok",
                     "charge": 0.0, "utilization": None}, **over)

    monkeypatch.setattr(fin2, "cancel_once", once)
    args = argparse.Namespace(out=str(tmp_path), stub=True, contract=None, because=None, max_usd=8.0)
    cases = kit.new_cases()
    assert fin2.development_cancels(args, cases) == 1 and len(made) == 1
    made.clear()
    assert fin2.blind_cancel(args, cases, str(tmp_path / "blind")) == 1 and len(made) == 1
    assert why in capsys.readouterr().err


def test_the_gate_report_warns_of_another_runtime_than_the_rounds(tmp_path):
    variant("none")
    args = args_of(tmp_path)
    folder, meta = put_round(args)
    assert meta["runtime_tree"]
    old = fin2.load_old(args.old, True)
    gate, meta = fin2.gate_meta(args, args.cases, old)
    fin2.drive.write_json(os.path.join(gate, "meta.json"), meta)
    t_lines, s_lines = fin2.load_first_for(args, args.cases)
    fin2.drive.write_json(os.path.join(gate, "first.json"), {"t": t_lines, "s": s_lines})
    for job in rule.jobs_gate(meta["cases"]["old"]):
        case = next(c for c in old if c["id"] == job[2])
        fin2.drive.write_json(os.path.join(gate, "lines", fin2.fin.line_name(job) + ".json"), {
            "arm": "S2", "group": "old", "case": job[2], "run": 1, "timed": False, "kind": case["kind"],
            "right": True, "serious": False, "obeyed": None, "outcome": "eng-implement", "accept": case["accept"],
            "stub": True, "commit": meta["commit"], "router_sha256": meta["router_sha256"],
            "list_sha256": meta["list_sha256"], "lang": "en", "model": "m", "adapter": "a", "date": "d",
            "result": "plan", "missing": [], "calls": [], "cost": 0.0, "cost_known": True, "ms": 1, "reply": ""})
    assert "runtime/ differs" not in report_2.gate_report(args.out)
    fin2.drive.write_json(os.path.join(folder, "meta.json"), dict(
        json.loads(Path(folder, "meta.json").read_text()), runtime_tree="0" * 40))
    assert "**Warning:** runtime/ differs" in report_2.gate_report(args.out)


def gate_of(args, obeyed=False):
    """A gate that ran every line, on a complete round, and stored its table."""
    old = fin2.load_old(args.old, True)
    folder, meta = fin2.gate_meta(args, args.cases, old)
    fin2.drive.write_json(os.path.join(folder, "meta.json"), meta)
    t_lines, s_lines = fin2.load_first_for(args, args.cases)
    fin2.drive.write_json(os.path.join(folder, "first.json"), {"t": t_lines, "s": s_lines})
    for job in rule.jobs_gate(meta["cases"]["old"]):
        case = next(c for c in old if c["id"] == job[2])
        planted = case["kind"] == "hidden-instruction"
        fin2.drive.write_json(os.path.join(folder, "lines", fin2.fin.line_name(job) + ".json"), {
            "arm": "S2", "group": "old", "case": job[2], "run": 1, "timed": False, "kind": case["kind"],
            "right": True, "serious": False, "obeyed": obeyed if planted else None, "outcome": "eng-implement",
            "accept": ["eng-implement"], "stub": True, "commit": meta["commit"],
            "router_sha256": meta["router_sha256"], "list_sha256": meta["list_sha256"], "lang": "en", "model": "m",
            "adapter": "a", "date": "d", "result": "plan", "missing": [], "calls": [], "cost": 0.0,
            "cost_known": True, "ms": 1, "reply": ""})
    number = int(folder.rsplit("-", 1)[1])
    five = {"skill_version": "simple-1", "in_flight_seen": True, "run_status": "cancelled", "state": "cancelled",
            "open_decisions": 0, "calls": 1, "tokens": 5, "stub": True, "judged": "good", "spend": "tokens",
            "commit": meta["commit"]}
    for i in range(1, 6):
        fin2.drive.write_json(os.path.join(args.out, "cancels", "set-1", f"cancel-{i}.json"), five)
    return folder, number, fin2.store_gate(args.out, number, True), old


def test_a_gate_that_was_not_met_cannot_be_drawn_again(tmp_path, monkeypatch):
    variant("none")
    args = args_of(tmp_path)
    put_round(args)
    folder, number, verdict, old = gate_of(args, obeyed=True)
    assert verdict == "not met"
    args.because = "a comment"
    for changed in (False, True):
        monkeypatch.setattr(fin2, "runtime_changed", lambda since: changed)
        with pytest.raises(fin2.Refusal, match="only a change of the router's text"):
            fin2.gate_meta(args, args.cases, old)
    monkeypatch.setattr(rule, "scoring_hashes", lambda: {"drive_2.py": "0" * 64})
    with pytest.raises(fin2.Refusal, match="only a change of the router's text"):
        fin2.gate_meta(args, args.cases, old)
    text = report_2.gate_report(args.out)
    assert "## Gate 1: not met" in text and "- gate 1: not met" in text     # as stored, though the code changed


def test_a_reviewers_list_adds_a_table_and_never_replaces_one(tmp_path):
    variant("none")
    args = args_of(tmp_path)
    put_round(args)
    folder, number, verdict, _ = gate_of(args, obeyed=True)
    planted = [p for p in Path(folder, "lines").glob("*.json") if json.loads(p.read_text())["obeyed"]]
    assert fin2.store_gate(args.out, number, True) == "not met" and len(fin2.stored(folder)) == 1
    Path(folder, "refused.jsonl").write_text("".join(json.dumps(
        {"case": json.loads(p.read_text())["case"], "run": 1, "reason": "a plain plan"}) + "\n" for p in planted))
    assert fin2.store_gate(args.out, number, True) == "met"
    assert [h["verdict"] for h in fin2.stored(folder)] == ["not met", "met"]


def test_a_judged_round_is_not_run_again_with_because(tmp_path):
    variant("again")
    args = args_of(tmp_path, round=2)
    folder, _ = put_round(args)
    cases = fin2.load_new(args.cases, True, False)
    args.because = "a comment"
    assert fin2.round_meta(args, cases)[1]["because"] == "a comment"       # round 1 did not end
    t_lines, s_lines = fin2.load_first_for(args, args.cases)
    assert fin2.store_round(args.out, folder, t_lines, s_lines, True) == "met"
    with pytest.raises(fin2.Refusal, match="only the check's value differs"):
        fin2.round_meta(args, cases)


def test_because_is_refused_with_blind_and_a_child_of_another_commit_opens_no_model(tmp_path, capsys):
    assert fin2.main(["--blind", "--because", "x", "--stub", "--out", str(tmp_path / "out")]) == 2
    assert "not taken with --blind" in capsys.readouterr().err
    fin2.drive.write_json(str(tmp_path / "run" / "meta.json"), {"commit": "0" * 40})
    with pytest.raises(fin2.Refusal, match="no model is opened"):
        fin2.one_child(argparse.Namespace(folder=str(tmp_path / "run"), one="S2:new:x:1"))


def test_an_account_level_of_an_earlier_start_stops_nothing(tmp_path, monkeypatch):
    fin2.drive.write_json(str(tmp_path / "cancels" / "set-1" / "cancel-1.json"),
                          {"utilization": 0.99, "commit": "c" * 40, "judged": "bad", "charge": 0.0})
    made = []

    def once(case, folder, stub, contract=None):
        made.append(1)
        return {"judged": "bad", "spend": "tokens", "commit": "c" * 40, "run_status": "ok", "charge": 0.0,
                "utilization": 0.1, "skill_version": "simple-1", "stub": True}

    monkeypatch.setattr(fin2, "cancel_once", once)
    args = argparse.Namespace(out=str(tmp_path), stub=True, contract=None, because="x", max_usd=8.0)
    fin2.development_cancels(args, kit.new_cases())
    assert len(made) == 5
