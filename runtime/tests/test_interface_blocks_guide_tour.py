"""Tests of the guide and tour block (UB-13): the setup guide (its tabs and their counts, the part rows in the boards' order, the quick conversation block,
loading, error, the phone's sheet) and the tour (the owl's bubble, its count, Back, Next and Finish, Escape, the spotlight), their rules and icons, and their
section of the gallery. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_guide_tour.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the two icons the boards draw that the interface did not have: the link's arrow and the tour button's compass
ICONS = {
    "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>',
    "compass": '<circle cx="12" cy="12" r="10"/><path d="m16.24 7.76-2.12 6.36-6.36 2.12 2.12-6.36 6.36-2.12z"/></svg>',
}

MODULES = ("guide-model.js", "guide.js", "tour.js")

STATES = [
    "ub-13/tour-button", "ub-13/picture", "ub-13/link", "ub-13/tabs", "ub-13/state-pill", "ub-13/command", "ub-13/head",
    "ub-13/first-run", "ub-13/required-done", "ub-13/skipped", "ub-13/phone-first-run", "ub-13/phone-required-done",
    "ub-13/bubble", "ub-13/bubble-last", "ub-13/spotlight", "ub-13/bubble-first", "ub-13/bubble-keyboard", "ub-13/bubble-above", "ub-13/bubble-left",
    "ub-13/step-1", "ub-13/step-2", "ub-13/step-3", "ub-13/step-4", "ub-13/step-5",
    "ub-13/guide-basics", "ub-13/part-to-do", "ub-13/part-not-available", "ub-13/part-no-text", "ub-13/part-done", "ub-13/lane-off",
    "ub-13/guide-connections", "ub-13/part-no-command", "ub-13/part-not-read", "ub-13/error", "ub-13/guide-work", "ub-13/lane-answering",
    "ub-13/lane-not-measured", "ub-13/loading",
    "ub-13/phone-step-2", "ub-13/phone-step-3", "ub-13/phone-step-4", "ub-13/phone-step-5",
    "ub-13/end-skipped", "ub-13/end-finished",
]


def ub13_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-13 guide and tour --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules and the icons ---------------------------------------------------------------------------------------------------


def test_the_section_holds_one_line_rules_of_the_block_with_tokens_only():
    section = strip_comments(ub13_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert len(lines) > 40
    for ln in lines:
        media = re.fullmatch(r"@media \(prefers-color-scheme: dark\) \{ ([^{}]+ \{ [^{}]+ \}) \}", ln)    # the guide's system-scheme picture rules
        ln = media.group(1) if media else ln
        assert re.fullmatch(r"[^{}]+ \{ [^{}]+ \}", ln), ln
        assert ".wb-blk" in ln.split(" {", 1)[0], ln
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(|data:", section)


def test_the_spotlight_the_bubble_and_the_part_follow_the_boards():
    # the ring: 2 px of the theme colour at an even 4 px gap, its own spread dimming the rest by half the shadow ink; above the world, under the bubble
    assert rule(".wb-blk-tour-ring") == declarations("position: absolute; z-index: 5; inset: -4px; box-sizing: border-box; border-radius: calc(var(--pui-radius) + 4px); "
                                                     "pointer-events: none; box-shadow: 0 0 0 2px var(--pui-theme), 0 0 0 9999px color-mix(in srgb, var(--wb-shadow-ink) 50%, transparent);")
    bubble = rule(".wb-blk-tour-bubble")
    assert bubble["z-index"] == "7" and bubble["width"] == "340px" and bubble["position"] == "absolute"
    assert rule(".wb-blk-tour-bubble.is-phone") == declarations("width: 358px;")
    assert rule(".wb-blk-tour-bubble.is-right")["left"] == "calc(100% + 18px)"
    assert rule(".wb-blk-tour-target > .wb-blk-tour-bubble.is-right") == declarations("left: calc(100% + 22px);"), "the tail gap is 22 px on every side"
    assert rule(".wb-blk-tour-bubble.is-below")["top"] == "calc(100% + 18px)"
    assert rule(".wb-blk-tour-target > .wb-blk-tour-bubble.is-below") == declarations("top: calc(100% + 22px);")
    assert rule(".wb-blk-tour-bubble.is-below.is-end") == declarations("left: auto; right: -14px;")
    assert rule(".wb-blk-tour-bubble.is-below.is-end::before") == declarations("left: auto; right: 27px;")
    # the part: the pill at its minimum width, the picture at 16:9 over the body's width, the title cut with an ellipsis, the id in the mono face
    assert rule(".wb-blk-gd-state") == declarations("min-width: 72px; justify-content: center;")
    pic = rule(".wb-blk-gd-pic")
    assert pic["aspect-ratio"] == "16 / 9" and pic["width"] == "100%"
    css_text = strip_comments(CSS.read_text(encoding="utf-8"))
    assert "border-style: dashed" not in css_text.split(".wb-blk-gd-pic {", 1)[1].split(".wb-blk-gd-sep", 1)[0], "no dashed box is left"
    assert ".wb-blk-gd-pic.is-missing" not in css_text, "the quiet frame is a hook with no rule of its own"
    shot = ".wb-blk-gd-pic > .wb-blk-gd-shot"
    for sel, shown in ((f"{shot}.is-dark", "none"), (f':root[data-pui-mode="dark"] {shot}.is-dark', "block"), (f':root[data-pui-mode="dark"] {shot}.is-light', "none")):
        assert rule(sel)["display"] == shown, sel
    for shown, theme in (("block", "dark"), ("none", "light")):
        line = f"@media (prefers-color-scheme: dark) {{ :root:not([data-pui-mode]) {shot}.is-{theme} {{ display: {shown}; }} }}"
        assert line in css_text, "the two system-scheme rules stand inside @media (prefers-color-scheme: dark)"
    assert rule(".wb-blk-gd-title")["text-overflow"] == "ellipsis"
    assert rule(".wb-blk-gd-title.is-id")["font-family"] == "var(--wb-font-mono)"
    # the tabs: each a third of the bar and one control high; the command wraps, never scrolls sideways
    tab = rule(".wb-blk-gd-tabs .wb-blk-gd-tab")
    assert tab["flex"] == "1 1 0" and tab["height"] == "var(--wb-control-h)"
    code = rule(".wb-blk-gd-code")
    assert code["overflow-wrap"] == "anywhere" and code["white-space"] == "pre-wrap"
    assert rule(".wb-blk-gd-grip-bar")["width"] == "40px" and rule(".wb-blk-gd-grip-bar")["height"] == "4px"


def test_the_two_new_icons_are_files_and_names():
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name, shape in ICONS.items():
        assert (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8") == WRAPPER + shape + "\n", name
        assert f'"{name}"' in listed
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base


def test_the_modules_draw_with_icon_files_and_reach_nothing():
    allowed = {"../dom.js", "../format.js", "../frame/icons.js", "./children.js", "./spinner.js", "./bust.js", "./cells.js", "./guide-model.js"}
    for name in MODULES:
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), name
        assert "<svg" not in text and "innerHTML" not in text and "location" not in text and "fetch(" not in text, name
        assert set(re.findall(r"""from\s+["']([^"']+)["']""", text)) <= allowed, name
    assert re.findall(r"""from\s+["']([^"']+)["']""", (BLOCKS / "guide-model.js").read_text(encoding="utf-8")) == [], "the model is pure"


# --- the model -----------------------------------------------------------------------------------------------------------------

MODEL = r"""
import * as m from "@JS@/blocks/guide-model.js";
const part = (id, state, required = false) => ({ id, title: id, text: "x", required, state });
const fresh = [part("project", "to-do", true), part("areas", "to-do", true), part("agents", "to-do", true), part("channels", "to-do"), part("sources", "done"),
  part("profiles", "to-do"), part("agent-chains", "not-available-yet"), { id: "release-checks", required: false, state: "to-do" }];
const tabs = m.guideTabs(fresh);
const done = m.guideTabs(fresh.map((p) => (p.required ? { ...p, state: "done" } : p)));
const allDone = m.guideTabs(fresh.map((p) => ({ ...p, state: "done" })));
console.log(JSON.stringify({
  tabs: tabs.map((t) => [t.key, t.label, t.parts.map((p) => p.id), t.notDone, m.tabName(t)]),
  open: m.openTab(tabs), openDone: m.openTab(done), openAll: m.openTab(allDone), openAt: m.openTab(tabs, "profiles"),
  names: [m.partName(fresh[0]), m.partName(fresh[4]), m.partName(fresh[6]), m.partName(fresh[7])],
  tour: fresh.map((p) => m.hasTour(p)),
  profile: [m.profileLine({ ...fresh[5], agents: [{ name: "ada", hasProfile: true }, { name: "bruno", hasProfile: true }, { name: "clara", hasProfile: false }] }),
    m.profileLine({ ...fresh[5], agents: [{ name: "ada", hasProfile: true }] }), m.profileLine(fresh[5])],
  guide: [m.guideName("ready", false), m.guideName("ready", true), m.guideName("loading", false), m.guideName("error", true)],
  step: m.stepName(2, 5), words: Object.values(m.STATES).map((s) => [s.word, s.tone]),
}));
"""


@needs_node
def test_the_model_sorts_the_parts_counts_them_and_names_them(tmp_path):
    o = run_node(tmp_path, MODEL)
    assert o["tabs"] == [
        ["basics", "Basics", ["project", "areas", "agents"], 3, "Basics, 3 not done"],
        ["connections", "Connections", ["channels", "sources"], 1, "Connections, 1 not done"],
        ["work", "Agents’ work", ["profiles", "agent-chains", "release-checks"], 3, "Agents’ work, 3 not done"],
    ]
    assert (o["open"], o["openDone"], o["openAll"], o["openAt"]) == ("basics", "connections", "basics", "work")
    assert o["names"] == ["project, to do, required", "sources, done, optional", "agent-chains, not available yet, optional", "release-checks, to do, optional"]
    assert o["tour"] == [True, True, True, True, True, True, False, False], "no tour on a part not available yet, nor on a part with no text"
    assert o["profile"] == ["2 of 3 agents have a profile. Without a profile:", None, None]
    assert o["guide"] == ["Setup guide", "Setup guide, half", "Setup guide, loading", "Setup guide, the read failed"]
    assert o["step"] == "Tour, step 2 of 5"
    assert o["words"] == [["done", "pui-success"], ["to do", "pui-theme"], ["not available yet", "pui-muted"], ["could not be read", "pui-error"]]


# --- the guide -----------------------------------------------------------------------------------------------------------------

GUIDE = r"""
import "@FAKE@";
import { createGuide } from "@JS@/blocks/guide.js";
const calls = [];
const g = createGuide({ onClose: () => calls.push("close"), onRetry: () => calls.push("retry"), onCopy: (c, l) => calls.push(`copy:${c}:${l}`),
  onLink: (id) => calls.push(`link:${id}`), onTour: (id) => calls.push(`tour:${id}`), agentHref: (a) => `#/agent/${a}`, pictureOf: (id) => (id === "project" ? { light: "./guide/project-light.webp", dark: "./guide/project-dark.webp", width: 720, height: 405 } : null), id: "gd" });
const lbl = (n) => n.attrs["aria-label"] || null;
const loading = { label: lbl(g.el), busy: g.el.attrs["aria-busy"] || null, text: g.el.textContent, tabs: g.el.querySelectorAll("[role=\"tab\"]").length };
g.set({ state: "error" });
const error = { label: lbl(g.el), text: g.el.textContent, tabs: g.el.querySelectorAll("[role=\"tab\"]").length, alert: g.el.querySelectorAll("[role=\"alert\"]").length };
g.el.querySelector(".wb-blk-gd-retry").click();
const parts = [
  { id: "project", title: "Project", required: true, state: "to-do", text: "The project’s configuration exists and is accepted.",
    commands: [{ label: "Accept the configuration", command: "openhora accept-config --project northwind-site" }] },
  { id: "channels", title: "Communication channels", required: false, state: "to-do", text: "No channel is running yet.",
    commands: [{ label: "Start a channel", command: "openhora channel start whatsapp --project northwind-site" }], link: "Open the Reception’s channels" },
  { id: "profiles", title: "Profiles", required: false, state: "could-not-be-read", text: "Every agent has a profile.", link: "Open an agent’s Profile tab",
    commands: [{ command: null, sentence: "No command is shown for this step: the profile file’s path cannot be written safely." }],
    agents: [{ name: "ada", hasProfile: true }, { name: "clara", hasProfile: false }] },
  { id: "agent-chains", title: "agent-chains", required: false, state: "not-available-yet", text: "A messaging profile holds the group agent-chains.",
    reason: "No messaging profile exists in this project yet.", commands: [{ label: "x", command: "openhora x" }], link: "Open x" },
  { id: "release-checks", required: false, state: "to-do", commands: [{ label: "Run the check", command: "openhora check release --project northwind-site" }] },
];
const lane = { state: "off", route: "provider-one", model: "example-model-a", leaves: ["a", "b", "c"], retention: "The route keeps requests for 30 days.",
  command: { label: "Read what leaves this machine, then turn it on again", command: "openhora lane-on --accept --project northwind-site" } };
g.set({ state: "ready", parts, lane });
const tabs = () => g.el.querySelectorAll("[role=\"tab\"]").map((t) => ({ label: lbl(t), selected: t.attrs["aria-selected"], tabindex: t.attrs.tabindex, text: t.textContent,
  controls: t.attrs["aria-controls"], id: t.attrs.id }));
const panel = () => { const p = g.el.querySelector("[role=\"tabpanel\"]"); return { label: lbl(p), labelledby: p.attrs["aria-labelledby"], id: p.attrs.id }; };
const shape = (sec) => sec.children.map((c) => (c.attrs.class || c.tagName).split(" ").filter((k) => k.startsWith("wb-blk-gd-")).join(" ") || c.tagName);
const ready = { label: lbl(g.el), busy: g.el.attrs["aria-busy"] || null, head: g.el.children[0].textContent, tablist: lbl(g.el.querySelector("[role=\"tablist\"]")), tabs: tabs(), panel: panel(),
  rows: g.el.querySelectorAll(".wb-blk-gd-part").map((s) => lbl(s)) };
const project = g.el.querySelector(".wb-blk-gd-part[data-part=\"project\"]");
const projectShape = shape(project);
project.querySelector(".wb-blk-gd-copy").click();
const copyLabel = lbl(project.querySelector(".wb-blk-gd-copy"));
const frame = project.querySelector(".wb-blk-gd-pic");
const shots = frame.querySelectorAll("img.wb-blk-gd-shot").map((i) => ({ cls: i.attrs.class, src: i.attrs.src, alt: i.attrs.alt, width: i.attrs.width, height: i.attrs.height, loading: i.attrs.loading, decoding: i.attrs.decoding }));
const picture = { role: frame.attrs.role || null, label: lbl(frame), cls: frame.attrs.class, shots, listeners: frame.querySelectorAll("img").map((i) => (i.listeners.error || []).length) };
frame.querySelectorAll("img")[0].listeners.error[0]();
picture.missing = { cls: frame.attrs.class, hidden: frame.attrs["aria-hidden"] || null, images: frame.querySelectorAll("img").length };
project.querySelector(".wb-blk-gd-tour").click();
const tourLabel = lbl(project.querySelector(".wb-blk-gd-tour"));
// the arrow keys move the focus and the choice along the tabs
const bar = g.el.querySelector("[role=\"tablist\"]");
g.el.querySelector(".wb-blk-gd-tab[data-tab=\"basics\"]").focus();
const key = (k) => bar.listeners.keydown.forEach((fn) => fn({ key: k, preventDefault() {}, stopPropagation() {} }));
key("ArrowRight");
const afterRight = { tabs: tabs(), focus: document.activeElement.attrs["data-tab"], panel: panel(), rows: g.el.querySelectorAll(".wb-blk-gd-part").map((s) => s.attrs["data-part"]) };
const channels = g.el.querySelector(".wb-blk-gd-part[data-part=\"channels\"]");
const channelsShape = shape(channels);
channels.querySelector(".wb-blk-gd-link").click();
key("End");
const work = { focus: document.activeElement.attrs["data-tab"], rows: g.el.querySelectorAll(".wb-blk-gd-part").map((s) => s.attrs["data-part"]),
  sep: g.el.querySelectorAll(".wb-blk-gd-sep").length };
const profiles = g.el.querySelector(".wb-blk-gd-part[data-part=\"profiles\"]");
const chains = g.el.querySelector(".wb-blk-gd-part[data-part=\"agent-chains\"]");
const release = g.el.querySelector(".wb-blk-gd-part[data-part=\"release-checks\"]");
const laneEl = g.el.querySelector(".wb-blk-gd-lane");
const rows = {
  profiles: { shape: shape(profiles), pill: profiles.querySelector(".wb-blk-gd-state").textContent, text: profiles.textContent, href: profiles.querySelector("a").attrs.href, copies: profiles.querySelectorAll(".wb-blk-gd-copy").length },
  chains: { shape: shape(chains), text: chains.textContent },
  release: { shape: shape(release), title: release.querySelector(".wb-blk-gd-title").attrs.class },
  lane: { label: lbl(laneEl), text: laneEl.textContent, items: laneEl.querySelectorAll("li").length, copy: lbl(laneEl.querySelector(".wb-blk-gd-copy")) },
};
key("Home");
key("ArrowLeft");
const wrapped = document.activeElement.attrs["data-tab"];
g.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
g.el.querySelector(".wb-blk-icon-sm").click();
// a tour that ends opens the guide at its part, and the focus goes to that part's tour button
g.set({ state: "ready", parts, lane, at: "channels" });
const focused = g.focusTour("channels");
const ended = { panel: panel().label, focus: document.activeElement.attrs.class, part: document.activeElement.parent.attrs["data-part"] };
const sheet = createGuide({ onClose() {}, onRetry() {}, onCopy() {}, onLink() {}, onTour() {}, agentHref: () => "#", sheet: true, onGrip: () => calls.push("grip") });
sheet.set({ state: "ready", parts, lane });
const grip = sheet.el.children[0];
grip.click();
console.log(JSON.stringify({ loading, error, ready, projectShape, copyLabel, picture, tourLabel, afterRight, channelsShape, work, rows, wrapped, calls, focused, ended,
  sheet: { label: lbl(sheet.el), cls: sheet.el.attrs.class, grip: [lbl(grip), grip.attrs.title, grip.children[0].attrs.class], head: sheet.el.children[1].textContent } }));
"""


@needs_node
def test_the_guide_draws_its_states_tabs_and_parts_in_the_boards_order(tmp_path):
    o = run_node(tmp_path, GUIDE)
    assert o["loading"] == {"label": "Setup guide, loading", "busy": "true", "text": "Setup guideLoading the setup guide...", "tabs": 0}
    assert o["error"] == {"label": "Setup guide, the read failed", "text": "Setup guideThis could not be read.Try again", "tabs": 0, "alert": 1}
    r = o["ready"]
    assert r["label"] == "Setup guide" and r["busy"] is None and r["head"] == "Setup guide" and r["tablist"] == "Setup guide parts"
    assert [t["label"] for t in r["tabs"]] == ["Basics, 1 not done", "Connections, 1 not done", "Agents’ work, 3 not done"]
    assert [t["text"] for t in r["tabs"]] == ["Basics1", "Connections1", "Agents’ work3"]
    assert [(t["selected"], t["tabindex"]) for t in r["tabs"]] == [("true", "0"), ("false", "-1"), ("false", "-1")]
    assert r["tabs"][0]["controls"] == "gd-panel" and r["panel"] == {"label": "Basics", "labelledby": "gd-tab-basics", "id": "gd-panel"}
    assert r["rows"] == ["Project, to do, required"]
    # a part to do: head, explanation, command, picture, tour button
    assert o["projectShape"] == ["wb-blk-gd-head", "wb-blk-gd-text", "wb-blk-gd-cmd", "wb-blk-gd-pic", "wb-blk-gd-tour"]
    assert o["copyLabel"] == "Copy: Accept the configuration" and o["tourLabel"] == "Tour of the part: Project"
    pic = o["picture"]
    assert pic["role"] is None and pic["label"] is None and pic["listeners"] == [1, 1]
    assert pic["shots"] == [{"cls": f"wb-blk-gd-shot is-{t}", "src": f"./guide/project-{t}.webp", "alt": "Project in the interface", "width": "720", "height": "405",
                              "loading": "lazy", "decoding": "async"} for t in ("light", "dark")]
    assert pic["missing"] == {"cls": "wb-blk-gd-pic is-missing", "hidden": "true", "images": 0}, "a file that fails to load leaves a quiet frame"
    a = o["afterRight"]
    assert a["focus"] == "connections" and [t["selected"] for t in a["tabs"]] == ["false", "true", "false"] and a["panel"]["label"] == "Connections"
    assert a["rows"] == ["channels"]
    assert o["channelsShape"] == ["wb-blk-gd-head", "wb-blk-gd-text", "wb-blk-gd-cmd", "wb-blk-gd-link", "wb-blk-gd-tour"]
    assert o["work"] == {"focus": "work", "rows": ["profiles", "agent-chains", "release-checks", None], "sep": 1}
    p = o["rows"]["profiles"]
    assert p["shape"] == ["wb-blk-gd-head", "wb-blk-gd-text", "wb-blk-gd-who", "wb-blk-gd-sentence", "wb-blk-gd-link", "wb-blk-gd-tour"]
    assert p["pill"] == "could not be read" and p["copies"] == 0 and p["href"] == "#/agent/clara"
    assert "1 of 2 agents have a profile. Without a profile:Clara" in p["text"] and "cannot be written safely." in p["text"]
    # not available yet: head, explanation, reason, picture last; no command, no link, no tour
    assert o["rows"]["chains"]["shape"] == ["wb-blk-gd-head", "wb-blk-gd-text", "wb-blk-gd-sentence"]
    assert o["rows"]["chains"]["text"].endswith("No messaging profile exists in this project yet.")
    # no explanation text: the id in the mono face, its commands, no picture and no tour
    assert o["rows"]["release"] == {"shape": ["wb-blk-gd-head", "wb-blk-gd-cmd"], "title": "wb-blk-gd-title is-id"}
    lane = o["rows"]["lane"]
    assert lane["label"] == "Quick conversation" and lane["items"] == 3 and lane["copy"] == "Copy: Read what leaves this machine, then turn it on again"
    assert lane["text"].startswith("Quick conversationoffThe quick conversation is off for this project.Routeprovider-oneModelexample-model-a")
    assert "What leaves the platform, kind by kind:" in lane["text"] and "The route keeps requests for 30 days." in lane["text"]
    assert o["wrapped"] == "work", "Home goes to the first tab and Left wraps to the last"
    assert o["calls"] == ["retry", "copy:openhora accept-config --project northwind-site:Accept the configuration", "tour:project", "link:channels", "close", "close", "grip"]
    assert o["focused"] is True and o["ended"] == {"panel": "Connections", "focus": "pui-btn pui-outline pui-surface wb-blk-gd-tour", "part": "channels"}
    assert o["sheet"] == {"label": "Setup guide, half", "cls": "wb-blk pui-card wb-blk-gd-sheet", "grip": ["Panel size, half", "Panel size, half", "wb-blk-gd-grip-bar"], "head": "Setup guide"}


AGENT_LINE = r"""
import "@FAKE@";
import { agentLine } from "@JS@/blocks/guide.js";
const states = { ada: "working", clara: "waiting", dario: "idle" };
const handlers = { agentHref: (a) => `#/agent/${a}`, agentState: (a) => states[a] };
const avatar = (line) => { const av = line.querySelector(".wb-blk-avatar"); return [av.attrs["aria-label"], av.attrs.title, av.querySelector(".wb-blk-avatar-mark").attrs.class]; };
console.log(JSON.stringify({ known: ["ada", "clara", "dario"].map((a) => avatar(agentLine(a, handlers))), unknown: avatar(agentLine("bruno", handlers)),
  none: avatar(agentLine("ada", { agentHref: () => "#" })) }));
"""


@needs_node
def test_an_agent_line_says_the_agents_own_state_and_never_claims_idle(tmp_path):
    o = run_node(tmp_path, AGENT_LINE)
    assert o["known"] == [["Ada, working", "Ada, working", "wb-blk-avatar-mark is-working"], ["Clara, waiting for you", "Clara, waiting for you", "wb-blk-avatar-mark is-waiting"],
                          ["Dario, idle", "Dario, idle", "wb-blk-avatar-mark is-idle"]]
    assert o["unknown"] == ["Bruno", "Bruno", "wb-blk-avatar-mark"] and o["none"] == ["Ada", "Ada", "wb-blk-avatar-mark"], "a state not given is not said"


# --- the tour ------------------------------------------------------------------------------------------------------------------

TOUR = r"""
import "@FAKE@";
import { createTour, spotlight } from "@JS@/blocks/tour.js";
const calls = [];
const t = createTour({ onBack: () => calls.push("back"), onNext: () => calls.push("next"), onFinish: () => calls.push("finish"), onClose: () => calls.push("close") });
const view = () => ({ label: t.el.attrs["aria-label"], role: t.el.attrs.role, cls: t.el.attrs.class, text: t.parts.text.textContent, count: t.parts.count.textContent,
  back: "disabled" in t.parts.back.attrs, next: t.parts.next.textContent, owl: t.el.querySelector(".wb-blk-avatar").attrs["aria-label"], cap: t.el.querySelector(".wb-blk-av-cap").textContent,
  close: [t.parts.close.attrs["aria-label"], t.parts.close.attrs.title], tabindex: t.parts.text.attrs.tabindex });
t.set({ step: 1, count: 5, text: "This list was hidden.", side: "right" });
const first = view();
t.parts.back.click(); t.parts.next.click();
t.set({ step: 2, count: 5, text: "Everything that waits for you is counted here.", side: "below-end", phone: true });
const second = view();
t.focusText();
const focus = document.activeElement === t.parts.text;
t.set({ step: 5, count: 5, text: "Last." });
const last = view();
t.parts.next.click(); t.parts.back.click(); t.parts.close.click();
let stopped = false;
t.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() { stopped = true; } }));
t.el.listeners.keydown.forEach((fn) => fn({ key: "Enter", preventDefault() {}, stopPropagation() {} }));
t.set({ step: 2, count: 5, text: "Above.", side: "above", back: false });
const above = view();
t.set({ step: 1, count: 5, text: "Left.", side: "left", back: true });
const left = view();
const button = document.createElement("button");
const lit = spotlight(button);
console.log(JSON.stringify({ first, second, last, above, left, focus, calls, stopped, props: t.el.style.props,
  lit: [lit.attrs.class, lit.children[0] === button, lit.children[1].attrs.class, lit.children[1].attrs["aria-hidden"]] }));
"""


@needs_node
def test_the_bubble_counts_the_steps_and_escape_ends_only_the_tour(tmp_path):
    o = run_node(tmp_path, TOUR)
    f = o["first"]
    assert f["label"] == "Tour, step 1 of 5" and f["role"] == "dialog" and f["count"] == "1 of 5" and f["back"] is True and f["next"] == "Next"
    assert f["cls"] == "wb-blk pui-card wb-blk-tour-bubble is-right"
    assert f["owl"] == "Reception, idle" and f["cap"] == "Reception" and f["close"] == ["Close", "Close"] and f["tabindex"] == "-1"
    s = o["second"]
    assert s["label"] == "Tour, step 2 of 5" and s["count"] == "2 of 5" and s["back"] is False and s["next"] == "Next"
    assert s["cls"] == "wb-blk pui-card wb-blk-tour-bubble is-below is-end is-phone" and s["text"] == "Everything that waits for you is counted here."
    assert o["props"] == {}, "the block writes no position: the screen places the bubble"
    assert o["focus"] is True, "a step that opens puts the focus on its text"
    assert o["last"]["next"] == "Finish" and o["last"]["count"] == "5 of 5" and o["last"]["cls"].endswith("is-alone")
    assert o["above"]["cls"] == "wb-blk pui-card wb-blk-tour-bubble is-above" and o["above"]["back"] is True, "`back: false` disables Back on any step"
    assert o["left"]["cls"] == "wb-blk pui-card wb-blk-tour-bubble is-left" and o["left"]["back"] is False, "`back: true` enables it on the first"
    assert o["calls"] == ["back", "next", "finish", "back", "close", "close"]
    assert o["stopped"] is True, "Escape ends the tour before any drawer under it"
    assert o["lit"] == ["wb-blk wb-blk-tour-target", True, "wb-blk-tour-ring", "true"]


# --- the gallery ---------------------------------------------------------------------------------------------------------------

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-13"]);
const section = main.querySelector("#ub-13");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((c) => ({ state: c.attrs["data-state"], caption: c.querySelector("figcaption").textContent,
    guide: (c.querySelector(".wb-blk-drawer") || c.querySelector(".wb-blk-gd-sheet") || { attrs: {} }).attrs["aria-label"] || null,
    bubbles: c.querySelectorAll(".wb-blk-tour-bubble").map((b) => b.attrs["aria-label"]), rings: c.querySelectorAll(".wb-blk-tour-ring").length,
    open: (c.querySelector("[role=\"tabpanel\"]") || { attrs: {} }).attrs["aria-label"] || null, text: c.textContent }));
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_gallery_draws_every_state_of_the_boards(tmp_path):
    assert [s for s in EXPECTED_STATES if s.startswith("ub-13/")] == STATES
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["title"] == "UB-13 · Guide and tour"
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = {c["state"]: c for c in o["cells"][mode]}
        assert list(cells) == STATES
        assert all(c["caption"] for c in cells.values())
        assert cells["ub-13/state-pill"]["caption"].startswith("State pill: the runtime’s four states as words in the soft badge")
        assert cells["ub-13/first-run"]["open"] == "Basics" and cells["ub-13/required-done"]["open"] == "Connections"
        assert cells["ub-13/phone-first-run"]["guide"] == "Setup guide, half" and cells["ub-13/phone-required-done"]["open"] == "Connections"
        assert cells["ub-13/skipped"]["guide"] is None
        assert cells["ub-13/guide-basics"]["open"] == "Basics" and cells["ub-13/guide-connections"]["open"] == "Connections" and cells["ub-13/guide-work"]["open"] == "Agents’ work"
        assert cells["ub-13/loading"]["guide"] == "Setup guide, loading" and cells["ub-13/error"]["guide"] == "Setup guide, the read failed"
        for n in range(1, 6):
            assert cells[f"ub-13/step-{n}"]["bubbles"] == [f"Tour, step {n} of 5"] and cells[f"ub-13/step-{n}"]["rings"] == 1
        for n in range(2, 6):
            assert cells[f"ub-13/phone-step-{n}"]["bubbles"] == [f"Tour, step {n} of 5"] and cells[f"ub-13/phone-step-{n}"]["rings"] == 1
        assert cells["ub-13/bubble-first"]["bubbles"] == ["Tour, step 1 of 5"] and "Finish" in cells["ub-13/bubble-last"]["text"]
        assert cells["ub-13/spotlight"]["rings"] == 1 and cells["ub-13/spotlight"]["bubbles"] == []
        for state in ("ub-13/end-skipped", "ub-13/end-finished"):
            assert cells[state]["open"] == "Connections", state
        assert "Telegram is running; WhatsApp is paused." in cells["ub-13/end-finished"]["text"]
        assert "No channel is running yet." in cells["ub-13/end-skipped"]["text"]
        assert "release-checks" in cells["ub-13/part-no-text"]["text"]
        assert "2 of 3 agents have a profile. Without a profile:" in cells["ub-13/part-no-command"]["text"]


def test_the_gallery_module_is_fictional_and_only_adds_its_lines():
    text = (INTERFACE / "demo" / "gallery-guide_tour.js").read_text(encoding="utf-8")
    assert "https://" not in text and "http://" not in text and "@" not in text
    gallery = (INTERFACE / "demo" / "gallery.js").read_text(encoding="utf-8")
    assert gallery.count("gallery-guide_tour.js") == 1 and gallery.count('{ id: "ub-13", title: "UB-13 · Guide and tour", draw: ub13 }') == 1


@needs_node
def test_the_start_text_links_open_places_that_exist(tmp_path):
    out = run_node(tmp_path, r"""
import { linkHash } from "@JS@/app/models/guide.js";
import { parse, canonical } from "@JS@/app/routes.js";
const PID = "3f9a1c07d2b4";
console.log(JSON.stringify(["chat", "inbox", "archive", "instructions"].map((id) => { const h = linkHash(PID, id); return [h, canonical(h) === h, parse(h).name]; })));
""")
    assert [(same, name) for _, same, name in out] == [(True, "agent"), (True, "inbox"), (True, "object"), (True, "object")], out
