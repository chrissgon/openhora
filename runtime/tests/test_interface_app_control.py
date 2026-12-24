"""Tests of the control room (package C-8 of the new interface): its models (`interface/js/app/models/control.js`) and its mount
(`interface/js/app/mount/control.js`), SCREEN-18 Skills, SCREEN-19 Costs and SCREEN-20 Connections over the building.

The models are pure, so they run under Node over the demo fixtures (`interface/js/mocks/fixtures/`, the real operations' answers that
scripts/demo_fixtures.py writes). Every name, id, count and sum a case checks is read from those fixture files and worked out here in Python, never typed
as a literal (the plan's section 6, rule 3b). The mount runs inside the shell (`js/app/main.js`) over the kit's fake document, with a fake client that
answers from the same fixtures: the room opens on the route's tab in the building's frame, the tabs replace the route, Close goes back to the building,
every part whose read the service does not answer holds the one sentence of the plan's Q-1 and nothing made up (D-4), each part whose read answers
(the gaps G-1, G-13, G-14, G-18, G-19, G-34, G-38, G-39, from the mock world of `interface/js/mocks/`) draws its data, a failed read draws the failure
with Try again and never older data, and the room calls no write of the client.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_control.py
"""
from __future__ import annotations

import copy
import functools
import json
import math

import pytest

from test_interface_blocks import INTERFACE, needs_node, run_node

FIXTURES = INTERFACE / "js" / "mocks" / "fixtures"
MODEL = INTERFACE / "js" / "app" / "models" / "control.js"
UNAVAILABLE = "This needs a newer openhora service."
BANDS = ["reliable", "watch", "needs a test"]
READS = {"projects", "versions", "pending", "status", "agents", "costs", "skills", "connections"}
# The client functions of the parts' reads (the routes the service does not have yet: G-13, G-14, G-19, G-18, G-1 and G-39, G-34, G-38).
# The client's writes: the room calls none of them.
WRITES = {"answer", "approve", "reject", "release", "setMode", "setModel", "giveConsent", "request", "cancel", "remind", "sourceAdd", "profileSet", "pairCode",
          "pairing", "layoutSet", "memoryErase", "reopen"}
PART_FNS = {"importedSkills": "imported", "interpreterStatus": "interpreter", "live": "live", "runs": "runs", "configRead": "config",
            "chainHolding": "chain-holding", "devices": None}


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


PROJECTS = fixture("projects")
PID = PROJECTS["projects"][0]["id"]
SKILLS = fixture("skills")
COSTS = fixture("costs")
AGENTS = fixture("agents")
CONNECTIONS = fixture("connections")


@functools.lru_cache(maxsize=None)
def gap_answers_text() -> str:
    """The answers of the parts' reads, from the mock world (`interface/js/mocks/world.js`, the dataset's one fictional world), for each project."""
    import tempfile
    from pathlib import Path
    body = r"""
import { createWorld } from "@JS@/mocks/world.js";
const world = createWorld();
const projects = (await world.handle("GET", "/api/v1/projects", new URLSearchParams(), null)).body.projects.map((p) => p.id);
const get = async (path) => { const got = await world.handle("GET", "/api/v1" + path, new URLSearchParams(), null); return got.body; };
const out = { devices: await get("/devices"), projects: {} };
for (const id of projects) {
  out.projects[id] = {};
  for (const [fn, route] of Object.entries(ROUTES)) if (route) out.projects[id][fn] = await get(`/projects/${id}/${route}`);
}
console.log(JSON.stringify(out));
""".replace("ROUTES", json.dumps(PART_FNS))
    with tempfile.TemporaryDirectory() as folder:
        return json.dumps(run_node(Path(folder), body))


def gap_answers() -> dict:
    return json.loads(gap_answers_text())


def model(tmp_path, body: str, **values) -> dict:
    """Run `body` with the models imported as `M` and `values` as constants; it sets `out`."""
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in values.items())
    return run_node(tmp_path, f'import * as M from "{MODEL.as_uri()}";\n{consts}const out = {{}};\n{body}\nconsole.log(JSON.stringify(out));\n')


# --- what the fixtures say, worked out here --------------------------------------------------------------------------------------------------------


def rank(band: str) -> int:
    return BANDS.index(band) if band in BANDS else len(BANDS)


def best_band(skill: dict) -> str:
    bands = [p["band"] for p in skill.get("proof") or []]
    return min(bands, key=rank) if bands else "needs a test"


def dollars(v: float) -> str:
    return f"${v:.2f}"


def figure(rows: list, field: str):
    known = [r[field] for r in rows if isinstance(r.get(field), (int, float))]
    if len(known) == len(rows):
        return dollars(sum(known))
    if not known:
        return "unknown"
    return ("atLeast", dollars(sum(known)))


def shape(fig):
    """A figure of the model as figure() words it."""
    if isinstance(fig, str):
        return fig
    if "atLeast" in fig:
        return ("atLeast", fig["atLeast"])
    return "unknown"


def groups(rows: list, key) -> dict:
    out: dict = {}
    for r in rows:
        out.setdefault(key(r), []).append(r)
    return out


# --- the Skills tab's model ------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_skills_model_holds_every_skill_of_the_read_with_its_best_band_and_a_row_per_model(tmp_path):
    out = model(tmp_path, "Object.assign(out, M.skillsModel({ skills: S }));", S=SKILLS)
    rows = out["model"]["skills"]
    assert [r["name"] for r in rows] == [s["name"] for s in SKILLS["skills"]], "every skill in scope, in the read's order"
    assert [r["version"] for r in rows] == [s["version"] for s in SKILLS["skills"]]
    assert [r["area"] for r in rows] == [s["area"] for s in SKILLS["skills"]]
    assert [r["band"] for r in rows] == [best_band(s) for s in SKILLS["skills"]], "a skill's band is the best of its models'"
    assert out["model"]["areas"] == sorted({s["area"] for s in SKILLS["skills"]}), "the Area filter offers each area once, sorted"
    assert out["model"]["checks"] == SKILLS["checks"], "the proof checks are the service's words"
    recommended = SKILLS["recommended_model"]
    for row, skill in zip(rows, SKILLS["skills"]):
        assert [m["model"] for m in row["models"]] == [p["model"] for p in skill["proof"]]
        for m, pair in zip(row["models"], skill["proof"]):
            assert m["band"] == pair["band"] and m["runs"] == str(pair["runs"]) and m["evidence"] == pair["source"]
            assert m["score"] == (f"{pair['score']:.2f}" if pair["score"] is not None else None), "a score is the service's, to two decimals; null is no run"
            assert m["mean"] == (f"{pair['mean']:.2f}" if pair["mean"] is not None else None)
            assert m["cause"] == (pair["cause"] or "-")
            marks = (["recommended"] if pair["model"] == recommended else []) + (["auto"] if pair["model"] == skill["recommended"] else [])
            assert m["marks"] == marks, "the marks follow the project's recommended model and the model auto would choose for the skill"
            assert pair["price"]["accessed"] in m["price"], "the price says the day it was read"


@needs_node
def test_the_note_names_what_auto_would_choose_for_the_skill_opened_last(tmp_path):
    skill = next(s for s in SKILLS["skills"] if s.get("recommended"))
    out = model(tmp_path, """
out.none = M.skillsModel({ skills: S }).model.choice;
out.chosen = M.skillsModel({ skills: S, opened: NAME }).model.choice;
out.unknown = M.skillsModel({ skills: S, opened: NAME + "-not-in-scope" }).model.choice;
""", S=SKILLS, NAME=skill["name"])
    assert out["none"] is None and out["unknown"] is None, "no skill opened: no note; a name the read does not hold: no note"
    assert out["chosen"] == {"skill": skill["name"], "auto": skill["recommended"], "recommended": SKILLS["recommended_model"]}


@needs_node
def test_imported_skills_and_the_interpreter_are_parts_the_service_does_not_answer_yet(tmp_path):
    out = model(tmp_path, "Object.assign(out, M.skillsModel({ skills: S }));", S=SKILLS)
    assert [(p["section"], p["kind"], p["text"]) for p in out["parts"]] == [("Imported", "unavailable", UNAVAILABLE),
                                                                           ("Interpreter", "unavailable", UNAVAILABLE)]
    assert out["model"]["imported"] == [] and out["model"]["importCommand"] is None, "no imported skill and no command are made up"


@needs_node
def test_a_price_and_a_cost_are_the_services_never_made_up(tmp_path):
    pair = copy.deepcopy(SKILLS["skills"][0]["proof"][0])
    no_price = dict(pair, price=None, expected_cost=None)
    no_usage = dict(pair, expected_cost=None)
    stale = dict(pair, price=dict(pair["price"], stale=True))
    out = model(tmp_path, """
out.none = [M.priceText(A.price), M.costText(A)];
out.usage = M.costText(B);
out.stale = M.priceText(C.price);
out.cost = M.costText(D);
out.score = [M.scoreText(null), M.scoreText(0), M.scoreText(0.875)];
""", A=no_price, B=no_usage, C=stale, D=pair)
    assert out["none"] == ["no price known", None], "no price: the screen's own mark, never a cost"
    assert out["usage"] == "no usage measured yet"
    assert out["stale"].endswith(f"read {pair['price']['accessed']}, stale"), "a stale price says so"
    value = pair["expected_cost"]
    decimals = 1 - math.floor(math.log10(value)) if value < 0.01 else 2   # two significant digits under a cent, as toPrecision(2)
    assert out["cost"] == f"${value:.{decimals}f}", "the expected cost of one run is the service's"
    assert out["score"] == [None, "0.00", "0.88"], "null is no run measured it, never 0.00"


# --- the Costs tab's model -------------------------------------------------------------------------------------------------------------------------


def costs_model(tmp_path, costs=COSTS, agents=AGENTS, states=None, today="2026-12-19") -> dict:
    return model(tmp_path, "Object.assign(out, M.costsModel({ costs: C, agents: A, states: ST, today: T }));",
                 C=costs, A=agents, ST=states or {}, T=today)


@needs_node
def test_the_summary_adds_the_rows_by_day_agent_model_and_adapter(tmp_path):
    out = costs_model(tmp_path)
    summary = out["model"]["summary"]
    rows = COSTS["rows"]
    expected = []
    for by, key, reverse in (("day", lambda r: r["day"], True), ("agent", lambda r: r["agent"] or "", False),
                             ("model", lambda r: r["model"], False), ("adapter", lambda r: r["adapter"], False)):
        for name, group in sorted(groups(rows, key).items(), reverse=reverse):
            expected.append((by, sum(r["runs"] for r in group), sum(r["tokens"] for r in group), sum(r["unknown_runs"] for r in group),
                             figure(group, "recorded_usd"), figure(group, "recomputed_usd")))
    got = [(r["by"], int(r["runs"]), int(r["tokens"].replace(",", "").lstrip("≥ ")), int(r["unknown"]), shape(r["recorded"]), shape(r["recomputed"]))
           for r in summary]
    assert got == expected, "one row per day (newest first), agent, model and adapter, each with the sums of its rows; a part unknown is at least, none known is Unknown"
    agents = [r["name"] for r in summary if r["by"] == "agent"]
    names = sorted({r["agent"] or "" for r in rows})
    assert [a["name"] for a in agents] == [("Reception" if n == "planning" else n) if n else "no agent" for n in names], \
        "an agent is named as the page names it: the planning agent is the Reception"


@needs_node
def test_the_runs_per_day_and_the_totals_come_from_the_rows(tmp_path):
    out = costs_model(tmp_path)
    rows = COSTS["rows"]
    by_day = groups(rows, lambda r: r["day"])
    assert [d["runs"] for d in out["model"]["days"]] == [sum(r["runs"] for r in by_day[d]) for d in sorted(by_day)], "oldest day first"
    totals = out["model"]["totals"]
    assert totals["runs"] == str(sum(r["runs"] for r in rows))
    rec = figure(rows, "recorded_usd")
    assert totals["recorded"] == (rec if isinstance(rec, str) and rec != "unknown" else "Unknown" if rec == "unknown" else f"≥ {rec[1]}")
    assert totals["duration"] == "-", "the read holds no duration: no figure, never a made-up one"


@needs_node
def test_the_caps_are_each_agents_meters_from_the_costs_read(tmp_path):
    out = costs_model(tmp_path)
    use = {a["name"]: a.get("caps_in_use") or {} for a in AGENTS["agents"]}
    expected = []
    for cap in COSTS["caps"]:
        name = "Reception" if cap["agent"] == "planning" else cap["agent"]
        if use.get(cap["agent"], {}).get("runs") is not False:
            expected.append({"name": f"{name} runs", "unit": "runs", "usdRecorded": 0, "usdReserved": 0, "runs": cap["runs_today"], "limit": cap["max_runs_per_day"]})
        if use.get(cap["agent"], {}).get("spend") is not False:
            expected.append({"name": f"{name} spend", "unit": "usd", "usdRecorded": cap["usd_recorded"], "usdReserved": cap["usd_reserved"], "runs": 0,
                             "limit": cap["max_usd_per_day"]})
    assert out["model"]["caps"] == expected


@needs_node
def test_live_figures_and_the_per_run_table_are_parts_the_service_does_not_answer_yet(tmp_path):
    out = costs_model(tmp_path)
    assert [(p["section"], p["text"]) for p in out["parts"]] == [("Live figures", UNAVAILABLE), ("Runs", UNAVAILABLE)]
    assert out["model"]["live"] == {"rows": [], "notLive": 0} and out["model"]["runs"]["rows"] == [], "no live figure and no run row is made up"
    assert out["model"]["runs"]["range"] == {"from": COSTS["since"], "to": "2026-12-19"}


@needs_node
def test_with_no_run_since_the_first_day_the_summary_and_the_chart_say_so(tmp_path):
    out = costs_model(tmp_path, costs=dict(COSTS, rows=[]))
    empty = [p for p in out["parts"] if p["kind"] == "empty"]
    assert [p["section"] for p in empty] == ["Summary", "Runs per day"]
    y, m, d = COSTS["since"].split("-")
    month = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][int(m) - 1]
    assert empty[0]["text"] == f"No run from {int(d)} {month} {y} to 19 Dec 2026."
    assert out["model"]["totals"]["runs"] == "0" and out["model"]["totals"]["recorded"] == "$0.00"


# --- the Connections tab's model -------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_connections_model_holds_the_classes_the_secrets_by_name_and_the_system(tmp_path):
    out = model(tmp_path, "Object.assign(out, M.connectionsModel({ connections: C }));", C=CONNECTIONS)
    m = out["model"]
    assert m["state"] == "ready"
    assert [c["name"] for c in m["classes"]] == [c["class"] for c in CONNECTIONS["classes"]]
    assert [c["found"] for c in m["classes"]] == [c["found"] for c in CONNECTIONS["classes"]]
    assert [c["skills"] for c in m["classes"]] == [c["skills"] for c in CONNECTIONS["classes"]]
    assert [c["provider"] for c in m["classes"]] == [c["provider"] for c in CONNECTIONS["classes"]]
    assert m["secrets"] == [{"name": s["name"], "found": s["found"], "where": s["where"] or "-"} for s in CONNECTIONS["secrets"]], \
        "a secret is a name, found or missing, and where: nothing else"
    image = CONNECTIONS["image"]
    assert m["system"]["image"]["word"] == ("present" if image["present"] else "missing")
    assert CONNECTIONS["platform"]["here"] in m["system"]["platform"]
    assert m["system"]["warnings"] == (" ".join(CONNECTIONS["warnings"]) or "none")
    assert m["widening"] is None and m["groups"] == [] and m["holders"] == [] and m["lane"] is None and m["phones"] == [], "nothing of a missing read"
    assert [(p["section"], p["text"], (p.get("insert") or {}).get("before")) for p in out["parts"]] == [
        ("Widening review", UNAVAILABLE, "Groups"), ("Groups", UNAVAILABLE, None), ("Holders of agent-chains", UNAVAILABLE, None),
        ("Quick conversation", UNAVAILABLE, "Phones"), ("Phones", UNAVAILABLE, None)]


@needs_node
def test_the_start_verdicts_are_the_services_and_a_failed_read_is_the_tabs_error(tmp_path):
    out = model(tmp_path, """
out.none = M.verdictsOf(null);
out.ok = M.verdictsOf({ secret_store: "ok", credential: "ok", docker: "ok", image: "ok", dispatch: "on", problems: [] });
out.bad = M.verdictsOf({ secret_store: "ok", credential: "no credential for the default model", docker: "ok", image: "ok", dispatch: "off", problems: [] });
out.error = M.connectionsModel({ connections: C, state: { state: "error", message: "The service could not read the connections." } });
out.states = [M.tabState([]), M.tabState([{ value: null, error: null, loaded: false }]), M.tabState([{ value: 1, error: { status: 500, message: "no" }, loaded: true }])];
""", C=CONNECTIONS)
    assert out["none"]["word"] == "not known" and out["ok"] == {"word": "ok", "tone": "success", "note": None}
    assert out["bad"]["word"] == "2 not ok" and "no credential for the default model" in out["bad"]["note"]
    assert out["error"] == {"model": {"state": "error", "message": "The service could not read the connections."}, "parts": []}
    assert [s["state"] for s in out["states"]] == ["ready", "loading", "error"], "an error wins over an older answer"


# --- the parts' reads (the gaps), from the mock world ----------------------------------------------------------------------------------------------


def world_project(fn: str, test) -> tuple:
    """The first project of the mock world whose answer of `fn` passes `test`: (id, answer)."""
    for pid, answers in gap_answers()["projects"].items():
        if test(answers[fn]):
            return pid, answers[fn]
    raise AssertionError(f"no project of the mock world answers {fn} as the case needs")


def ok(value) -> dict:
    return {"value": value, "error": None, "loaded": True}


@needs_node
def test_the_imported_skills_and_the_interpreter_draw_their_reads(tmp_path):
    _, imported = world_project("importedSkills", lambda a: a["skills"])
    _, interp = world_project("interpreterStatus", lambda a: a["bands"])
    out = model(tmp_path, """Object.assign(out, M.skillsModel({ skills: S, reads: { "imported-skills": I, "interpreter-status": N } }));""",
                S=SKILLS, I=ok(imported), N=ok(interp))
    assert out["parts"] == [], "both parts draw their data"
    m = out["model"]
    assert [x["name"] for x in m["imported"]] == [x["name"] for x in imported["skills"]]
    for row, skill in zip(m["imported"], imported["skills"]):
        assert (row["origin"], row["commit"], row["step"], row["area"]) == (skill["origin"], skill["commit"], skill["step"], skill["area"])
        assert row["audit"]["word"] == (skill["verdict"] or "not audited") and row["owner"]["name"] == skill["agent"]
        assert row["band"] == {"model": skill["bands"][0]["model"], "band": skill["bands"][0]["band"], "marks": skill["bands"][0]["marks"]}
        assert row["command"] == skill["next"]["step"]["command"], "the next step's ready line, never one made up"
    it = m["interpreter"]
    assert it["status"]["word"] == ("in force" if interp["in_force"] else "not in force")
    assert it["daily"] == {"model": interp["daily"]["model"], "provider": interp["daily"]["provider"], "retention": interp["daily"]["retention"]}
    assert it["fallback"]["model"] == interp["fallbacks"][0]["model"]
    assert [(b["model"], b["route"], b["language"], b["band"]) for b in it["bands"]] == [(b["model"], b["route"], b["language"], b["band"]) for b in interp["bands"]]
    assert it["profiles"] == [[g, ", ".join(interp["profiles"][g]) or "none"] for g in ("interpret", "interpret-fallback")]
    assert it["turnOn"] == interp["status_line"] and it["command"] == interp["steps"][0]["command"]
    assert it["leaves"] == [], "what leaves is the what-leaves read's, not read here: nothing made up"


@needs_node
def test_a_part_read_draws_unavailable_for_a_missing_route_its_failure_and_its_loading_line(tmp_path):
    out = model(tmp_path, """
out.route = M.partOf({ value: null, error: { status: 404, word: "not_found", message: "no such route, project or file" }, loaded: true }, "Imported");
out.bare = M.partOf({ value: null, error: { status: 404, word: "not_found", message: "" }, loaded: true }, "Imported");
out.project = M.partOf({ value: null, error: { status: 404, word: "not_found", message: "no such project" }, loaded: true }, "Imported");
out.failed = M.partOf({ value: { skills: [] }, error: { status: 500, word: "internal", message: "The store is locked." }, loaded: true }, "Imported");
out.loading = M.partOf({ value: null, error: null, loaded: false }, "Groups", { before: "Phones" });
out.none = M.partOf(null, "Imported");
out.drawn = M.partOf({ value: { skills: [] }, error: null, loaded: true }, "Imported");
out.model = M.skillsModel({ skills: S, reads: { "imported-skills": { value: { skills: [] }, error: { status: 500, word: "internal", message: "The store is locked." }, loaded: true } } });
""", S=SKILLS)
    assert out["route"] == out["bare"] == out["none"] == {"section": "Imported", "kind": "unavailable", "text": UNAVAILABLE}, "a real 404 still draws the sentence"
    assert out["project"] == {"section": "Imported", "kind": "error", "text": "no such project"}, "a 404 with its own sentence is a failure"
    assert out["failed"] == {"section": "Imported", "kind": "error", "text": "The store is locked."}
    assert out["loading"] == {"section": "Groups", "kind": "loading", "text": "Loading...", "insert": {"before": "Phones"}}
    assert out["drawn"] is None
    assert out["model"]["model"]["imported"] == [], "a failed read draws no older data"


@needs_node
def test_the_live_figures_and_the_per_run_table_draw_their_reads_and_the_filters_choose_among_the_rows(tmp_path):
    _, live = world_project("live", lambda a: a.get("agents"))
    _, runs = world_project("runs", lambda a: len({r["agent"] for r in a["rows"]}) > 1)
    agent = runs["rows"][0]["agent"]
    out = model(tmp_path, """
out.all = M.costsModel({ costs: C, today: "2026-12-19", reads: { live: L, runs: R } });
out.one = M.costsModel({ costs: C, today: "2026-12-19", reads: { live: L, runs: R }, chosen: { agent: AGENT } });
out.idle = M.costsModel({ costs: C, today: "2026-12-19", reads: { live: { value: { schema: 1, live: null }, error: null, loaded: true }, runs: R } });
""", C=COSTS, L=ok(live), R=ok(runs), AGENT=agent)
    m = out["all"]["model"]
    assert out["all"]["parts"] == [] and m["live"]["notLive"] == live["not_counted"]
    fresh = live["age_seconds"] <= 5
    assert [(r["agent"]["name"], r["tokPerMin"]) for r in m["live"]["rows"]] == [(a["agent"], a["tokens_per_minute"] if fresh else None) for a in live["agents"]]
    assert m["runs"]["total"] == len(runs["rows"]) and len(m["runs"]["rows"]) == len(runs["rows"])
    assert m["runs"]["range"]["from"] == runs["since"]
    for row, run in zip(m["runs"]["rows"], runs["rows"]):
        assert row["model"] == run["model"] and row["credential"] == (run["credential"] or "-") and row["billing"] == (run["billing"] or "unknown")
        assert row["status"] == ("done" if run["status"] == "ok" else run["status"])
        assert row["recorded"] == (f"${run['cost_usd']:.2f}" if run["cost_usd"] is not None else {"unknown": "this run recorded no cost"}), "an unknown cost is never $0"
    assert m["runs"]["filters"]["agents"] == ["All agents", *dict.fromkeys(r["agent"] for r in runs["rows"])]
    assert [r["agent"]["name"] for r in out["one"]["model"]["runs"]["rows"]] == [r["agent"] for r in runs["rows"] if r["agent"] == agent]
    assert out["idle"]["parts"][0] == {"section": "Live figures", "kind": "empty", "text": "No run is running now."}


@needs_node
def test_the_groups_the_lane_the_holders_and_the_phones_draw_their_reads(tmp_path):
    answers = gap_answers()
    pid = next(iter(answers["projects"]))
    config, holding, devices = answers["projects"][pid]["configRead"], answers["projects"][pid]["chainHolding"], answers["devices"]
    out = model(tmp_path, """
out.drawn = M.connectionsModel({ connections: C, reads: { "config-read": G, "chain-holding": H, devices: D } });
out.waiting = M.connectionsModel({ connections: C, reads: { "config-read": W, "chain-holding": H, devices: D } });
""", C=CONNECTIONS, G=ok(config), H=ok(holding), D=ok(devices),
                W=ok(dict(config, accepted=False, widening=config["widening"] or [{"channel": "messaging", "group": "decide", "means": "x"}],
                          accept={"label": "Accept the file", "command": "accept-config"})))
    m = out["drawn"]["model"]
    assert out["drawn"]["parts"] == [], "every part draws its data"
    assert [g["group"] for g in m["groups"]] == list(config["groups"]) and [g["meaning"] for g in m["groups"]] == list(config["groups"].values())
    for g in m["groups"]:
        assert ("page" in g["channels"]) == (g["group"] in config["channels"]["page"]["groups"])
    assert m["widening"] is None if config["accept"] is None else m["widening"]["command"] == config["accept"]["command"], "a widening waits only while not accepted"
    w = out["waiting"]["model"]["widening"]
    assert w["command"] == "accept-config" and [i["group"] for i in w["items"]] == [x["group"] for x in (config["widening"] or [{"group": "decide"}])]
    lane = config["lane"]
    assert m["lane"]["route"] == lane["route"] and m["lane"]["model"] == lane["model"] and m["lane"]["leaves"] == [lane["leaves"]]
    assert m["lane"]["state"] == ("answering" if lane["answering"] else "off" if lane["switch"] == "off" else "not-measured")
    assert [(h["holds"], h["command"]) for h in m["holders"]] == [(x["holds"], None if x["holds"] else x["command"]["command"]) for x in holding["starters"]]
    shown = [d for d in devices["devices"] if d["state"] != "revoked"]
    assert [(p["label"], p["state"], p["command"]) for p in m["phones"]] == [(d["label"], d["state"], d["revoke_command"]["command"]) for d in shown]


# --- the mount, inside the shell -------------------------------------------------------------------------------------------------------------------


def prelude(start: str, *, matches: bool = False, failing: dict | None = None, hanging: tuple = (), parts: dict | None = None) -> str:
    """The fake window, document and client, as the shell's own test builds them, with the control room's reads too. `failing` maps a read's name to
    [status, word, message, next]; a read named in `hanging` never answers. `parts` gives the client functions of the parts' reads with their answers
    (none given: the client has no such function, as a client of an older service)."""
    answers = {name: fixture(name) for name in ("projects", "versions", "pending", "status", "agents", "costs", "skills", "connections")}
    answers.update(parts or {})
    return r"""
import "@FAKE@";
import { createApp } from "@JS@/app/main.js";
const ANSWERS = """ + json.dumps(answers) + r""";
const FAILING = """ + json.dumps(failing or {}) + r""";
const HANGING = """ + json.dumps(list(hanging)) + r""";
const WRITES = """ + json.dumps(sorted(WRITES)) + r""";
const START = """ + json.dumps(start) + r""";
class ApiError extends Error { constructor(status, word, message, next = null) { super(message); this.name = "ApiError"; this.status = status; this.word = word; this.next = next; } }
const calls = [];
const api = { onAuthFailure() {}, onWrite() {}, tokenFile: async () => ({ token_file: null, commands: {} }), pollJob: async (id) => ({ job: id, state: "done" }) };
for (const name of Object.keys(ANSWERS)) {
  api[name] = async (...args) => {
    calls.push([name, ...args]);
    if (HANGING.includes(name)) return new Promise(() => {});
    const f = FAILING[name];
    if (f) throw new ApiError(...f);
    return structuredClone(ANSWERS[name]);
  };
}
// the writes of the real client, so that a call of any of them is seen
for (const name of WRITES) {
  api[name] = async (...args) => { calls.push([name, ...args]); return {}; };
}
// any other function of the client is a route an older service lacks: it answers the service's 404 (the chrome's reads of the gaps too)
const client = new Proxy(api, { get(target, name) {
  if (name in target || typeof name !== "string") return target[name];
  return async (...args) => { calls.push([name, ...args]); throw new ApiError(404, "not_found", "no such route, project or file"); };
} });
const listeners = {};
const fire = (type, event) => (listeners[type] || []).slice().forEach((fn) => fn(event || {}));
const media = { matches: """ + json.dumps(matches) + r""", fns: [], addEventListener(type, fn) { this.fns.push(fn); }, removeEventListener() {} };
const entries = [START];
let index = 0;
const later = (fn) => Promise.resolve().then(fn);
const win = {
  location: {
    get hash() { return entries[index]; },
    set hash(v) { entries.splice(index + 1); entries.push(v); index += 1; later(() => fire("hashchange")); },
    host: "127.0.0.1:8765",
    replace(v) { entries[index] = v; later(() => fire("hashchange")); },
  },
  history: { back() { if (index > 0) { index -= 1; later(() => { fire("popstate"); fire("hashchange"); }); } } },
  matchMedia: (query) => { media.query = query; return media; },
  addEventListener(type, fn) { (listeners[type] ||= []).push(fn); }, removeEventListener() {},
  setTimeout: () => 0, clearTimeout() {},
};
const doc = { hidden: false, activeElement: null, addEventListener() {}, removeEventListener() {} };
const token = { getToken: () => "t".repeat(40), clearToken() {} };
const root = document.createElement("div");
const app = createApp({ root, window: win, document: doc, api: client, token });
const settle = async () => { for (let i = 0; i < 16; i++) await new Promise((r) => setTimeout(r, 0)); };
const all = (node, sel) => Array.from(node.querySelectorAll(sel));
const one = (sel) => root.querySelector(sel);
const room = () => all(root, ".wb-blk-pl").find((p) => p.querySelector('[role="tabpanel"]')) || null;
const panel = () => { const r = room(); return r ? r.querySelector('[role="tabpanel"]') : null; };
const sectionText = (title) => { const p = panel(); const s = p ? p.children.find((c) => c.attrs && c.attrs["aria-label"] === title) : null; return s ? s.textContent : null; };
const sectionsOf = () => { const p = panel(); return p ? p.children.filter((c) => c.tagName === "SECTION").map((c) => c.attrs["aria-label"]) : []; };
const tab = (key) => all(root, '[role="tab"]').find((t) => t.attrs["data-tab"] === key);
const called = () => [...new Set(calls.map((c) => c[0]))].sort();
"""


@needs_node
def test_the_room_opens_on_the_skills_tab_in_the_buildings_frame_with_the_skills_read(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}/control") + r"""
app.start();
await settle();
const s = app.state();
console.log(JSON.stringify({ base: s.base, overlay: s.overlay, hash: win.location.hash, name: room() ? room().attrs["aria-label"] || "" : null,
  title: room() ? room().textContent.includes("Control room") : false, skills: all(root, ".wb-blk-trow-skill").length,
  imported: sectionText("Imported"), interpreter: sectionText("Interpreter"), sections: sectionsOf(),
  read: calls.filter((c) => c[0] === "skills").map((c) => c.slice(1)), called: called(),
  open: one(".wb-scr-03-screen") ? one(".wb-scr-03-screen").cls().includes("wb-scr-18-room") : null }));
""")
    assert out["base"] == "world" and out["overlay"] == "control" and out["hash"] == f"#/p/{PID}/control", "the room stands over the building"
    assert out["title"] and out["skills"] == len(SKILLS["skills"]), "a row per skill of the read"
    assert out["sections"] == ["Skills", "Imported", "Interpreter"]
    for part in ("imported", "interpreter"):
        assert UNAVAILABLE in out[part] and "No imported skill yet." not in out[part], "the part whose read is missing holds the sentence alone"
    assert out["read"] and all(args == [PID] for args in out["read"]), "the skills of the route's project"
    assert not set(out["called"]) & WRITES, "the room calls no write"


@needs_node
def test_a_filter_and_an_opened_skill_keep_the_sentences_and_the_note_names_auto(tmp_path):
    skill = next(s for s in SKILLS["skills"] if s.get("recommended"))
    out = run_node(tmp_path, prelude(f"#/p/{PID}/control/skills") + r"""
app.start();
await settle();
const band = all(root, "select").find((s) => (s.attrs.id || "").includes("-band-"));
band.value = "needs a test";
band.listeners.change.forEach((fn) => fn({}));
await settle();
const filtered = { rows: all(root, ".wb-blk-trow-skill").length, imported: sectionText("Imported") };
band.value = "All bands";
band.listeners.change.forEach((fn) => fn({}));
await settle();
const chevron = all(root, ".wb-blk-trow-skill").find((r) => r.textContent.includes(NAME)).querySelector("button");
chevron.click();
await settle();
console.log(JSON.stringify({ filtered, note: sectionText("Skills"), models: all(root, ".wb-blk-trow-model").length, interpreter: sectionText("Interpreter") }));
""".replace("NAME", json.dumps(skill["name"])))
    assert out["filtered"]["rows"] == sum(1 for s in SKILLS["skills"] if best_band(s) == "needs a test"), "the Band filter keeps the skills of that best band"
    assert UNAVAILABLE in out["filtered"]["imported"], "a redraw of the screen keeps the sentence"
    assert f"For {skill['name']}, auto would choose {skill['recommended']}; recommended: {SKILLS['recommended_model']}." in out["note"]
    assert out["models"] == len(skill["proof"]) and UNAVAILABLE in out["interpreter"]


@needs_node
def test_the_tabs_replace_the_route_and_each_draws_its_reads(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}") + r"""
app.start();
await settle();
win.location.hash = "#/p/PID/control";
await settle();
const depth = entries.length;
tab("costs").click();
await settle();
const costs = { hash: win.location.hash, depth: entries.length, overlay: app.state().overlay, sections: sectionsOf(), live: sectionText("Live figures"),
  runs: sectionText("Runs"), summary: panel().children.find((c) => c.attrs["aria-label"] === "Summary").querySelectorAll("tbody tr").length,
  caps: panel().children.find((c) => c.attrs["aria-label"] === "Caps").textContent, rooms: all(root, ".wb-blk-pl").filter((p) => p.querySelector('[role="tabpanel"]')).length };
tab("connections").click();
await settle();
const conn = { hash: win.location.hash, depth: entries.length, sections: sectionsOf(), widening: sectionText("Widening review"), groups: sectionText("Groups"),
  holders: sectionText("Holders of agent-chains"), lane: sectionText("Quick conversation"), phones: sectionText("Phones"),
  classes: panel().children.find((c) => c.attrs["aria-label"] === "Requirement classes").querySelectorAll("tbody tr").length,
  secrets: panel().children.find((c) => c.attrs["aria-label"] === "Secrets").querySelectorAll("tbody tr").length, text: panel().textContent };
tab("skills").click();
await settle();
console.log(JSON.stringify({ depth, costs, conn, back: { hash: win.location.hash, skills: all(root, ".wb-blk-trow-skill").length },
  costsRead: calls.filter((c) => c[0] === "costs").length, statusRead: calls.filter((c) => c[0] === "status").length, called: called() }));
""".replace("PID", PID))
    c = out["costs"]
    assert c["hash"] == f"#/p/{PID}/control/costs" and c["depth"] == out["depth"] and c["overlay"] == "control", "a tab replaces the route: Back leaves the room"
    assert c["sections"] == ["Live figures", "Runs", "Summary", "Runs per day", "Totals", "Caps"]
    assert UNAVAILABLE in c["live"] and UNAVAILABLE in c["runs"], "no live figure and no per-run row without their reads"
    assert c["summary"] == sum(len(groups(COSTS["rows"], k)) for k in (lambda r: r["day"], lambda r: r["agent"] or "", lambda r: r["model"], lambda r: r["adapter"]))
    assert all(f"{'Reception' if cap['agent'] == 'planning' else cap['agent']} runs" in c["caps"] for cap in COSTS["caps"])
    assert c["rooms"] == 1, "one room stands in the drawer"
    assert out["costsRead"] == out["statusRead"], "the costs read is the chrome's: read no more often than the chrome's other reads of the project"
    k = out["conn"]
    assert k["hash"] == f"#/p/{PID}/control/connections" and k["depth"] == out["depth"]
    assert k["sections"] == ["Widening review", "Groups", "Requirement classes", "Secrets", "System", "Holders of agent-chains", "Quick conversation", "Phones"]
    for part in ("widening", "groups", "holders", "lane", "phones"):
        assert UNAVAILABLE in k[part], part
    assert "No phone is paired." not in k["text"] and "Pair a phone" not in k["text"], "no phone state is made up without the devices read"
    assert k["classes"] == len(CONNECTIONS["classes"]) and k["secrets"] == len(CONNECTIONS["secrets"])
    assert out["back"] == {"hash": f"#/p/{PID}/control/skills", "skills": len(SKILLS["skills"])}
    assert not set(out["called"]) & WRITES, "the room calls no write"


@needs_node
def test_close_goes_back_to_the_building(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}") + r"""
app.start();
await settle();
win.location.hash = "#/p/PID/control/connections";
await settle();
room().querySelector('[aria-label="Close"]').click();
await settle();
console.log(JSON.stringify({ hash: win.location.hash, overlay: app.state().overlay, room: Boolean(room()), base: app.state().base }));
""".replace("PID", PID))
    assert out["hash"] == f"#/p/{PID}" and out["overlay"] is None and not out["room"] and out["base"] == "world", "Close goes back to the building"


@needs_node
def test_the_mount_holds_the_open_tabs_reads_only_and_leaves_without_moving_the_route(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import { mount } from "@JS@/app/mount/control.js";
import { createScreen } from "@JS@/screens/building_view.js";
import { h } from "@JS@/dom.js";
const ANSWERS = """ + json.dumps({"skills": SKILLS, "costs": COSTS, "agents": AGENTS, "connections": CONNECTIONS}) + r""";
const held = new Map();
const log = [];
const reads = { use(key, fn, ...args) {
  held.set(key.read, (held.get(key.read) || 0) + 1);
  log.push(["use", key.read, key.project, ...args]);
  return { state: () => ({ value: ANSWERS[key.read], error: null, loaded: true }), reload: async () => true,
    release() { held.set(key.read, held.get(key.read) - 1); log.push(["release", key.read]); } };
} };
const api = { skills() {}, costs() {}, agents() {}, connections() {} };
const building = createScreen({ layout: "desk", backdrop: () => h("div"), handlers: {} });
const moves = [];
const ctxOf = (tab) => ({ route: { name: "control", project: PID, tab }, layout: "desk", reads, api, frame: building.frame, chrome: { rail: { agents: [] } },
  agentLook: undefined, go: (x) => moves.push(["go", x]), replace: (x) => moves.push(["replace", x]), close: () => moves.push(["close"]), reload() {}, can: () => false });
const m = mount(ctxOf("skills"));
m.update(ctxOf("skills"));
const first = Object.fromEntries(held);
m.update(ctxOf("costs"));
const second = Object.fromEntries(held);
const overlay = building.frame.el.textContent.includes("Control room");
m.dispose();
console.log(JSON.stringify({ first, second, after: Object.fromEntries(held), moves, overlay, left: building.frame.el.textContent.includes("Control room"),
  uses: log.filter((l) => l[0] === "use") }));
""".replace("PID", json.dumps(PID)))
    assert {k: v for k, v in out["first"].items() if v} == {"skills": 1}, "the Skills tab holds the skills read alone"
    assert {k: v for k, v in out["second"].items() if v} == {"costs": 1, "agents": 1}, "the Costs tab holds the costs and agents reads, and lets skills go"
    assert all(u[2] == PID and u[3] == PID for u in out["uses"]), "each read is the route's project's, called with its id, as the chrome calls it"
    assert out["overlay"] and not out["left"], "the room stands in the frame's drawer while it is mounted, and leaves with the mount"
    assert not any(v for v in out["after"].values()), "every read is let go"
    assert out["moves"] == [], "a tab drawn by its route and the mount leaving move no route: only the person's Close does"


@needs_node
def test_a_failed_read_draws_the_failure_with_try_again_and_never_older_data(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}/control/skills", failing={"skills": [500, "internal", "The proof cannot be read.", None]}) + r"""
app.start();
await settle();
const text = panel().textContent;
const before = calls.filter((c) => c[0] === "skills").length;
all(panel(), "button").find((b) => b.textContent === "Try again").click();
await settle();
console.log(JSON.stringify({ text, rows: all(root, ".wb-blk-trow-skill").length, again: calls.filter((c) => c[0] === "skills").length - before }));
""")
    assert "The proof cannot be read." in out["text"] and "Try again" in out["text"] and out["rows"] == 0, "the service's sentence and Try again, no table"
    assert out["again"] == 1, "Try again reads the tab's read once more"


@needs_node
def test_before_the_first_answer_the_tab_draws_its_loading_line(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}/control/connections", hanging=("connections",)) + r"""
app.start();
await settle();
console.log(JSON.stringify({ text: panel().textContent, busy: Boolean(panel().querySelector(".wb-blk-loading")) }));
""")
    assert out["text"] == "Loading the connections..." and out["busy"], "the loading line alone, no empty table and no state made up"


@needs_node
def test_on_a_phone_the_room_stands_in_the_sheet(tmp_path):
    out = run_node(tmp_path, prelude(f"#/p/{PID}/control/costs", matches=True) + r"""
app.start();
await settle();
console.log(JSON.stringify({ base: app.state().base, overlay: app.state().overlay, live: sectionText("Live figures"), sections: sectionsOf() }))
""")
    assert out["base"] == "phone" and out["overlay"] == "control"
    assert UNAVAILABLE in out["live"] and "Caps" in out["sections"]


def part_answers() -> dict:
    """The parts' reads as the mock world answers them, for the room's project: the first world project with an imported skill, and a live read with
    running agents from whichever project has one."""
    answers = gap_answers()
    pid = next(p for p, a in answers["projects"].items() if a["importedSkills"]["skills"])
    out = {fn: answers["projects"][pid][fn] for fn in PART_FNS if fn != "devices"}
    out["live"] = next(a["live"] for a in answers["projects"].values() if a["live"].get("agents"))
    out["devices"] = answers["devices"]
    return out


@needs_node
def test_each_tab_draws_its_parts_reads_reading_each_once(tmp_path):
    parts = part_answers()
    out = run_node(tmp_path, prelude(f"#/p/{PID}/control", parts=parts) + r"""
app.start();
await settle();
const skills = { imported: sectionText("Imported"), interpreter: sectionText("Interpreter"), sections: sectionsOf() };
tab("costs").click();
await settle();
const costs = { live: sectionText("Live figures"), runs: sectionText("Runs"), rows: panel().children.find((c) => c.attrs["aria-label"] === "Runs").querySelectorAll("tbody tr").length };
tab("connections").click();
await settle();
const laneEl = panel().children.find((c) => c.attrs && c.attrs.class === "wb-scr-20-lane") || null;   // the screen's own block, beside the sections
const conn = { sections: sectionsOf(), groups: sectionText("Groups"), holders: sectionText("Holders of agent-chains"), lane: laneEl ? laneEl.textContent : null,
  phones: sectionText("Phones"), laneBeforePhones: panel().textContent.indexOf(laneEl ? laneEl.textContent : "-") < panel().textContent.lastIndexOf("Phones") };
const counts = {};
for (const c of calls) counts[c[0]] = (counts[c[0]] || 0) + 1;
console.log(JSON.stringify({ skills, costs, conn, counts, devicesArgs: calls.filter((c) => c[0] === "devices").map((c) => c.slice(1)),
  configArgs: calls.filter((c) => c[0] === "configRead").map((c) => c.slice(1)), called: called() }));
""")
    s, c, k = out["skills"], out["costs"], out["conn"]
    for text in (s["imported"], s["interpreter"], c["live"], c["runs"], k["groups"], k["holders"], k["lane"], k["phones"]):
        assert text and UNAVAILABLE not in text and "Loading..." not in text, ("each part draws its read's data", s, c, k)
    assert all(x["name"] in s["imported"] for x in parts["importedSkills"]["skills"])
    assert parts["interpreterStatus"]["daily"]["model"] in s["interpreter"] and parts["interpreterStatus"]["status_line"] in s["interpreter"]
    assert all(a["agent"] in c["live"] for a in parts["live"]["agents"]) and c["rows"] == len(parts["runs"]["rows"])
    assert all(g in k["groups"] for g in parts["configRead"]["groups"]) and parts["configRead"]["lane"]["route"] in k["lane"]
    assert all(d["label"] in k["phones"] for d in parts["devices"]["devices"] if d["state"] != "revoked")
    assert k["laneBeforePhones"], "the quick conversation stands before the phones (the screen's own block)"
    assert all(out["counts"][fn] == 1 for fn in PART_FNS), out["counts"]
    assert out["devicesArgs"] == [[]] and out["configArgs"] == [[PID]], "the phones are the service's, the configuration the project's"
    assert not set(out["called"]) & WRITES, "the room calls no write"


@needs_node
def test_a_part_whose_route_the_service_lacks_draws_the_sentence_and_a_failed_one_its_failure_with_try_again(tmp_path):
    parts = part_answers()
    out = run_node(tmp_path, prelude(f"#/p/{PID}/control/skills", parts=parts, failing={
        "importedSkills": [404, "not_found", "no such route, project or file", None], "interpreterStatus": [500, "internal", "The interpreter cannot be read.", None]}) + r"""
app.start();
await settle();
const imported = sectionText("Imported");
const interpreter = sectionText("Interpreter");
const before = calls.filter((c) => c[0] === "interpreterStatus").length;
const skillsBefore = calls.filter((c) => c[0] === "skills").length;
panel().children.find((c) => c.attrs["aria-label"] === "Interpreter").querySelectorAll("button").find((b) => b.textContent === "Try again").click();
await settle();
console.log(JSON.stringify({ imported, interpreter, again: calls.filter((c) => c[0] === "interpreterStatus").length - before,
  skillsAgain: calls.filter((c) => c[0] === "skills").length - skillsBefore, rows: all(root, ".wb-blk-trow-skill").length }));
""")
    assert UNAVAILABLE in out["imported"], "a real 404 of a route the service lacks keeps the not-available sentence"
    assert "The interpreter cannot be read." in out["interpreter"] and "Try again" in out["interpreter"] and UNAVAILABLE not in out["interpreter"]
    assert out["again"] == 1 and out["skillsAgain"] == 0, "Try again reads the failed read again, and only it"
    assert out["rows"] == len(SKILLS["skills"]), "a part's failure leaves the rest of the tab drawn"
