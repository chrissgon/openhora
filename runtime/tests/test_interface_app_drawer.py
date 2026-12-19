"""Tests of the agent drawer's model and mount (`interface/js/app/models/drawer.js` and `interface/js/app/mount/drawer.js`, package C-3 of the new
interface): SCREEN-4 drawn from the service's answers, and its handlers wired to the client. The model is pure and runs under Node over the demo fixtures
(`interface/demo/fixtures/`, the real operations' answers that scripts/demo_fixtures.py writes); every name, id and count a case checks is read from those
files and worked out here in Python, never typed as a literal (the plan's section 6, rule 3b). The mount runs under Node over the kit's fake document, in
a computer frame, with the real read cache over a fake client that records every call: Resume sends nothing (agents REQ-80), the Mode section offers
only the narrower modes and sends only those, and the Chat tab of any agent but the planning agent sends nothing (D-15). The two exact-content guards of
the drawer (the consent and the profile, paths 5 and 6 of the plan's section 7.3) are in test_interface_app_approvals_consent.py and
test_interface_app_approvals_profile.py, over the harness of this file.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_drawer.py
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from test_interface_blocks import INTERFACE, needs_node, run_node

FIXTURES = INTERFACE / "demo" / "fixtures"
PLANNING = "planning"
MODES = ["stopped", "supervised", "milestones", "autonomous", "autonomous-with-policy"]
NOT_AVAILABLE = "This needs a newer openhora service."
WRITES = ["setMode", "setModel", "giveConsent", "profileSet", "profileAccept", "profileReject", "say"]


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
console.log(JSON.stringify(out));
"""


def model(tmp_path: Path) -> dict:
    consts = {"PID": PID, "NAMES": NAMES, "PLANNING": PLANNING, "AGENTS": AGENTS, "STATUS": STATUS, "PENDING": PENDING, "PROFILE": PROFILE,
              "CONVERSATION": CONVERSATION}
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
        assert d["now"]["timeline"] == {"days": [{"label": NOT_AVAILABLE, "entries": []}]}, "the timeline has no read yet (G-23)"
        assert d["profile"]["memory"] == {"items": [{"tomb": NOT_AVAILABLE}]}, "memory has no read yet (G-37)"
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
        if name == PLANNING:
            assert [m["id"] for m in chat] == [m["id"] for m in CONVERSATION["messages"]], "the planning agent's chat is the project conversation (D-10)"
            assert [m["from"] for m in chat] == [{"user": "person", "assistant": "agent"}.get(m["role"], "system") for m in CONVERSATION["messages"]]
        else:
            assert chat == [{"id": 0, "from": "system", "text": NOT_AVAILABLE}], "another agent's chat has no conversation yet (G-32, D-15)"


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
    assert absent["drawer"]["profile"]["profile"] == {"text": "TEMPLATE TEXT"} and absent["profile"] == {"base": "none", "proposal": None}, \
        "a profile not written yet starts from the template and saves over the base `none`"
    missing = o["missing"]
    assert missing["drawer"]["profile"]["profile"] == {"text": "", "error": NOT_AVAILABLE} and missing["profile"] is None, \
        "a profile read the service lacks draws the sentence and binds nothing"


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
import { settle } from "@FAKE@";
import { createReads } from "@JS@/app/reads.js";
import { createDesktopFrame } from "@JS@/screens/frame.js";
import { mount } from "@JS@/app/mount/drawer.js";
import * as routes from "@JS@/app/routes.js";
const answers = structuredClone(DATA);
const calls = [];
const reply = (v) => Promise.resolve(structuredClone(v));
const record = (name, value) => (...args) => { calls.push([name, ...args]); return reply(typeof value === "function" ? value(...args) : value); };
const api = {
  versions: () => reply({ projects: {} }), projects: () => reply(answers.projects), pollJob: (id) => reply({ job: id, state: "done" }),
  pending: record("pending", () => answers.pending), agents: record("agents", () => answers.agents), status: record("status", () => answers.status),
  profile: record("profile", () => answers.profile), conversation: record("conversation", () => answers.conversation),
  setMode: record("setMode", (p, n, mode) => ({ agent: n, mode, accepted: true })), setModel: record("setModel", {}), giveConsent: record("giveConsent", {}),
  profileSet: record("profileSet", {}), profileAccept: record("profileAccept", {}), profileReject: record("profileReject", {}),
  say: record("say", { job: "job-1", state: "done" }),
};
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


def drive(tmp_path: Path, body: str, *, agent: str = PLANNING, answers: dict | None = None, plant: str = "null", cannot: list | None = None) -> dict:
    """Mount the drawer of `agent` over the fake client and run `body`, which fills `out`; `plant` is a JavaScript function (api, answers) => client."""
    consts = {"DATA": answers or data(), "PID": PID, "AGENT": agent, "WRITES": WRITES, "CANNOT": cannot or []}
    head = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in consts.items()) + f"const PLANT = {plant};\n"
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
    assert o["inOverlay"] is True and o["label"] == f"{PLANNING}, agent drawer, Now"
    assert o["reads"] == sorted(["agents", "conversation", "pending", "profile", "status"]), "the drawer's reads, each once"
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
def test_the_chat_of_an_agent_other_than_the_planning_agent_sends_nothing(tmp_path):
    for name in [n for n in NAMES if n != PLANNING]:
        o = drive(tmp_path, CHAT, agent=name)
        assert o["sent"] == [], f"{name}: the Chat tab sends nothing until per-agent conversations land (D-15, G-32)"
        assert NOT_AVAILABLE in o["text"], f"{name}: the Chat tab draws the one sentence of a missing read"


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
