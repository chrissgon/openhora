"""Tests of the agent drawer's model and mount (`interface/js/app/models/drawer.js` and `interface/js/app/mount/drawer.js`, package C-3 of the new
interface): SCREEN-4 drawn from the service's answers, and its handlers wired to the client. The model is pure and runs under Node over the demo fixtures
(`interface/js/mocks/fixtures/`, the real operations' answers that scripts/demo_fixtures.py writes); every name, id and count a case checks is read from those
files and worked out here in Python, never typed as a literal (the plan's section 6, rule 3b). The mount runs under Node over the kit's fake document, in
a computer frame, with the real read cache over a fake client that records every call: Resume sends nothing (agents REQ-80), the Mode section offers
only the narrower modes and sends only those, and the Chat tab of every agent sends to its own conversation (G-32). The parts of the routes the service
does not have yet (the timeline G-23, memory G-37, standing approvals G-2, autonomous work G-35, delegations G-36, holders of agent-chains G-34, the
live states G-21) draw the answers in their designs' shapes (`GAPS` below, built from the fixtures' names), and draw the one sentence of a missing read
when the service answers 404 or the client has no function for them. Memory's edit and erase send the hash of the item drawn. The two exact-content guards of
the drawer (the consent and the profile, paths 5 and 6 of the plan's section 7.3) are in test_interface_app_approvals_consent.py and
test_interface_app_approvals_profile.py, over the harness of this file.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_drawer.py
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import standin_tree as st
from test_interface_blocks import INTERFACE, needs_node, run_node

FIXTURES = INTERFACE / "js" / "mocks" / "fixtures"
PLANNING = "planning"
ops_natural = st.load("ops_natural")
typed_command = st.load("typed_command")
phrases = st.load("phrases")

MODES = ["stopped", "supervised", "milestones", "autonomous", "autonomous-with-policy"]
NOT_AVAILABLE = "This needs a newer openhora service."
WRITES = ["setMode", "setModel", "giveConsent", "profileSet", "profileAccept", "profileReject", "say", "memoryEdit", "memoryErase", "memoryEraseAll", "threadErase"]


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


PROJECTS = fixture("projects")
AGENTS = fixture("agents")
STATUS = fixture("status")
PENDING = fixture("pending")
PROFILE = fixture("profile")
CONVERSATION = fixture("conversation")
PID = PROJECTS["projects"][0]["id"]
NAMES = [a["name"] for a in AGENTS["agents"]]
OTHER = next(n for n in NAMES if n != PLANNING)


# The answers of the routes the service does not have yet, in their designs' shapes (js/mocks/world-gaps.js answers the same keys), with the fixtures'
# names: `OTHER` and the planning agent each hold some of each.
TODAY_UTC = "2026-10-01"
GAPS = {
    "timeline": {"schema": 1, "project": PID, "day": TODAY_UTC,
                 "opening": [{"agent": OTHER, "state": "idle", "room": "area:engineering", "since": "2026-10-01T00:00:00Z"}],
                 "entries": [{"id": 1, "agent": OTHER, "state": "queued", "at": "2026-10-01T08:00:00Z", "step_kind": None, "step_target": None, "room": "area:engineering"},
                             {"id": 2, "agent": OTHER, "state": "working", "at": "2026-10-01T08:05:00Z", "step_kind": "writing", "step_target": "docs/a.md",
                              "room": "area:engineering"}], "next_after": None},
    "memories": {"schema": 1, "agent": OTHER, "items": [
        {"id": 7, "agent": OTHER, "state": "live", "text": "Check a change on a phone.", "sha256": "a" * 64, "characters": 26,
         "source": {"kind": "task", "ref": "task:2", "run": 1}, "derived_from": None, "written_by": f"agent:{OTHER}", "written_at": "2026-10-01T07:30:00Z",
         "from_external_content": True, "erased_at": None},
        {"id": 6, "agent": OTHER, "state": "live", "text": "Summary of the chat.", "sha256": "b" * 64, "characters": 20,
         "source": {"kind": "thread-summary", "ref": None, "run": None}, "derived_from": {"conversation": f"agent:{OTHER}", "first": 1, "last": 4},
         "written_by": "review", "written_at": "2026-10-01T06:30:00Z", "from_external_content": False, "erased_at": None},
        {"id": 5, "agent": OTHER, "state": "erased", "text": None, "sha256": None, "source": None, "derived_from": None, "written_by": f"agent:{OTHER}",
         "written_at": "2026-09-30T06:30:00Z", "from_external_content": False, "erased_at": "2026-10-01T09:00:00Z"}],
        "next_before": None, "counts": {"live": 2, "erased": 1, "external": 1}},
    "standingList": {"schema": 1, "day": TODAY_UTC, "agents": [
        {"agent": OTHER, "mode": "milestones", "active": [
            {"id": 1, "policy": "open-pull-request", "bounds_file": "docs/bounds.md", "approval_sha256": "c" * 64, "expires_at": "2026-10-05T00:00:00Z",
             "covers_now": True, "why": "covers", "actions_today": 2, "end": {"label": "End", "command": "openhora standing-end --id 1"}},
            {"id": 3, "policy": "post-note", "bounds_file": "docs/note.md", "approval_sha256": "d" * 64, "expires_at": "2026-10-09T00:00:00Z",
             "covers_now": False, "why": "the bounds name another folder", "actions_today": 0, "end": {"label": "End", "command": "openhora standing-end --id 3"}}],
         "ended": [{"id": 2, "policy": "post-telegram", "status": "revoked", "ended_at": "2026-09-28T00:00:00Z", "cause": "ended-by-person", "replaced_by": None}]},
        {"agent": PLANNING, "mode": "supervised", "active": [], "ended": []}]},
    "autonomousWork": {"agent": OTHER, "on_auto": False, "warning_text": "w", "warning_sha256": "e" * 64,
                       "estimate": {"price_table_date": "2026-09-01", "by_kind": [
                           {"kind": "code", "usd": 0.42, "reviewer_model": "model-r", "tiebreaker_model": "model-t"},
                           {"kind": "other", "usd": 0.1, "reviewer_model": "model-r", "tiebreaker_model": None}]},
                       "review_rounds": 2, "review_skill_by_kind": {"code": "eng-code-review", "other": "core-work-review"},
                       "fixed_models": {"reviewer": None, "tiebreaker": None},
                       "opt_in": {"on": False, "command": {"label": "Opt in", "command": "openhora autonomous-opt-in"}},
                       "consent_command": {"label": "Consent", "command": "openhora consent --agent x"}, "consent": None},
    "delegations": {"delegations": [{"id": "d-1", "agent": OTHER, "words": "Answer a question about sizes.", "in_force": True,
                                     "remove_command": {"label": "Remove", "command": "openhora delegation-remove --id d-1"}},
                                    {"id": "d-2", "agent": OTHER, "words": "Not in force.", "in_force": False, "remove_command": None}],
                    "match_state": "ready", "add_commands": {OTHER: {"label": "Add", "command": "openhora delegation-add --agent x"}}},
    "chainHolding": {"project": PID, "starters": [{"starter": "page", "name": None, "holds": True, "command": None},
                                                  {"starter": "terminal", "name": None, "holds": True, "command": None},
                                                  {"starter": "messaging", "name": "staff", "holds": False, "command": None}]},
    "agentStates": {"schema": 1, "project": PID, "agents": [{"agent": OTHER, "state": "working", "since": "2026-10-01T07:30:00Z", "room": "area:engineering",
                                                             "open_decisions": 0, "newest_step": None}]},
}
# each gap answer's model input and the client's read name it is held under
GAP_INPUTS = {"timeline": "timeline", "memories": "memories", "standingList": "standing", "autonomousWork": "autonomy", "delegations": "delegations",
              "chainHolding": "holding", "agentStates": "states"}


def data(**changes) -> dict:
    """The answers the fake client gives, as the fixtures hold them, with `changes` replacing one."""
    out = {"projects": PROJECTS, "agents": AGENTS, "status": STATUS, "pending": PENDING, "profile": PROFILE, "conversation": CONVERSATION}
    out.update(changes)
    return copy.deepcopy(out)


def with_agent(name: str, **fields) -> dict:
    """A copy of the agents answer with fields of one agent changed."""
    answer = copy.deepcopy(AGENTS)
    for row in answer["agents"]:
        if row["name"] == name:
            row.update(fields)
    return answer


def owner(row: dict) -> str:
    return row.get("agent") or PLANNING


def narrower(mode: str) -> list:
    at = MODES.index(mode) if mode in MODES else 0
    return list(reversed(MODES[:at]))


# --- the model, pure ---------------------------------------------------------------------------------------------------------------------------


MODEL = r"""
import * as D from "@JS@/app/models/drawer.js";
const read = (value, error = null) => ({ value, error, loaded: value !== null || error !== null });
const input = (name, extra = {}) => ({
  project: PID, projectName: "shop", agent: name, now: new Date("2026-10-01T09:30:00Z"), canConsent: true,
  agents: read(AGENTS), status: read(STATUS), pending: read(PENDING), profile: read(PROFILE), conversation: read(CONVERSATION), ...extra,
});
const out = {};
out.agents = Object.fromEntries(NAMES.map((name) => [name, D.drawerOf(input(name))]));
out.loading = D.drawerOf(input(NAMES[0], { agents: read(null) }));
out.outside = D.drawerOf(input("nobody-here"));
out.absent = D.drawerOf(input(PLANNING, { profile: read({ ...PROFILE, present: false, sha256: null, text: "", template: "TEMPLATE TEXT", proposal: null }) }));
out.missing = D.drawerOf(input(PLANNING, { profile: read(null, { status: 404, message: "not found" }) }));
out.narrower = Object.fromEntries(D.MODES.map((m) => [m, D.narrowerModes(m)]));
out.isNarrower = D.MODES.map((m) => D.MODES.filter((w) => D.isNarrower(m, w)));
out.constant = D.NOT_AVAILABLE;
const gapped = (name, extra = {}) => input(name, { ...Object.fromEntries(Object.entries(GAP_INPUTS).map(([fn, key]) => [key, read(GAPS[fn])])), ...extra });
out.gaps = D.drawerOf(gapped(OTHER, { memory: { filter: true, editing: { id: 7, error: "refused" } } }));
out.gapsPlanning = D.drawerOf(gapped(PLANNING));
const missing404 = Object.fromEntries(Object.values(GAP_INPUTS).map((key) => [key, read(null, { status: 404, message: "" })]));
out.gaps404 = D.drawerOf(input(OTHER, { ...missing404, conversation: read(null, { status: 404, message: "" }) }));
out.gapsLoading = D.drawerOf(input(OTHER, Object.fromEntries(Object.values(GAP_INPUTS).map((key) => [key, read(null)]))));
out.gapsRefused = D.drawerOf(input(OTHER, Object.fromEntries(Object.values(GAP_INPUTS).map((key) => [key, read(null, { status: 500, message: "The store is locked." })]))));
out.today = (() => { const d = new Date("2026-10-01T09:30:00Z"); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; })();
out.clock = ["2026-10-01T08:05:00Z", "2026-10-01T08:00:00Z", "2026-10-01T00:00:00Z"].map((s) => { const d = new Date(s); return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`; });
console.log(JSON.stringify(out));
"""


def model(tmp_path: Path) -> dict:
    consts = {"PID": PID, "NAMES": NAMES, "PLANNING": PLANNING, "AGENTS": AGENTS, "STATUS": STATUS, "PENDING": PENDING, "PROFILE": PROFILE,
              "CONVERSATION": CONVERSATION, "GAPS": GAPS, "GAP_INPUTS": GAP_INPUTS, "OTHER": OTHER}
    head = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in consts.items())
    lines = MODEL.strip().split("\n")
    return run_node(tmp_path, lines[0] + "\n" + head + "\n".join(lines[1:]))


@needs_node
def test_each_agents_drawer_is_drawn_from_the_fixtures(tmp_path):
    o = model(tmp_path)
    assert o["constant"] == NOT_AVAILABLE
    tasks = [t for r in STATUS["requests"] for t in r.get("tasks", [])]
    for row in AGENTS["agents"]:
        name = row["name"]
        out = o["agents"][name]
        d = out["drawer"]
        assert d["state"] == "ready" and d["agent"]["name"] == name and d["agent"]["stopped"] == (row["mode"] == "stopped")
        assert d["agent"]["reception"] == (name == PLANNING)
        assert d["agent"]["role"] == ("Reception" if name == PLANNING else row["pack"].replace("-", " ").capitalize())
        assert [n["id"] for n in d["now"]["needs"]] == [p["id"] for p in PENDING["pending"] if owner(p) == name], "Needs you: the agent's open decisions"
        assert [t["id"] for t in d["now"]["tasks"]] == [t["id"] for t in tasks if owner(t) == name], "Tasks: the agent's tasks of the status read"
        assert d["now"]["now"]["slots"] == {"used": row["slots_held"], "total": row["max_parallel"]}
        assert [r["id"] for r in d["now"]["now"].get("running", [])] == [t["id"] for t in tasks if owner(t) == name and t["state"] == "running"]
        assert d["now"]["timeline"] == {"days": [{"label": NOT_AVAILABLE, "entries": []}]}, "a timeline read not given reads as missing (G-23)"
        assert d["profile"]["memory"] == {"items": [{"tomb": NOT_AVAILABLE}]}, "a memory read not given reads as missing (G-37)"
        cards = {c["word"]: c["n"] for c in d["profile"]["stats"]["cards"]}
        assert cards == {"slots": row["max_parallel"], "queued": row["queued"], "held": row["held"]}
        mode = d["settings"]["mode"]
        assert mode["mode"] == row["mode"] and mode["narrower"] == narrower(row["mode"])
        assert mode["wider"] == [{"mode": w["mode"], "command": w["command"]} for w in row["wider"]]
        models = d["settings"]["model"]["models"]
        assert [m["id"] for m in models] == [c["model"] for c in row["model_commands"] if c["model"] not in ("auto", "default")]
        assert [m["id"] for m in models if m.get("recommended")] == [row["recommended_model"]] if row["recommended_model"] else []
        assert "consent" not in d["settings"]["model"] and out["consent"] is None, "no fixture agent needs a consent"
        assert d["settings"]["autonomy"]["project"] == "shop"
        chat = d["chat"]["messages"]
        assert [m["id"] for m in chat] == [m["id"] for m in CONVERSATION["messages"]], "every agent's chat is its conversation's rows (D-10, G-32)"
        assert [m["from"] for m in chat] == [{"user": "person", "assistant": "agent"}.get(m["role"], "system") for m in CONVERSATION["messages"]]


@needs_node
def test_the_profile_binds_the_hashes_of_the_answer_it_drew(tmp_path):
    o = model(tmp_path)
    planning = o["agents"][PLANNING]
    profile = planning["drawer"]["profile"]["profile"]
    assert profile["text"] == PROFILE["text"]
    assert profile["proposal"]["text"] == PROFILE["proposal"]["text"]
    assert profile["proposal"]["by"] == PROFILE["proposal"]["by"].split(":", 1)[-1]
    assert planning["profile"] == {"base": PROFILE["sha256"], "proposal": PROFILE["proposal"]["sha256"]}
    absent = o["absent"]
    assert profile["base"] == PROFILE["sha256"], "the section's data carries the hash that guards its text: the field keeps it with the text it shows"
    assert absent["drawer"]["profile"]["profile"] == {"text": "TEMPLATE TEXT", "base": "none"} and absent["profile"] == {"base": "none", "proposal": None}, \
        "a profile not written yet starts from the template and saves over the base `none`"
    missing = o["missing"]
    assert missing["drawer"]["profile"]["profile"] == {"text": "", "error": NOT_AVAILABLE} and missing["profile"] is None, \
        "a profile read the service lacks draws the sentence and binds nothing"


@needs_node
def test_the_parts_of_the_routes_the_service_lacks_draw_their_answers(tmp_path):
    o = model(tmp_path)
    out = o["gaps"]
    d = out["drawer"]
    g = GAPS
    # the timeline (G-23): the agent's entries newest first, then the state it opened the day in; the day is "Today" when it is the browser's day
    day = d["now"]["timeline"]["days"]
    assert len(day) == 1 and day[0]["label"] == ("Today" if o["today"] == TODAY_UTC else TODAY_UTC)
    entries = day[0]["entries"]
    assert [e["state"] for e in entries] == ["working", "queued", "idle"] and {e["room"] for e in entries} == {"Engineering"}
    assert [e["time"] for e in entries] == o["clock"] and entries[0]["step"] == {"kind": "writing", "target": "docs/a.md"} and "step" not in entries[1]
    # memory (G-37): the live items with their source and writer, the erased one as its tombstone, the filter and the item in edit with its refusal
    memory = d["profile"]["memory"]
    live = [i for i in memory["items"] if "tomb" not in i]
    assert [i["id"] for i in live] == [7, 6] and live[0]["source"] == "task #2" and live[0]["writer"] == {"agent": OTHER} and live[0]["external"] is True
    assert live[1]["source"] == "a chat summary" and live[1]["writer"] == {"word": "review"} and "external" not in live[1]
    assert [i["tomb"] for i in memory["items"] if "tomb" in i] == ["A memory erased 30 min ago"]
    edited = g["memories"]["items"][0]
    assert memory["filter"] is True and memory["editing"] == {"id": edited["id"], "text": edited["text"], "base": edited["sha256"], "error": "refused"}
    assert out["memories"] == [{"id": m["id"], "sha256": m["sha256"], "text": m["text"]} for m in g["memories"]["items"] if m["state"] == "live"], \
        "what Memory drew, with each item's hash: the edit and the erase send these"
    assert out["chatMemories"] == 1, "one memory was made from the agent's own chat"
    # the delegations line (G-36): the words in force, and the command that adds one
    assert d["profile"]["profile"]["delegations"] == {"names": "Answer a question about sizes.", "command": g["delegations"]["add_commands"][OTHER]["command"]}
    # the standing approvals (G-2): the active ones (a "why not now" only for one that does not cover now) and the ended one
    mode = d["settings"]["mode"]
    active = g["standingList"]["agents"][0]["active"]
    assert [a["name"] for a in mode["approvals"]] == [a["policy"] for a in active] and [a["covers"] for a in mode["approvals"]] == [True, False]
    assert mode["approvals"][0] == {"name": "open-pull-request", "covers": True, "bounds": "docs/bounds.md", "expires": "2026-10-05", "actions": 2,
                                    "command": active[0]["end"]["command"], "id": str(active[0]["id"])}
    assert mode["approvals"][1]["why"] == active[1]["why"]
    assert mode["ended"] == [{"name": "post-telegram", "how": "ended by you", "date": "2026-09-28"}] and "approvalsNote" not in mode
    # autonomous work (G-35) and the holders of agent-chains (G-34)
    auto = d["settings"]["autonomy"]
    assert auto["onAuto"] is False and auto["holders"] == "The page and the terminal"
    assert auto["estimate"] == {"cost": "$0.10 to $0.42", "prices": "2026-09-01", "reviewer": "model-r", "tiebreaker": "model-t", "rounds": 2,
                                "skills": "eng-code-review, core-work-review", "command": g["autonomousWork"]["consent_command"]["command"]}
    assert auto["peer"] == {"on": False, "command": g["autonomousWork"]["opt_in"]["command"]["command"]}
    # how long the agent has been in its state (G-21), when the live state read says the drawer's own word
    assert d["now"]["now"]["state"] == "working" and d["now"]["now"]["since"] == "2 h"
    # the planning agent: no row in the standing read is no approval; no delegation in force is no line
    planning = o["gapsPlanning"]["drawer"]
    assert planning["settings"]["mode"]["approvals"] == [] and "delegations" not in planning["profile"]["profile"]
    assert planning["now"]["timeline"]["days"][0]["entries"] == [], "the read holds no entry of the planning agent"


@needs_node
def test_a_part_whose_read_the_service_lacks_draws_the_one_sentence_and_a_failed_or_pending_read_says_so(tmp_path):
    o = model(tmp_path)
    d = o["gaps404"]["drawer"]
    assert d["now"]["timeline"] == {"days": [{"label": NOT_AVAILABLE, "entries": []}]}
    assert d["profile"]["memory"] == {"items": [{"tomb": NOT_AVAILABLE}]} and o["gaps404"]["memories"] == []
    assert d["settings"]["mode"]["approvalsNote"] == NOT_AVAILABLE and d["settings"]["mode"]["approvals"] == []
    assert d["settings"]["autonomy"]["estimateNote"] == NOT_AVAILABLE and "estimate" not in d["settings"]["autonomy"]
    assert d["settings"]["autonomy"]["holders"] == "Those listed in the holders table", "with no holders read, the table the link opens names them"
    assert d["chat"]["messages"] == [{"id": 0, "from": "system", "text": NOT_AVAILABLE}], "a conversation read the service lacks"
    assert "delegations" not in d["profile"]["profile"]
    refused = o["gapsRefused"]["drawer"]
    assert refused["now"]["timeline"]["days"][0]["label"] == "This could not be read." and refused["settings"]["mode"]["approvalsNote"] == "This could not be read."
    loading = o["gapsLoading"]["drawer"]
    assert loading["now"]["timeline"] == {"days": []} and loading["profile"]["memory"] == {"items": [{"tomb": "Loading"}]}
    assert loading["settings"]["mode"]["approvalsNote"] == "Loading" and loading["settings"]["autonomy"]["estimateNote"] == "Loading"


@needs_node
def test_the_modes_offered_are_the_narrower_ones_only(tmp_path):
    o = model(tmp_path)
    assert o["narrower"] == {m: narrower(m) for m in MODES}
    assert o["isNarrower"] == [MODES[:i] for i in range(len(MODES))], "a mode is narrower only when it stands below the agent's own"


@needs_node
def test_before_the_agents_answer_the_drawer_loads_and_an_unknown_agent_is_outside_the_configuration(tmp_path):
    o = model(tmp_path)
    assert o["loading"]["drawer"]["state"] == "loading" and o["loading"]["consent"] is None and o["loading"]["profile"] is None
    outside = o["outside"]["drawer"]
    assert outside["state"] == "ready" and outside["agent"]["inConfig"] is False and outside["agent"]["name"] == "nobody-here"
    assert o["outside"]["consent"] is None and o["outside"]["profile"] is None


# --- the mount, over the fake document ---------------------------------------------------------------------------------------------------------


HARNESS = r"""
import "@FAKE@";
import { settle, waitFor } from "@FAKE@";
import { createReads } from "@JS@/app/reads.js";
import { createDesktopFrame } from "@JS@/screens/frame.js";
import { mount } from "@JS@/app/mount/drawer.js";
import * as routes from "@JS@/app/routes.js";
const answers = structuredClone(DATA);
const calls = [];
const reply = (v) => Promise.resolve(structuredClone(v));
const record = (name, value) => (...args) => { calls.push([name, ...args]); return reply(typeof value === "function" ? value(...args) : value); };
const api = {
  threadsOpen: () => true,
  versions: () => reply({ projects: {} }), projects: () => reply(answers.projects), pollJob: (id) => reply({ job: id, state: "done" }),
  pending: record("pending", () => answers.pending), agents: record("agents", () => answers.agents), status: record("status", () => answers.status),
  profile: record("profile", () => answers.profile), conversation: record("conversation", () => answers.conversation),
  setMode: record("setMode", (p, n, mode) => ({ agent: n, mode, accepted: true })), setModel: record("setModel", {}), giveConsent: record("giveConsent", {}),
  profileSet: record("profileSet", {}), profileAccept: record("profileAccept", {}), profileReject: record("profileReject", {}),
  say: record("say", { job: "job-1", state: "done" }),
};
// the routes the service does not have yet: present only when the case gives their answers (else the client lacks them, an older client)
if (GAPS) {
  for (const name of Object.keys(GAPS)) api[name] = record(name, () => answers.gaps[name]);
  answers.gaps = structuredClone(GAPS);
  api.memoryEdit = record("memoryEdit", {}); api.memoryErase = record("memoryErase", {}); api.memoryEraseAll = record("memoryEraseAll", {});
  api.threadErase = record("threadErase", {});
}
// what the mount is given as the client: the fake one, or a planted mount's version of it (a guard must catch the planted one)
const client = typeof PLANT === "function" ? PLANT(api, answers) : api;
const reads = createReads({ api });
reads.use({ project: PID, read: "pending" }, api.pending, PID);
const frame = createDesktopFrame({ backdrop: () => document.createElement("div") });
const gone = [];
let route = routes.parse(routes.agentHash(PID, AGENT));
const ctx = () => ({
  route, layout: "desk", reads, api: client, prefs: {}, service: { state: "ready", command: null, message: null }, chrome: null, panel: null,
  projects: answers.projects.projects, address: "", frame, handlers: {}, agentLook: undefined,
  go: (hash) => { gone.push(hash); route = routes.parse(hash); }, replace: () => {}, close: () => gone.push("close"), reload: () => {},
  can: (op) => !(CANNOT || []).includes(op),
});
const mounted = mount(ctx());
await settle();
mounted.update(ctx());
const drawer = () => frame.overlay.querySelector(".wb-blk-agd");
const body = () => drawer().querySelector(".wb-blk-agd-body");
const buttons = (root) => Array.from(root.querySelectorAll("button"));
const byText = (root, text) => buttons(root).filter((b) => b.textContent === text)[0] || null;
const tab = async (word) => { byText(drawer(), word).click(); await settle(); };
const writes = () => calls.filter((c) => WRITES.includes(c[0]));
const mark = () => calls.length;
const since = (at) => calls.slice(at);
const labelled = (root, label) => Array.from(root.querySelectorAll("[aria-label]")).filter((n) => n.attrs["aria-label"] === label);
const out = {};
"""


# One key pressed in a fake element as a browser sends it, for the Escape rule of a focused field (the plan's section 2.3): the kit's fake document keeps
# no capture flag and sends no event, so this records which listeners were added for the capture phase (it must run before the elements are made) and
# `pressKey(target, key, after)` runs the capture phase down the parents, the target, then the bubble phase up, each node's listeners in their order; a
# `stopPropagation` stops the press after the node it was called on, and `after` (the shell's window listener) hears a press that got through.
PRESS = r"""
import { FakeNode as PressNode } from "@FAKE@";
const CAPTURED = new WeakMap();
const addListener = PressNode.prototype.addEventListener;
PressNode.prototype.addEventListener = function (type, fn, options) {
  addListener.call(this, type, fn);
  if (options === true || (options && options.capture)) { if (!CAPTURED.has(this)) CAPTURED.set(this, new Set()); CAPTURED.get(this).add(fn); }
};
function pressKey(target, key, after) {
  let stopped = false;
  let prevented = false;
  const event = { key, target, isComposing: false, get defaultPrevented() { return prevented; }, preventDefault() { prevented = true; }, stopPropagation() { stopped = true; } };
  const path = [];
  for (let at = target; at; at = at.parent) path.push(at);
  const captures = (node, fn) => CAPTURED.has(node) && CAPTURED.get(node).has(fn);
  const run = (node, phase) => { for (const fn of (node.listeners.keydown || []).slice()) if (phase === "target" || captures(node, fn) === (phase === "capture")) fn(event); };
  const steps = [...path.slice(1).reverse().map((node) => [node, "capture"]), [target, "target"], ...path.slice(1).map((node) => [node, "bubble"])];
  for (const [node, phase] of steps) { run(node, phase); if (stopped) return { reached: false, prevented }; }
  if (after) after(event);
  return { reached: true, prevented };
}
"""


def drive(tmp_path: Path, body: str, *, agent: str = PLANNING, answers: dict | None = None, plant: str = "null", cannot: list | None = None,
          gaps: dict | None = None, setup: str = "") -> dict:
    """Mount the drawer of `agent` over the fake client and run `body`, which fills `out`; `plant` is a JavaScript function (api, answers) => client;
    `gaps`, the answers of the routes the service does not have yet (none: the client has no function for them); `setup`, code run before the mount."""
    consts = {"DATA": answers or data(), "PID": PID, "AGENT": agent, "WRITES": WRITES, "CANNOT": cannot or [], "GAPS": gaps}
    head = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in consts.items()) + f"const PLANT = {plant};\n" + setup
    script = HARNESS.replace('import * as routes from "@JS@/app/routes.js";\n', 'import * as routes from "@JS@/app/routes.js";\n' + head, 1)
    return run_node(tmp_path, script + body + "\nconsole.log(JSON.stringify(out));\n")


@needs_node
def test_the_drawer_stands_in_the_frame_it_is_given_and_leaves_it_on_dispose(tmp_path):
    o = drive(tmp_path, r"""
out.inOverlay = frame.overlay.children[0] === drawer();
out.label = drawer().attrs["aria-label"];
out.reads = calls.filter((c) => !WRITES.includes(c[0])).map((c) => c[0]).sort();
out.writes = writes();
mounted.dispose();
out.after = frame.overlay.children.length;
""")
    assert o["inOverlay"] is True and o["label"] == "Reception, agent drawer, Now"
    assert o["reads"] == sorted(["agents", "conversation", "pending", "profile", "status"]), "the drawer's reads, each once (a client with no gap function)"
    assert o["writes"] == [], "opening the drawer sends nothing"
    assert o["after"] == 0, "disposed, the drawer leaves the frame's drawer place"


@needs_node
def test_resume_sends_nothing_and_opens_the_settings_tab_with_the_wider_modes(tmp_path):
    agent = OTHER
    o = drive(tmp_path, r"""
const at = mark();
out.head = byText(drawer(), "Resume") !== null;
byText(drawer(), "Resume").click();
await settle();
mounted.update(ctx());
out.calls = since(at);
out.gone = gone.slice();
out.selected = Array.from(drawer().querySelectorAll('[role="tab"]')).filter((t) => t.attrs["aria-selected"] === "true").map((t) => t.textContent);
out.text = body().textContent;
""", agent=agent, answers=data(agents=with_agent(agent, mode="stopped")))
    assert o["head"] is True, "a stopped agent's head offers Resume"
    assert o["calls"] == [], "Resume sends nothing and reads nothing (agents REQ-80)"
    assert o["selected"] == ["Settings"], "Resume opens the Settings tab, on the Mode section"
    assert o["gone"] == [f"#/p/{PID}/agent/{agent}"]
    row = next(a for a in AGENTS["agents"] if a["name"] == agent)
    assert "A wider mode is set in the terminal, not on this page." in o["text"]
    for wider in row["wider"]:
        assert wider["command"] in o["text"], "the wider modes are the service's commands to copy"


@needs_node
def test_the_mode_section_offers_and_sends_only_the_narrower_modes_and_pause_is_stopped(tmp_path):
    agent = OTHER
    top = MODES[-1]
    o = drive(tmp_path, r"""
await tab("Settings");
const group = labelled(drawer(), "Narrower modes")[0];
out.offered = buttons(group).map((b) => b.textContent);
out.sent = [];
for (const word of out.offered) {
  const at = mark();
  byText(labelled(drawer(), "Narrower modes")[0], word).click();
  await settle();
  out.sent.push(since(at).filter((c) => WRITES.includes(c[0])));
}
const at = mark();
byText(drawer(), "Pause").click();
await settle();
out.pause = since(at).filter((c) => WRITES.includes(c[0]));
""", agent=agent, answers=data(agents=with_agent(agent, mode=top)))
    assert o["offered"] == narrower(top), "the controls are the modes below the agent's own, the nearest first"
    assert o["sent"] == [[["setMode", PID, agent, word]] for word in narrower(top)], "each sends set-mode with its own word, and nothing else"
    assert o["pause"] == [["setMode", PID, agent, "stopped"]], "Pause is set-mode with stopped"


@needs_node
def test_a_stopped_agent_offers_no_mode_and_pause_is_not_drawn(tmp_path):
    agent = OTHER
    o = drive(tmp_path, r"""
await tab("Settings");
out.group = labelled(drawer(), "Narrower modes").length;
out.pause = byText(drawer(), "Pause");
out.writes = writes();
""", agent=agent, answers=data(agents=with_agent(agent, mode="stopped")))
    assert o["group"] == 0 and o["pause"] is None and o["writes"] == []


CHAT = r"""
await tab("Chat");
out.text = body().textContent;
const field = drawer().querySelector(".wb-blk-agd-composer").querySelector("textarea");
field.value = "Please check the pricing page.";
(field.listeners.input || []).forEach((fn) => fn({}));
const at = mark();
drawer().querySelector(".wb-blk-agd-composer").querySelector("button").click();
await settle();
out.sent = since(at).filter((c) => WRITES.includes(c[0]));
out.left = field.value;
"""


@needs_node
def test_the_chat_of_an_agent_other_than_the_planning_agent_sends_to_its_own_conversation(tmp_path):
    for name in [n for n in NAMES if n != PLANNING]:
        o = drive(tmp_path, "out.reads = calls.filter((c) => c[0] === 'conversation');\n" + CHAT, agent=name)
        assert o["sent"] == [["say", PID, "Please check the pricing page.", {"conversation": f"agent:{name}"}]], f"{name}: `say` in its own conversation (G-32)"
        assert o["reads"] == [["conversation", PID, {"conversation": f"agent:{name}"}]], f"{name}: the chat reads the agent's own conversation, once"
        assert o["left"] == ""


@needs_node
def test_opening_the_drawer_reads_each_of_its_reads_once_and_draws_the_gap_parts(tmp_path):
    o = drive(tmp_path, r"""
out.reads = calls.filter((c) => !WRITES.includes(c[0])).map((c) => c[0]).sort();
out.now = body().textContent;
await tab("Profile");
out.profile = body().textContent;
await tab("Settings");
out.settings = body().textContent;
out.after = calls.filter((c) => !WRITES.includes(c[0])).length;
""", agent=OTHER, gaps=GAPS)
    assert o["reads"] == sorted(["agents", "conversation", "pending", "profile", "status", *GAPS]), "every read once; a tab click reads nothing again"
    assert o["after"] == len(o["reads"])
    assert "writing" in o["now"] and "docs/a.md" in o["now"] and NOT_AVAILABLE not in o["now"]
    assert GAPS["memories"]["items"][0]["text"] in o["profile"] and "Answer a question about sizes." in o["profile"]
    assert "open-pull-request" in o["settings"] and "The page and the terminal" in o["settings"] and "$0.10 to $0.42" in o["settings"]
    assert NOT_AVAILABLE not in o["profile"] + o["settings"]


ERASE = r"""
import { FakeNode } from "@FAKE@";
// the fake document sends no event up: here an event goes up the parents, as the browser's does, so that the mount hears a cancelled dialog
FakeNode.prototype.dispatchEvent = function (event) {
  for (let at = this; at; at = at.parent) for (const fn of (at.listeners[event.type] || [])) fn(event);
  return true;
};
await tab("Profile");
const dialog = () => Array.from(frame.el.querySelectorAll("dialog")).filter((d) => d.open)[0] || null;
const dialogButton = (word) => byText(dialog(), word);
const memorySave = () => buttons(body()).filter((b) => b.textContent === "Save").pop();     // the Profile section has a Save of its own, first
"""


@needs_node
def test_memory_erase_and_edit_send_the_hash_of_the_item_drawn_and_a_cancelled_dialog_stays_gone(tmp_path):
    items = [m for m in GAPS["memories"]["items"] if m["state"] == "live"]
    o = drive(tmp_path, ERASE + r"""
labelled(drawer(), "Erase memory")[0].click();
await settle();
out.opened = Boolean(dialog());
mounted.update(ctx());          // a redraw (a reload, the route) keeps the dialog standing
await settle();
out.kept = Boolean(dialog());
dialogButton("Cancel").click();
await settle();
mounted.update(ctx());
await settle();
out.cancelled = { open: Boolean(dialog()), writes: writes() };
labelled(drawer(), "Erase memory")[1].click();
await settle();
dialogButton("Erase").click();
await settle();
out.erased = writes();
labelled(drawer(), "Edit memory")[0].click();
await settle();
const area = Array.from(body().querySelectorAll("textarea")).pop();      // the Profile text first, then the memory in edit
out.editText = area.value;
area.value = "Check a change on a phone and a tablet.";
memorySave().click();
await settle();
out.edited = writes().slice(1);
byText(body(), "Erase the chat with " + AGENT).click();
await settle();
out.chatDialog = dialog() ? dialog().textContent : "";
const box = dialog().querySelector("input");
box.checked = true;
dialogButton("Erase").click();
await settle();
out.chat = writes().slice(2);
""", agent=OTHER, gaps=GAPS)
    assert o["opened"] and o["kept"], "the erase dialog stays open across a redraw"
    assert o["cancelled"] == {"open": False, "writes": []}, "a cancelled dialog sends nothing and a redraw does not stand it up again"
    assert o["erased"] == [["memoryErase", PID, OTHER, items[1]["id"], items[1]["sha256"]]], "Erase sends the drawn item's hash"
    assert o["editText"] == items[0]["text"]
    assert o["edited"] == [["memoryEdit", PID, OTHER, items[0]["id"], "Check a change on a phone and a tablet.", items[0]["sha256"]]], \
        "a save sends the drawn item's hash as its base"
    assert "1 memory was made from it" in o["chatDialog"]
    assert o["chat"] == [["threadErase", PID, OTHER, {"withMemories": True}]], "the chat's erase, with the memories made from it when the box is checked"


@needs_node
def test_a_refused_memory_save_says_the_services_sentence_in_the_editor(tmp_path):
    refused = "The memory changed since it was read."
    plant = "(api) => ({ ...api, memoryEdit: () => Promise.reject(new Error(" + json.dumps(refused) + ")) })"
    o = drive(tmp_path, ERASE + r"""
labelled(drawer(), "Edit memory")[0].click();
await settle();
memorySave().click();
await settle();
out.text = body().textContent;
out.editing = body().querySelectorAll("textarea").length === 2;     // the Profile text and the memory still in edit
""", agent=OTHER, gaps=GAPS, plant=plant)
    assert refused in o["text"] and o["editing"], "the refusal is said over the editor, which stays open"


@needs_node
def test_the_planning_agents_chat_sends_the_project_conversation(tmp_path):
    o = drive(tmp_path, CHAT, agent=PLANNING)
    assert o["sent"] == [["say", PID, "Please check the pricing page."]], "the planning agent's chat is `say`, the project conversation (D-10)"
    assert o["left"] == "", "a message the service took leaves the composer empty"
    for message in CONVERSATION["messages"]:
        assert message["text"].split("\n")[0] in o["text"]


@needs_node
def test_a_refused_settings_write_says_the_services_sentence_in_the_mode_section(tmp_path):
    agent = OTHER
    top = MODES[-1]
    refused = "The service's own sentence of the refusal."
    plant = "(api) => ({ ...api, setMode: () => Promise.reject(new Error(" + json.dumps(refused) + ")) })"
    o = drive(tmp_path, r"""
await tab("Settings");
byText(labelled(drawer(), "Narrower modes")[0], labelled(drawer(), "Narrower modes")[0].querySelector("button").textContent).click();
await settle();
out.text = body().textContent;
""", agent=agent, answers=data(agents=with_agent(agent, mode=top)), plant=plant)
    assert refused in o["text"], "the refusal is said under the mode's line, in the service's words"


@needs_node
def test_picking_a_model_row_sends_nothing_and_only_the_fix_press_sends_it_once(tmp_path):
    agent = OTHER
    row = next(a for a in AGENTS["agents"] if a["name"] == agent)
    target = next(c["model"] for c in row["model_commands"] if c["model"] not in ("auto", "default"))
    o = drive(tmp_path, r"""
await tab("Settings");
const radio = (id) => Array.from(drawer().querySelectorAll("input")).filter((i) => i.attrs["aria-label"] === id)[0];
const at = mark();
// the arrow keys move the check through the rows, and each move fires the row's change
for (const id of ["auto", "default, auto", TARGET]) { (radio(id).listeners.change || []).forEach((fn) => fn({})); await settle(); }
out.picked = since(at).filter((c) => WRITES.includes(c[0]));
out.text = body().textContent;
const press = mark();
const fix = byText(drawer(), "Fix " + TARGET);
out.button = fix !== null;
if (fix) { fix.click(); fix.click(); }
await settle();
out.sent = since(press).filter((c) => WRITES.includes(c[0]));
out.after = byText(drawer(), "Fix " + TARGET) !== null;
""".replace("TARGET", json.dumps(target)), agent=agent)
    assert o["picked"] == [], "picking a row, by a click or an arrow key, sends nothing"
    assert o["button"] and "the project then waits until you accept it in the terminal with accept-config" in o["text"]
    assert o["sent"] == [["setModel", PID, agent, target]], "the Fix press sends set-model once, with the picked model"
    assert o["after"] is False, "after the write the fixed row is drawn again, with no button"



@needs_node
def test_a_field_with_typed_text_keeps_escape_and_an_empty_one_lets_the_drawer_close(tmp_path):
    """B2: the chat's composer holding typed text keeps Escape (layers.keepsEscape, the plan's section 2.3): the drawer stays open, the draft stays and the
    shell is not told; with the composer empty, Escape closes the drawer and is marked used, so the shell closes no second layer."""
    o = drive(tmp_path, r"""
await tab("Chat");
const field = drawer().querySelector(".wb-blk-agd-composer").querySelector("textarea");
const shell = [];
field.value = "A message not sent yet";
(field.listeners.input || []).forEach((fn) => fn({}));
out.typed = pressKey(field, "Escape", (e) => shell.push(e.defaultPrevented));
out.typedGone = gone.slice();
out.draft = field.value;
out.open = Boolean(drawer());
field.value = "";
out.empty = pressKey(field, "Escape", (e) => shell.push(e.defaultPrevented));
out.emptyGone = gone.slice();
out.shell = shell;
""", setup=PRESS)
    assert o["typed"] == {"reached": False, "prevented": False} and o["typedGone"] == [], "a typed draft keeps Escape: nothing closes"
    assert o["draft"] == "A message not sent yet" and o["open"] is True, "the draft stays in the composer and the drawer stays open"
    assert o["empty"]["reached"] is True and o["emptyGone"] == ["close"], "an empty composer lets Escape close the drawer"
    assert o["shell"] == [True], "the drawer's own close marks the press used: the shell closes no second layer"


@needs_node
def test_a_failed_say_job_with_a_numeric_id_is_followed_and_puts_the_line_back_as_not_sent(tmp_path):
    """B4: the service gives a job's id as a number (`{job: 7}`); the drawer follows it as the feed does, and a job that ends failed puts the line back
    among the unsent ones, drawn as "not sent"."""
    plant = r"""(api) => {
  api.pollJob = (id) => { calls.push(["pollJob", id]); return Promise.resolve({ job: id, state: "failed", error: { message: "The model call failed." } }); };
  return { ...api, say: (...args) => { calls.push(["say", ...args]); return Promise.resolve({ job: 7, state: "running" }); } };
}"""
    o = drive(tmp_path, r"""
await tab("Chat");
const field = drawer().querySelector(".wb-blk-agd-composer").querySelector("textarea");
field.value = "Please check the pricing page.";
(field.listeners.input || []).forEach((fn) => fn({}));
drawer().querySelector(".wb-blk-agd-composer").querySelector("button").click();
await settle();
mounted.update(ctx());
await settle();
out.polls = calls.filter((c) => c[0] === "pollJob");
out.left = field.value;
out.text = body().textContent;
""", agent=OTHER, plant=plant)
    assert o["polls"] == [["pollJob", "7"]], "the numeric job id is followed, as text"
    assert o["left"] == "", "the composer was cleared when the service took the line"
    assert "Please check the pricing page." in o["text"] and "not sent" in o["text"], "the failed job puts the line back, drawn as not sent"
    assert "The model call failed." in o["text"], "the failed job's sentence is said under the chat"


@needs_node
def test_a_page_that_may_not_say_draws_no_composer_and_says_the_withheld_line(tmp_path):
    o = drive(tmp_path, r"""
await tab("Chat");
out.composer = drawer().querySelector(".wb-blk-agd-composer") !== null;
out.text = body().textContent;
out.sent = writes();
""", agent=PLANNING, cannot=["say"])
    assert o["composer"] is False and "The project's settings do not allow this on the page: say." in o["text"] and o["sent"] == []


@needs_node
def test_a_typed_decision_command_is_not_sent_and_the_chat_says_where_decisions_are_taken(tmp_path):
    o = drive(tmp_path, CHAT.replace("Please check the pricing page.", "/approve 12"), agent=PLANNING)
    assert o["sent"] == [], "a decision is taken on its card, never by a typed line"
    assert o["left"] == "/approve 12", "the draft stays"
    o = drive(tmp_path, CHAT.replace("Please check the pricing page.", "/approved is a word I like") + "out.text = body().textContent;\n", agent=PLANNING)
    assert o["sent"] == [["say", PID, "/approved is a word I like"]], "only the command itself is refused"


@needs_node
def test_a_typed_decision_line_says_decide_on_the_card(tmp_path):
    o = drive(tmp_path, CHAT.replace("Please check the pricing page.", "  /Release 4") + "await settle();\nout.text = body().textContent;\n", agent=PLANNING)
    assert o["sent"] == [] and "Decisions are taken on their card, in the inbox." in o["text"]


# The draft read back as code points: U+0085 and the like break the line the harness reads its answer from.
ESCAPED = 'out.left = Array.from(field.value).map((c) => c.charCodeAt(0).toString(16).padStart(4, "0")).join(" ");\n'


def escaped(text: str) -> str:
    return " ".join(f"{ord(c):04x}" for c in text)


@needs_node
def test_a_typed_decision_is_refused_as_the_service_parser_reads_it(tmp_path):
    """m1: the service turns C0 controls and DEL into a space and strips U+0085 (ops_core._text) before parse_chat; the page refuses what it would run.
    A full-width slash and a zero-width character before the slash are no commands to parse_chat (the word must start with "/"): they are sent."""
    for text in ["\u0001/approve 12", "\u0000/approve 12", "\u001b/release 4", "\u007f/approve 12", "\u0085/approve 12", "/approve\u000012", "/approve\u001f12",
                 "\n/approve 12"]:
        o = drive(tmp_path, CHAT.replace("Please check the pricing page.", json.dumps(text)[1:-1]) + ESCAPED, agent=PLANNING)
        assert o["sent"] == [] and o["left"] == escaped(text), f"refused, draft kept: {text!r}"
    for text in ["\uff0fapprove 12", "\u200b/approve 12"]:
        o = drive(tmp_path, CHAT.replace("Please check the pricing page.", json.dumps(text)[1:-1]), agent=PLANNING)
        assert o["sent"] == [["say", PID, text]], f"not a command to the service, so sent: {text!r}"


@needs_node
def test_every_blank_the_service_reads_after_a_command_is_one_the_page_refuses_a_decision_over(tmp_path):
    """#1435: the service reads a command word ended by any blank of `typed_command.BLANK`; the page must call each of them a blank too, or it would send as a sentence a
    line the service runs as a decision. The list is built from the pattern itself, so the two cannot drift apart."""
    blanks = [c for c in map(chr, range(0x110000)) if typed_command.BLANK.fullmatch(c)]
    assert {"\n", "\u00a0", "\u2028"} <= set(blanks), "the list holds the blanks of the issue"
    lines = [f"/APPROVE{blank}12" for blank in blanks]
    script = 'import { typedDecision } from "@JS@/app/models/drawer.js";\n' + f"console.log(JSON.stringify({{ out: {json.dumps(lines)}.map(typedDecision) }}));\n"
    assert run_node(tmp_path, script)["out"] == ["approve"] * len(lines)


@needs_node
def test_a_say_refused_at_the_post_says_the_services_sentence_and_puts_the_line_back(tmp_path):
    """m2: the POST itself is refused (HTTP 409 or 412): the sentence is said under the chat and the line is drawn as not sent."""
    refused = "Say is turned off for this project."
    plant = "(api) => ({ ...api, say: () => Promise.reject(new Error(" + json.dumps(refused) + ")) })"
    o = drive(tmp_path, CHAT + "await settle();\nout.text = body().textContent;\n",
              agent=PLANNING, plant=plant)
    assert refused in o["text"] and "Please check the pricing page." in o["text"] and "not sent" in o["text"]


@needs_node
def test_show_tab_opens_the_tab_of_the_agent_it_holds_and_sends_nothing(tmp_path):
    o = drive(tmp_path, r"""
const at = mark();
const selected = () => Array.from(drawer().querySelectorAll('[role="tab"]')).filter((t) => t.attrs["aria-selected"] === "true").map((t) => t.textContent);
out.before = selected();
out.other = mounted.showTab("nobody-here", "Settings");
out.afterOther = selected();
out.settings = mounted.showTab(AGENT, "Settings");
out.afterSettings = selected();
out.profile = mounted.showTab(AGENT, "Profile");
out.afterProfile = selected();
out.empty = mounted.showTab("", "Settings");
out.calls = since(at).filter((c) => WRITES.includes(c[0]));
out.gone = gone.slice();
""")
    assert o["before"] == ["Now"] and o["other"] is False and o["afterOther"] == ["Now"], "a drawer that does not hold the agent answers false and changes nothing"
    assert o["settings"] is True and o["afterSettings"] == ["Settings"] and o["profile"] is True and o["afterProfile"] == ["Profile"], "the tour's tab is shown by name"
    assert o["empty"] is False
    assert o["calls"] == [] and o["gone"] == [], "showing a tab sends nothing and opens no route"


# --- a chat answer that names a decision opens its card ----------------------------------------------------------------------------------------

LANGUAGES = [{}, {"language": "pt-BR"}]
KINDS = ["plan", "question", "review", "effect", "acceptance", "your_document"]


def card(number: int, kind: str, **more) -> dict:
    return {"id": number, "task_id": 3, "run_id": 4, "kind": kind, "title": "Post the launch note", "body": "Text.", **more}


def read_reply(out: dict, cfg: dict) -> str:
    return ops_natural._render("pending", out, cfg, "page")


def ids_of(tmp_path: Path, texts: list) -> list:
    return run_node(tmp_path, 'import { decisionIdsOf } from "@JS@/app/models/chat-decisions.js";\n'
                    f"console.log(JSON.stringify({json.dumps(texts)}.map((t) => decisionIdsOf(t))));\n")


@needs_node
def test_the_answer_that_names_a_decision_is_read_in_every_form_the_runtime_writes(tmp_path):
    cases = []
    for cfg in LANGUAGES:
        def cut(number):
            return phrases.text("NAT_KEPT_CUT", cfg, id=number)
        rows = [card(n + 2, kind) for n, kind in enumerate(KINDS)]
        listed = read_reply({"pending": rows}, cfg)
        cases += [
            (f"{read_reply(card(5, 'effect'), cfg)}\n{cut(5)}", [5]),
            (f"Anything said before.\n{cut(12)}", [12]),
            (listed, [r["id"] for r in rows]),
            (f"{listed}\n{cut(5)}", [r["id"] for r in rows]),
            (f"{read_reply({'pending': rows[:2]}, cfg)}\n{cut(9)}\n{cut(11)}", [2, 3]),
        ]
        cases += [(read_reply(card(7, kind), cfg), [7]) for kind in KINDS]
        cases.append((read_reply({"id": 8, "kind": "plan", "title": "A plan"}, cfg), [8]))
    cases += [(json.dumps(card(4, "question"), indent=2), [4]), (json.dumps({"pending": [card(4, "question"), card(9, "plan")]}), [4, 9]),
              (json.dumps({"pending": [card(4, "question"), card(4, "question")]}), [4])]
    for (text, wanted), got in zip(cases, ids_of(tmp_path, [t for t, _ in cases])):
        assert got == wanted, text


@needs_node
def test_a_number_in_any_other_answer_opens_no_card(tmp_path):
    texts = ["2 tasks are running.\n#2 is the slowest.", "Request 1 is open: see decision 1.", "#3 question from the assistant: which one?",
             "#1 plan: Move the guides\nThat is all.", "id: 1\nname: something", "id: 1\nkind: note", "The kind: plan\nid: 1", '{"id": 1', '{"id": "1", "kind": "plan"}',
             '{"id": 1, "kind": "note"}', '{"pending": []}', '{"pending": [{"id": 1}]}', "[1]", "null", "",
             "Some of the text of decision 3 is left out here. Open decision 4 to see it whole.",
             f"{phrases.text('NAT_KEPT_CUT', {}, id=3)}\nAnd more."]
    for text, got in zip(texts, ids_of(tmp_path, texts)):
        assert got == [], text


ANSWER_CHAT = {"messages": [
    {"id": 1, "role": "user", "author": "person", "text": "#1 plan: a line the person typed", "created_at": "2026-10-01T08:00:00Z"},
    {"id": 2, "role": "assistant", "author": PLANNING, "text": "#1 plan: Move the guides\n#99 question: Gone already", "created_at": "2026-10-01T08:01:00Z"},
    {"id": 3, "role": "assistant", "author": PLANNING, "text": "#99 question: Gone already", "created_at": "2026-10-01T08:02:00Z"},
]}


@needs_node
def test_an_answer_about_an_open_decision_carries_its_row_and_a_closed_one_carries_none(tmp_path):
    # the decision belongs to another agent than the one whose chat is read: every open decision of the project can be named
    theirs = {"pending": [{**r, "agent": OTHER} if r["id"] == 1 else r for r in PENDING["pending"]]}
    o = drive(tmp_path, r"""
await tab("Chat");
const rows = () => Array.from(drawer().querySelectorAll(".wb-blk-agd-msg")).map((m) => m.querySelectorAll("button").map((b) => [b.textContent, b.getAttribute("aria-label")]));
out.rows = rows();
const at = mark();
drawer().querySelectorAll(".wb-blk-agd-msg").map((m) => m.querySelector("button")).filter(Boolean)[0].click();
await settle();
out.gone = gone.slice();
out.writes = since(at).filter((c) => WRITES.includes(c[0]));
""", answers=data(conversation=ANSWER_CHAT, pending=theirs))
    first = next(r for r in PENDING["pending"] if r["id"] == 1)
    person, open_one, closed_one = o["rows"]
    assert person == [] and closed_one == [], "the person's line and a closed decision draw no row"
    named = f"#1 \u00b7 {first['title']}"
    assert open_one == [[f"{first['kind']}{named}", f"{first['kind']} {named}"]], "the row shows the decision's number, with its kind in its name, and no age"
    assert o["gone"] == [f"#/p/{PID}/card/1"] and o["writes"] == [], "the press opens the card and decides nothing"


@needs_node
def test_the_drawer_of_a_project_not_accepted_says_so_and_never_loads(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import { drawerOf } from "@JS@/app/models/drawer.js";
import { panelStateOf } from "@JS@/app/models/panel-state.js";
import { createAgentDrawer } from "@JS@/blocks/agent-drawer.js";
const none = { value: null, error: null, loaded: false };
const built = drawerOf({ project: "3f9a1c07d2b4", agent: "planning", said: panelStateOf({ state: "not-accepted" }, [{}]), now: new Date(), agents: none, status: none, pending: none, memory: {} });
const drawer = createAgentDrawer({ href: () => "#" });
drawer.set(built.drawer);
console.log(JSON.stringify({ state: built.drawer.state, text: drawer.el.textContent, busy: drawer.el.attrs["aria-busy"] || null }));
""")
    assert out["state"] == "closed" and out["busy"] is None and "Loading" not in out["text"]
    assert "This project's settings wait to be accepted. Until then its agents do not work." in out["text"]


@needs_node
def test_receptions_empty_chat_says_what_to_write(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import { chatSection } from "@JS@/blocks/agent-chat.js";
console.log(JSON.stringify({ reception: chatSection([], { name: "Reception", reception: true }, {}).textContent, other: chatSection([], { name: "Ada" }, {}).textContent }));
""")
    assert out["reception"].endswith("Nothing was asked here yet. Write to Reception what you need.")
    assert out["other"].endswith("No message with Ada yet.")


@needs_node
def test_receptions_invitation_comes_when_the_conversation_answers_empty(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import { createAgentDrawer } from "@JS@/blocks/agent-drawer.js";
const drawer = createAgentDrawer({ href: () => "#" });
const model = (chat) => ({ state: "ready", agent: { name: "planning", role: "Reception", state: "idle", reception: true }, tab: "Chat", chat });
drawer.set(model({ messages: [], lane: null, unread: true }));
const before = drawer.el.textContent;
drawer.set(model({ messages: [], lane: null }));
console.log(JSON.stringify({ before, after: drawer.el.textContent }));
""")
    assert "Nothing was asked here yet." not in out["before"] and "Nothing was asked here yet. Write to Reception what you need." in out["after"]


SAID_TWICE = r"""
import { chatOf } from "@JS@/app/models/drawer.js";
const read = (messages) => ({ value: { conversation: "project", messages } });
const person = (id, text) => ({ id, role: "user", text });
const seen = (chat) => chat.messages.map((m) => [m.from, m.text, m.status || null]);
"""


@needs_node
def test_a_line_the_service_kept_and_could_not_answer_is_drawn_once(tmp_path):
    out = run_node(tmp_path, SAID_TWICE + r"""
const kept = chatOf("planning", read([person(4, "Check the page.")]), [{ text: "  Check the page. ", after: 3 }]);
const answered = chatOf("planning", read([person(4, "Check the page."), { id: 5, role: "assistant", text: "Done." }]), [{ text: "Check the page.", after: 3 }]);
const two = chatOf("planning", read([person(4, "Check the page.")]), [{ text: "Check the page.", after: 3 }, { text: "Check the page.", after: 3 }]);
console.log(JSON.stringify({ kept: seen(kept), answered: seen(answered), two: seen(two) }));
""")
    assert out["kept"] == [["person", "Check the page.", "not answered"]]
    assert out["answered"] == [["person", "Check the page.", None], ["agent", "Done.", None], ["person", "Check the page.", "not sent"]], "an answered line is another one"
    assert out["two"] == [["person", "Check the page.", "not answered"], ["person", "Check the page.", "not sent"]], "each stored line answers for one"


@needs_node
def test_an_older_line_with_the_same_words_does_not_hide_a_line_not_sent(tmp_path):
    out = run_node(tmp_path, SAID_TWICE + r"""
console.log(JSON.stringify(seen(chatOf("planning", read([person(4, "Check the page.")]), [{ text: "Check the page.", after: 4 }]))));
""")
    assert out == [["person", "Check the page.", None], ["person", "Check the page.", "not sent"]]


@needs_node
def test_a_state_with_no_known_start_is_the_word_alone(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import { stateLine } from "@JS@/blocks/agent-now.js";
console.log(JSON.stringify([stateLine("working", "").textContent, stateLine("working", "3 min").textContent]));
""")
    assert out == ["Working", "Working for 3 min"]


@needs_node
def test_a_failed_line_sent_between_another_line_and_its_answer_is_drawn_once(tmp_path):
    out = run_node(tmp_path, SAID_TWICE + r"""
const said = [person(4, "First line."), person(5, "Second line."), { id: 6, role: "assistant", text: "Done." }];
console.log(JSON.stringify(seen(chatOf("planning", read(said), [{ text: "Second line.", after: 3 }]))));
""")
    assert out == [["person", "First line.", None], ["person", "Second line.", "not answered"], ["agent", "Done.", None]]


@needs_node
def test_a_refused_line_pressed_again_is_never_said_as_not_answered_while_it_is_on_its_way(tmp_path):
    plant = r"""(api, answers) => {
  let tries = 0;
  api.pollJob = () => new Promise(() => {});
  return { ...api, say: (p, text) => {
    calls.push(["say", p, text]);
    tries += 1;
    if (tries === 1) return Promise.reject(new Error("Not now."));
    answers.conversation.messages.push({ id: 9001, role: "user", text });
    return Promise.resolve({ job: 7, state: "running" });
  } };
}"""
    answers = data()
    answers["conversation"] = {**answers["conversation"], "messages": []}
    out = drive(tmp_path, CHAT + r"""
await settle();
field.value = "Please check the pricing page.";
(field.listeners.input || []).forEach((fn) => fn({}));
drawer().querySelector(".wb-blk-agd-composer").querySelector("button").click();
await settle();
await reads.reload("retry");
await settle();
mounted.update(ctx());
await settle();
out.text = body().textContent;
out.states = Array.from(drawer().querySelectorAll(".wb-blk-agd-msg-state")).map((n) => n.textContent);
out.presses = calls.filter((c) => c[0] === "say").length;
""", agent=PLANNING, plant=plant, answers=answers)
    assert out["presses"] == 2
    assert out["text"].count("Please check the pricing page.") == 1, "the line on its way alone: the same words taken are the refused line sent again (W2-182)"
    assert "not answered" not in out["states"] and "not sent" not in out["states"], out["states"]


@needs_node
def test_the_empty_chats_sentence_is_gone_as_soon_as_a_line_is_on_its_way(tmp_path):
    plant = r"""(api) => { api.pollJob = () => new Promise(() => {});
  return { ...api, say: (...args) => { calls.push(["say", ...args]); return Promise.resolve({ job: 7, state: "running" }); } }; }"""
    answers = data()
    answers["conversation"] = {**answers["conversation"], "messages": []}
    out = drive(tmp_path, CHAT + "await settle(); mounted.update(ctx()); await settle(); out.after = body().textContent;\n", agent=PLANNING, plant=plant, answers=answers)
    assert "Nothing was asked here yet." in out["text"] and "Nothing was asked here yet." not in out["after"], out["after"]


@needs_node
def test_a_reception_nobody_may_write_to_says_only_that_nothing_was_asked(tmp_path):
    answers = data()
    answers["conversation"] = {**answers["conversation"], "messages": []}
    out = drive(tmp_path, 'await tab("Chat"); out.text = body().textContent;\n', agent=PLANNING, cannot=["say"], answers=answers)
    assert "Nothing was asked here yet." in out["text"] and "Write to Reception" not in out["text"]


@needs_node
def test_a_link_to_write_puts_the_focus_in_the_message_field(tmp_path):
    out = drive(tmp_path, r"""
let focused = null;
const real = document.createElement;
out.shown = mounted.showTab(AGENT, "Chat", true);
await settle();
const field = drawer().querySelector(".wb-blk-agd-composer").querySelector("textarea");
out.focused = document.activeElement === field;
""", agent=PLANNING)
    assert out == {"shown": True, "focused": True}


@needs_node
def test_a_line_not_sent_leaves_an_older_line_with_the_same_words_as_it_was(tmp_path):
    answers = data()
    answers["conversation"] = {**answers["conversation"], "messages": [{"id": 4, "role": "user", "text": "Please check the pricing page."}]}
    out = drive(tmp_path, CHAT + r"""
await settle(); mounted.update(ctx()); await settle();
out.states = Array.from(drawer().querySelectorAll(".wb-blk-agd-msg-state")).map((n) => n.textContent);
""", agent=PLANNING, answers=answers, plant='(api) => ({ ...api, say: () => Promise.reject(new Error("Not now.")) })')
    assert out["states"] == ["not sent"], "the line that was already there stays as it was: the newest line at the press is remembered"


@needs_node
def test_the_drawer_obeys_the_projects_own_word_that_its_settings_are_not_accepted(tmp_path):
    answers = data()
    answers["projects"] = copy.deepcopy(answers["projects"])
    for entry in answers["projects"]["projects"]:
        entry["config"] = {**(entry.get("config") or {}), "accepted": False}
    out = drive(tmp_path, "out.text = drawer().textContent;\n", answers=answers)
    assert "This project's settings wait to be accepted." in out["text"], out["text"][:200]


@needs_node
def test_a_conversation_still_being_read_claims_nothing_and_a_failed_read_says_so(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import { chatOf } from "@JS@/app/models/drawer.js";
import { chatSection } from "@JS@/blocks/agent-chat.js";
import { createAgentDrawer } from "@JS@/blocks/agent-drawer.js";
const agent = { name: "planning", role: "Reception", state: "idle", reception: true };
const reading = chatOf("planning", { value: null, error: null, loaded: false }, []);
const failed = chatOf("planning", { value: null, error: { status: 500, message: "" }, loaded: true }, []);
const drawer = createAgentDrawer({ href: () => "#" });
const text = (chat) => { drawer.set({ state: "ready", agent, tab: "Chat", chat }); return drawer.el.querySelector(".wb-blk-agd-body").textContent; };
console.log(JSON.stringify({ reading: text(reading), failed: text(failed), back: text(reading) }));
""")
    assert out == {"reading": "Loading the conversation...", "failed": "This could not be read.", "back": "Loading the conversation..."}, out


@needs_node
def test_nothing_is_said_to_one_who_may_not_write_before_the_conversation_is_read(tmp_path):
    out = run_node(tmp_path, SAID_TWICE + r"""
import { chatWith } from "@JS@/app/models/drawer.js";
const reading = chatOf("planning", { value: null, error: null, loaded: false }, []);
console.log(JSON.stringify([seen(chatWith(reading, null, "Withheld.", "Nothing was asked here yet.")), seen(chatWith(chatOf("planning", read([]), []), null, "Withheld.", "Nothing was asked here yet."))]));
""")
    assert out == [[["system", "Withheld.", None]], [["system", "Nothing was asked here yet.", None], ["system", "Withheld.", None]]]


@needs_node
def test_the_stored_line_at_the_next_presss_newest_answers_for_the_older_press(tmp_path):
    out = run_node(tmp_path, SAID_TWICE + r"""
console.log(JSON.stringify(seen(chatOf("planning", read([person(5, "Check the page.")]), [{ text: "Check the page.", after: 3, until: 5 }]))));
""")
    assert out == [["person", "Check the page.", "not answered"]]


@needs_node
def test_the_focus_asked_by_a_link_is_given_once_and_not_taken_back_at_the_next_draw(tmp_path):
    out = drive(tmp_path, r"""
mounted.showTab(AGENT, "Chat", true);
await settle();
const field = drawer().querySelector(".wb-blk-agd-composer").querySelector("textarea");
out.first = document.activeElement === field;
document.activeElement = null;
mounted.update(ctx()); await settle();
out.again = document.activeElement === field;
""", agent=PLANNING)
    assert out == {"first": True, "again": False}


@needs_node
def test_an_agents_task_with_a_nothing_code_says_nothing_to_do(tmp_path):
    status = copy.deepcopy(STATUS)
    first, second = [t for r in status["requests"] for t in r["tasks"]][:2]
    first.update({"state": "cancelled", "nothing_code": "no_reply"})
    second.update({"state": "cancelled", "agent": first["agent"]})
    consts = {"STATUS": status, "AGENTS": AGENTS, "PENDING": PENDING, "PROFILE": PROFILE, "CONVERSATION": CONVERSATION, "PID": PID, "NAME": owner(first)}
    body = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in consts.items()) + r"""
import * as D from "@JS@/app/models/drawer.js";
const read = (value) => ({ value, error: null, loaded: true });
const built = D.drawerOf({ project: PID, projectName: "shop", agent: NAME, now: new Date(), agents: read(AGENTS), status: read(STATUS), pending: read(PENDING),
  profile: read(PROFILE), conversation: read(CONVERSATION) });
console.log(JSON.stringify(built.drawer.now.tasks));
"""
    rows = {r["id"]: r["state"] for r in run_node(tmp_path, body)}
    assert rows[first["id"]] == "nothing to do" and rows[second["id"]] == "cancelled"
