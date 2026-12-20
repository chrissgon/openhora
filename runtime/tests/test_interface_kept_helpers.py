"""Tests of the pure helpers of interface/js/ that the new page keeps (the plan's D-8), each kept with its module: the page's channel
policy (`permissions.js`), the plan card's rows (`cards/plan-rows.js`), what a task waits for (`waits.js`), the display words
(`format.js`), the Control room's pure model (`control-model.js`, which `models.js` imports), the drawing helper of `dom.js` and the
list of icons (`frame/icons.js`). No browser, no model and no service: the modules run under Node, and the static cases read their text.

The cases are copied from test files that are deleted with the old page (package X-1), by package K-2 of the new interface; each section
names the file it came from. A case that also drove a module of the old page keeps only its part over the kept module, and says so.
The look of an agent (`office/look.js`) needs no case here: `test_interface_office_art.py`, which is kept, tests `lookFor` and `hueOf`,
and what `test_interface_office.py` asked of a look (one accent colour as its top, four looks for four agents) is in that file's look case.

X-1 moved the Control room's model to `js/control-model.js` (D-8): `CONTROL_MODEL` below is its one path.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_kept_helpers.py
"""
from __future__ import annotations

import posixpath
import re

from interface_kit import INTERFACE, JS, needs_node, run_floor_node, run_plates_node as run_node

CONTROL_MODEL = "control-model.js"      # under interface/js (moved from views/ by X-1, D-8)


def run_model(tmp_path, body: str) -> dict:
    """Run `body` with Node, `@CM@` standing for the URI of the Control room's model."""
    return run_node(tmp_path, body.replace("@CM@", "@JS@/" + CONTROL_MODEL))


# =====================================================================================================================================
# permissions.js (from test_interface_msg3c.py)
# =====================================================================================================================================
# Kept: the module's own rules and the tie between its two lists and the writes of api.js. Dropped: the cases over the old page's controls
# (floor/*.js, cards/plan*.js, views/lobby*.js, cards/save-flow.js), their markup and their `node --check`, all deleted with the old page;
# the README case, whose section X-2 rewrites. Who may call a write of api.js is the writer guard of test_interface_files.py (B-1, X-1).

def text(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def keys_of(block_name: str) -> set[str]:
    source = text("permissions.js")
    body = re.search(r"export const " + block_name + r" = Object\.freeze\(\{(.*?)\n\}\);", source, re.S)
    assert body, block_name
    return set(re.findall(r"^\s+([A-Za-z]+):", body.group(1), re.M))


# --- static --------------------------------------------------------------------------------------------------------------------------

def test_permissions_module_exists_has_no_network_and_covers_absent_null_list_and_pairs():
    source = text("permissions.js")
    assert not re.search(r"\bfetch\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon|import .* from \"\./(api|transport|data)\.js\"", source)
    assert not re.search(r"innerHTML|document\.|window\.", source), "the module only reads a list"
    for name in ("can", "withheld", "OPS", "EXEMPT", "lineText", "fingerprint", "reader"):
        assert re.search(rf"export (function|const) {name}\b", source), name
    for rule in ("permissions", "Array.isArray(found.allowed)", "`${op}:${kind}`", "startsWith(`${op}:`)"):
        assert rule in source, rule


def test_every_write_function_of_api_is_gated_or_exempt_with_a_reason():
    api = text("api.js")
    posts = set()
    for chunk in api.split("\nexport function ")[1:]:
        body = chunk.split("\n}\n", 1)[0]
        if 'send("POST"' in body:
            posts.add(re.match(r"\w+", chunk).group(0))
    # the transport helpers that are not operations carry no route of their own
    assert posts == {"answer", "release", "approve", "reject", "request", "route", "cancel", "retry", "goAhead", "handOver", "verdict", "stopTask", "setMode", "setModel", "giveConsent", "say", "sync", "dispatch", "stageFile", "flowSave", "routineCreate", "routineChange", "routineApprove", "routinePause", "routineResume", "routineCancel", "instructionsSet", "instructionsAdd", "attachmentAdd", "attachmentDiscard", "mediaIn", "videoNew", "videoRun", "videoStoryboard", "videoLookStills", "captionsEdit", "videoMediaFind", "videoMediaFetchPicks", "videoMediaApprove", "videoMediaWebsearch", "videoMediaApproveAsset", "videoMediaScanExplain", "videoDirect", "audioRemove", "audioFind", "audioFetch", "audioKeep", "audioRole", "audioStarter", "videoAudioApprove", "videoDraftApprove", "profileSet", "profileAccept", "profileReject", "sourceAdd", "sourceImport", "sourceRefresh", "sourceDescribe", "remind", "reminderForget", "reminderRestore",
                     # the writes of the routes the service does not have yet (marked in api.js; test_interface_mocks.py)
                     "feedSearch", "reopen", "layoutSet", "sourceRemove", "sourceRestore", "sourceAddAndImport", "memoryEdit", "memoryErase", "memoryEraseAll",
                     "threadErase", "teamErase", "pairCode", "pairing"}
    ops, exempt = keys_of("OPS"), keys_of("EXEMPT")
    # a write that does not spell send("POST") the usual way (a method key, a verb in a variable) is found too
    wrote = {re.match(r"\w+", chunk).group(0) for chunk in api.split("\nexport function ")[1:]
             if re.search(r"\bPOST\b|\bPUT\b|\bDELETE\b|\bPATCH\b|\bmethod:", chunk.split("\n}\n", 1)[0])}
    assert wrote <= ops | exempt | {"transport"}, f"api.js functions that write and are in neither list: {sorted(wrote - ops - exempt)}"
    assert not ops & exempt, "a function is gated or exempt, not both"
    assert ops | exempt == posts, f"api.js writes {sorted(posts)}; permissions.js names {sorted(ops | exempt)}"
    reasons = re.findall(r"^\s+(?:cancel|setMode|sync|dispatch): \"(.+)\",$", text("permissions.js"), re.M)
    assert len(reasons) == 4 and all(len(r) > 10 for r in reasons)
    for name in ("cancel", "setMode"):
        assert "brake" in re.search(rf"{name}: \"(.*)\"", text("permissions.js")).group(1)



RULES = r"""
import { can, withheld, lineText, fingerprint, reader, OPS, EXEMPT } from "@JS@/permissions.js";
const list = (allowed) => ({ id: "p", permissions: { channel: "page", allowed } });
const out = {};
out.absent = [can({ id: "p" }, "release"), can({ id: "p" }, "approve", "plan"), can(null, "say"), can(undefined, "say")];
out.nullOnes = [can({ id: "p", permissions: null }, "release"), can({ id: "p", permissions: null }, "approve", "effect")];
out.notUnderstood = [can({ id: "p", permissions: {} }, "release"), can({ id: "p", permissions: { allowed: "all" } }, "release"), can({ id: "p", permissions: "x" }, "release")];
const read = list(["status", "approve:plan", "cancel", "set-mode:down", "answer"]);
out.plain = [can(read, "answer"), can(read, "release"), can(read, "say"), can(read, "cancel")];
out.pairs = [can(read, "approve", "plan"), can(read, "approve", "acceptance"), can(read, "approve", "effect"), can(read, "approve", "go-ahead"), can(read, "set-mode", "down"), can(read, "set-mode", "up")];
out.approveWithoutKind = [can(read, "approve"), can(list(["answer"]), "approve")];
out.emptyList = [can(list([]), "answer"), can(list([]), "approve", "plan")];
out.withheld = withheld(read, ["answer", "release", ["approve", "go-ahead"], "approve:acceptance", "approve:effect", "release", "say"]);
out.withheldAllowed = withheld(null, ["release", "say"]);
out.line = lineText(["route", "approve", "say", "reject", "approve", "request"]);
const mine = (op) => op === "say";
out.fingerprint = [fingerprint(() => true), fingerprint(() => false), fingerprint(mine)];
out.reader = [reader({}) ("x"), reader({ can: () => false })("x"), reader(null)("x")];
out.keys = [Object.keys(OPS).sort(), Object.keys(EXEMPT).sort(), Object.isFrozen(OPS), Object.isFrozen(EXEMPT), OPS.goAhead, OPS.handOver];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_rules_for_absent_null_a_list_and_pairs(tmp_path):
    got = run_floor_node(tmp_path, RULES)
    assert got["absent"] == [True, True, True, True], "no key (an older service): everything shows as before"
    assert got["nullOnes"] == [True, True], "null (not accepted): the page is under the 412 band, every write answers with the command"
    assert got["notUnderstood"] == [True, True, True], "a shape the page does not know hides nothing"
    assert got["plain"] == [True, False, False, True]
    assert got["pairs"] == [True, False, False, False, True, False]
    assert got["approveWithoutKind"] == [True, False]
    assert got["emptyList"] == [False, False]
    assert got["withheld"] == ["release", "go-ahead", "approve", "say"], "the words are operation names, each once, in the order asked"
    assert got["withheldAllowed"] == []
    assert got["line"] == "Turned off for the page: approve, reject, say, request, route. Use the terminal."
    assert got["fingerprint"][0] != got["fingerprint"][1] != got["fingerprint"][2] and got["fingerprint"][0] != got["fingerprint"][2]
    assert got["reader"] == [True, False, True]
    assert got["keys"][0] == sorted(["answer", "release", "approve", "reject", "request", "route", "retry", "goAhead", "handOver", "stageFile", "flowSave", "routineCreate", "routineChange", "routineApprove", "routineResume", "instructionsSet", "instructionsAdd", "attachmentAdd", "attachmentDiscard", "mediaIn", "videoNew", "videoRun", "videoStoryboard", "videoLookStills", "captionsEdit", "videoMediaFind", "videoMediaFetchPicks", "videoMediaApprove", "videoMediaWebsearch", "videoMediaApproveAsset", "videoMediaScanExplain", "videoDirect", "audioRemove", "audioFind", "audioFetch", "audioKeep", "audioRole", "audioStarter", "videoAudioApprove", "videoDraftApprove", "verdict", "say", "giveConsent", "profileSet", "profileAccept", "profileReject", "sourceAdd", "sourceImport", "sourceRefresh", "sourceDescribe", "remind", "reminderForget", "reminderRestore",
                                     "reopen", "layoutSet", "sourceRemove", "sourceRestore", "sourceAddAndImport", "memoryEdit", "memoryErase", "memoryEraseAll",
                                     "threadErase", "teamErase", "pairCode"])
    assert got["keys"][1] == sorted(["cancel", "stopTask", "setMode", "setModel", "sync", "dispatch", "routinePause", "routineCancel", "feedSearch", "pairing"])
    assert got["keys"][2:] == [True, True, "go-ahead", "hand-over"]


# =====================================================================================================================================
# cards/plan-rows.js (from test_interface_lobby.py, test_interface_language.py, test_interface_parallel.py, test_interface_sources.py)
# =====================================================================================================================================

# test_interface_lobby.py, test_the_plan_card_builds_its_table_limits_hash_and_text_from_the_payload_alone: its body also built the old
# Lobby's model (views/lobby-model.js), which is deleted; the plan card's rows are the whole of this case.
PLAN_ROWS = r"""
import * as rows from "@JS@/cards/plan-rows.js";

const out = {};
const hash = "0123456789abcdef".repeat(4);
const plan = { id: 22, kind: "plan", title: "Plan: x (3 tasks)", body: "stored text", payload: { plan_sha256: hash, limits: { max_running: 3, timeout_seconds: 1800, retries: 2 }, estimate: { runs_at_least: 3 },
  tasks: [{ key: "a", title: "Build the page", skill: "eng-implement", depends_on: [], milestone: false, web: false, agent: "engineering" }, { key: "b", title: "Review", skill: "eng-review", depends_on: ["a"], milestone: true, web: true },
    { key: "c", title: "Publish", skill: "mkt-publish", depends_on: ["a", "b", "zz"], milestone: true, mandatory_milestone: true, web: false }] } };
out.planRows = rows.taskRows(plan);
out.limits = [rows.limitsLine(plan), rows.limitsLine({ payload: { limits: { timeout_seconds: 60, retries: 1 }, estimate: { runs_at_least: 1 } } }), rows.limitsLine({ payload: {} }), rows.limitsLine({})];
out.hash = [rows.planHash(plan), rows.planHash({ payload: { plan_sha256: "abc" } }), rows.planHash({}), rows.planText(plan)];
out.columns = rows.COLUMNS;
out.stacked = rows.stackedRow(rows.taskRows(plan)[0]);
out.failures = [rows.failureText({ status: 409, word: "busy", message: "x" }), rows.failureText({ status: 404, word: "not_found", message: "no" }), rows.failureText({ status: 409, word: "refused", message: "hash mismatch" }), rows.failureText(null)];

// test_interface_language.py: the plan card's language line (the rest of that case is the old Lobby's form and language.js)
const task = (over = {}) => ({ key: "a", title: "A", skill: "demo-a", depends_on: [], ...over });
const item = (tasks, project = "pt-BR") => ({ payload: { tasks, ...(project ? { project_language: project } : {}) } });
out.line = [rows.languageLine(item([task(), task({ key: "b" })])), rows.languageLine(item([task({ language: "en" }), task({ key: "b", language: "en" })])),
  rows.languageLine(item([task({ language: "en" }), task({ key: "b" }), task({ key: "c", step: "ingest" })])), rows.languageLine(item([task(), task({ key: "b", language: "es" }), task({ key: "c" })])),
  rows.languageLine(item([task()], null)), rows.languageLine({}), rows.languageLine(item([{ key: "s", step: "ingest" }]))];

// test_interface_parallel.py: the limits line says how many tasks run at a time (the rest of that case is the old Floor's card, floor/cards.js)
const limited = (limits, estimate = { runs_at_least: 4 }) => ({ payload: { limits, estimate } });
out.maxRunning = [rows.limitsLine(limited({ max_running: 3, timeout_seconds: 1800, retries: 2 })), rows.limitsLine(limited({ max_running: 1, timeout_seconds: 1800, retries: 1 })), rows.limitsLine(limited({ timeout_seconds: 1800, retries: 2 })),
  rows.limitsLine(limited({ one_task_at_a_time: true, timeout_seconds: 1800, retries: 2 }))];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_plan_card_builds_its_table_limits_hash_and_text_from_the_payload_alone(tmp_path):
    got = run_node(tmp_path, PLAN_ROWS)
    assert got["columns"] == ["#", "Task", "Skill", "Agent", "After", "Milestone", "Web"]
    assert got["planRows"] == [
        {"n": "1", "task": "Build the page", "skill": "eng-implement", "agent": "engineering", "after": "-", "milestone": "no", "web": "no"},
        {"n": "2", "task": "Review", "skill": "eng-review", "agent": "-", "after": "1", "milestone": "yes", "web": "yes"},
        {"n": "3", "task": "Publish", "skill": "mkt-publish", "agent": "-", "after": "1, 2", "milestone": "yes (mandatory)", "web": "no"}]
    assert got["limits"] == ["Up to 3 tasks at a time; each run at most 1800 s, retried at most 2 times. At least 3 runs.", "each run at most 60 s, retried at most 1 time. At least 1 run.", "", ""]
    assert got["hash"] == ["0123456789abcdef" * 4, "", "", "stored text"], "a hash that is not 64 hex characters is not shown as one"
    assert got["stacked"] == {"head": "1  Build the page", "skill": "eng-implement", "agent": "engineering", "tail": "After - · Milestone no · Web no"}
    assert got["failures"] == ["A model run is already going for this project. Nothing was started; try again when it ends.", "That item is not there any more.", "hash mismatch", "The request failed."]


@needs_node
def test_the_plan_cards_language_line_names_the_projects_language_and_each_requested_one(tmp_path):
    got = run_node(tmp_path, PLAN_ROWS)
    assert got["line"] == ["Language: pt-BR", "Language: en (requested)", "Language: en (requested) for task 1; pt-BR for task 2",
                           "Language: pt-BR for tasks 1, 3; es (requested) for task 2", "", "", "Language: pt-BR"]


@needs_node
def test_the_limits_line_says_how_many_tasks_run_at_a_time_from_max_running(tmp_path):
    got = run_node(tmp_path, PLAN_ROWS)["maxRunning"]
    assert got[0] == "Up to 3 tasks at a time; each run at most 1800 s, retried at most 2 times. At least 4 runs."
    assert got[1].startswith("Up to 1 task at a time; ") and got[2] == "each run at most 1800 s, retried at most 2 times. At least 4 runs."
    assert got[3] == got[2], "the old key says nothing any more"


# test_interface_sources.py: the rows of a plan whose tasks receive sources (the file's other case is the old plan card, cards/plan.js)
SOURCE_ROWS = r"""
import * as rows from "@JS@/cards/plan-rows.js";

const hash = "0123456789abcdef".repeat(4);
const plan = { id: 22, kind: "plan", title: "Plan", body: "text", payload: { plan_sha256: hash, limits: {}, estimate: {},
  tasks: [{ key: "a", title: "Research", skill: "core-research", depends_on: [], milestone: false, web: true, sources: ["survey", "notes"] },
    { key: "b", title: "Analysis", skill: "biz-market-analysis", depends_on: ["a"], milestone: false, web: false, sources: ["survey"] },
    { key: "c", title: "Review", skill: "eng-review", depends_on: [], milestone: false, web: true },
    { key: "d", title: "Odd", skill: "x", depends_on: [], web: true, sources: "survey" },
    { key: "e", title: "Odder", skill: "x", depends_on: [], web: true, sources: [1, null, "", "ok"] }] } };
const table = rows.taskRows(plan);
const out = {};
out.rows = table.map((r) => [r.n, r.web, r.sources === undefined ? null : r.sources]);
out.keys = table.map((r) => Object.keys(r));
out.flags = table.map((r) => rows.webWithSources(r));
out.tails = table.map((r) => rows.stackedRow(r).tail);
out.sourcesOf = [rows.sourcesOf({}), rows.sourcesOf({ sources: null }), rows.sourcesOf({ sources: ["a", "b"] })];
out.note = rows.WEB_SOURCES_NOTE;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_task_that_receives_sources_lists_their_ids_and_a_task_with_none_has_the_row_it_always_had(tmp_path):
    got = run_node(tmp_path, SOURCE_ROWS)
    assert got["rows"] == [["1", "yes", ["survey", "notes"]], ["2", "no", ["survey"]], ["3", "yes", None], ["4", "yes", None], ["5", "yes", ["ok"]]]
    assert got["keys"][2] == ["n", "task", "skill", "agent", "after", "milestone", "web"], "no source: the keys are those of the row before P4"
    assert got["keys"][0][-1] == "sources"
    assert got["flags"] == [True, False, False, False, True], "a web task with sources is flagged; a task without the web, or without sources, is not"
    assert got["tails"][0] == "After - · Milestone no · Web yes · Sources survey, notes"
    assert got["tails"][2] == "After - · Milestone no · Web yes" and got["tails"][1].endswith("· Web no · Sources survey")
    assert got["sourcesOf"] == [[], [], ["a", "b"]]
    assert "open network" in got["note"] and "your choice" in got["note"]


# =====================================================================================================================================
# waits.js (from test_interface_adjustments.py)
# =====================================================================================================================================
# test_interface_adjustments.py, test_a_task_that_waits_says_for_what_on_the_chips_the_bar_and_the_rows_and_has_the_go_ahead_its_state_allows:
# its part over waits.js. The actions a state allows, the plate's chips and the tracking bar were the old page's (floor/tasks-model.js,
# floor-model.js, scene/plates.js, model.js), which are deleted with it.

WAITS = r"""
import * as w from "@JS@/waits.js";

const input = { task_id: 10, request_id: 3, reason: "docs/brand/identity.md, written by task #10" };
const input2 = { task_id: 12, request_id: 4, reason: "docs/brand/voice.md, written by task #12" };
const after = { task_id: null, request_id: 3, reason: "after request #3" };
const task = (id, state, extra = {}) => ({ id, key: `k${id}`, title: `Task ${id}`, skill: "design-system", state, note: null, agent: "design", requestId: 2, waiting_for: [], ...extra });
const out = {};
out.label = [w.waitingLabel(task(5, "planned", { waiting_for: [input] })), w.waitingLabel(task(5, "planned", { waiting_for: [input, input2, after] })), w.waitingLabel(task(5, "planned")), w.waitingLabel({})];
out.lines = w.waitLines(task(5, "planned", { waiting_for: [input, after] }));
out.kinds = [w.waitKinds(task(5, "planned", { waiting_for: [input] })), w.waitKinds(task(5, "planned", { waiting_for: [after] })), w.waitKinds(task(5, "planned", { waiting_for: [input, after] })), w.waitKinds(task(5, "planned"))];
out.junk = w.waitsOf({ waiting_for: [null, "x", { reason: "" }, { task_id: 1 }, input] }).length;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_task_that_waits_says_for_what_and_which_go_ahead_its_waits_allow(tmp_path):
    got = run_node(tmp_path, WAITS)
    assert got["label"] == ["waiting for #10", "waiting for #10, #12, request #3", "", ""]
    assert got["lines"] == ["waiting for #10: docs/brand/identity.md, written by task #10", "waiting for request #3"], "the person's own after reads once"
    assert got["kinds"] == [{"goAhead": True, "dropAfter": False}, {"goAhead": False, "dropAfter": True}, {"goAhead": True, "dropAfter": True}, {"goAhead": False, "dropAfter": False}]
    assert got["junk"] == 1, "an entry with no text reason is not a wait"


# =====================================================================================================================================
# format.js (from test_interface_caps_billing.py, test_interface_scene.py, test_interface_adj_b1.py, test_interface_r4_frame.py,
# test_interface_plates_meters.py)
# =====================================================================================================================================

WORDS = r"""
import * as format from "@JS@/format.js";

const out = {};
out.words = format.METER_WORDS;
out.tips = format.METER_TIPS;
out.frozen = [Object.isFrozen(format.METER_WORDS), Object.isFrozen(format.METER_TIPS)];
out.use = [
  format.metersInUse(undefined), format.metersInUse({}), format.metersInUse({ caps_in_use: { runs: true, spend: false } }),
  format.metersInUse({ caps_in_use: { runs: false, spend: true } }), format.metersInUse({ caps_in_use: { runs: true, spend: true } }),
  format.metersInUse({ caps_in_use: { runs: false, spend: false } }), format.metersInUse({ caps_in_use: "yes" }),
];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_meters_are_named_by_what_they_count_and_the_tooltips_say_the_billing(tmp_path):
    got = run_node(tmp_path, WORDS)
    assert got["words"] == {"runs": "Runs today", "spend": "Spend today"}
    assert got["tips"] == {
        "runs": "Counted against the cap of runs per day: runs on a subscription or free credential.",
        "spend": "Counted against the cap of dollars per day: runs on a metered credential (an API key); a run whose cost is not recorded yet counts at the per-run limit."}
    assert got["frozen"] == [True, True]


@needs_node
def test_a_meter_is_in_use_unless_the_service_says_it_is_not(tmp_path):
    both, only_runs, only_spend, neither = ({"runs": True, "spend": True}, {"runs": True, "spend": False},
                                            {"runs": False, "spend": True}, {"runs": False, "spend": False})
    got = run_node(tmp_path, WORDS)["use"]
    assert got == [both, both, only_runs, only_spend, both, neither, both], \
        "no caps_in_use (an older service) shows both; only an explicit false hides a meter"


# test_interface_scene.py, test_the_router_reads_every_hash_form_and_falls_back_to_the_city_and_the_formats_are_the_displays_words: its part over
# format.js; test_interface_adj_b1.py, test_a_line_resolved_within_the_minute_says_just_now_never_now_ago: its part over format.js;
# test_interface_r4_frame.py, test_the_tracking_bar_shows_the_project_as_a_badge_steps_without_state_words_and_how_long_the_task_ran: its part
# over format.js; test_interface_plates_meters.py, test_the_spend_meter_has_two_segments_with_both_numbers_labelled_and_the_runs_total_is_a_plain_line:
# its part over format.js. The rest of each was the old page's router, inbox, tracking bar, meters and plates, deleted with it.
AGES = r"""
import * as format from "@JS@/format.js";

const now = new Date("2026-10-08T12:00:00Z");
const out = {};
out.age = ["2026-10-08T11:59:30Z", "2026-10-08T11:48:00Z", "2026-10-08T07:00:00Z", "2026-10-06T12:00:00Z", "nonsense", null].map((s) => format.age(s, now));
out.words = [format.ageWords("2026-10-06T12:00:00Z", now), format.ageWords("2026-10-08T11:00:00Z", now), format.ageWords("2026-10-08T11:59:59Z", now)];
out.fmt = [format.dollars(3.8249), format.dollars("x"), format.share(5, 0), format.share(7, 5), format.share(1, 4), format.kindWord("your_document"), format.kindWord("mystery"), format.agentWord("planning"), format.agentWord("marketing"), format.agentWord(""), format.shownAgent("planning"), format.shownAgent("ada")];
out.ago = ["now", "12 min", "5 h", "2 d", "", undefined].map((s) => format.agoPhrase(s));
out.runningFor = [format.runningFor("2026-10-08T11:48:00Z", now), format.runningFor("2026-10-08T11:59:30Z", now), format.runningFor("2026-10-08T07:00:00Z", now), format.runningFor("2026-10-06T07:00:00Z", now), format.runningFor("", now), format.runningFor(undefined, now)];
out.spend = [format.spendNote(0.14, 1.5), format.spendNote(0.14, 0), format.spendNote(0, 0), format.spendNote(0, 1.5)];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_formats_are_the_displays_words(tmp_path):
    got = run_node(tmp_path, AGES)
    assert got["age"] == ["now", "12 min", "5 h", "2 d", "", ""]
    assert got["words"] == ["2 days", "1 hour", "just now"]
    assert got["fmt"] == ["$3.82", "$0.00", 0, 1, 0.25, "Your document", "mystery", "Reception", "Marketing", "Reception", "Reception", "ada"]


@needs_node
def test_one_helper_words_an_age_and_a_line_resolved_within_the_minute_says_just_now_never_now_ago(tmp_path):
    got = run_node(tmp_path, AGES)
    assert got["ago"] == ["just now", "12 min ago", "5 h ago", "2 d ago", "", ""], "one helper words an age"
    for path in JS.rglob("*.js"):
        assert not re.search(r"\$\{[^}]*age[^}]*\} ago", path.read_text(encoding="utf-8")), f"{path.name} builds an age phrase by hand: use format.agoPhrase"


@needs_node
def test_how_long_a_task_has_run_is_a_duration_not_a_time(tmp_path):
    got = run_node(tmp_path, AGES)
    assert got["runningFor"] == ["for 12 min", "for under a minute", "for 5 h", "for 2 d", "", ""]


@needs_node
def test_the_spend_note_names_the_reserved_part_only_when_something_is_reserved(tmp_path):
    got = run_node(tmp_path, AGES)
    assert got["spend"] == ["$0.14 recorded · up to $1.50 reserved", "$0.14 recorded", "", "$0.00 recorded · up to $1.50 reserved"], "the reserved part only when something is reserved"


# test_interface_caps_billing.py, test_the_page_names_no_tier_for_a_cap_and_the_state_words_say_runs_and_spend: its part over the kept modules
# (the other files it read, floor-model.js, frame/kpis.js, scene/plates.js and floor/agent-tab.js, are deleted with the old page).
def test_the_kept_modules_name_no_tier_for_a_cap():
    text = "\n".join((JS / name).read_text(encoding="utf-8") for name in ("format.js", CONTROL_MODEL))
    for old in ("Reference-model runs", "Floor-model spend", "reference-model runs", "floor-model spend"):
        assert old not in text, old


# =====================================================================================================================================
# The Control room's model, views/control-model.js (from test_interface_control.py, test_interface_r4_control.py,
# test_interface_caps_billing.py, test_interface_plates_meters.py, test_interface_scene_r4_server.py)
# =====================================================================================================================================
# Dropped: the cases where the model only fed a module of the old page (the three tabs and the view, views/control*.js; the server room's
# 3D builder, views/control-scene.js, scene/*.js, in test_interface_control.py, test_interface_r4_control.py, test_interface_scene_feedback.py,
# test_interface_scene_r4_server.py and test_interface_scene_round2.py), all deleted with the old page. The model's own answers to those
# cases' inputs are kept below.

MODEL_SCRIPT = r"""
import * as m from "@CM@";

const pair = (model, band, score, extra = {}) => ({ model, adapter: model === "model-a" ? "adapter-a" : "adapter-b", band, cause: null, score, mean: score, runs: 9, source: "lab",
  price: { input: 3, output: 15, cache_read: 0.3, cache_write: 3.75, source: "https://prices.example/models", accessed: "2026-10-01", age_days: 14, stale: false }, expected_cost: 0.0012, ...extra });
const skill = (name, area, first, second, extra = {}) => ({ name, version: "1.0.0", area, manifest: true, runs_here: 0, proof: [first, second], ...extra });
const skills = [
  skill("brand-voice", "brand", pair("model-a", "reliable", 0.8657), pair("model-b", "watch", 0.58, { cause: "pessimistic score under 0.70" }), { recommended: "model-a" }),
  skill("brand-identity", "brand", pair("model-a", "watch", 0.66), pair("model-b", "needs a test", null, { mean: null, runs: 0, cause: "no evidence on this model", source: null, expected_cost: null, price: null })),
  skill("mkt-publish", "marketing", pair("model-a", "reliable", 1), pair("model-b", "needs a test", null, { mean: null, runs: 0 }), { manifest: false }),
];
const out = {};
// the chips: the library's classes by band, the score to two decimals, "-" for a null score (never 0.00)
out.chips = skills.map((s) => ["model-a", "model-b"].map((t) => { const c = m.chipOf(s, t); return [c.band, c.className, c.score]; }));
out.noPair = m.chipOf({ proof: [] }, "model-a");
out.summaries = skills.map((s) => { const c = m.summaryOf(s); return [c.band, c.reliable, c.total, c.text]; });
out.noSummary = m.summaryOf({ proof: [] });
out.models = m.modelsOf(skills);
out.prices = [m.priceWords({ input: 3, output: 15 }), m.priceWords({ input: 0.02376, output: 0.72 }), m.priceWords(null), m.priceWords({})];
out.dates = [m.priceDate({ accessed: "2026-10-01", age_days: 14, stale: false }), m.priceDate({ accessed: "2026-07-01", age_days: 106, stale: true }), m.priceDate(null)];
out.costs = [m.costWords({ expected_cost: 0.0012 }), m.costWords({ expected_cost: 0.5 }), m.costWords({ expected_cost: null, price: {} }), m.costWords({ expected_cost: null, price: null })];
out.recommended = [m.recommendedLine(skills[0]), m.recommendedLine(skills[1])];
out.oddBand = m.bandClass("surprise");
out.scores = [m.scoreText(0), m.scoreText(0.126), m.scoreText(null), m.scoreText(undefined), m.scoreText("0.5"), m.scoreText(NaN)];
// the filters narrow the rows: area, band on either tier, the name case-insensitively
out.areas = m.areasOf(skills);
out.byArea = m.filterSkills(skills, { area: "brand" }).map((s) => s.name);
out.byBandReliable = m.filterSkills(skills, { band: "reliable" }).map((s) => s.name);
out.byBandWatch = m.filterSkills(skills, { band: "watch" }).map((s) => s.name);
out.byBandNeeds = m.filterSkills(skills, { band: "needs a test" }).map((s) => s.name);
out.byName = m.filterSkills(skills, { name: "  VOICE " }).map((s) => s.name);
out.byAll = m.filterSkills(skills, { area: "brand", band: "watch", name: "ident" }).map((s) => s.name);
out.none = m.filterSkills(skills, { name: "zzz" }).length;
// the open row: two sentences from the pairs; a null cause is "none"; a null mean is "-"
out.detail = m.detailLines(skills[0]);
out.detailUntested = m.detailLines(skills[1]);
out.detailOneRun = m.detailLine(pair("model-a", "watch", 0.5, { runs: 1 }));
out.detailMissing = m.detailLines({ proof: [] });
out.manifest = [m.manifestText(skills[0]), m.manifestText(skills[2]), m.manifestText({})];
// the notice: shown when either check is not ok, both lines whole
out.noticeOk = m.checksNotice({ measurement: "ok", image: "ok" });
out.noticeImage = m.checksNotice({ measurement: "ok", image: "the image on this machine is not the one the evidence of 2 skill(s) was measured in" });
out.noticeMeasure = m.checksNotice({ measurement: "the gate file changed", image: "ok" });
out.noticeNone = m.checksNotice(undefined);
// the platform chip follows `same`: true same, false differs, null no chip; the page states no consequence
const plat = (same) => m.platformCard({ platform: { machine: "arm64", evidence: "linux/arm64", here: same === false ? "linux/amd64" : "linux/arm64", same } });
out.platform = [true, false, null].map((same) => { const p = plat(same); return [p.chip, p.tone, p.differs, p.here, p.evidence]; });
out.platformUnknown = m.platformCard({ platform: { machine: null, evidence: null, here: null, same: null } });
out.platformMissing = m.platformCard({});
out.image = [{ name: "wb:1", present: true, evidence: true }, { name: "wb:1", present: true, evidence: false }, { name: "wb:1", present: true, evidence: null }, { name: null, present: false, evidence: null }]
  .map((image) => { const c = m.imageCard({ image }); return [c.name, c.chip, c.tone, c.sentence]; });
// connections rows: a provider or "no provider found", needed-by whole, a secret is a name, a status and a place
out.classes = m.classRows({ classes: [{ class: "publisher:social", provider: null, found: false, note: "none", skills: ["mkt-publish", "mkt-engage"] }, { class: "integration:vcs", provider: "github", found: true, note: null, skills: ["eng-code-review"] }] });
out.secrets = m.secretRows({ secrets: [{ name: "CODE_HOST_TOKEN", found: true, where: "secret store", value: "never", masked: "xxx", length: 40 }, { name: "FLOOR_MODEL_KEY", found: false, where: null }] });
out.secretNames = out.secrets.map((r) => m.secretName(r));
// costs words
const row = (day, agent, runs, extra = {}) => ({ day, agent, model: "m", adapter: "a", runs, tokens: 1000 * runs, recorded_usd: null, recomputed_usd: 1.5, unknown_runs: 0, price: { source: "provider price page", accessed: "2026-09-30", age_days: 14, stale: false }, ...extra });
out.recorded = [m.recordedCell(row("d", "x", 1)), m.recordedCell(row("d", "x", 1, { recorded_usd: 1.87 })), m.recordedCell(row("d", "x", 1, { recorded_usd: 0 }))];
out.recomputed = [
  m.recomputedCell(row("d", "x", 1, { recomputed_usd: 3.84 })),
  m.recomputedCell(row("d", "x", 1, { recomputed_usd: null, price: null })),
  m.recomputedCell(row("d", "x", 1, { recomputed_usd: null, unknown_runs: 1 })),
  m.recomputedCell(row("d", "x", 1, { recomputed_usd: null, unknown_runs: 3 })),
];
out.tokens = [m.tokensText(412300), m.tokensText(null), m.tokensText(0)];
out.agentLabel = [m.agentLabel(null), m.agentLabel("brand")];
out.newest = m.newestFirst([row("2026-10-06", "b", 1), row("2026-10-07", "a", 1), row("2026-10-06", "a", 1), row("2026-10-07", "b", 1)]).map((r) => `${r.day} ${r.agent}`);
out.footnote = m.footnote([row("d", "x", 1)]);
out.footnoteTwo = m.footnote([row("d", "x", 1), row("d", "y", 1, { price: { source: "other page", accessed: "2026-10-01", age_days: 13, stale: true } })]);
out.footnoteNone = m.footnote([row("d", "x", 1, { price: null })]);
out.caps = m.capsLine([{ agent: "engineering", max_runs_per_day: 12, max_usd_per_day: 4 }, { agent: "marketing", max_runs_per_day: 6, max_usd_per_day: 3.5 }], [{ name: "engineering", runs_today: 5, usd_today: 1.87 }]);
out.capsNoAgents = m.capsLine([{ agent: "engineering", max_runs_per_day: 12, max_usd_per_day: 4 }], null).text;
out.capsNone = m.capsLine([], []);
// the chart: seven days up to the newest, never before `since`, a day with no runs an empty column, the scale the largest day
const rows = [
  row("2026-10-01", "engineering", 3), row("2026-10-01", "marketing", 1), row("2026-10-02", "engineering", 5), row("2026-10-04", "engineering", 6),
  row("2026-10-04", "brand", 2), row("2026-10-07", "engineering", 9), row("2026-10-07", "marketing", 2), row("2026-10-07", "brand", 1),
];
const chart = m.chartOf(rows, "2026-09-07");
out.chart = {
  days: chart.days.map((d) => [d.day, d.label, d.total, d.segments.map((s) => [s.series, s.runs])]),
  series: chart.series.map((s) => [s.key, s.className, s.runs]),
  max: chart.max, head: chart.head, body: chart.body,
  tops: chart.days.map((d) => Math.round(d.segments.reduce((sum, s) => sum + s.height, 0))),
  engineeringFirst: chart.days[6].segments[0].base, engineeringHeight: Math.round(chart.days[6].segments[0].height),
};
out.chartSince = m.chartOf(rows, "2026-10-05").days.map((d) => d.day);
out.chartOther = (() => {
  const many = ["a", "b", "c", "d", "e"].map((a, i) => row("2026-10-07", a, 10 - i));
  const c = m.chartOf(many, "2026-09-07");
  return { series: c.series.map((s) => [s.key, s.className, s.runs]), head: c.head, body: c.body };
})();
out.chartNone = [m.chartOf([], "2026-10-01"), m.chartOf([row("not a day", "x", 1)], null)];
out.chartNullAgent = m.chartOf([row("2026-10-07", null, 2)], null).head;
out.title = m.columnTitle(chart.days[6]);
out.labels = [m.dayLabel("2026-10-07"), m.dayLabel("2026-01-01"), m.addDays("2026-03-01", -1), m.addDays("2026-12-31", 1)];
out.tabs = [m.tabOf("costs"), m.tabOf("connections"), m.tabOf("nope"), m.tabOf(null), m.TABS.map((t) => t[1])];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_control_models_chips_filters_notice_platform_chart_and_words_follow_the_handoff(tmp_path):
    got = run_model(tmp_path, MODEL_SCRIPT)
    ok, muted, error = "pui-chip pui-success pui-soft", "pui-chip pui-muted pui-soft", "pui-chip pui-error pui-soft"
    assert got["chips"] == [
        [["reliable", ok, "0.87"], ["watch", muted, "0.58"]],
        [["watch", muted, "0.66"], ["needs a test", error, "-"]],
        [["reliable", ok, "1.00"], ["needs a test", error, "-"]],
    ], "the band is the operation's word with the library's class; a score is two decimals; an untested pair has no score: '-', never 0.00"
    assert got["summaries"] == [["reliable", 1, 2, "1 of 2 models"], ["watch", 0, 2, "0 of 2 models"], ["reliable", 1, 2, "1 of 2 models"]], "the best band of a skill's models, and how many are reliable"
    assert got["noSummary"]["total"] == 0 and got["noSummary"]["text"] == "no model" and got["models"] == ["model-a", "model-b"]
    assert got["prices"] == ["$3.00 in, $15.00 out per million tokens", "$0.0238 in, $0.72 out per million tokens", "no price known", "no price known"]
    assert got["dates"] == ["read 2026-10-01", "read 2026-07-01, stale (106 days)", ""], "the date of a price is beside it, and a stale one says so"
    assert got["costs"] == ["about $0.0012 a run", "about $0.50 a run", "no cost estimate: its runs measured no usage yet", "no cost estimate: no price known"]
    assert got["recommended"] == ["Recommended: model-a, the cheapest model on which this skill is reliable.",
                                  "Recommended: none yet (no model is reliable for this skill with a price and a measured usage)."]
    assert got["noPair"] is None and got["oddBand"] == muted
    assert got["scores"] == ["0.00", "0.13", "-", "-", "-", "-"], "only a number is a score (a real 0 stays 0.00; a string, null and NaN are '-')"
    assert got["areas"] == ["brand", "marketing"]
    assert got["byArea"] == ["brand-voice", "brand-identity"] and got["none"] == 0
    assert got["byBandReliable"] == ["brand-voice", "mkt-publish"], "a band matches any of a skill's models"
    assert got["byBandWatch"] == ["brand-voice", "brand-identity"] and got["byBandNeeds"] == ["brand-identity", "mkt-publish"]
    assert got["byName"] == ["brand-voice"] and got["byAll"] == ["brand-identity"]
    priced = "Price: $3.00 in, $15.00 out per million tokens (read 2026-10-01). about $0.0012 a run."
    assert got["detail"] == [
        f"model-a (lab evidence): adapter-a, reliable, mean 0.87, 9 runs. {priced} Cause: none.",
        f"model-b (lab evidence): adapter-b, watch, mean 0.58, 9 runs. {priced} Cause: pessimistic score under 0.70.",
    ]
    assert got["detailUntested"][1] == "model-b (no evidence): adapter-b, needs a test, mean -, 0 runs. Price: no price known. no cost estimate: no price known. Cause: no evidence on this model."
    assert got["detailOneRun"] == f"model-a (lab evidence): adapter-a, watch, mean 0.50, 1 run. {priced} Cause: none."
    assert got["detailMissing"] == ["The service sent no proof for this skill."]
    assert got["manifest"] == ["yes", "no", "no"]
    assert got["noticeOk"] is None and got["noticeNone"] is None, "the notice is hidden when both checks are ok"
    assert got["noticeImage"] == {
        "title": "A check of the proof failed",
        "sentence": "These skills run as not proven: without autonomy, on any model.",
        "lines": ["Measurement check: ok", "Image check: the image on this machine is not the one the evidence of 2 skill(s) was measured in"],
    }
    assert got["noticeMeasure"]["lines"] == ["Measurement check: the gate file changed", "Image check: ok"], "either check shows it; both lines are always printed"
    assert got["platform"] == [["same", "pui-success", False, "linux/arm64", "linux/arm64"], ["differs", "pui-warn", True, "linux/amd64", "linux/arm64"], [None, "pui-warn", False, "linux/arm64", "linux/arm64"]], \
        "same true is 'same', false is 'differs', null is no chip; here and evidence are shown"
    assert got["platformUnknown"] == {"here": "not known", "evidence": "not known", "chip": None, "tone": "pui-warn", "differs": False}
    assert got["platformMissing"]["chip"] is None
    assert got["image"] == [
        ["wb:1", "present", "pui-success", "It is the image the evidence was measured in: yes"],
        ["wb:1", "present", "pui-success", "It is the image the evidence was measured in: no"],
        ["wb:1", "present", "pui-success", "It is the image the evidence was measured in: not known"],
        ["-", "missing", "pui-error", "It is the image the evidence was measured in: not known"],
    ]
    # R-54, E-15: the row also carries the skills as a list and their count (the tab shows `<n> skills` as a disclosure past four) and whether a provider exists
    assert got["classes"][0] == {"class": "publisher:social", "provider": "no provider found", "provided": False, "found": False, "status": "missing", "needed": "mkt-publish, mkt-engage",
                                 "skills": ["mkt-publish", "mkt-engage"], "count": 2, "note": "none"}
    assert got["classes"][1]["provider"] == "github" and got["classes"][1]["status"] == "found"
    assert got["secrets"] == [{"name": "CODE_HOST_TOKEN", "found": True, "status": "found", "where": "secret store"},
                              {"name": "FLOOR_MODEL_KEY", "found": False, "status": "missing", "where": "-"}], \
        "a secret row holds a name, a status and a place: never a value, a masked value or a length"
    assert got["secretNames"] == ["CODE_HOST_TOKEN, found, in the secret store", "FLOOR_MODEL_KEY, missing"]
    assert got["recorded"] == [{"text": "not recorded", "muted": True}, {"text": "$1.87", "muted": False}, {"text": "$0.00", "muted": False}]
    assert got["recomputed"] == [{"text": "$3.84", "muted": False}, {"text": "no price", "muted": True}, {"text": "unknown (1 run)", "muted": True}, {"text": "unknown (3 runs)", "muted": True}]
    assert got["tokens"] == ["412,300", "-", "0"] and got["agentLabel"] == ["no agent", "brand"]
    assert got["newest"] == ["2026-10-07 a", "2026-10-07 b", "2026-10-06 b", "2026-10-06 a"], "newest day first; within a day the operation's order stays"
    assert got["footnote"] == "Recomputed from token counts and the prices of the workbench's price table (runtime/prices.json; source: provider price page, read 2026-09-30). A run whose usage is unknown shows unknown and is counted."
    assert "source: provider price page, read 2026-09-30; other page, read 2026-10-01, stale)" in got["footnoteTwo"]
    assert "source:" not in got["footnoteNone"] and "A model with no price shows no price." in got["footnoteNone"]
    assert got["caps"]["text"] == "Caps · engineering: runs 5 / 12, spend $1.87 / $4.00; marketing: runs - / 6, spend - / $3.50"
    assert "subscription or free credential" in got["caps"]["title"] and "metered credential" in got["caps"]["title"]
    assert got["capsNoAgents"] == "Caps · engineering: runs - / 12, spend - / $4.00" and got["capsNone"] is None
    chart = got["chart"]
    assert [d[0] for d in chart["days"]] == [f"2026-10-0{n}" for n in range(1, 8)], "seven days up to the newest day with rows, an empty column for a day with none"
    assert [d[1] for d in chart["days"]][0] == "Oct 1" and [d[2] for d in chart["days"]] == [4, 5, 0, 8, 0, 0, 12]
    assert chart["days"][3][3] == [["engineering", 6], ["brand", 2]] and chart["days"][2][3] == [], "the largest series is the lowest segment; no segment for no runs"
    assert chart["series"] == [["engineering", "wb-series-1", 23], ["brand", "wb-series-2", 3], ["marketing", "wb-series-3", 3]]
    assert chart["max"] == 12 and chart["tops"] == [33, 42, 0, 67, 0, 0, 100], "the scale is the largest day's total"
    assert chart["engineeringFirst"] == 0 and chart["engineeringHeight"] == 75
    assert chart["head"] == ["Day", "engineering", "brand", "marketing"]
    assert chart["body"][6] == ["Oct 7", 9, 1, 2] and chart["body"][2] == ["Oct 3", 0, 0, 0], "the table holds the same numbers as the chart"
    assert got["chartSince"] == ["2026-10-05", "2026-10-06", "2026-10-07"], "never before since"
    assert got["chartOther"]["series"] == [["a", "wb-series-1", 10], ["b", "wb-series-2", 9], ["c", "wb-series-3", 8], ["other", "wb-series-other", 13]]
    assert got["chartOther"]["head"] == ["Day", "a", "b", "c", "other"] and got["chartOther"]["body"][-1] == ["Oct 7", 10, 9, 8, 13] and len(got["chartOther"]["body"]) == 7
    assert got["chartNone"] == [None, None] and got["chartNullAgent"] == ["Day", "no agent"]
    assert got["title"] == "Oct 7: 12 runs (engineering 9, brand 1, marketing 2)"
    assert got["labels"] == ["Oct 7", "Jan 1", "2026-02-28", "2027-01-01"]
    assert got["tabs"] == ["costs", "connections", "skills", "skills", ["Skills", "Costs", "Connections"]]


# test_interface_control.py, test_the_control_room_modules_exist_and_the_pure_one_imports_no_document_or_network: its part over the model,
# with the import read as the file it resolves to (the model moves at X-1); the other control*.js modules are deleted with the old page.
def test_the_control_rooms_model_imports_only_the_display_words_and_no_document_or_network():
    path = JS / CONTROL_MODEL
    model = path.read_text(encoding="utf-8")
    imports = re.findall(r'^import .* from "([^"]+)"', model, re.M)
    folder = posixpath.dirname(CONTROL_MODEL)
    assert [posixpath.normpath(posixpath.join(folder, i)) for i in imports] == ["format.js"], "the pure module imports only the display words"
    code = "\n".join(line for line in model.splitlines() if not line.lstrip().startswith(("//", "*", "/**")))
    assert not re.search(r"\bdocument\b|\bwindow\b|\bfetch\b|\bapi\.", code)
    assert 'import("' not in model


# test_interface_control.py, test_the_control_room_never_puts_a_secrets_value_anywhere: its part over the model (the tab that drew the rows,
# views/control-connections.js, is deleted with the old page).
def test_a_secrets_row_of_the_model_is_a_name_a_status_and_a_place_never_a_value():
    model = (JS / CONTROL_MODEL).read_text(encoding="utf-8")
    rows = model[model.index("export function secretRows"):model.index("/** The accessible name of a secret's row")]
    assert not re.search(r"\.(value|masked|length|token|secret)\b", rows), "no field other than name, found and where is read from a secret"
    assert re.search(r'name: String\(s\.name\),\s*found: s\.found === true,\s*status:.*\s*where:', model), "a secret row is made of a name, a status and a place"


# test_interface_r4_control.py, test_every_wb_class_the_control_room_builds_is_a_rule_of_the_stylesheet: its part over the model (the tab
# words). Its other parts read the old Control room's modules and main.js, deleted with the old page.
def test_the_three_tab_words_are_the_models():
    model = (JS / CONTROL_MODEL).read_text(encoding="utf-8")
    assert re.search(r'TABS = Object\.freeze\(\[\["skills", "Skills"\], \["costs", "Costs"\], \["connections", "Connections"\]\]\)', model)


# test_interface_caps_billing.py (test_the_caps_line_names_runs_and_spend_and_leaves_out_a_part_not_in_use and
# test_the_plain_total_is_named_all_runs_today_so_it_does_not_share_the_meters_name), test_interface_plates_meters.py
# (test_the_meters_say_which_model_they_count_and_the_caps_line_uses_the_same_words and
# test_the_spend_meter_has_two_segments_with_both_numbers_labelled_and_the_runs_total_is_a_plain_line): their parts over the caps line. Their
# other parts were the old page's meters, plates, KPI cards and Agent tab, deleted with it.
CAPS = r"""
import * as control from "@CM@";

const agent = (extra = {}) => ({ name: "engineering", pack: "x", enabled: true, mode: "supervised", acting_mode: "supervised", max_runs_per_day: 8, max_usd_per_day: 2,
  runs_today: 3, usd_today: 0.14, usd_recorded: 0.14, usd_reserved: 0, runs_total_today: 3, runs_without_cost: 0, queued: 0, held: 0, wider: [],
  billing: { runs: ["subscription", "free"], spend: ["metered"] }, ...extra });
const USE = { both: { runs: true, spend: true }, runs: { runs: true, spend: false }, spend: { runs: false, spend: true } };
const out = {};
const caps = [{ agent: "engineering", max_runs_per_day: 12, max_usd_per_day: 4 }, { agent: "marketing", max_runs_per_day: 6, max_usd_per_day: 3.5 }];
const bare = { usd_recorded: undefined, usd_reserved: undefined, runs_total_today: undefined };      // no split, no total: the plain line
const used = (use) => [agent({ runs_today: 5, usd_today: 1.87, ...bare, caps_in_use: use }), agent({ name: "marketing", runs_today: 2, usd_today: 0.5, ...bare, caps_in_use: use })];
out.caps = { both: control.capsLine(caps, used(USE.both)), runs: control.capsLine(caps, used(USE.runs)), spend: control.capsLine(caps, used(USE.spend)),
  noAgents: control.capsLine(caps, null), none: control.capsLine([], used(USE.both)) };
out.capsTotal = control.capsLine(caps.slice(0, 1), [agent({ runs_today: 5, usd_today: 1.87, usd_recorded: undefined, usd_reserved: undefined, caps_in_use: USE.both })]).text;
out.meters = control.capsLine([{ agent: "engineering", max_runs_per_day: 12, max_usd_per_day: 4 }], [{ name: "engineering", runs_today: 5, usd_today: 1.87 }]);
const split = (extra = {}) => agent({ runs_today: 0, usd_today: 1.64, usd_recorded: 0.14, usd_reserved: 1.5, runs_total_today: 3, runs_without_cost: 1, ...extra });
out.split = control.capsLine([{ agent: "engineering", max_runs_per_day: 8, max_usd_per_day: 2 }], [split({ runs_today: 5 })]);
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_caps_line_names_runs_and_spend_and_leaves_out_a_part_not_in_use(tmp_path):
    got = run_model(tmp_path, CAPS)
    c = got["caps"]
    assert c["both"]["text"] == "Caps · engineering: runs 5 / 12, spend $1.87 / $4.00; marketing: runs 2 / 6, spend $0.50 / $3.50"
    assert c["runs"]["text"] == "Caps · engineering: runs 5 / 12; marketing: runs 2 / 6"
    assert c["spend"]["text"] == "Caps · engineering: spend $1.87 / $4.00; marketing: spend $0.50 / $3.50"
    assert c["noAgents"]["text"] == "Caps · engineering: runs - / 12, spend - / $4.00; marketing: runs - / 6, spend - / $3.50"
    assert c["none"] is None
    assert c["both"]["title"] == "Counted against the cap of runs per day: runs on a subscription or free credential. Counted against the cap of dollars per day: runs on a metered credential (an API key); a run whose cost is not recorded yet counts at the per-run limit."
    assert got["capsTotal"] == "Caps · engineering: runs 5 / 12, spend $1.87 / $4.00, All runs today: 3"


@needs_node
def test_the_caps_line_uses_the_meters_words_and_says_what_is_recorded_and_reserved(tmp_path):
    got = run_model(tmp_path, CAPS)
    assert got["meters"]["text"] == "Caps · engineering: runs 5 / 12, spend $1.87 / $4.00"
    assert "subscription or free credential" in got["meters"]["title"] and "metered credential" in got["meters"]["title"]
    assert got["split"]["text"] == "Caps · engineering: runs 5 / 8, spend $1.64 / $2.00 ($0.14 recorded · up to $1.50 reserved), All runs today: 3"


# test_interface_plates_meters.py, the CONTROL body that test_interface_r4_control.py's
# test_the_connections_tab_shows_each_problem_the_service_found_at_its_start_and_the_command_that_starts_it_again runs: its part over the model.
# The card the Connections tab drew from the rows (views/control-connections.js) is deleted with the old page.
SERVICE = r"""
import * as model from "@CM@";

const START = "uv run --with keyring==25.7.0 python3 /ck/runtime/service.py --project /work/shop";
const service = { secret_store: "this interpreter cannot read the secret store: start with uv", credential: "the default model's credential (KEY) is neither set nor found in the secret store", docker: "ok", image: "the eval image x is not on this machine", dispatch: "off", problems: ["lab: boom"], start: START, at: "2026-10-08T11:00:00Z" };
const out = {};
out.rows = model.serviceRows(service).map((r) => [r.what, r.sentence, r.command]);
out.ok = model.serviceRows({ ...service, secret_store: "ok", credential: "ok", image: "ok", dispatch: "every 30 s", problems: [] });
out.none = [model.serviceRows(null), model.serviceRows(undefined)];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_service_rows_are_each_problem_the_service_found_at_its_start_and_the_command_that_starts_it_again(tmp_path):
    got = run_model(tmp_path, SERVICE)
    whats = [r[0] for r in got["rows"]]
    assert whats == ["Secret store", "Credential", "Image", "Dispatch", "Problem"], "one row per verdict that is not ok, in this order"
    commands = {r[0]: r[2] for r in got["rows"]}
    assert commands["Secret store"].startswith("uv run --with keyring==25.7.0 python3 /ck/runtime/service.py"), "the service's `start`, verbatim"
    assert commands["Dispatch"] == commands["Secret store"], "dispatch off is started again the same way"
    assert commands["Credential"] is None and commands["Image"] is None and commands["Problem"] is None, "no command exists for these: the sentence only"
    assert got["ok"] == [] and got["none"] == [[], []]


# test_interface_control.py, test_the_server_room_has_one_led_per_connection_fact_and_one_bar_per_summed_day_and_nothing_else_on_it;
# test_interface_r4_control.py, test_the_racks_keep_their_brackets_on_a_failed_read_and_the_open_of_map_is_derived_from_opens and
# test_the_scene_says_the_connections_were_not_read_when_the_read_failed; test_interface_scene_r4_server.py,
# test_the_page_draws_no_brackets_on_a_phone_while_loading_or_not_accepted_so_the_room_wears_none_there_the_pointers_included and
# test_the_model_names_the_object_of_the_open_tab_and_the_screen_passes_the_tab: their parts over the model's `sceneModel`, `OPENS` and
# `OPEN_OF`. What the 3D builder drew from the model (the lights, the bars, the meshes, the brackets) is deleted with the old page.
SCENE = r"""
import { sceneModel, OPENS, OPEN_OF } from "@CM@";

const conn = (classes, secrets, image) => ({
  classes: classes.map((found, i) => ({ class: `c${i}`, provider: found ? "p" : null, found, note: null, skills: [] })),
  secrets: secrets.map((found, i) => ({ name: `S${i}`, found, where: found ? "env" : null })),
  image: { name: "i", present: image, evidence: true }, platform: {},
});
const row = (day, runs) => ({ day, agent: "a", model: "m", adapter: "x", runs, tokens: null, recorded_usd: null, recomputed_usd: null, unknown_runs: 0, price: null });
const out = {};
// seven classes (two missing), three secrets (one missing), the image present: 11 facts
const connections = conn([true, true, false, true, true, false, true], [true, false, true], true);
const costs = { since: "2026-09-08", rows: [row("2026-10-01", 3), row("2026-10-01", 1), row("2026-10-02", 5), row("2026-10-04", 8), row("2026-10-07", 12)] };
const full = sceneModel({ accepted: true, connections, costs });
out.model = { ready: full.ready, facts: full.facts, missing: full.missing, leds: full.leds.join(","), racks: full.racks.map((r) => [r.name, r.missing, r.tip]), bars: full.bars.map((v) => +v.toFixed(4)), label: full.label };
// 21 facts and more: only the slots exist, the missing count is still every fact's
const many = sceneModel({ accepted: true, connections: conn(new Array(10).fill(true), new Array(13).fill(false), true), costs: null });
out.many = { facts: many.facts, missing: many.missing, off: many.leds.filter((l) => l === "off").length, leds: many.leds.length };
out.loadingModel = (({ ready, label, facts }) => ({ ready, label, facts }))(sceneModel({ accepted: true }));
out.loadingLeds = sceneModel({ accepted: true, connections: null, costs: null }).leds.every((l) => l === "off");
out.notAccepted = (({ ready, label }) => ({ ready, label }))(sceneModel({ accepted: false, connections, costs }));
// a window of two days sits at the right end of the seven bars
out.short = sceneModel({ accepted: true, connections, costs: { since: "2026-10-06", rows: [row("2026-10-06", 2), row("2026-10-07", 4)] } }).bars.map((v) => +v.toFixed(2));
out.opens = OPENS;
out.unread = sceneModel({ accepted: true, connections: null }).racks.map((r) => r.tip);
// the object of the open tab (test_interface_r4_control.py, B3-5)
const one = { classes: [{ class: "c", provider: "p", found: true, note: null, skills: [] }], secrets: [], image: { name: "i", present: true, evidence: true }, platform: {} };
out.ready = ["skills", "costs", "connections"].map((tab) => sceneModel({ accepted: true, connections: one, tab }).open);
out.failed = ["skills", "costs", "connections"].map((tab) => { const m = sceneModel({ accepted: true, connections: null, failed: true, tab }); return [m.open, m.ready, m.failed, m.leds.every((l) => l === "off"), m.bars.every((b) => b === 0)]; });
out.loading = sceneModel({ accepted: true, connections: null, tab: "connections" }).open;
out.notAcceptedOpen = sceneModel({ accepted: false, connections: one, failed: true, tab: "connections" }).open;
out.flag = [sceneModel({ accepted: true, connections: one }).failed, sceneModel({ accepted: true, connections: null, failed: true }).failed];
// OPEN_OF is the grouping of OPENS: one list, not two that must agree
const grouped = {};
for (const [object, tab] of Object.entries(OPENS)) (grouped[tab] ||= []).push(object);
out.derived = [JSON.stringify(OPEN_OF) === JSON.stringify(grouped), Object.isFrozen(OPEN_OF), Object.isFrozen(OPEN_OF.connections)];
// test_interface_scene_r4_server.py: no object is named while the room is loading or the project is not accepted
const ready = sceneModel({ accepted: true, connections: conn([true, false], [], true), costs: null, tab: "costs" });
out.quiet = [ready.open, sceneModel({ accepted: true, connections: null, costs: null, tab: "costs" }).open, sceneModel({ accepted: false, connections: conn([true], [], true), costs: null, tab: "connections" }).open];
// the labels (test_interface_r4_control.py, A6-13)
const none = { classes: [], secrets: [], image: { name: "i", present: true, evidence: true }, platform: {} };
out.labels = [sceneModel({ accepted: true, connections: null, failed: true }).label, sceneModel({ accepted: true, connections: null }).label,
  sceneModel({ accepted: false, connections: null, failed: true }).label, sceneModel({ accepted: true, connections: none }).label];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_server_rooms_model_has_one_light_per_connection_fact_and_one_bar_per_summed_day(tmp_path):
    got = run_model(tmp_path, SCENE)
    model = got["model"]
    assert model["ready"] is True and model["facts"] == 11 and model["missing"] == 3
    assert model["leds"] == ",".join(["ok", "ok", "bad", "ok", "ok", "bad", "ok", "ok", "bad", "ok", "ok"] + ["off"] * 10), \
        "each class, then each secret, then the image; the slots left over are off"
    tip = "Connections · 3 missing · Connections tab"
    assert model["racks"] == [["store · tasks", 2, tip], ["integrations", 1, tip], ["vcs · publishers", 0, tip]]
    # days Oct 1 to Oct 7: 4, 5, 0, 8, 0, 0, 12 runs, each over the largest day
    assert model["bars"] == [0.3333, 0.4167, 0, 0.6667, 0, 0, 1]
    assert model["label"] == "Server room: 3 racks, 3 connections missing, runs of the last 7 days"
    assert got["many"] == {"facts": 24, "missing": 13, "off": 0, "leds": 21}
    assert got["loadingModel"] == {"ready": False, "label": "Server room, loading", "facts": 0} and got["loadingLeds"] is True
    assert got["notAccepted"] == {"ready": False, "label": "Server room, waiting for the configuration to be accepted"}
    assert got["short"] == [0, 0, 0, 0, 0, 0.5, 1]
    assert got["unread"] == ["Connections · nothing read yet"] * 3, "before the connections are read the racks say so"
    assert got["opens"] == {"rack-1": "connections", "rack-2": "connections", "rack-3": "connections", "wall": "costs", "console": "skills"}


@needs_node
def test_the_model_names_the_object_of_the_open_tab_keeps_it_on_a_failed_read_and_derives_open_of_from_opens(tmp_path):
    got = run_model(tmp_path, SCENE)
    rack = ["rack-1", "rack-2", "rack-3"]
    assert got["ready"] == [["console"], ["wall"], rack]
    assert got["failed"] == [[["console"], False, True, True, True], [["wall"], False, True, True, True], [rack, False, True, True, True]], \
        "a failed read keeps the open tab's object marked; the lights stay off and the bars empty (nothing was read)"
    assert got["loading"] == [] and got["notAcceptedOpen"] == [], "no object is named while loading or while the project is not accepted, a failed read or not"
    assert got["flag"] == [False, True]
    assert got["derived"] == [True, True, True]
    assert got["quiet"] == [["wall"], [], []], "the model names no object while the room is loading or the project is not accepted"
    model = (JS / CONTROL_MODEL).read_text(encoding="utf-8")
    assert "export const OPEN_OF = " in model or "OPEN_BY_TAB" in model, "the model says which object a tab opens on"


@needs_node
def test_the_server_rooms_label_says_the_connections_were_not_read_when_the_read_failed(tmp_path):
    got = run_model(tmp_path, SCENE)["labels"]
    assert got == ["Server room, connections not read", "Server room, loading", "Server room, waiting for the configuration to be accepted",
                   "Server room: 3 racks, 0 connections missing, runs of the last 7 days"]


# =====================================================================================================================================
# dom.js (from test_interface_r4_frame.py)
# =====================================================================================================================================

SVG = r"""
import "@FAKE@";
import { svg } from "@JS@/dom.js";
const out = {};
for (const name of ["onclick", "onload", "style", "href", "xlink:href"]) {
  try { svg("circle", { [name]: name === "style" ? "fill: red" : "x" }); out[name] = "built"; } catch (e) { out[name] = e.message; }
}
const text = svg("text", { text: "<b>x</b>", x: 1, hidden: true, y: null, z: false }, "a", ["b", null], undefined);
out.text = [text.tagName, text.textContent, text.attrs.x, "hidden" in text.attrs, "y" in text.attrs, "z" in text.attrs];
out.child = svg("g", {}, svg("path", { d: "M0 0" })).children[0].attrs.d;
console.log(JSON.stringify(out));
"""


@needs_node
def test_svg_refuses_an_event_a_style_and_a_link_and_assigns_text_as_text(tmp_path):
    got = run_node(tmp_path, SVG)
    for name in ("onclick", "onload", "style"):
        assert "is not allowed" in got[name], f"{name} is refused"
    for name in ("href", "xlink:href"):
        assert "links to nothing" in got[name], f"{name} is refused: a drawing of the page links to nothing"
    assert got["text"] == ["TEXT", "<b>x</b>ab", "1", True, False, False], "`text` is a text node (never markup); strings and arrays of strings are text children; null and false attributes are skipped"
    assert got["child"] == "M0 0"


# --- the cascade: a phone rule that a later rule of the stylesheet beats is a rule that never applies -------------------------------------------


# =====================================================================================================================================
# frame/icons.js (from test_interface_scene.py)
# =====================================================================================================================================
# test_interface_scene.py, test_the_stylesheet_derives_the_pages_tokens_from_the_librarys_and_every_icon_it_names_is_a_clean_file: its part
# over the icons. The icons' rules are read from css/base.css, the kept sheet that holds them; its other parts read the old page's tokens.
def test_every_icon_the_module_lists_is_a_clean_file_and_a_rule_of_the_base_stylesheet():
    css = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    named = sorted(set(re.findall(r'url\("\.\./icons/([a-z0-9-]+)\.svg"\)', css)))
    classes = sorted(set(re.findall(r"\.wb-icon-([a-z0-9-]+) \{", css)))
    files = sorted(p.stem for p in (INTERFACE / "icons").glob("*.svg"))
    assert named == classes == files, "one class and one file for each icon"
    listed = re.search(r"ICONS = Object\.freeze\(\[(.*?)\]\)", (JS / "frame" / "icons.js").read_text(encoding="utf-8"), re.S).group(1)
    assert sorted(re.findall(r'"([a-z0-9-]+)"', listed)) == files
    for path in (INTERFACE / "icons").glob("*.svg"):
        text = path.read_text(encoding="utf-8")
        assert "<metadata" not in text and "c2pa" not in text.lower() and len(text) < 1000, f"{path.name}: a clean icon file, no embedded metadata"
        assert 'viewBox="0 0 24 24"' in text and 'stroke="currentColor"' in text
