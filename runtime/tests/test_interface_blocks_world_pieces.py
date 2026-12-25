"""Tests of the world pieces block (UB-11, UB-11b, UB-11c): the figure in its state's pose with its name label and bubble, the bubble setting, the room's
tab, the building's label, the brackets, the dashed marker, the empty card, the world's twin list (its words, its keyboard and its focus), the canvas
fallback and the city's empty card, their rules and icons, and their section of the gallery. Offline: Node and the shared fake document, and the
stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_world_pieces.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, DEMO, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

MODULES = {
    "pixel-art.js": ["../office/art/character/render.js"],
    "world-labels.js": ["../dom.js", "../frame/icons.js", "../office/overlay.js", "./bust.js"],
    "world-marks.js": ["../dom.js"],
    "world-figure.js": ["../dom.js", "./pixel-art.js", "./world-labels.js", "./world-marks.js"],
    "world-twin.js": ["../dom.js", "../frame/arrows.js", "../format.js", "./children.js", "./world-labels.js"],
    "world-states.js": ["../dom.js", "./copy.js", "./world-marks.js"],
}

# The rules that carry the boards' measures (openhora-bridge.css, the world pieces' lines): (selector, declarations).
RULES = [
    (".wb-blk-art", "display: block; image-rendering: pixelated;"),
    (".wb-blk-art.is-x3", "zoom: 3;"),
    (".wb-blk-art.is-dim", "opacity: 0.5;"),
    (".wb-blk-wp-dim", "opacity: 0.5;"),
    (".wb-blk-wp-at", "position: absolute; left: var(--wb-x, 0px); top: var(--wb-y, 0px);"),
    (".wb-blk-wp-label", "box-sizing: border-box; display: flex; align-items: center; gap: 6px; max-width: 160px; padding: 4px 8px 4px 6px; border: 1px solid var(--pui-border); border-radius: var(--pui-radius); background-color: var(--wb-raised); box-shadow: var(--wb-elev); color: var(--pui-text); font-size: 12px; line-height: 1.2; white-space: nowrap;"),
    (".wb-blk-wp-bubble", "position: relative; box-sizing: border-box; display: flex; align-items: center; gap: 4px; max-width: 240px; padding: 2px 6px; border: 1px solid var(--pui-border); border-radius: var(--pui-radius); background-color: var(--wb-raised); box-shadow: var(--wb-elev); color: var(--pui-text); font-size: 12px; line-height: 1.2; white-space: nowrap;"),
    (".wb-blk-wp-tab", "box-sizing: border-box; display: flex; align-items: center; gap: 6px; max-width: 200px; height: 26px; padding: 0 8px; border: 1px solid var(--pui-border); border-bottom-width: 0; border-radius: var(--pui-radius) var(--pui-radius) 0 0; background-color: var(--wb-raised); color: var(--pui-text); font-size: 12px; line-height: 1.2; white-space: nowrap;"),
    (".wb-blk-wp-tab.is-hover", "background-color: var(--wb-sunken);"),
    (".wb-blk-wp-tab.is-selected", "border-color: var(--pui-theme);"),
    (".wb-blk-wp-dot", "flex: none; width: 8px; height: 8px; border-radius: 9999px; background-color: var(--pui-warn);"),
    (".wb-blk-wp-blabel.is-selected", "border-color: var(--pui-theme);"),
    (".wb-blk-wp-ring", "position: absolute; inset: -6px; pointer-events: none;"),
    (".wb-blk-wp-br", "position: absolute; box-sizing: border-box; width: 12px; height: 12px; border: 0 solid var(--wb-select); filter: drop-shadow(1px 0 0 var(--wb-select-halo)) drop-shadow(-1px 0 0 var(--wb-select-halo)) drop-shadow(0 1px 0 var(--wb-select-halo)) drop-shadow(0 -1px 0 var(--wb-select-halo));"),
    (".wb-blk-wp-say", "max-width: 220px; white-space: normal; justify-content: center;"),
    (".wb-blk-wp-say-text", "min-width: 0; overflow: hidden; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; line-clamp: 2; overflow-wrap: anywhere; text-align: center;"),
    (".wb-blk-wp-say-chip", "display: none; font-family: var(--wb-font-emoji);"),
    (".wb-blk-wp-say.is-chip", "width: 28px; height: 20px; padding: 0;"),
    (".wb-blk-wp-emote", "position: absolute; top: var(--wb-y); left: calc(50% + var(--wb-x)); box-sizing: border-box; width: 24px; height: 24px; display: grid; place-items: center; border: 1px solid var(--pui-border); border-radius: 9999px; background-color: var(--wb-raised); box-shadow: var(--wb-elev); font-family: var(--wb-font-emoji); font-size: 14px; line-height: 1; pointer-events: none;"),
    (".wb-blk-wp-emote.is-left", "left: auto; right: calc(50% + var(--wb-x));"),
    (".wb-blk-wp-marker", "display: block; box-sizing: border-box; width: 48px; height: 48px; border: 2px dashed var(--pui-muted); border-radius: 4px;"),
    (".wb-blk-wp-twin", "box-sizing: border-box; width: 260px; background-color: var(--wb-raised); box-shadow: var(--wb-elev);"),
    (".wb-blk-wp-twin.is-clipped:not(:focus-within)", "position: absolute; width: 1px; height: 1px; margin: -1px; overflow: hidden; clip-path: inset(50%);"),
    (".wb-blk-wp-twin-btn", "box-sizing: border-box; width: 100%; min-height: 32px; display: flex; align-items: center; gap: 8px; padding: 4px 6px; border: 0; border-radius: var(--pui-radius); background-color: transparent; color: var(--pui-text); font: inherit; font-size: 13px; line-height: 1.3; text-align: left; cursor: pointer;"),
    (".wb-blk-wp-sw.is-working", "color: var(--pui-success-ink, color-mix(in oklab, var(--pui-success), var(--pui-text) 25%));"),
    (".wb-blk-wp-sw.is-waiting, .wb-blk-wp-sw.is-held, .wb-blk-wp-sw.is-not-accepted", "color: var(--pui-warn-ink, var(--wb-ink-warn));"),
    (".wb-blk-wp-noproj", "box-sizing: border-box; width: 460px; max-width: 100%; display: flex; flex-direction: column; gap: 10px; padding: 12px; background-color: var(--wb-raised); box-shadow: var(--wb-elev); color: var(--pui-text);"),
]

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the step kinds' icons the interface did not hold yet (lucide's drawings, as the other icon files)
ICONS = {
    "circle-check": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/></svg>',
    "eye": '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"/><circle cx="12" cy="12" r="3"/></svg>',
    "message-circle": '<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/></svg>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>',
}

STATES = [s for s in EXPECTED_STATES if s.startswith("ub-11/")]


def section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-11 world pieces --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules, the icons and the imports ----------------------------------------------------------------------------------------


def test_the_world_pieces_rules():
    text = strip_comments(section())
    lines = [ln for ln in text.splitlines() if ln.strip()]
    assert len(lines) > 40
    for line in lines:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]+; \}", line), f"one rule per line: {line}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-blk" in selector, selector
    for selector, body in RULES:
        assert rule(selector) == declarations(body), selector
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(|data:", text), "tokens only"


def test_the_step_icons_are_files_and_names():
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name, shape in ICONS.items():
        assert (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8") == WRAPPER + shape + "\n", name
    for name in (*ICONS, "pencil", "file-text", "clock", "activity"):
        assert f'"{name}"' in listed, name
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base, name


def test_each_module_imports_only_what_it_needs_and_draws_no_art_by_hand():
    for name, imports in MODULES.items():
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), name
        assert re.findall(r"""from\s+["']([^"']+)["']""", text) == imports, name
        assert "<svg" not in text and "innerHTML" not in text and "fillRect" not in text, name
        for call in re.findall(r"setProperty\(\s*\"([^\"]+)\"", text):
            assert call in ("--wb-x", "--wb-y"), (name, call)


# --- the labels, the bubbles and the setting -----------------------------------------------------------------------------------

LABELS = r"""
import "@FAKE@";
import { nameLabel, stepBubble, heldBubble, roomTab, buildingLabel, showsLabel, bubbleOf, STATE_WORDS, STEP_KINDS } from "@JS@/blocks/world-labels.js";
const d = (n) => n.isText ? n.data : ({ tag: n.tagName, cls: n.attrs.class || "", aria: n.attrs["aria-hidden"] || null, label: n.attrs["aria-label"] || null,
  title: n.attrs.title || null, role: n.attrs.role || null, kids: n.children.map(d) });
const label = nameLabel({ name: "Ada", state: "working" });
const bubble = stepBubble({ kind: "writing", target: "site/pricing.html" });
const kindOnly = stepBubble({ kind: "waiting for a reply" });
const unknown = stepBubble({ kind: "drafting", target: "x" });
const fig = (state, extra = {}) => ({ name: "Ada", state, step: { kind: "writing", target: "a.md" }, ...extra });
const matrix = {};
for (const setting of ["all", "important", "none"]) {
  matrix[setting] = {};
  for (const [key, f] of Object.entries({ working: fig("working"), waiting: fig("waiting"), held: fig("held"), queued: fig("queued", { step: null }), failed: fig("idle", { failed: true }),
    reception: fig("working", { reception: true }), receptionIdle: fig("idle", { reception: true, step: null }) })) {
    const b = bubbleOf(setting, f);
    matrix[setting][key] = [showsLabel(setting, f), b ? b.textContent : null];
  }
}
console.log(JSON.stringify({ label: d(label), labelText: label.textContent, bubble: d(bubble), bubbleText: bubble.textContent, kindOnly: kindOnly.textContent,
  unknown: [unknown.textContent, unknown.children[0].attrs.class], held: [d(heldBubble()), heldBubble().textContent], matrix, words: STATE_WORDS, kinds: STEP_KINDS,
  tab: d(roomTab({ name: "Marketing", agents: 1, waiting: true })), tabText: roomTab({ name: "Marketing", agents: 1, waiting: true }).textContent,
  tabClasses: [roomTab({ name: "A", agents: 1 }), roomTab({ name: "A", agents: 1, hover: true }), roomTab({ name: "A", agents: 1, selected: true }), roomTab({ name: "A", agents: 1, opens: false, hover: true })].map((t) => t.attrs.class),
  blabel: [buildingLabel({ name: "Harbor app" }).attrs.class, buildingLabel({ name: "Harbor app", selected: true }).attrs.class, buildingLabel({ name: "Harbor app" }).textContent],
  states: Object.keys(STATE_WORDS).map((s) => [nameLabel({ name: "B", state: s }).textContent, nameLabel({ name: "B", state: s }).querySelector(".wb-blk-avatar-mark").attrs.class]) }));
"""


@needs_node
def test_the_label_the_bubbles_and_the_tabs(tmp_path):
    o = run_node(tmp_path, LABELS)
    assert o["words"] == {"working": "working", "waiting": "waiting for you", "queued": "queued", "idle": "idle", "off": "off", "held": "held", "not-accepted": "not accepted"}
    assert o["kinds"] == {"looking up": "search", "reading": "file-text", "writing": "pencil", "running a check": "circle-check", "asking a colleague": "message-circle",
                          "waiting for a reply": "clock", "reviewing": "eye", "working": "activity", "handing over": "send"}
    label = o["label"]
    assert label["cls"] == "wb-blk-wp-label" and label["aria"] == "true", "the twin list names the figure; the label is for the eye"
    avatar, text = label["kids"]
    assert avatar["cls"] == "wb-blk-avatar wb-blk-wp-av" and avatar["role"] == "img" and avatar["label"] == "Ada, working" and avatar["title"] == "Ada, working"
    assert avatar["kids"][1]["cls"] == "wb-blk-avatar-mark is-working"
    assert [k["cls"] for k in text["kids"]] == ["wb-blk-name-link", "wb-blk-wp-label-sub wb-blk-wp-sw is-working"] and text["kids"][0]["title"] == "Ada"
    assert o["labelText"] == "Adaworking"
    assert [s[0] for s in o["states"]] == ["Bworking", "Bwaiting for you", "Bqueued", "Bidle", "Boff", "Bheld", "Bnot accepted"]
    assert o["bubble"]["cls"] == "wb-blk-wp-bubble" and o["bubble"]["aria"] == "true"
    assert o["bubble"]["kids"][0]["cls"] == "wb-icon wb-icon-pencil wb-i12"
    assert o["bubble"]["kids"][2]["cls"] == "wb-blk-wp-bubble-target" and o["bubble"]["kids"][2]["title"] == "site/pricing.html"
    assert o["bubbleText"] == "writingsite/pricing.html" and o["kindOnly"] == "waiting for a reply"
    assert o["unknown"] == ["workingx", "wb-icon wb-icon-activity wb-i12"], "a kind outside the closed list reads as the generic word"
    assert o["held"][1] == "!held" and o["held"][0]["kids"][0]["cls"] == "wb-blk-wp-bang"
    assert o["tabText"] == "Marketing1" and [k["cls"] for k in o["tab"]["kids"]] == ["wb-blk-wp-tab-name", "pui-badge pui-soft pui-theme pui-rounded-full", "wb-blk-wp-dot"]
    assert o["tab"]["aria"] == "true"
    assert o["tabClasses"] == ["wb-blk-wp-tab is-opens", "wb-blk-wp-tab is-opens is-hover", "wb-blk-wp-tab is-opens is-selected", "wb-blk-wp-tab"], "a tab that opens nothing has no hover"
    assert o["blabel"] == ["wb-blk-wp-blabel", "wb-blk-wp-blabel is-selected", "Harbor app"]


@needs_node
def test_the_bubble_setting(tmp_path):
    m = run_node(tmp_path, LABELS)["matrix"]
    assert m["all"] == {"working": [True, "writinga.md"], "waiting": [True, None], "held": [True, "!held"], "queued": [True, None], "failed": [True, "writinga.md"],
                        "reception": [True, "writinga.md"], "receptionIdle": [True, None]}
    # important: only a figure that waits for the person, is held, had a failed run, or is the reception on a step
    assert m["important"] == {"working": [False, None], "waiting": [True, None], "held": [True, "!held"], "queued": [False, None], "failed": [True, "writinga.md"],
                              "reception": [True, "writinga.md"], "receptionIdle": [False, None]}
    assert all(v == [False, None] for v in m["none"].values())
    # a figure that waits for the person has no bubble in any setting (OPEN-23)
    assert all(m[s]["waiting"][1] is None for s in m)


# --- the figure ------------------------------------------------------------------------------------------------------------------

FIGURE = r"""
import "@FAKE@";
import { createFigure } from "@JS@/blocks/world-figure.js";
import { keyFrames, artCanvas, hairRow } from "@JS@/blocks/pixel-art.js";
import { LOOKS } from "@DEMO@/gallery-data.js";
const look = LOOKS.ada;
const calls = [], painted = [];
const f = createFigure({ onOpen: () => calls.push("open"), onFollow: () => calls.push("follow"), onPoint: (over) => calls.push(over ? "in" : "out"), paint: (c, b) => painted.push([b.w, b.h]) });
const show = () => ({ cls: f.el.attrs.class, kids: f.el.children.map((n) => n.attrs.class), head: (f.el.querySelector(".wb-blk-wp-head") || { style: { props: {} } }).style.props,
  headKids: f.el.querySelector(".wb-blk-wp-head") ? f.el.querySelector(".wb-blk-wp-head").children.map((n) => n.attrs.class) : [], canvas: f.el.children[0].attrs });
f.set({ name: "Ada", look, state: "working", pose: "type", dir: "up", step: { kind: "writing", target: "a.md" } });
const working = show();
f.set({ name: "Ada", look, state: "working", pose: "sit", dir: "up", setting: "none", marked: true });
const marked = show();
f.set({ name: "Clara", look, state: "not-accepted", pose: "sit", dir: "up", setting: "none", dim: true, scale: 4 });
const dim = show();
f.set({ name: "Bruno", look, state: "waiting", pose: "raise_hand", dir: "down", scale: 2 });
const waiting = show();
const fire = (type) => (f.el.listeners[type] || []).forEach((fn) => fn({}));
["mouseenter", "click", "dblclick", "mouseleave"].forEach(fire);
const fireWith = (type, detail) => (f.el.listeners[type] || []).forEach((fn) => fn({ detail }));
const before = calls.length;
fireWith("click", 1); fireWith("click", 2); fireWith("dblclick", 2);
const double = calls.slice(before);
let thrown = null;
try { artCanvas({ data: new Uint8ClampedArray(4), w: 1, h: 1 }, 7); } catch (e) { thrown = e.message; }
console.log(JSON.stringify({ working, marked, dim, waiting, calls: calls.slice(0, before), double, painted, thrown, frames: ["type", "walk", "raise_hand", "wait", "sit", "stand", "sleep"].map((p) => keyFrames(p)),
  rows: [hairRow("type"), hairRow("sit"), hairRow("stand"), hairRow("raise_hand", true), hairRow("walk")] }));
"""


@needs_node
def test_the_figure_its_head_its_brackets_and_its_events(tmp_path):
    o = run_node(tmp_path, FIGURE.replace("@DEMO@", DEMO.as_uri()))
    w = o["working"]
    assert w["cls"] == "wb-blk wb-blk-wp-fig" and w["kids"] == ["wb-blk-art is-x3", "wb-blk-wp-head"]
    assert w["canvas"]["width"] == "24" and w["canvas"]["height"] == "37" and w["canvas"]["aria-hidden"] == "true"
    assert w["headKids"] == ["wb-blk-wp-bubble", "wb-blk-wp-label"], "the bubble stands over the label"
    assert w["head"] == {"--wb-y": f"{o['rows'][0] * 3}px"}
    m = o["marked"]
    assert m["cls"] == "wb-blk wb-blk-wp-fig is-marked" and m["kids"] == ["wb-blk-art is-x3", "wb-blk-wp-ring"], "setting none: no head; the brackets when marked"
    assert o["dim"]["kids"] == ["wb-blk-art is-x4 is-dim"] and o["dim"]["cls"] == "wb-blk wb-blk-wp-fig"
    assert o["waiting"]["headKids"] == ["wb-blk-wp-label"] and o["waiting"]["head"] == {"--wb-y": f"{o['rows'][2] * 2}px"}
    assert o["calls"] == ["in", "open", "follow", "out"]
    assert o["double"] == ["open", "follow"], "a double-click opens the drawer once (its second click is ignored), then follows"
    assert o["painted"] == [[24, 37]] * 4
    assert o["thrown"] == "a piece is shown at 1 to 6 times its size"
    assert o["rows"] == [12, 12, 8, 12, 8], "seated, the hair drops SEAT_DROP rows"
    assert o["frames"] == [
        {"frames": [{"frame": 0, "ms": 0}, {"frame": 1, "ms": 120}, {"frame": 2, "ms": 240}, {"frame": 3, "ms": 360}], "cycleMs": 480},
        {"frames": [{"frame": 0, "ms": 0}, {"frame": 1, "ms": 140}, {"frame": 2, "ms": 280}, {"frame": 3, "ms": 420}], "cycleMs": 560},
        {"frames": [{"frame": 0, "ms": 0}, {"frame": 1, "ms": 320}], "cycleMs": 640},
        {"frames": [{"frame": 0, "ms": 0}, {"frame": 1, "ms": 480}], "cycleMs": 960},
        {"frames": [{"frame": 0, "ms": 0}, {"frame": 1, "ms": 800}], "cycleMs": 1600},
        {"frames": [{"frame": 0, "ms": 0}, {"frame": 1, "ms": 650}], "cycleMs": 1300},
        {"frames": [{"frame": 0, "ms": 0}, {"frame": 1, "ms": 1000}], "cycleMs": 2000},
    ]


# --- the marks -------------------------------------------------------------------------------------------------------------------

MARKS = r"""
import "@FAKE@";
import { brackets, marker, emptyCard, missingArt, worldHint, placeAt, boardHint, WORLD_WORDS } from "@JS@/blocks/world-marks.js";
const b = brackets();
const placed = placeAt(marker(), 12.4, 30.6);
const widths = [180, 200, 220, 160].map((width) => emptyCard(WORLD_WORDS.noChannel, { width }).attrs.class);
const card = emptyCard(WORLD_WORDS.emptyRoom), tip = worldHint(boardHint("Engineering")), miss = missingArt("desk art: not drawn yet");
console.log(JSON.stringify({ widths, ring: [b.attrs.class, b.attrs["aria-hidden"], b.children.map((c) => c.attrs.class)], placed: [placed.attrs.class, placed.attrs["aria-hidden"], placed.style.props],
  card: [card.attrs.class, card.children[0].tagName, card.textContent], tip: [tip.attrs.class, tip.attrs.role, tip.textContent], miss: [miss.tagName, miss.attrs.class, miss.textContent], words: WORLD_WORDS }));
"""


@needs_node
def test_the_brackets_the_marker_the_card_and_the_hint(tmp_path):
    o = run_node(tmp_path, MARKS)
    assert o["ring"] == ["wb-blk-wp-ring", "true", ["wb-blk-wp-br is-tl", "wb-blk-wp-br is-tr", "wb-blk-wp-br is-bl", "wb-blk-wp-br is-br"]]
    assert o["placed"] == ["wb-blk-wp-marker wb-blk-wp-at", "true", {"--wb-x": "12px", "--wb-y": "31px"}]
    assert o["card"] == ["pui-card wb-blk-wp-empty", "P", "No agent works in this room yet."]
    assert o["widths"] == ["pui-card wb-blk-wp-empty is-w180", "pui-card wb-blk-wp-empty is-w200", "pui-card wb-blk-wp-empty is-w220", "pui-card wb-blk-wp-empty"]
    for width in (180, 200, 220):
        assert rule(f".wb-blk-wp-empty.is-w{width}") == declarations(f"max-width: {width}px;"), "the boards' widths for the longer sentences"
    assert o["tip"] == ["pui-tooltip wb-blk-wp-tip", "tooltip", "Open the Engineering board"]
    assert o["miss"] == ["P", "wb-blk-wp-missing", "desk art: not drawn yet"]
    assert o["words"] == {
        "emptyRoom": "No agent works in this room yet.",
        "noAreaAgent": "This project has no area agents in its configuration.",
        "noChannel": "No channel is set up yet.",
        "noSource": "No source yet. Add one with New source.",
        "noProject": "The service has no project. Start it with --project <folder>.",
        "cityFallback": "This browser cannot draw the city. Every project is listed below.",
        "officeFallback": "This browser cannot draw the office. Every agent is listed below.",
        "projects": "Projects",
        "otherProjects": "Other projects",
    }


# --- the twin list ---------------------------------------------------------------------------------------------------------------

TWIN = r"""
import "@FAKE@";
import { createWorldTwin } from "@JS@/blocks/world-twin.js";
const opened = [], focused = [];
const t = createWorldTwin({ onOpen: (e) => opened.push(e.id), onFocusEntry: (e) => focused.push(e ? e.id : null) });
const entries = [
  { kind: "room", id: "reception", name: "Reception", agents: 1 },
  { kind: "figure", id: "reception", name: "Reception", state: "idle", room: "Reception" },
  { kind: "object", id: "channel", hint: "Open the Telegram channel" },
  { kind: "room", id: "engineering", name: "Engineering", agents: 1, waiting: true },
  { kind: "figure", id: "ada", name: "Ada", state: "working", room: "Engineering", decisions: 1 },
  { kind: "object", id: "board", hint: "Open the Engineering board" },
  { kind: "room", id: "design", name: "Design", agents: 3 },
];
t.set({ title: "Northwind site", entries });
const list = t.el.children[1];
const buttons = () => list.querySelectorAll("button");
const rows = () => buttons().map((b) => ({ label: b.attrs["aria-label"] || null, text: b.textContent, kids: b.children.map((c) => c.attrs.class), type: b.attrs.type, cls: b.attrs.class }));
const first = rows();
const key = (k) => (list.listeners.keydown || []).forEach((fn) => fn({ key: k, preventDefault() {}, stopPropagation() {} }));
const at = () => buttons().indexOf(document.activeElement);
const moves = [];
buttons()[0].focus(); (buttons()[0].listeners.focus || []).forEach((fn) => fn({}));
key("ArrowDown"); moves.push(at()); key("ArrowDown"); moves.push(at()); key("End"); moves.push(at()); key("ArrowDown"); moves.push(at());
key("ArrowUp"); moves.push(at()); key("Home"); moves.push(at()); key("ArrowUp"); moves.push(at());
(buttons()[0].listeners.blur || []).forEach((fn) => fn({}));
buttons()[4].click();
const ada = t.buttonOf({ kind: "figure", id: "ada" });
const dropped = ada.dropped || 0;
t.set({ title: "Northwind site", entries: [...entries.slice(0, 4), { ...entries[4], state: "waiting", decisions: 2 }, entries[5]] });
const after = rows();
console.log(JSON.stringify({ root: [t.el.tagName, t.el.attrs.class, t.el.attrs["aria-label"]], head: [t.el.children[0].attrs.class, t.el.children[0].children[0].attrs.class, t.el.children[0].textContent],
  list: [list.tagName, list.attrs.class, list.children.map((li) => [li.tagName, li.attrs.class])[0]], first, moves, opened, focused, after,
  kept: t.buttonOf({ kind: "figure", id: "ada" }) === ada, droppedBefore: dropped, droppedAfter: ada.dropped || 0, gone: t.buttonOf({ kind: "room", id: "design" }) }));
"""


@needs_node
def test_the_twin_list_its_words_its_keys_and_its_focus(tmp_path):
    o = run_node(tmp_path, TWIN)
    assert o["root"] == ["SECTION", "wb-blk pui-card wb-blk-wp-twin is-clipped", "Northwind site"], "clipped until an entry holds the focus"
    assert o["head"] == ["pui-card-header", "wb-blk-t-section", "Northwind site"]
    assert o["list"] == ["UL", "pui-list wb-blk-wp-twin-list", ["LI", "pui-list-item"]]
    rows = o["first"]
    assert all(r["type"] == "button" and r["cls"] == "wb-blk-wp-twin-btn" for r in rows)
    assert [r["label"] for r in rows] == ["Reception, 1 agent", "Reception, idle, in Reception", None, "Engineering, 1 agent, a decision waits",
                                         "Ada, working, in Engineering, 1 decision", None, "Design, 3 agents"]
    assert [r["text"] for r in rows] == ["Reception1 agent", "Receptionidle, in Reception", "Open the Telegram channel", "Engineering1 agent",
                                        "Adaworking, in Engineering, 1 decision", "Open the Engineering board", "Design3 agents"]
    assert rows[3]["kids"] == ["wb-blk-wp-twin-text", "wb-blk-wp-dot"] and rows[4]["kids"] == ["wb-blk-avatar wb-blk-wp-av", "wb-blk-wp-twin-text"]
    assert o["moves"] == [1, 2, 6, 6, 5, 0, 0], "Up and Down move one entry, Home and End to the ends; they stop at the ends"
    assert o["opened"] == ["ada"]
    assert o["focused"] == ["reception", None], "the focused entry's piece wears the brackets; leaving clears them"
    assert o["after"][4]["label"] == "Ada, waiting for you, in Engineering, 2 decisions" and len(o["after"]) == 6
    assert o["kept"] is True and o["droppedAfter"] == o["droppedBefore"], "a redraw keeps the button that holds the focus"
    assert o["gone"] is None


WORDS = r"""
import "@FAKE@";
import { entryWords, agentsWord } from "@JS@/blocks/world-twin.js";
console.log(JSON.stringify({ project: entryWords({ kind: "project", id: "a", name: "Atlas docs" }),
  projectFull: entryWords({ kind: "project", id: "n", name: "Northwind site", agents: 4, waiting: true }),
  building: entryWords({ kind: "building", id: "n", name: "Northwind site", agents: 26, notDrawn: 2 }),
  single: entryWords({ kind: "building", id: "n", name: "Northwind site", agents: 25, notDrawn: 1 }), one: agentsWord(1), many: agentsWord(0) }));
"""


@needs_node
def test_the_city_entries_and_the_building_entry_past_24_agents(tmp_path):
    o = run_node(tmp_path, WORDS)
    assert o["project"] == {"name": "Atlas docs", "sub": None, "label": None, "dot": False}
    assert o["projectFull"] == {"name": "Northwind site", "sub": "4 agents, a decision waits", "label": "Northwind site, 4 agents, a decision waits", "dot": False}
    assert o["building"] == {"name": "Northwind site", "sub": "26 agents; 2 more agents are not drawn; they are listed below.",
                             "label": "Northwind site, 26 agents, 2 more agents are not drawn; they are listed below.", "dot": False}
    assert o["single"] == {"name": "Northwind site", "sub": "25 agents; 1 more agent is not drawn; it is listed below.",
                           "label": "Northwind site, 25 agents, 1 more agent is not drawn; it is listed below.", "dot": False}, "one agent not drawn: the singular"
    assert o["one"] == "1 agent" and o["many"] == "0 agents"


# --- the world's states ----------------------------------------------------------------------------------------------------------

STATES_JS = r"""
import "@FAKE@";
import { canvasFallback, noProjectCard } from "@JS@/blocks/world-states.js";
import { createWorldTwin } from "@JS@/blocks/world-twin.js";
const twin = createWorldTwin({ onOpen() {}, clipped: false });
twin.set({ title: "Projects", entries: [{ kind: "project", id: "a", name: "Atlas docs" }] });
const fb = canvasFallback("city", twin.el);
const other = createWorldTwin({ onOpen() {}, clipped: false });
const office = canvasFallback("office", other.el);
const copied = [], timers = [];
let answer = true;
const later = (fn, ms) => timers.push([fn, ms]);
const card = noProjectCard({ command: "openhora serve --project northwind-site", copy: async (t) => { copied.push(t); return answer; }, later });
const copy = card.querySelector("button");
const status = card.querySelector(".wb-blk-copy-status");
const idle = [copy.attrs["aria-label"], copy.textContent];
const kids = card.children.map((n) => n.attrs.class), field = card.children[1].children.map((n) => n.attrs.class);
const press = async () => { for (const fn of copy.listeners.click || []) await fn({}); };
await press();
const done = [copy.attrs["aria-label"], copy.textContent, status.textContent, timers.map((t) => t[1])];
timers[0][0]();
const back = [copy.attrs["aria-label"], copy.textContent];
answer = false;
await press();
const failed = [copy.attrs["aria-label"], copy.textContent, status.textContent, status.attrs.class];
console.log(JSON.stringify({ idle, done, back, failed, kids, field, fb: [fb.attrs.class, fb.children[0].attrs.class, fb.children[0].attrs.role, fb.children[0].textContent, fb.children[1].attrs.class],
  office: office.children[0].textContent,
  card: [card.attrs.class, card.attrs.role, card.children[0].textContent, card.querySelector("code").textContent, card.querySelector("code").attrs.class],
  copy: [copy.attrs.type, copy.attrs.class], copied }));
"""


@needs_node
def test_the_canvas_fallback_and_the_city_with_no_project(tmp_path):
    o = run_node(tmp_path, STATES_JS)
    assert o["fb"] == ["wb-blk wb-blk-wp-fb", "pui-card wb-blk-wp-fbline", "status", "This browser cannot draw the city. Every project is listed below.", "wb-blk pui-card wb-blk-wp-twin"]
    assert o["office"] == "This browser cannot draw the office. Every agent is listed below."
    assert o["card"] == ["wb-blk pui-card wb-blk-wp-noproj", "status", "The service has no project. Start it with --project <folder>.",
                         "openhora serve --project northwind-site", "wb-blk-t-code wb-blk-command-code"]
    # the command is UB-09's Copy field: Copied for 2 s, announced as the button's name, and the line when the browser refuses
    assert o["kids"] == [None, "wb-blk-cmd"] and o["field"] == ["wb-blk-command", "wb-blk-copy-status"]
    assert o["copy"] == ["button", "pui-btn pui-outline pui-surface wb-blk-copy"]
    assert o["idle"] == ["Copy: start the service", "Copy"]
    assert o["done"] == ["Copied", "Copied", "", [2000]]
    assert o["back"] == ["Copy: start the service", "Copy"]
    assert o["failed"] == ["Copy: start the service", "Copy", "Could not copy. Select the command and copy it.", "wb-blk-copy-status is-error"]
    assert o["copied"] == ["openhora serve --project northwind-site"] * 2


# --- the gallery -----------------------------------------------------------------------------------------------------------------

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-11"]);
const section = main.querySelector("#ub-11");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => ({ state: cell.attrs["data-state"], caption: cell.children[1].textContent,
    blk: cell.children[0].attrs.class, figs: cell.querySelectorAll(".wb-blk-wp-fig").length, arts: cell.querySelectorAll("canvas").length, text: cell.children[0].textContent,
    missing: cell.querySelectorAll(".wb-blk-wp-missing").map((m) => m.textContent), focus: cell.querySelectorAll(".is-focus").map((b) => b.attrs["aria-label"] || b.textContent),
    rings: cell.querySelectorAll(".wb-blk-wp-ring").length, ada: (cell.querySelector(".wb-blk-wp-fig") || { style: { props: {} } }).style.props,
    empty: cell.querySelectorAll(".wb-blk-wp-empty").map((e) => e.attrs.class) }));
}
console.log(JSON.stringify(out));
"""

# UB-11 drawn alone, with canvases that keep the pixels put on them: what each building of UB-11b shows, and where the picture and its label are placed.
# The footprint of a building is 896 px wide and shown at 1/8, and the picture is the box of a four-floor building.
CITY_GALLERY = r"""
import "@FAKE@";
import { ub11 } from "@DEMO@/gallery-world_pieces.js";
import { buildingBox } from "@JS@/office/city/sizes.js";
globalThis.ImageData = class { constructor(data, w, h) { this.data = data; this.width = w; this.height = h; } };
const element = document.createElement;
document.createElement = (tag) => { const n = element(tag); if (tag === "canvas") n.getContext = () => ({ putImageData: (image) => { n.pixels = image; } }); return n; };
const column = document.createElement("div");
ub11(column);
const box = buildingBox({ x: 0, y: 0, w: 896 }, 4);
const city = (cell) => ({
  pictures: cell.querySelectorAll("canvas").map(({ pixels }) => ({ w: pixels.width, h: pixels.height, data: Buffer.from(pixels.data).toString("base64"),
    colours: new Set(new Uint32Array(Uint8ClampedArray.from(pixels.data).buffer)).size })),
  frames: cell.querySelectorAll(".wb-gal-bld").map((b) => b.style.props["--wb-gal-h"]),
  tops: cell.querySelectorAll(".wb-gal-bld").map((b) => b.style.props["--wb-y"]), feet: cell.querySelectorAll(".wb-blk-wp-blabel").map((l) => l.style.props["--wb-y"]),
});
const out = { size: [box.w / 8, box.h / 8] };
for (const state of ["city-default", "city-one-building"]) out[state] = city(column.querySelector(`[data-state="ub-11/${state}"]`));
console.log(JSON.stringify(out));
"""

CAPTIONS = {
    "ub-11/fig-working": "Working · pose type, at its seat, faces up (its back to the room), screen code · with its name label and its step bubble (setting all)",
    "ub-11/fig-waiting": "Waiting for you · pose raise_hand, standing at the room's board, faces down (towards the person) · no bubble until OPEN-23 is answered",
    "ub-11/setting-important": "important (the default at every width): only the figures that wait for you, are held, had a failed run or are the reception on a step (a held figure's “!” bubble shows here, drawn in the figure states)",
    "ub-11/tab-hover": "A room's tab under the pointer: the sunken fill, the hint, and brackets round the room",
    "ub-11/city-default": "Default: one building per project, labelled with its name",
    "ub-11/more-than-24": "More than 24 agents: the first 24 are drawn and the rooms of the others are drawn empty; the twin list is open on the building’s entry, which says “2 more agents are not drawn; they are listed below.”",
}


@needs_node
def test_the_gallery_city_draws_a_live_building_for_each_project_with_its_label_on_the_roof(tmp_path):
    o = run_node(tmp_path, CITY_GALLERY.replace("@DEMO@", DEMO.as_uri()))
    three, one = o["city-default"], o["city-one-building"]
    assert len(three["pictures"]) == 3 and len(one["pictures"]) == 1
    for picture in three["pictures"] + one["pictures"]:
        assert [picture["w"], picture["h"]] == o["size"], "the live painter's facade over a footprint, at the size the code gives"
        assert picture["colours"] > 8, "a painted picture, not a blank one"
    assert len({p["data"] for p in three["pictures"]}) == 3, "each project has its own building"
    for cell in (three, one):
        assert cell["frames"] == [f"{p['h']}px" for p in cell["pictures"]], "the frame is as high as the picture: a building with a back yard is lower than its picture"
        assert cell["feet"] == cell["tops"] and all(cell["tops"]), "each label stands on the roof of its building, with no back yard between them"


@needs_node
def test_the_gallery_section_draws_every_state_in_both_modes(tmp_path):
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", DEMO.as_uri()))
    assert o["title"] == "UB-11 · World pieces"
    dark, light = o["cells"]["wb-gal-dark"], o["cells"]["wb-gal-light"]
    assert [c["state"] for c in dark] == STATES and [c["state"] for c in light] == STATES
    assert len(STATES) == len(set(STATES))
    for a, b in zip(dark, light):
        assert a == b, a["state"]
    cells = {c["state"]: c for c in dark}
    for state, caption in CAPTIONS.items():
        assert cells[state]["caption"] == caption, state
    assert all(c["blk"] == "wb-blk" for c in dark)
    assert "writing" in cells["ub-11/fig-working"]["text"] and "Ada" in cells["ub-11/fig-working"]["text"]
    assert cells["ub-11/fig-type-frames"]["arts"] == 4 and cells["ub-11/fig-hand-frames"]["arts"] == 2 and cells["ub-11/fig-walk-frames"]["arts"] == 4
    assert cells["ub-11/fig-hand-frames"]["text"].endswith("frame 1 · 320 ms, then frame 0 at 640 ms")
    # the setting: all draws three labels, important one (Bruno waits), none no label
    assert [cells[f"ub-11/setting-{s}"]["text"].count("waiting for you") for s in ("all", "important", "none")] == [1, 1, 0]
    assert "writing" in cells["ub-11/setting-all"]["text"] and "writing" not in cells["ub-11/setting-important"]["text"]
    assert cells["ub-11/figure-hover"]["rings"] == 1 and cells["ub-11/figure-click"]["rings"] == 0
    assert cells["ub-11/figure-focus"]["focus"] == ["Ada, working, in Engineering, 1 decision"]
    assert cells["ub-11/city-focus"]["focus"] == ["Atlas docs"] and cells["ub-11/city-hover"]["rings"] == 1
    assert cells["ub-11/city-default"]["arts"] == 3 and cells["ub-11/city-one-building"]["arts"] == 1, "one canvas for each building the live painter drew"
    assert not any("city art" in m for c in dark for m in c["missing"]), "no city cell is captioned as missing"
    assert cells["ub-11/more-than-24"]["focus"] == ["Northwind site, 26 agents, 2 more agents are not drawn; they are listed below."]
    assert "No agent works in this room yet." in cells["ub-11/room-empty"]["text"]
    assert "No channel is set up yet." in cells["ub-11/reception-no-channel"]["text"]
    assert "No source yet. Add one with New source." in cells["ub-11/archive-no-source"]["text"]
    assert [cells[s]["empty"] for s in ("ub-11/room-empty", "ub-11/reception-no-channel", "ub-11/archive-no-source", "ub-11/building-no-area-agent")] == [
        ["pui-card wb-blk-wp-empty wb-blk-wp-at"], ["pui-card wb-blk-wp-empty is-w180 wb-blk-wp-at"], ["pui-card wb-blk-wp-empty is-w200 wb-blk-wp-at"], ["pui-card wb-blk-wp-empty is-w220 wb-blk-wp-at"]]
    assert "This project has no area agents in its configuration." in cells["ub-11/building-no-area-agent"]["text"]
    assert cells["ub-11/building-not-accepted"]["figs"] == 3 and "Ada" not in cells["ub-11/building-not-accepted"]["text"], "not accepted: no labels"
    # a piece the art lacks is captioned, never drawn by hand
    assert cells["ub-11/fig-reception"]["missing"] == ["owl: new art, not drawn yet"]
    assert cells["ub-11/label-reception"]["missing"] == ["owl: new art, not drawn yet"], "the owl's avatar is new art: captioned"
    assert "npm test -- --reporter=dot site/pricing.spec.js site/plans.spec.js" in cells["ub-11/bubble-command"]["text"], "the board's command (its files named .spec.js, as a .test.js name reads as a host to the demo check), under 80 characters"
    assert cells["ub-11/figure-hover"]["ada"] == {"--wb-x": "96px", "--wb-y": "80px"}, "Ada stands clear of the room's caption at its foot"
    assert all(m.endswith(("not drawn yet", "not exported yet")) for c in dark for m in c["missing"])


ALLOWED = {"Northwind", "Harbor", "Atlas", "Ada", "Bruno", "Clara", "Reception", "Engineering", "Marketing", "Design", "Break", "Archive", "Open", "Telegram",
           "Customer", "Success", "Documentation", "The", "Projects"}


def test_the_gallery_section_is_fictional_and_draws_no_art_by_hand():
    text = (DEMO / "gallery-world_pieces.js").read_text(encoding="utf-8")
    assert "https://" not in text and "http://" not in text and "@" not in text
    assert "<svg" not in text and "innerHTML" not in text and "fillRect" not in text
    for domain in set(re.findall(r"\b(?:[a-z0-9-]+\.)+(?:com|org|net|io|dev|app|ai|co|example|test)\b(?![.\w])", text)):
        assert domain == "northwind.example", domain   # a file name (site/plans.test.js) is not a host
    for value in re.findall(r'name: "([^"\n]*)"', text):
        for word in re.findall(r"\b[A-Z][a-z]+\b", value):
            assert word in ALLOWED, f"{word!r} in {value!r} is not a known fictional name"
    gallery = (DEMO / "gallery.js").read_text(encoding="utf-8")
    assert 'import { ub11 } from "./gallery-world_pieces.js";' in gallery and '{ id: "ub-11", title: "UB-11 · World pieces", draw: ub11 },' in gallery


COSTUME = r"""
import "@FAKE@";
import { figureCanvas } from "@JS@/blocks/pixel-art.js";
import { lookFor } from "@JS@/office/look.js";
const look = lookFor("ada");
const sum = (buf) => { let h = 0; for (let i = 0; i < buf.data.length; i++) h = (Math.imul(h, 31) + buf.data[i]) | 0; return h; };
const hash = (extra) => { const got = []; figureCanvas(look, { pose: "stand", dir: "down", ...extra }, 3, { paint: (c, buf) => got.push(sum(buf)) }); return got[0]; };
console.log(JSON.stringify({ none: hash({}), santa: hash({ costume: "santa" }), mask: hash({ costume: "mask" }), vampire: hash({ costume: "vampire" }) }));
"""


@needs_node
def test_a_costume_reaches_the_renderer(tmp_path):
    out = run_node(tmp_path, COSTUME)
    assert out["santa"] != out["none"] and out["vampire"] != out["none"], "a costume the renderer draws changes the figure"
    assert out["mask"] == out["none"], "a word the renderer does not draw is ignored"


FIGURE_COSTUME = r"""
import "@FAKE@";
import { createFigure } from "@JS@/blocks/world-figure.js";
import { lookFor } from "@JS@/office/look.js";
const sum = (buf) => { let h = 0; for (let i = 0; i < buf.data.length; i++) h = (Math.imul(h, 31) + buf.data[i]) | 0; return h; };
const seen = [];
const fig = createFigure({ paint: (c, buf) => seen.push(sum(buf)) });
const model = { name: "Ada", state: "working", look: lookFor("ada"), pose: "type", dir: "up", scale: 3, costume: null };
fig.set(model); const plain = seen.pop();
fig.set({ ...model, costume: "santa" }); const dressed = seen.pop();
fig.setFrame(1); const dressedFrame1 = seen.pop();
fig.set(model); fig.setFrame(1); const plainFrame1 = seen.pop();
console.log(JSON.stringify({ plain, dressed, dressedFrame1, plainFrame1 }));
"""


@needs_node
def test_a_dressed_figure_is_drawn_with_its_costume_on_every_frame(tmp_path):
    out = run_node(tmp_path, FIGURE_COSTUME)
    assert out["dressed"] != out["plain"], "a figure given a costume is drawn differently from the undressed one"
    assert out["dressedFrame1"] != out["plainFrame1"], "the costume stays on when the figure changes frame"


KEPT = r"""
import "@FAKE@";
import { createFigure } from "@JS@/blocks/world-figure.js";
import { createOwl } from "@JS@/blocks/world-owl.js";
import { lookFor } from "@JS@/office/look.js";
const out = {};
const watch = (name, block, models) => {
  block.set(models[0]);
  const canvas = block.el.children[0];
  const was = canvas.dropped || 0;
  block.setFrame(1); block.setFrame(0); block.mark(true); block.mark(false); block.set(models[1]); block.setFrame(1); block.rescale(2);
  out[name] = { first: block.el.children[0] === canvas, taken: (canvas.dropped || 0) - was, canvases: block.el.children.filter((n) => (n.attrs.class || "").includes("wb-blk-art")).length, kids: block.el.children.map((n) => n.attrs.class) };
};
const ada = { name: "Ada", state: "working", look: lookFor("ada"), pose: "type", dir: "up", scale: 3, step: { kind: "writing", target: "a.md" } };
watch("figure", createFigure({ paint: () => {} }), [ada, { ...ada, pose: "walk", dir: "down", marked: true }]);
watch("owl", createOwl({ paint: () => {} }), [{ frame: "type", scale: 3 }, { frame: "raise", scale: 3 }]);
// what stays around the picture is left in the page too: the wing's button (its focus, a press on it) and a figure's label
const around = (name, block, model, cls) => {
  block.set(model);
  const find = () => block.el.children.find((n) => (n.attrs.class || "") === cls);
  const node = find(), was = node ? node.dropped || 0 : -1;
  block.mark(true); block.mark(false); block.mark(true); block.setFrame(1); block.rescale(2);
  if (name === "wing") block.set(model);
  out[name] = { there: Boolean(node) && find() === node, taken: node ? (node.dropped || 0) - was : -1 };
};
around("wing", createOwl({ paint: () => {} }), { frame: "raise", scale: 3 }, "wb-blk-wp-owl-wing");
around("head", createFigure({ paint: () => {} }), ada, "wb-blk-wp-head");
// a dimmed figure stays dim at another scale
const dimmed = createFigure({ paint: () => {} });
dimmed.set({ ...ada, dim: true });
dimmed.rescale(2);
out.dim = dimmed.el.children[0].attrs.class;
console.log(JSON.stringify(out));
"""


@needs_node
def test_what_stays_around_a_picture_is_never_taken_out_and_a_dimmed_figure_stays_dim_at_another_scale(tmp_path):
    out = run_node(tmp_path, KEPT)
    for name in ("wing", "head"):
        assert out[name] == {"there": True, "taken": 0}, (name, out[name])
    assert "is-dim" in out["dim"] and "is-x2" in out["dim"], out["dim"]


@needs_node
def test_the_picture_of_a_figure_and_of_the_owl_never_leaves_the_page(tmp_path):
    """A canvas taken out of the page between a press and its release gets no click from the browser: each frame and model is painted on the one already there."""
    out = run_node(tmp_path, KEPT)
    for name in ("figure", "owl"):
        assert out[name]["first"] and out[name]["taken"] == 0 and out[name]["canvases"] == 1, (name, out[name])
    assert out["figure"]["kids"][1:] == ["wb-blk-wp-head", "wb-blk-wp-ring"], "what stands around the picture still follows the model"
    assert out["owl"]["kids"][1:] == ["wb-blk-wp-owl-wing"]


SAY = r"""
import "@FAKE@";
import { bubbleOf } from "@JS@/blocks/world-labels.js";
const f = (extra = {}) => ({ name: "Ada", state: "idle", step: null, say: "Coffee time!", ...extra });
const text = (setting, fig) => { const b = bubbleOf(setting, fig); return b ? [b.textContent, b.attrs.class] : null; };
console.log(JSON.stringify({ all: text("all", f()), important: text("important", f()), none: text("none", f()), half: text("all", f({ scale: 0.5 })), full: text("all", f({ scale: 1 })),
  handing: text("all", f({ handing: "box" })), held: text("all", f({ state: "held" })), noSay: text("all", f({ say: null })) }));
"""


@needs_node
def test_an_idle_figures_line_shows_at_all_and_important_and_not_at_none_or_half_zoom(tmp_path):
    m = run_node(tmp_path, SAY)
    line = ["Coffee time!💬", "wb-blk-wp-bubble wb-blk-wp-say"]   # the chip's emoji is in the bubble's text: "Coffee time!" has none of its own, so the chip shows the balloon
    assert m["all"] == line and m["important"] == line and m["full"] == line
    assert m["none"] is None and m["half"] is None, "never at none, and not at the phone's half zoom"
    assert m["handing"][1] != line[1] and m["held"][1] != line[1], "a figure that hands an item or is held shows its own bubble, not the line"
    assert m["noSay"] is None
