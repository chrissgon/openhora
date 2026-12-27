"""Tests of the setup guide's model and mount (package C-9 of the new interface, and MOCK): `interface/js/app/models/guide.js` and
`interface/js/app/mount/guide.js`, SCREEN-24 and FLOW-31.

The guide registers the project's setup read (`GET /projects/{p}/setup`, G-7, `api.setup`, answered by its mock until the service has it) and draws its
parts with the page's words (onboarding OPEN-1's recommended answer) and its lane; a read that failed, an older service's 404 among them, draws the
block's error state, Try again and no tab, never parts of its own (onboarding EDGE-6; the plan's D-4); a part's link opens the panel onboarding REQ-36
names. A part shows its tour button only when the tour model gives it steps (none is written yet, onboarding OPEN-1). The mount runs under Node over the
blocks' fake document, in a frame built as a base builds it (the prelude of `test_interface_app_settings.py`): the guide stands in the drawer's place on
a computer and in the bottom sheet on the phone; Try again asks the page's reads again; Close, Escape in it and the sheet going down close the route to
the building, once; a draw that changes nothing leaves its nodes alone; the route's end takes it away and lets the read go.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_guide.py
"""
from __future__ import annotations

import json
from pathlib import Path

from test_interface_app_settings import AGENTS, PID, mount_prelude, node
from test_interface_mocks import LIVE
from test_interface_blocks import needs_node

NAMES = [a["name"] for a in AGENTS["agents"]]
WORLD = "3f9a1c07d2b4"      # the mock world's Northwind site (interface/js/mocks/content.js)

# The page's client with its mocks on (this suite turns them off for its other tests), and a read cache that reads once per registration.
MOCKED = r"""
delete process.env.OPENHORA_MOCKS;
const { setToken } = await import("@JS@/token.js");
setToken("t".repeat(64));
const realApi = await import("@JS@/api.js");
const { MOCKS, WORLD, CHECKED } = await import("@JS@/mocks/index.js");
for (const n of @LIVE@) MOCKS[n] = n === "versions" ? CHECKED : WORLD;
const readies = [];
const reads = { use(key, fn, ...args) {
  calls.push(["use", key.read, ...args]);
  const st = { value: null, error: null, loaded: false };
  const ready = fn(...args).then((v) => { st.value = v; st.loaded = true; }, (e) => { st.error = { status: e.status, word: e.word, message: e.message, next: null }; st.loaded = true; });
  readies.push(ready);
  return { state: () => st, ready, release() { calls.push(["release", key.read]); } };
} };
""".replace("@LIVE@", json.dumps(sorted(LIVE)))


@needs_node
def test_the_guide_draws_its_error_state_when_the_setup_read_fails_and_links_open_their_panels(tmp_path):
    out = node(tmp_path, r"""
import { guideOf, linkHash, LINKS } from "@JS@/app/models/guide.js";
const PID = """ + json.dumps(PID) + r""";
const NAMES = """ + json.dumps(NAMES) + r""";
const agents = NAMES.map((name, i) => ({ name, hasProfile: i !== 1 }));
console.log(JSON.stringify({
  missing: guideOf(null), at: guideOf(null, "sources"), loading: guideOf({ value: null, error: null, loaded: false }),
  failed: guideOf({ value: null, error: { status: 500, word: "internal", message: "", next: null }, loaded: true }),
  links: LINKS, sources: linkHash(PID, "sources"), phone: linkHash(PID, "phone-pairing"), integrations: linkHash(PID, "integrations"),
  profiles: linkHash(PID, "profiles", agents), allHave: linkHash(PID, "profiles", NAMES.map((name) => ({ name, hasProfile: true }))),
  noAgent: linkHash(PID, "profiles", []), channels: linkHash(PID, "channels"), unknown: linkHash(PID, "agent-chains"), badProject: linkHash("nope", "sources"),
}));
""")
    assert out["missing"] == {"state": "error", "at": None} and out["at"] == {"state": "error", "at": "sources"}, \
        "no setup read registered: the guide's error state, never parts of its own"
    assert out["loading"]["state"] == "loading" and out["failed"]["state"] == "error", "a read that failed: Try again, no part"
    assert out["links"] == ["profiles", "sources", "phone-pairing", "integrations"]
    assert out["sources"] == f"#/p/{PID}/object/archive/sources", "the sources' link opens the Archive's panel (REQ-36)"
    assert out["phone"] == out["integrations"] == f"#/p/{PID}/control/connections", "the Phones section and the integrations, on Connections"
    assert out["profiles"] == f"#/p/{PID}/agent/{NAMES[1]}", "the profiles' link opens the first agent with no profile"
    assert out["allHave"] == f"#/p/{PID}/agent/{NAMES[0]}" and out["noAgent"] is None
    assert out["channels"] is None and out["unknown"] is None and out["badProject"] is None


@needs_node
def test_the_guide_draws_the_parts_of_the_setup_read_with_the_pages_words_and_its_lane(tmp_path):
    out = node(tmp_path, r"""
import { guideOf, partOf, laneOf } from "@JS@/app/models/guide.js";
const read = (value) => ({ value, error: null, loaded: true });
const answer = { schema: 1, lane: { answering: false, switch: "on", reason: "not-measured", cause: "hash-changed", route: null, model: null,
    leaves: "The words of the message.", retention: "Kept 30 days.", off_command: { label: "Turn it off", command: "openhora lane-off" },
    on_command: { label: "Turn it on", command: null, reason: "It is on." } },
  parts: [
    { id: "project", position: 1, required: true, state: "done", reason: null, commands: [], agents: null },
    { id: "channels", position: 2, required: false, state: "to-do", reason: null, commands: [{ label: "Connect Telegram", command: "openhora connect" }], agents: null },
    { id: "profiles", position: 3, required: false, state: "to-do", reason: null, commands: [{ label: "Write a profile", command: null, reason: "No safe path." }],
      agents: [{ name: "ada", profile: true }, { name: "bruno", profile: false }] },
    { id: "agent-chains", position: 4, required: false, state: "not-available-yet", reason: "No messaging profile exists in this project yet.", commands: [], agents: null },
    { id: "phone", position: 5, required: false, state: "could-not-be-read", reason: null, commands: [], agents: null },
    { id: "something-new", position: 6, required: false, state: "to-do", reason: null, commands: [], agents: null },
    { id: "broken", position: 7, required: false, state: "half-done", reason: null, commands: [], agents: null },
  ] };
const off = { ...answer.lane, answering: false, switch: "off", cause: null };
console.log(JSON.stringify({
  ready: guideOf(read(answer), "profiles"), toured: partOf(answer.parts[0], { project: [{ text: "x", target: "top.inbox" }] }).tour,
  answering: laneOf({ ...answer.lane, answering: true, cause: null }), off: laneOf(off), bad: guideOf(read({ parts: "no" })),
}));
""")
    ready = out["ready"]
    assert ready["state"] == "ready" and ready["at"] == "profiles"
    parts = {p["id"]: p for p in ready["parts"]}
    assert list(parts) == ["project", "channels", "profiles", "agent-chains", "phone-pairing", "something-new"], \
        "the read's order; the read's `phone` is the guide's phone-pairing; a row in a state the runtime does not give is left out"
    assert parts["project"] == {"id": "project", "required": True, "state": "done", "title": "Project", "text": "The project’s configuration exists and is accepted.",
                                "commands": [], "tour": True}
    assert parts["channels"]["text"] == "At least one channel is configured." and "link" not in parts["channels"] and parts["channels"]["commands"] == [{"label": "Connect Telegram", "command": "openhora connect"}], \
        "the channels part has the page's words, and its link opens nothing so none is drawn"
    assert parts["profiles"]["agents"] == [{"name": "ada", "hasProfile": True}, {"name": "bruno", "hasProfile": False}]
    assert parts["profiles"]["commands"] == [{"label": "Write a profile", "command": None, "sentence": "No safe path."}] and parts["profiles"]["link"] == "Open an agent’s Profile tab"
    assert parts["agent-chains"]["reason"] == "No messaging profile exists in this project yet."
    assert parts["phone-pairing"]["link"] == "Open the control room’s Phones section" and parts["phone-pairing"]["state"] == "could-not-be-read"
    assert "title" not in parts["something-new"], "a part the page has no words for shows its id"
    assert {i: p["tour"] for i, p in parts.items()} == {"project": True, "channels": True, "profiles": True, "agent-chains": True, "phone-pairing": True,
                                                         "something-new": False} and out["toured"] is True, "a tour button for every part the page has a tour for"
    assert ready["lane"] == {"state": "not-measured", "route": "none", "model": "none", "leaves": ["The words of the message."], "retention": "Kept 30 days.",
                             "command": {"label": "Turn it off", "command": "openhora lane-off"}, "cause": "Cause: the route’s text changed since you accepted it."}
    assert out["answering"]["state"] == "answering" and "cause" not in out["answering"]
    assert out["off"]["state"] == "off" and out["off"]["command"] == {"label": "Turn it on", "command": None, "sentence": "It is on."}
    assert out["bad"]["state"] == "error"


@needs_node
def test_the_mount_reads_the_setup_once_and_draws_the_mocked_parts(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{WORLD}/guide") + MOCKED + r"""
draw();
const guide = guidePart.mount(ctxOf({ reads, api: realApi }));
guide.update(ctxOf({ reads, api: realApi }));
const loading = frame.overlay.children[0].attrs["aria-label"];
await Promise.all(readies);
guide.update(ctxOf({ reads, api: realApi }));
guide.update(ctxOf({ reads, api: realApi }));
const el = frame.overlay.children[0];
const tabs = walk(el).filter((n) => n.attrs.role === "tab").map((n) => n.attrs["aria-label"] || n.textContent);
const partsShown = walk(el).filter((n) => n.attrs["data-part"]).map((n) => n.attrs["data-part"]);
const copies = walk(el).filter((n) => n.tagName === "BUTTON" && n.textContent === "Copy").length;
const link = walk(el).find((n) => n.cls().includes("wb-blk-gd-link"));
if (link) link.click();
guide.dispose();
console.log(JSON.stringify({ loading, label: el.attrs["aria-label"], text: el.textContent, tabs, partsShown, copies,
  tours: walk(el).filter((n) => n.cls().includes("wb-blk-gd-tour")).length, unknown: partsShown.filter((id) => !["project", "channels", "profiles", "agent-chains", "phone-pairing"].includes(id)).length,
  calls: calls.filter((c) => c[0] !== "api") }));
""")
    assert out["loading"] == "Setup guide, loading", "the read not answered yet: the loading state"
    assert out["label"] == "Setup guide" and "This could not be read." not in out["text"]
    assert len(out["tabs"]) == 3 and out["partsShown"], "the guide draws the read's parts in its tabs"
    assert out["copies"] >= 1, "a part to do shows the runtime's command with Copy"
    assert out["tours"] == len(out["partsShown"]), "every part with a tour shows its button"
    uses = [c for c in out["calls"] if c[0] == "use"]
    assert uses == [["use", "setup", WORLD]], "one registration of the setup read for three draws"
    assert ["release", "setup"] in out["calls"], "the route's end lets the read go"
    assert any(c[0] == "go" for c in out["calls"]), "a part's link opens its panel"


# A service with no setup route (the read answers 404): how to start, from what the page holds, and no read to try again.
START = r"""
const lacking = { use(key, fn, ...args) { const st = { value: null, error: { status: 404, word: "not_found", message: "no such route, project or file", next: null }, loaded: true };
    return { state: () => st, ready: Promise.resolve(true), release() {} }; },
  pending: () => ({ value: { pending: [{ id: 1 }, { id: 2 }, { id: 3 }] }, error: null, loaded: true }) };
const listed = (agents) => ({ top: {}, list: { projects: [{ id: PID, name: "Shop", areas: agents }] } });
const reception = [{ name: "Reception", agents: [{ name: "Reception", id: "planning", reception: true }] }];
const went = [], tabs = [];
const draw1 = (areas, say = true) => {
  const ctx = () => ctxOf({ reads: lacking, api: { setup: async () => ({}) }, chrome: listed(areas), go: (h) => went.push(h), showTab: (a, t) => { tabs.push([a, t]); return true; }, can: () => say });
  const guide = guidePart.mount(ctx()); guide.update(ctx());
  const el = frame.overlay.children[0];
  const links = walk(el).filter((n) => n.cls().includes("wb-blk-gd-link"));
  const seen = { label: el.attrs["aria-label"], text: el.textContent, tabs: walk(el).filter((n) => n.attrs.role === "tab").length, links: links.map((n) => n.textContent),
    alerts: walk(el).filter((n) => n.attrs.role === "alert").length };
  for (const link of links) link.click();
  return [seen, guide];
};
"""


@needs_node
def test_a_service_with_no_setup_read_shows_how_to_start_and_no_try_again(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}/guide") + START + r"""
draw();
const [seen, guide] = draw1(reception);
await Promise.resolve();
guide.dispose();
console.log(JSON.stringify({ seen, went, tabs }));
""")
    seen = out["seen"]
    assert seen["label"] == "Setup guide" and seen["tabs"] == 0 and seen["alerts"] == 0 and "Try again" not in seen["text"] and "failed" not in seen["text"]
    for words in ("openhora is an office: each project is a building and its agents work in it.", "Say what you need.",
                  "Write it to Reception in your own words. It answers, or makes a plan for you to approve.", "Decide what waits for you.",
                  "Plans and questions wait in the inbox until you answer.", "Give the agents something to read.",
                  "Add a file to the Archive, or write the project's instructions."):
        assert words in seen["text"], words
    assert seen["links"] == ["Write to Reception", "Open the inbox (3)", "Open the Archive", "Open the instructions"]
    assert out["went"] == [f"#/p/{PID}/agent/planning", f"#/p/{PID}/inbox", f"#/p/{PID}/object/archive/sources", f"#/p/{PID}/object/instructions/project"]
    assert out["tabs"] == [["planning", "Chat"]], "the first link opens Reception's chat"


@needs_node
def test_how_to_start_invites_nobody_to_write_who_may_not(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}/guide") + START + r"""
draw();
const [seen, guide] = draw1(reception, false);
guide.dispose();
console.log(JSON.stringify(seen));
""")
    assert "Say what you need." not in out["text"] and "Write to Reception" not in out["links"] and out["links"][0] == "Open the inbox (3)", out


@needs_node
def test_a_project_with_no_reception_is_told_so_and_offered_no_chat(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}/guide") + START + r"""
draw();
const [seen] = draw1([]);
console.log(JSON.stringify(seen));
""")
    assert "There is no one to ask yet. This project has no agents. The person who looks after the platform adds them." in out["text"]
    assert "Say what you need." not in out["text"] and out["links"] == ["Open the inbox (3)", "Open the Archive", "Open the instructions"]


@needs_node
def test_a_read_that_failed_still_offers_try_again(tmp_path):
    out = node(tmp_path, r"""
import { guideOf } from "@JS@/app/models/guide.js";
const failed = (status) => guideOf({ value: null, error: { status, word: "x", message: "", next: null }, loaded: true }, null, undefined, { reception: true, waiting: 0 });
console.log(JSON.stringify([failed(500).state, failed(0).state, failed(404).state]));
""")
    assert out == ["error", "error", "start"]


@needs_node
def test_on_a_computer_the_guide_stands_in_the_drawer_with_try_again_and_closes_once(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}/guide") + r"""
draw();
const guide = guidePart.mount(ctxOf());
guide.update(ctxOf());
const el = frame.overlay.children[0];
const look = { place: frame.overlay.attrs.class, label: el.attrs["aria-label"], text: el.textContent, tabs: walk(el).filter((n) => n.attrs.role === "tab").length,
  tours: walk(el).filter((n) => n.cls().includes("wb-blk-gd-tour")).length };
const retry = walk(el).find((n) => n.tagName === "BUTTON" && n.textContent === "Try again");
retry.click();
guide.update(ctxOf());                             // a draw that changes nothing leaves the guide's nodes alone
const same = walk(el).find((n) => n.tagName === "BUTTON" && n.textContent === "Try again") === retry;
const key = fire(el, "keydown", keyEvent(retry));  // Escape in the guide: the block closes it
const close = walk(el).find((n) => n.tagName === "BUTTON" && n.attrs["aria-label"] === "Close");
if (close) close.click();
guide.update(ctxOf());
guide.dispose();
console.log(JSON.stringify({ look, same, key: key.defaultPrevented, calls, overlay: frame.overlay.children.length }));
""")
    assert out["look"]["place"].endswith("is-drawer") and out["look"]["label"] == "Setup guide, the read failed"
    assert "This could not be read." in out["look"]["text"] and "Try again" in out["look"]["text"]
    assert out["look"]["tabs"] == 0 and out["look"]["tours"] == 0, "no tab and no part, so no tour button (flows.md SCREEN-24 error)"
    assert out["same"] is True
    assert out["key"] is True, "an Escape in the guide is closed by the guide: the shell closes nothing more with it"
    assert out["calls"] == [["reload"], ["close"]], "Try again asks the reads again; Escape (then Close) closes the route once; nothing of the service"
    assert out["overlay"] == 0, "the route's end takes the guide away"


@needs_node
def test_on_the_phone_the_guide_fills_the_sheet_and_the_sheet_going_down_closes_the_route(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}/guide", layout="phone") + r"""
draw();
const guide = guidePart.mount(ctxOf());
guide.update(ctxOf());
const content = frame.shell.sheet.content();
const look = { name: content ? content.name : null, text: content ? content.el.textContent : "" };
frame.shell.sheet.close();                         // the sheet's handle, a drag or Escape takes it down
guide.update(ctxOf());
guide.dispose();
console.log(JSON.stringify({ look, calls, after: frame.shell.sheet.content() ? true : false }));
""")
    assert out["look"]["name"] == "Setup guide" and "This could not be read." in out["look"]["text"]
    assert out["calls"] == [["close"]], "the sheet going down closes the route, once"
    assert out["after"] is False


@needs_node
def test_the_mount_gives_the_guide_its_pictures(tmp_path):
    out = node(tmp_path, r"""
import { pictureOf, PICTURES, PICTURE_SIZE } from "@JS@/app/models/guide-pictures.js";
console.log(JSON.stringify({ one: pictureOf("sources"), none: pictureOf("nope"), based: pictureOf("sources", "../guide/"), ids: PICTURES, size: PICTURE_SIZE,
  all: PICTURES.map((id) => pictureOf(id)) }));
""")
    assert out["one"] == {"light": "./guide/sources-light.webp", "dark": "./guide/sources-dark.webp", "width": 720, "height": 405}
    assert out["none"] is None and out["based"]["light"] == "../guide/sources-light.webp" and out["based"]["dark"].startswith("../guide/")
    assert out["size"] == {"width": 720, "height": 405}
    guide = Path(__file__).resolve().parents[2] / "interface" / "guide"
    for pic in out["all"]:
        for key in ("light", "dark"):
            assert (guide / Path(pic[key]).name).is_file(), f"{pic[key]} is not under interface/guide/"
    source = (Path(__file__).resolve().parents[2] / "interface" / "js" / "app" / "mount" / "guide.js").read_text(encoding="utf-8")
    assert "pictureOf: (id) => pictureOf(id)" in source.replace("/** @type {string} */ ", ""), "the mount's handlers give the guide its pictures"


@needs_node
def test_each_place_route_is_a_route_of_the_page(tmp_path):
    places = json.loads((Path(__file__).resolve().parents[2] / "scripts" / "guide_pictures" / "places.json").read_text(encoding="utf-8"))["places"]
    routes = {p["id"]: p["route"].replace("{project}", WORLD).replace("{agent}", "ada") for p in places}
    out = node(tmp_path, r"""
import { parse } from "@JS@/app/routes.js";
const routes = """ + json.dumps(routes) + r""";
console.log(JSON.stringify(Object.fromEntries(Object.entries(routes).map(([id, hash]) => { const r = parse(hash); return [id, { name: r.name, kind: r.kind || null, tab: r.tab || null, agent: r.agent || null }]; }))));
""")
    for pid in ("project", "areas", "agents"):
        assert out[pid]["name"] == "building", pid
    for pid in ("channels", "agent-chains"):
        assert out[pid]["name"] == "object" and out[pid]["kind"] == "channel", pid
    assert out["sources"]["name"] == "object" and out["sources"]["kind"] == "archive"
    for pid in ("integrations", "phone-pairing"):
        assert out[pid]["name"] == "control" and out[pid]["tab"] == "connections", pid
    for pid in ("profiles", "autonomous-mode"):
        assert out[pid]["name"] == "agent" and out[pid]["agent"] == "ada", pid
    assert out["delegations"]["name"] == "agent" and out["delegations"]["agent"] == "clara", "the delegations picture is Clara's Profile"


@needs_node
def test_the_tour_button_starts_the_tour_and_the_guide_reopens_at_the_part_with_the_focus_on_its_button(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{WORLD}/guide") + MOCKED + r"""
draw();
const ctx = () => ctxOf({ reads, api: realApi });
const tourButtons = () => walk(frame.overlay.children[0]).filter((n) => n.cls().includes("wb-blk-gd-tour"));
const one = guidePart.mount(ctx());
one.update(ctx());
await Promise.all(readies);
one.update(ctx());
const buttons = tourButtons();
const clicked = buttons[buttons.length - 1];
const label = clicked.attrs["aria-label"];
const mark = calls.length;
clicked.click();
const started = { layers: parts.tour.layers().length, replaces: calls.slice(mark).filter((c) => c[0] === "replace").length };
one.dispose();
parts.tour.escape({ step: "dialog", kind: "tour" });
const back = calls.slice(mark).filter((c) => c[0] === "replace").map((c) => c[1]).pop();
// the shell draws the guide route again: a new mount, whose read is not ready yet
document.activeElement = null;
hash = back;
const two = guidePart.mount(ctx());
two.update(ctx());
const waiting = document.activeElement;
await Promise.all(readies);
two.update(ctx());
const focused = document.activeElement;
const reopened = { label: focused && focused.attrs["aria-label"], same: focused === tourButtons().find((n) => n.attrs["aria-label"] === label), waiting };
// a mount that is not a return from a tour takes no focus
two.dispose();
document.activeElement = null;
const three = guidePart.mount(ctx());
three.update(ctx());
await Promise.all(readies);
three.update(ctx());
console.log(JSON.stringify({ label, started, back, reopened, third: document.activeElement }));
""")
    assert out["started"] == {"layers": 1, "replaces": 1}, "the button starts the part's tour, which opens its first place by replace"
    assert out["back"] == f"#/p/{WORLD}/guide", "the end of the tour replaces to the guide"
    assert out["reopened"]["waiting"] is None, "the focus waits for the read: a guide that is still loading has no tour button to focus"
    assert out["reopened"]["same"] is True and out["reopened"]["label"] == out["label"], "the guide reopens with the focus on the tour button of the part toured"
    assert out["third"] is None, "a guide opened any other way takes no focus"


@needs_node
def test_with_no_agent_the_profiles_and_autonomous_work_mode_parts_show_no_tour_button(tmp_path):
    out = node(tmp_path, r"""
import { guideOf } from "@JS@/app/models/guide.js";
const parts = ["profiles", "delegations", "autonomous-mode", "agent-chains", "sources"].map((id) => ({ id, position: 1, required: false, state: "to-do", reason: null, commands: [],
  agents: id === "profiles" ? [] : null }));
const read = (value) => ({ value, error: null, loaded: true });
const model = (agents) => guideOf(read({ parts: parts.map((p) => ({ ...p, agents: p.id === "profiles" ? agents : null })), lane: null }), null);
const tours = (g) => Object.fromEntries(g.parts.map((p) => [p.id, p.tour]));
console.log(JSON.stringify({ none: tours(model([])), some: tours(model([{ name: "ada", profile: true }])) }));
""")
    assert out["none"]["profiles"] is False and out["none"]["autonomous-mode"] is False, "no agent to open: no drawer tour"
    assert out["none"]["delegations"] is True and out["none"]["agent-chains"] is True and out["none"]["sources"] is True, "the other parts keep theirs"
    assert out["some"]["profiles"] is True and out["some"]["autonomous-mode"] is True


@needs_node
def test_how_to_start_is_not_said_while_the_agents_are_not_read(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}/guide") + START + r"""
draw();
const [seen, guide] = draw1(undefined);
guide.dispose();
console.log(JSON.stringify(seen));
""")
    assert out["label"] == "Setup guide, loading" and "openhora is an office" not in out["text"], out
