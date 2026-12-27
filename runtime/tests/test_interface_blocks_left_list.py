"""Tests of the left list block (UB-04): the 300 px list panel of the building, with "Back to the city", the rooms, agents and working counters, the
tabs Rooms and Places, the search and the filters, the open tab's body (project headers, area headers, agent rows, place rows), its empty, link and
loading states, its handle, its pure model, its rules and icons, and its section of the gallery. Offline: Node and the shared fake document, and the
stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_left_list.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

INK_WARN = "var(--pui-warn-ink, color-mix(in oklab, var(--pui-warn), var(--pui-text) 25%))"
INK_SUCCESS = "var(--pui-success-ink, color-mix(in oklab, var(--pui-success), var(--pui-text) 25%))"

# Every rule of the UB-04 section, in order: (selector, declarations). The canvas's rules each stands for: openhora-bridge.css 89, 208-211, 224-282,
# 290-296, 352, 602-603, 1620, 1633-1635.
RULES = [
    (".wb-blk-ll-wrap", "position: relative; box-sizing: border-box; width: calc(var(--wb-list-w) + 30px); padding-right: 30px; flex: none; display: flex; flex-direction: column;"),
    (".wb-blk-ll-wrap.is-closed", "pointer-events: none;"),
    (".wb-blk-ll-wrap.is-drawer", "width: 100%; padding-right: 0;"),
    (".wb-blk-ll-wrap.is-drawer > .wb-blk-ll", "width: 100%;"),
    (".wb-blk-ll", "box-sizing: border-box; width: var(--wb-list-w); flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; background-color: var(--wb-raised); box-shadow: var(--wb-elev); color: var(--pui-text);"),
    (".wb-blk-ll[hidden]", "display: none;"),
    (".wb-blk-ll-head", "flex: none; display: flex; flex-direction: column; gap: 8px; padding: 8px 12px 12px; background-color: transparent; color: var(--pui-text); border-bottom: 1px solid var(--pui-border);"),
    (".wb-blk-ll-back", "box-sizing: border-box; width: 100%; height: var(--wb-control-h); min-height: var(--wb-control-h); justify-content: flex-start; padding: 0 8px;"),
    (".wb-blk-ll-counters", "display: flex; gap: 8px;"),
    (".wb-blk-ll-counter", "box-sizing: border-box; flex: 1 1 0; min-width: 0; height: var(--wb-control-h); padding: 0 12px; gap: 4px; justify-content: center; cursor: pointer;"),
    (".wb-blk-ll-tabs", "box-sizing: border-box; width: 100%; display: flex; align-items: center; gap: 2px; border-bottom: 1px solid var(--pui-border);"),
    (".wb-blk-ll-tab", "box-sizing: border-box; flex: 1 1 0; min-width: 0; height: var(--wb-control-h); justify-content: center; padding: 0 12px; margin-bottom: -1px; border: 0; border-bottom: 2px solid transparent; border-radius: 0; color: var(--pui-text-muted);"),
    ('.wb-blk-ll-tab[aria-selected="true"]', "border-bottom-color: var(--pui-theme); color: var(--pui-text); font-weight: 600;"),
    (".wb-blk-ll-search", "box-sizing: border-box; width: 100%; min-width: 0; max-width: 100%; height: var(--wb-control-h);"),
    (".wb-blk-ll-search > .pui-addon", "background-color: var(--wb-sunken);"),
    (".wb-blk-ll-filters", "display: flex; flex-wrap: wrap; align-items: center; gap: 6px;"),
    (".wb-blk-ll-flabel", "flex: none; width: 48px;"),
    (".wb-blk-ll-toggle", "box-sizing: border-box; height: 28px; padding: 0 10px; font: inherit; font-size: 12px; cursor: pointer;"),
    (".wb-blk-ll-body", "display: flex; flex-direction: column; gap: 0; padding: 4px 8px 8px; min-height: 0; flex: 1 1 auto; overflow-y: auto; scrollbar-width: thin; scrollbar-color: var(--pui-text-muted) transparent;"),
    (".wb-blk-ll-project, .wb-blk-ll-place", "box-sizing: border-box; width: 100%; min-height: var(--wb-control-h); display: flex; align-items: center; gap: 10px; padding: 0 8px; border: 1px solid transparent; border-radius: var(--pui-radius); background-color: transparent; color: var(--pui-text); font: inherit; text-align: left; cursor: pointer; transition: background-color 0.12s, border-color 0.12s;"),
    (".wb-blk-ll-project:hover, .wb-blk-ll-place:hover", "background-color: var(--wb-sunken);"),
    (".wb-blk-ll-project", "margin-top: 4px;"),
    (".wb-blk-ll-area", "display: flex; align-items: center; gap: 8px; margin: 8px 0 2px; padding: 0 8px; font-size: 12px; line-height: 1.5; font-weight: 600; color: var(--pui-text-muted);"),
    (".wb-blk-ll-area > .wb-blk-row-title", "flex: 0 1 auto; min-width: 0;"),
    (".wb-blk-ll-row", "--wb-blk-ll-ring: var(--wb-raised); box-sizing: border-box; width: 100%; display: grid; grid-template-columns: 32px minmax(0, 1fr) auto; align-items: start; gap: 10px; padding: 8px; border: 1px solid transparent; border-radius: var(--pui-radius); background-color: transparent; color: var(--pui-text); font: inherit; text-align: left; cursor: pointer; transition: background-color 0.12s, border-color 0.12s;"),
    (".wb-blk-ll-row:hover, .wb-blk-ll-row.is-selected", "--wb-blk-ll-ring: var(--wb-sunken); background-color: var(--wb-sunken);"),
    (".wb-blk-ll-row:hover .wb-blk-name-link", "text-decoration-thickness: 2px;"),
    (".wb-blk-ll-row .wb-blk-avatar-mark", "box-shadow: 0 0 0 2px var(--wb-blk-ll-ring);"),
    (".wb-blk-ll-row .wb-blk-avatar-mark.is-working", "background-color: var(--pui-success);"),
    (".wb-blk-ll-row .wb-blk-avatar-mark.is-held, .wb-blk-ll-row .wb-blk-avatar-mark.is-not-accepted", "background-color: var(--wb-blk-ll-ring); border: 2px solid var(--pui-warn);"),
    (".wb-blk-ll-row .wb-blk-avatar-mark.is-loading", "background-color: var(--wb-blk-ll-ring); border: 2px solid var(--pui-muted);"),
    (".wb-blk-ll-row.is-waiting .wb-blk-ll-line > .wb-blk-row-title", f"color: {INK_WARN};"),
    (".wb-blk-ll-main", "display: flex; flex-direction: column; min-width: 0;"),
    (".wb-blk-ll-line", "display: flex; align-items: baseline; gap: 6px; min-width: 0;"),
    (".wb-blk-ll-line > .wb-blk-t-small", "flex: 0 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;"),
    (".wb-blk-ll-line > .wb-blk-name-link", "flex: none;"),
    (".wb-blk-ll-line > .wb-blk-t-small:not(.wb-blk-row-title)", "flex: 0 0 auto; max-width: 50%;"),
    (".wb-blk-ll-line > .wb-blk-row-title", "flex: 0 100 auto; margin-left: auto; text-align: right;"),
    (".wb-blk-ll-trail", "display: flex; align-items: center; gap: 8px; padding-top: 4px;"),
    (".wb-blk-ll-meter", "margin-top: 4px;"),
    (".wb-blk-ll-sw.is-working", f"color: {INK_SUCCESS};"),
    (".wb-blk-ll-sw.is-waiting, .wb-blk-ll-sw.is-held, .wb-blk-ll-sw.is-not-accepted", f"color: {INK_WARN};"),
    (".wb-blk-ll-sw.is-idle, .wb-blk-ll-sw.is-off, .wb-blk-ll-sw.is-queued, .wb-blk-ll-sw.is-loading", "color: var(--pui-text-muted);"),
    (".wb-blk-ll-status", "box-sizing: border-box; display: inline-block; width: 10px; height: 10px; flex: none; border-radius: 2px; background-color: var(--pui-muted);"),
    (".wb-blk-ll-status.is-working", "background-color: var(--pui-success);"),
    (".wb-blk-ll-status.is-waiting", "background-color: var(--pui-warn);"),
    (".wb-blk-ll-status.is-held", "background-color: transparent; border: 2px solid var(--pui-warn);"),
    (".wb-blk-ll-logo", "box-sizing: border-box; display: inline-block; width: 16px; height: 16px; flex: none; border: 1px dashed var(--pui-muted); border-radius: 4px;"),
    ('.wb-blk-ll-warn', 'display: inline-flex; flex: none; color: var(--pui-warn-ink, color-mix(in oklab, var(--pui-warn), var(--pui-text) 25%));'),
    ('.wb-blk-ll-sr', 'position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0;'),
    (".wb-blk-ll-empty", "display: flex; flex-direction: column; align-items: center; gap: 12px; padding: 32px 12px; text-align: center; color: var(--pui-text-muted);"),
    (".wb-blk-ll-empty > p", "margin: 0;"),
    (".wb-blk-ll-empty > .pui-btn", "box-sizing: border-box; height: var(--wb-control-h); padding: 0 10px;"),
    (".wb-blk-ll-other", "color: var(--wb-link); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 2px; text-decoration-color: var(--wb-link);"),
    (".wb-blk-ll-other:hover", "text-decoration-thickness: 2px;"),
    (".wb-blk-ll-handle", "position: absolute; z-index: 2; box-sizing: border-box; width: 24px; height: 48px; padding: 0; justify-content: center; left: calc(var(--wb-list-w) - 12px); top: calc(50% - 24px); background-color: var(--wb-raised); box-shadow: var(--wb-elev); pointer-events: auto;"),
    (".wb-blk-ll-handle.is-closed", "left: calc(6px - var(--wb-edge));"),
]
MOTION = "@media (prefers-reduced-motion: reduce) { .wb-blk-ll-row, .wb-blk-ll-project, .wb-blk-ll-place { transition: none; } }"

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the canvas's own drawings of the ten new icons (UB-04 board), as files of icons/
ICONS = {
    "arrow-left": '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/></svg>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>',   # the file UB-11 added first
    "lock": '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>',
    "repeat": '<path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/></svg>',
    "video": '<path d="m16 13 5.223 3.482a.5.5 0 0 0 .777-.416V7.87a.5.5 0 0 0-.752-.432L16 10.5"/><rect x="2" y="6" width="14" height="12" rx="2"/></svg>',
    "bell": '<path d="M10.268 21a2 2 0 0 0 3.464 0"/><path d="M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326"/></svg>',
    "layout-dashboard": '<rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/></svg>',
    "archive": '<rect width="20" height="5" x="2" y="3" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8"/><path d="M10 12h4"/></svg>',
    "sliders-horizontal": '<line x1="21" x2="14" y1="4" y2="4"/><line x1="10" x2="3" y1="4" y2="4"/><line x1="21" x2="12" y1="12" y2="12"/><line x1="8" x2="3" y1="12" y2="12"/><line x1="21" x2="16" y1="20" y2="20"/><line x1="12" x2="3" y1="20" y2="20"/><line x1="14" x2="14" y1="2" y2="6"/><line x1="8" x2="8" y1="10" y2="14"/><line x1="16" x2="16" y1="18" y2="22"/></svg>',
}
REUSED = ["building-2", "activity", "chevron-down", "chevron-right", "chevron-left", "file-text"]

STATES = [s for s in EXPECTED_STATES if s.startswith("ub-04/")]
# The boards' captions, verbatim.
CAPTIONS = {
    "ub-04/rooms": "Default: the list open, the body scrolling",
    "ub-04/places": "The same list on its Places tab: the Places group from its top, the body a live scroll; scrolling down reaches Harbor app and Atlas docs",
    "ub-04/no-match": "Search with no match, the filter Held on",
    "ub-04/long-name": "A long name cut with an ellipsis",
    "ub-04/focus-back": "Focus-visible on Back to the city",
    "ub-04/link-places": 'Rooms open, no match for "board" there, 4 matches in Places: the empty state is a link',
    "ub-04/focus-tab": "Focus-visible on the Places tab (the ring is the ordinary ring, 2 px, offset 2 px)",
    "ub-04/loading": "Loading",
    "ub-04/focus-row": "Focus-visible on the Ada row",
    "ub-04/link-rooms": 'Places open, no match for "Ada" there, 1 match in Rooms: the same link the other way',
    "ub-04/no-match-places": "Places open, no match in either tab",
    "ub-04/world-open": "The list open: the full list at the left edge, with the agent rail in the column at the right edge",
    "ub-04/world-hidden": 'The list hidden: the rail stays in its column, the handle stands 6 px from the world\'s left edge, focus-visible on "Show the list"',
    "ub-04/part-counters": "Counter buttons (icon and figure; the word is the accessible name and the tooltip)",
    "ub-04/part-toggles": "Filter toggles: off, and pressed",
    "ub-04/part-area": "Area header with its count right after the name",
    "ub-04/part-row-waiting": "Agent row: waiting for you (amber avatar mark, amber count badge and amber text, no fill)",
    "ub-04/part-row-idle": "Agent row: default, idle",
    "ub-04/part-row-hover": "Agent row: hover (the neutral fill of the selected row, the name underlined; the pointer is over the row, which is not open)",
    "ub-04/part-row-gone": 'Agent row: an agent the configuration no longer lists, under its area: marked "not in the configuration", with its decision count (agents EDGE-5, decisions EDGE-2); no raised hand in the world',
    "ub-04/part-back": "Back to the city (Perfect UI link-style button, full width of the header, 36 px high)",
    "ub-04/part-search": "Search field (Perfect UI input group, an addon and an input)",
    "ub-04/part-project": "Project header: expanded, collapsed (the name and its chevron only, no fill)",
    "ub-04/part-place": "Place row",
    "ub-04/part-row-selected": "Agent row: selected (the drawer is open: neutral fill, aria-current)",
    "ub-04/part-status": "Status squares: working, waiting for you, held (outline), idle, off",
    "ub-04/part-tabs": "List tabs: Rooms open, Places open, focus-visible on Places (Perfect UI link-style buttons with the site tab line)",
    "ub-04/part-handles": 'Panel handles: "Hide the list", "Show the list"',
}

PLACE_NAMES = ["Instructions", "Held files", "Routines", "Videos", "Reminders", "Reception board", "Engineering board", "Marketing board", "Design board",
               "Archive", "Control room", "Telegram", "WhatsApp"]


def ub04_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-04 left list --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules and the icons ---------------------------------------------------------------------------------------------------


def test_the_left_list_rules():
    section = strip_comments(ub04_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert [ln.split(" {", 1)[0] for ln in lines[:-1]] == [s for s, _ in RULES], "the section holds exactly the rules of the table, in order"
    assert lines[-1] == MOTION, "the rows stop their transition under reduced motion"
    for selector, text in RULES:
        assert rule(selector) == declarations(text), selector
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", section), "tokens only: no colour literal, no picture"
    assert "--wb-ink-" not in section, "the ink tokens are the library's (with its own definition as the fallback until the vendored copy has them)"


def test_the_ten_new_icons_are_files_and_names():
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name, shape in ICONS.items():
        assert (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8") == WRAPPER + shape + "\n", name
    for name in (*ICONS, *REUSED):
        assert f'"{name}"' in listed, name
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base, name


def test_the_modules_draw_with_icon_files_and_reach_nothing():
    for name in ("left-list.js", "left-list-model.js"):
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert text.startswith("// @ts-check") and "<svg" not in text and "innerHTML" not in text, name
        assert "location" not in text and "href" not in text, f"{name}: a press calls a handler; the screen opens the route"
    assert re.findall(r"""from\s+["']([^"']+)["']""", (BLOCKS / "left-list-model.js").read_text(encoding="utf-8")) == [], "the model is pure"
    imports = re.findall(r"""from\s+["']([^"']+)["']""", (BLOCKS / "left-list.js").read_text(encoding="utf-8"))
    assert imports == ["../dom.js", "../frame/icons.js", "./children.js", "./spinner.js", "./bust.js", "./left-list-model.js"]


# --- the model -----------------------------------------------------------------------------------------------------------------

DATA = r"""
const RECEPTION = { name: "Reception", state: "idle", reception: true, runs: 0, cap: 4 };
const ADA = { name: "Ada", state: "working", activity: "writing site/pricing.html", decisions: 1, runs: 2, cap: 4 };
const BRUNO = { name: "Bruno", state: "waiting", activity: "waiting for a reply", decisions: 1, runs: 3, cap: 4 };
const CLARA = { name: "Clara", state: "idle", runs: 1, cap: 4 };
const PLACES = ["Instructions", "Held files", "Routines", "Videos", "Reminders", "Reception board", "Engineering board", "Marketing board", "Design board", "Archive",
  "Control room"].map((name, i) => ({ key: `p${i}`, name, icon: "file-text" })).concat([{ key: "telegram", name: "Telegram", logo: "telegram" }, { key: "whatsapp", name: "WhatsApp", logo: "whatsapp" }]);
const NORTHWIND = { id: "northwind-site", name: "Northwind site", places: PLACES,
  areas: [{ name: "Reception", agents: [RECEPTION] }, { name: "Engineering", agents: [ADA] }, { name: "Marketing", agents: [BRUNO] }, { name: "Design", agents: [CLARA] }] };
const PROJECTS = [NORTHWIND, { id: "harbor-app", name: "Harbor app" }, { id: "atlas-docs", name: "Atlas docs" }];
const BASE = { state: "ready", tab: "rooms", query: "", stateFilters: [], projectFilters: [], projects: PROJECTS, chosen: "northwind-site",
  counters: { rooms: 7, agents: 4, working: 1 }, selected: null, open: true };
"""

MODEL = r"""
import { counterName, rowName, avatarName, activityOf, stateWord, listView, otherTabWords, emptySentence, listKeyOf, STATE_FILTERS, TABS, COUNTERS } from "@JS@/blocks/left-list-model.js";
""" + DATA + r"""
const v = (changes) => { const r = listView({ ...BASE, ...changes }); return { count: r.count, other: r.other, groups: r.groups.map((g) => [g.project.name, g.expanded, g.areas.map((a) => [a.name, a.agents.map((x) => x.name)]), g.places.map((p) => p.name)]) }; };
const k = (key, extra = {}) => listKeyOf({ key, target: { tagName: "DIV" }, ...extra });
console.log(JSON.stringify({
  counters: [counterName("rooms", 7), counterName("agents", 4), counterName("working", 1), counterName("rooms", 1), counterName("agents", 1), counterName("rooms", null), counterName("agents", undefined), counterName("working", null)],
  rows: [rowName(RECEPTION, "Reception"), rowName(ADA, "Engineering"), rowName(BRUNO, "Marketing"), rowName(CLARA, "Design"), rowName({ ...CLARA, decisions: 1, inConfig: false }, "Design"),
    rowName({ ...ADA, decisions: 2, role: "Engineering" }, "Customer success and documentation")],
  avatars: [avatarName(RECEPTION), avatarName(ADA), avatarName(BRUNO), avatarName({ ...CLARA, inConfig: false })],
  activity: [activityOf(ADA), activityOf(CLARA), activityOf({ ...CLARA, inConfig: false })],
  words: ["working", "waiting", "queued", "held", "idle", "off", "not-accepted", "loading", "odd"].map(stateWord),
  rooms: v({}), places: v({ tab: "places" }), held: v({ stateFilters: ["held"] }), working: v({ stateFilters: ["working", "waiting"] }),
  dora: v({ query: "Dora", stateFilters: ["held"] }), board: v({ query: "board" }), adaPlaces: v({ tab: "places", query: "Ada" }), doraPlaces: v({ tab: "places", query: "Dora" }),
  byArea: v({ query: "market" }), byProject: v({ query: "NORTHWIND" }), harbor: v({ projectFilters: ["harbor-app"] }), heldPlaces: v({ tab: "places", stateFilters: ["held"] }),
  links: [otherTabWords("rooms", 4), otherTabWords("places", 1), otherTabWords("rooms", 1), otherTabWords("places", 3)],
  empty: [emptySentence("rooms"), emptySentence("places")],
  keys: [k("/"), k("["), k("]"), k("a"), k("/", { ctrlKey: true }), k("[", { metaKey: true }), k("/", { altKey: true }), k("/", { target: { tagName: "INPUT" } }),
    k("[", { target: { tagName: "textarea" } }), k("/", { target: { tagName: "DIV", isContentEditable: true } }), listKeyOf({ key: "/" })],
  filters: STATE_FILTERS, tabs: TABS, counterKeys: COUNTERS.map((c) => [c.key, c.icon]),
}));
"""


@needs_node
def test_the_model_names_counts_and_filters_as_the_boards_say(tmp_path):
    o = run_node(tmp_path, MODEL)
    assert o["counters"] == ["7 rooms", "4 agents", "1 working", "1 room", "1 agent", "rooms, loading", "agents, loading", "working, loading"]
    assert o["rows"] == [
        "Reception, idle, idle",
        "Ada, Engineering, working, 1 decision, writing site/pricing.html",
        "Bruno, Marketing, waiting for you, 1 decision, waiting for a reply",
        "Clara, Design, idle, idle",
        "Clara, Design, not in the configuration, 1 decision",
        "Ada, Engineering, working, 2 decisions, writing site/pricing.html",
    ]
    assert o["avatars"] == ["Reception, idle", "Ada, working", "Bruno, waiting for you", "Clara"]
    assert o["activity"] == ["writing site/pricing.html", "idle", "not in the configuration"]
    assert o["words"] == ["working", "waiting for you", "queued", "held", "idle", "off", "not accepted", "loading", "odd"]
    nw = ["Reception", "Engineering", "Marketing", "Design"]
    assert o["rooms"] == {"count": 4, "other": 13, "groups": [["Northwind site", True, [[a, [n]] for a, n in zip(nw, ["Reception", "Ada", "Bruno", "Clara"])], []],
                                                             ["Harbor app", False, [], []], ["Atlas docs", False, [], []]]}
    assert o["places"]["count"] == 13 and o["places"]["groups"][0][3] == PLACE_NAMES and o["places"]["groups"][0][2] == []
    assert [g[0] for g in o["places"]["groups"]] == ["Northwind site", "Harbor app", "Atlas docs"]
    assert o["held"]["count"] == 0 and o["working"]["groups"][0][2] == [["Engineering", ["Ada"]], ["Marketing", ["Bruno"]]]
    # the boards' searches: "Dora" with Held on matches nothing anywhere; "board" holds 4 places; "Ada" on Places holds 1 agent
    assert (o["dora"]["count"], o["dora"]["other"]) == (0, 0)
    assert (o["board"]["count"], o["board"]["other"]) == (0, 4)
    assert (o["adaPlaces"]["count"], o["adaPlaces"]["other"]) == (0, 1)
    assert (o["doraPlaces"]["count"], o["doraPlaces"]["other"]) == (0, 0)
    assert o["byArea"]["groups"][0][2] == [["Marketing", ["Bruno"]]], "the search looks in the area (the role) too"
    assert o["byProject"]["count"] == 4, "and in the project's name, case aside"
    assert [g[0] for g in o["harbor"]["groups"]] == ["Harbor app"], "a project filter narrows the projects"
    assert o["heldPlaces"]["count"] == 13, "a state filter leaves the places as they are"
    assert o["links"] == ["4 matches in Places", "1 match in Rooms", "1 match in Places", "3 matches in Rooms"]
    assert o["empty"] == ["no agent matches", "No place matches."]
    assert o["keys"] == ["search", "toggle", None, None, None, None, None, None, None, None, "search"]
    assert o["filters"] == [["waiting", "Waiting for you"], ["working", "Working"], ["held", "Held"], ["off", "Off"]]
    assert o["tabs"] == [["rooms", "Rooms"], ["places", "Places"]]
    assert o["counterKeys"] == [["rooms", "building-2"], ["agents", "users"], ["working", "activity"]]


# --- the block -----------------------------------------------------------------------------------------------------------------

DRAW = r"""
import "@FAKE@";
import { createLeftList } from "@JS@/blocks/left-list.js";
""" + DATA + r"""
const calls = [];
const rec = (name) => (...args) => calls.push([name, ...args]);
const list = createLeftList({ onBack: rec("back"), onCounter: rec("counter"), onTab: rec("tab"), onSearch: rec("search"), onStateFilter: rec("state"),
  onProjectFilter: rec("project-filter"), onClear: rec("clear"), onGroup: rec("group"), onAgent: rec("agent"), onDecision: rec("decision"), onPlace: rec("place"),
  onToggleList: rec("toggle") });
const card = () => list.el.children[0];
const head = () => card().children[0];
const body = () => card().children[1];
const cls = (n) => n.attrs.class;
const btn = (n) => ({ cls: cls(n), label: n.attrs["aria-label"] || null, title: n.attrs.title || null, text: n.textContent, pressed: n.attrs["aria-pressed"] || null,
  selected: n.attrs["aria-selected"] || null, tabindex: n.attrs.tabindex || null, expanded: n.attrs["aria-expanded"] || null, current: n.attrs["aria-current"] || null, type: n.attrs.type || null });
const snap = () => ({
  wrap: cls(list.el), card: { cls: cls(card()), role: card().attrs.role, label: card().attrs["aria-label"], hidden: card().hidden, busy: card().attrs["aria-busy"] || null },
  head: head().children.map((c) => cls(c) + (c.attrs.role ? `|${c.attrs.role}` : "") + (c.attrs["aria-label"] ? `|${c.attrs["aria-label"]}` : "")),
  back: btn(head().children[0]), backIcon: head().children[0].children[0].attrs.class,
  counters: head().querySelector(".wb-blk-ll-counters").children.map((c) => ({ ...btn(c), icon: c.children[0].attrs.class, fig: c.children[1].textContent, figCls: cls(c.children[1]) })),
  tabs: head().querySelector(".wb-blk-ll-tabs").children.map((c) => ({ ...btn(c), role: c.attrs.role })),
  input: (() => { const i = head().querySelector("input"); return { cls: cls(i), type: i.attrs.type, placeholder: i.attrs.placeholder, label: i.attrs["aria-label"], value: i.value }; })(),
  addon: head().querySelector(".pui-addon").attrs["aria-hidden"],
  filters: head().querySelectorAll(".wb-blk-ll-filters").map((r) => [r.attrs.role, r.attrs["aria-label"], r.children[0].textContent, cls(r.children[0]), ...r.children.slice(1).map(btn)]),
  body: { cls: cls(body()), role: body().attrs.role, label: body().attrs["aria-label"] },
  parts: body().children.map((c) => [c.tagName, cls(c), c.textContent]),
  projects: body().querySelectorAll(".wb-blk-ll-project").map((p) => ({ ...btn(p), icon: p.children[1].attrs.class, nameCls: cls(p.children[0]) })),
  areas: body().querySelectorAll(".wb-blk-ll-area").map((a) => ({ role: a.attrs.role, level: a.attrs["aria-level"], name: a.children[0].textContent, title: a.children[0].attrs.title, badge: cls(a.children[1]), count: a.children[1].textContent })),
  rows: body().querySelectorAll(".wb-blk-ll-row").map((r) => {
    const av = r.children[0], main = r.children[1], trail = r.children[2];
    const meter = main.querySelector(".wb-blk-ll-meter");
    return { ...btn(r), avatar: [av.attrs.role, av.attrs["aria-label"], av.attrs.title, av.children.map((x) => cls(x))], item: cls(r.parent), list: cls(r.parent.parent),
      line: main.children[0].children.slice(0, -1).map((x) => [cls(x), x.textContent]), activity: [cls(main.children[0].children.at(-1)), main.children[0].children.at(-1).textContent], mainKids: main.children.length,
      meter: meter ? [meter.attrs.role, meter.attrs["aria-label"], meter.attrs["aria-valuemin"], meter.attrs["aria-valuemax"], meter.attrs["aria-valuenow"], cls(meter.children[0])] : null,
      badge: trail ? [cls(trail), cls(trail.children[0]), trail.children[0].textContent] : null };
  }),
  places: body().querySelectorAll(".wb-blk-ll-place").map((p) => ({ ...btn(p), mark: cls(p.children[0]), logo: p.children[0].attrs["data-logo"] || null, nameCls: cls(p.children[1]) })),
  empty: body().querySelectorAll(".wb-blk-ll-empty").map((e) => [e.attrs.role, ...e.children.map((c) => [c.tagName, cls(c), c.textContent])]),
  handle: { ...btn(list.el.children[1]), icon: list.el.children[1].children[0].attrs.class },
});
const out = {};
list.set({ ...BASE, selected: "Ada" }); out.rooms = snap();
list.set({ ...BASE, tab: "places" }); out.places = snap();
list.set({ ...BASE, query: "Dora", stateFilters: ["held"] }); out.dora = snap();
list.set({ ...BASE, query: "board" }); out.board = snap();
list.set({ ...BASE, tab: "places", query: "Ada" }); out.ada = snap();
list.set({ ...BASE, tab: "places", query: "Dora" }); out.doraPlaces = snap();
list.set({ ...BASE, back: false }); out.noBack = snap();
list.set({ ...BASE, back: true }); out.withBack = snap();
list.set({ ...BASE, state: "loading" }); out.loading = snap();
list.set({ ...BASE, open: false }); out.hidden = snap();
list.set({ ...BASE, projects: [{ ...NORTHWIND, areas: [{ name: "Design", agents: [{ ...CLARA, decisions: 1, inConfig: false }, { ...CLARA, name: "Dana", state: "held", decisions: 3 }] }] }] }); out.edge = snap();
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_back_row_follows_the_models_back_field_the_city_leaves_it_out(tmp_path):
    o = run_node(tmp_path, DRAW)
    assert o["noBack"]["head"][0].startswith("wb-blk-ll-counters"), "back: false draws no Back to the city (the city's list, CITY-WORLD 7.5)"
    assert o["withBack"]["head"][0].endswith("wb-blk-ll-back") and o["rooms"]["head"][0].endswith("wb-blk-ll-back"), "back: true, and the default, draw it"


def test_the_list_draws_its_header_and_the_rooms_tab(tmp_path):
    o = run_node(tmp_path, DRAW)["rooms"]
    assert o["wrap"] == "wb-blk wb-blk-ll-wrap"
    assert o["card"] == {"cls": "pui-card wb-blk-ll", "role": "region", "label": "Agents and places", "hidden": False, "busy": None}
    # top to bottom: Back to the city, the counters, the tabs, the search, the state filters, the project filters (agents REQ-86)
    assert o["head"] == ["pui-btn pui-link pui-surface wb-blk-ll-back", "wb-blk-ll-counters|group|Counters", "wb-blk-ll-tabs|tablist|Rooms and places",
                         "pui-input-group wb-blk-ll-search", "wb-blk-ll-filters|group|State", "wb-blk-ll-filters|group|Project"]
    assert o["back"]["text"] == "Back to the city" and o["back"]["type"] == "button" and o["backIcon"] == "wb-icon wb-icon-arrow-left wb-i16"
    assert [(c["label"], c["title"], c["fig"]) for c in o["counters"]] == [("7 rooms", "7 rooms", "7"), ("4 agents", "4 agents", "4"), ("1 working", "1 working", "1")]
    assert [c["icon"] for c in o["counters"]] == ["wb-icon wb-icon-building-2 wb-i16", "wb-icon wb-icon-users wb-i16", "wb-icon wb-icon-activity wb-i16"]
    assert all(c["cls"] == "pui-btn pui-outline pui-surface wb-blk-ll-counter" and c["figCls"] == "wb-blk-t-fig" for c in o["counters"])
    assert [(t["text"], t["role"], t["selected"], t["tabindex"], t["cls"]) for t in o["tabs"]] == [
        ("Rooms", "tab", "true", "0", "pui-btn pui-link pui-surface wb-blk-ll-tab"), ("Places", "tab", "false", "-1", "pui-btn pui-link pui-surface wb-blk-ll-tab")]
    assert o["input"] == {"cls": "pui-input", "type": "search", "placeholder": "Search agents and places", "label": "Search agents and places", "value": ""}
    assert o["addon"] == "true"
    state, project = o["filters"]
    assert state[:4] == ["group", "State", "State", "wb-blk-t-micro wb-blk-t-muted wb-blk-ll-flabel"]
    assert [(c["text"], c["pressed"], c["cls"]) for c in state[4:]] == [(w, "false", "pui-chip pui-outline pui-surface wb-blk-ll-toggle") for w in ("Waiting for you", "Working", "Held", "Off")]
    assert project[:3] == ["group", "Project", "Project"] and [c["text"] for c in project[4:]] == ["Northwind site", "Harbor app", "Atlas docs"]
    assert o["body"] == {"cls": "pui-card-content wb-blk-ll-body", "role": "tabpanel", "label": "Rooms"}
    # the chosen project expanded first, its rooms with their agents, then the others as headers
    assert [(p["text"], p["expanded"], p["title"], p["icon"]) for p in o["projects"]] == [
        ("Northwind site", "true", "Northwind site", "wb-icon wb-icon-chevron-down wb-i16 wb-blk-t-muted"),
        ("Harbor app", "false", "Harbor app", "wb-icon wb-icon-chevron-right wb-i16 wb-blk-t-muted"),
        ("Atlas docs", "false", "Atlas docs", "wb-icon wb-icon-chevron-right wb-i16 wb-blk-t-muted")]
    assert all(p["cls"] == "wb-blk-ll-project wb-blk-inset-focus" and p["nameCls"] == "wb-blk-t-section wb-blk-grow wb-blk-row-title" for p in o["projects"])
    assert [(a["name"], a["title"], a["count"], a["role"], a["level"]) for a in o["areas"]] == [
        (n, n, "1", "heading", "3") for n in ("Reception", "Engineering", "Marketing", "Design")]
    assert all(a["badge"] == "pui-badge pui-soft pui-muted pui-rounded-full" for a in o["areas"])
    rows = {r["label"].split(",")[0]: r for r in o["rows"]}
    assert [r["label"] for r in o["rows"]] == ["Reception, idle, idle", "Ada, Engineering, working, 1 decision, writing site/pricing.html",
                                                "Bruno, Marketing, waiting for you, 1 decision, waiting for a reply", "Clara, Design, idle, idle"]
    assert all(r["title"] == r["label"] and r["item"] == "pui-list-item wb-blk-row-item" and r["list"] == "pui-list wb-blk-rows" for r in o["rows"])
    assert rows["Ada"]["cls"] == "wb-blk-ll-row wb-blk-inset-focus is-selected" and rows["Ada"]["current"] == "true", "the open drawer's row: neutral fill, aria-current"
    assert rows["Bruno"]["cls"] == "wb-blk-ll-row wb-blk-inset-focus is-waiting" and rows["Bruno"]["current"] is None, "waiting: no fill, the amber marks"
    assert rows["Clara"]["cls"] == rows["Reception"]["cls"] == "wb-blk-ll-row wb-blk-inset-focus"
    assert rows["Ada"]["avatar"] == ["img", "Ada, working", "Ada, working", ["wb-blk-avatar-art", "wb-blk-avatar-mark is-working"]]
    assert rows["Bruno"]["avatar"][3][1] == "wb-blk-avatar-mark is-waiting" and rows["Reception"]["avatar"][1] == "Reception, idle"
    assert rows["Reception"]["line"] == [["wb-blk-t-name wb-blk-name-link", "Reception"]], "the Reception has no word beside its name (agents REQ-85)"
    assert rows["Ada"]["line"] == [["wb-blk-t-name wb-blk-name-link", "Ada"], ["wb-blk-t-small wb-blk-t-muted", "Engineering"]]
    assert rows["Ada"]["activity"] == ["wb-blk-t-small wb-blk-t-muted wb-blk-row-title", "writing site/pricing.html"]
    assert rows["Clara"]["activity"] == ["wb-blk-t-small wb-blk-t-muted wb-blk-row-title wb-blk-ll-sw is-idle", "idle"], "the state word takes its state's colour"
    assert all(r["mainKids"] == (2 if r["meter"] else 1) for r in o["rows"]), "the main column holds the line, then the meter only: the activity left it"
    assert rows["Ada"]["meter"] == ["meter", "Ada, runs 2 of 4", "0", "4", "2", "wb-blk-fill wb-blk-tone-ok"]
    assert rows["Reception"]["meter"][1] == "Reception, runs 0 of 4"
    assert rows["Ada"]["badge"] == ["wb-blk-ll-trail", "pui-badge pui-soft pui-warn pui-rounded-full", "1"] and rows["Clara"]["badge"] is None
    assert o["places"] == [] and o["empty"] == []
    assert o["handle"] == {**o["handle"], "label": "Hide the list", "title": "Hide the list", "expanded": "true", "cls": "pui-btn pui-outline pui-surface wb-blk-ll-handle",
                           "icon": "wb-icon wb-icon-chevron-left wb-i16"}


def test_the_activity_closes_the_name_line_pushed_right_and_cut_by_an_ellipsis():
    css = (INTERFACE / "css" / "blocks.css").read_text()
    js = (INTERFACE / "js" / "blocks" / "left-list.js").read_text()
    assert "line.append(activity);" in js and js.index("line.append(activity);") < js.index('h("span", { class: "wb-blk-ll-main" }, line)')
    assert ".wb-blk-ll-line > .wb-blk-row-title { flex: 0 100 auto; margin-left: auto; text-align: right; }" in css
    assert ".wb-blk-ll-line > .wb-blk-name-link { flex: none; }" in css, "the name never shrinks"
    assert ".wb-blk-ll-line > .wb-blk-t-small:not(.wb-blk-row-title) { flex: 0 0 auto; max-width: 50%; }" in css, "the role never shrinks before the activity"
    assert ".wb-blk-row-title { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }" in css, "the activity is one line cut with an ellipsis"
    assert "wb-blk-ll-main > .wb-blk-t-muted" not in css and "flex-direction: column; min-width: 0; }" in css


@needs_node
def test_the_places_tab_has_no_state_filters_and_lists_the_places(tmp_path):
    o = run_node(tmp_path, DRAW)["places"]
    assert [t["selected"] for t in o["tabs"]] == ["false", "true"] and [t["tabindex"] for t in o["tabs"]] == ["-1", "0"]
    assert [f[1] for f in o["filters"]] == ["Project"], "the state filters show on Rooms only"
    assert o["body"]["label"] == "Places" and o["rows"] == [] and o["areas"] == []
    assert [p["text"] for p in o["projects"]] == ["Northwind site", "Harbor app", "Atlas docs"] and o["projects"][0]["expanded"] == "true"
    assert [p["text"] for p in o["places"]] == PLACE_NAMES
    assert all(p["cls"] == "wb-blk-ll-place wb-blk-inset-focus" and p["nameCls"] == "wb-blk-grow wb-blk-row-title" for p in o["places"])
    assert o["places"][0]["mark"] == "wb-icon wb-icon-file-text wb-i16 wb-blk-t-muted"
    # a channel's own logo has no home yet (a brand colour is a colour literal the page refuses): an empty slot, decorative
    assert [(p["mark"], p["logo"]) for p in o["places"][-2:]] == [("wb-blk-ll-logo", "telegram"), ("wb-blk-ll-logo", "whatsapp")]


@needs_node
def test_the_empty_states_are_the_boards_words(tmp_path):
    o = run_node(tmp_path, DRAW)
    clear = ["BUTTON", "pui-btn pui-outline pui-surface", "Clear search and filters"]
    assert o["dora"]["empty"] == [["status", ["P", None, "no agent matches"], clear]]
    assert o["dora"]["input"]["value"] == "Dora" and [c["pressed"] for c in o["dora"]["filters"][0][4:]] == ["false", "false", "true", "false"]
    assert o["dora"]["filters"][0][6]["cls"] == "pui-chip pui-soft pui-theme wb-blk-ll-toggle", "a pressed toggle is the soft theme chip"
    assert o["dora"]["projects"] == [] and o["dora"]["rows"] == [], "the empty state stands alone in the body"
    assert o["board"]["empty"] == [["status", ["BUTTON", "pui-btn pui-link pui-surface wb-blk-ll-other", "4 matches in Places"], clear]]
    assert o["ada"]["empty"] == [["status", ["BUTTON", "pui-btn pui-link pui-surface wb-blk-ll-other", "1 match in Rooms"], clear]]
    assert o["doraPlaces"]["empty"] == [["status", ["P", None, "No place matches."], clear]]


@needs_node
def test_loading_hidden_and_the_configurations_edge(tmp_path):
    o = run_node(tmp_path, DRAW)
    loading = o["loading"]
    assert loading["card"]["busy"] == "true"
    assert [(c["label"], c["fig"]) for c in loading["counters"]] == [("rooms, loading", "..."), ("agents, loading", "..."), ("working, loading", "...")]
    assert loading["parts"] == [["DIV", "wb-blk-loading", "Loading the agents..."]]
    assert o["rooms"]["card"]["busy"] is None
    hidden = o["hidden"]
    assert hidden["card"]["hidden"] is True and hidden["wrap"] == "wb-blk wb-blk-ll-wrap is-closed", "Back to the city hides with the list"
    assert hidden["handle"]["label"] == "Show the list" and hidden["handle"]["title"] == "Show the list" and hidden["handle"]["expanded"] == "false"
    assert hidden["handle"]["cls"] == "pui-btn pui-outline pui-surface wb-blk-ll-handle is-closed" and hidden["handle"]["icon"] == "wb-icon wb-icon-chevron-right wb-i16"
    gone, held = o["edge"]["rows"]
    assert gone["label"] == "Clara, Design, not in the configuration, 1 decision" and gone["avatar"][1] == "Clara"
    assert gone["avatar"][3][1] == "wb-blk-avatar-mark is-idle" and gone["activity"][1] == "not in the configuration" and gone["meter"] is None
    assert gone["badge"][2] == "1"
    assert held["avatar"][3][1] == "wb-blk-avatar-mark is-held" and held["activity"][0].endswith("wb-blk-ll-sw is-held") and held["badge"][2] == "3"
    assert [a["count"] for a in o["edge"]["areas"]] == ["2"]


REFUSED = r"""
import "@FAKE@";
import { createLeftList } from "@JS@/blocks/left-list.js";
const list = createLeftList({});
list.set({ state: "not-accepted", projects: [{ id: "a", name: "Shop" }], chosen: "a", counters: null });
const q = (s) => list.el.querySelector(s);
console.log(JSON.stringify({ text: q(".wb-blk-ll-body").textContent, busy: list.el.querySelector("[aria-busy]") !== null,
  figs: list.el.querySelectorAll(".wb-blk-ll-counters button").map((b) => b.textContent) }));
"""


@needs_node
def test_the_list_of_a_project_not_accepted_says_so(tmp_path):
    o = run_node(tmp_path, REFUSED)
    assert o["text"] == "This project's settings wait to be accepted. Until then its agents do not work."
    assert o["busy"] is False and o["figs"] == ["-", "-", "-"]


PRESS = r"""
import "@FAKE@";
import { createLeftList } from "@JS@/blocks/left-list.js";
""" + DATA + r"""
const calls = [];
const rec = (name) => (...args) => calls.push([name, ...args]);
const list = createLeftList({ onBack: rec("back"), onCounter: rec("counter"), onTab: rec("tab"), onSearch: rec("search"), onStateFilter: rec("state"),
  onProjectFilter: rec("project-filter"), onClear: rec("clear"), onGroup: rec("group"), onAgent: rec("agent"), onDecision: rec("decision"), onPlace: rec("place"),
  onToggleList: rec("toggle") });
list.set({ ...BASE });
const q = (s) => list.el.querySelector(s);
const qa = (s) => list.el.querySelectorAll(s);
const press = (n) => n.click();
const key = (n, k) => { let prevented = false; n.listeners.keydown.forEach((fn) => fn({ key: k, preventDefault() { prevented = true; } })); return prevented; };
const out = {};
press(q(".wb-blk-ll-back"));
const counters = qa(".wb-blk-ll-counter");
counters.forEach(press);
out.searchFocused = document.activeElement === q("input");
const input = q("input"); input.value = "ad"; input.listeners.input.forEach((fn) => fn({}));
const tabs = qa(".wb-blk-ll-tab");
press(tabs[1]);
const tablist = q(".wb-blk-ll-tabs");
out.keys = [];
for (const k of ["ArrowRight", "ArrowLeft", "End", "Home", "Enter"]) {
  const prevented = key(tablist, k);
  out.keys.push([k, prevented, document.activeElement ? document.activeElement.textContent : null]);
}
const state = q(".wb-blk-ll-filters").children;
press(state[1]); press(state[2]);
const projectChips = qa(".wb-blk-ll-filters")[1].children;
press(projectChips[2]);
const rows = qa(".wb-blk-ll-row");
press(rows[1]);
const badge = rows[1].querySelector(".pui-badge");
rows[1].listeners.click.forEach((fn) => fn({ target: badge }));
const projects = qa(".wb-blk-ll-project");
press(projects[1]);
press(list.el.children[1]);
// focus kept: the search field and a state chip are never detached by a set, and the focus stays on them
input.focus();
const before = input.dropped || 0;
list.set({ ...BASE, query: "ad", stateFilters: ["working"] });
out.inputKept = [document.activeElement === input, (input.dropped || 0) === before, input.value];
state[2].focus();
const chipBefore = state[2].dropped || 0;
list.set({ ...BASE, query: "ad", stateFilters: [] });
out.chipKept = [document.activeElement === state[2], (state[2].dropped || 0) === chipBefore, state[2].attrs["aria-pressed"]];
const chipNow = qa(".wb-blk-ll-filters")[1].children[1];
list.set({ ...BASE, projectFilters: ["northwind-site"] });
out.projectChipKept = qa(".wb-blk-ll-filters")[1].children[1] === chipNow && chipNow.attrs["aria-pressed"] === "true";
// a row in the body keeps the focus at its place when the body is redrawn
qa(".wb-blk-ll-row")[2].focus();
list.set({ ...BASE });
out.rowFocus = document.activeElement && document.activeElement.attrs["aria-label"];
// the empty state's controls
list.set({ ...BASE, query: "board" });
press(q(".wb-blk-ll-other"));
press(q(".wb-blk-ll-empty").children[1]);
list.set({ ...BASE, tab: "places", query: "Ada" });
press(q(".wb-blk-ll-other"));
list.set({ ...BASE, tab: "places" });
press(qa(".wb-blk-ll-place")[9]);
// focusSearch, for the screen's "/" key
document.activeElement = null;
list.focusSearch();
out.focusSearch = document.activeElement === q("input");
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_every_press_calls_its_handler_and_the_keys_behave(tmp_path):
    o = run_node(tmp_path, PRESS)
    assert o["searchFocused"] is True, "the agents counter moves focus to the search field (agents REQ-59)"
    assert o["keys"] == [["ArrowRight", True, "Places"], ["ArrowLeft", True, "Places"], ["End", True, "Places"], ["Home", True, "Rooms"], ["Enter", False, "Rooms"]]
    calls = o["calls"]
    assert calls[:5] == [["back"], ["counter", "rooms"], ["counter", "agents"], ["counter", "working"], ["search", "ad"]]
    # a click opens Places; Right, Left and End ask for Places (the open tab is still Rooms: the screen decides), Home is already Rooms
    assert calls[5:9] == [["tab", "places"], ["tab", "places"], ["tab", "places"], ["tab", "places"]]
    assert calls[9:12] == [["state", "waiting", True], ["state", "working", True], ["project-filter", "harbor-app", True]]
    assert calls[12:14] == [["agent", "Ada", "northwind-site"], ["decision", "Ada", "northwind-site"]], "a press on the count opens the oldest decision (agents REQ-61); a row gives its project (agents REQ-58)"
    assert calls[14:16] == [["group", "harbor-app"], ["toggle"]], "a header press asks to open or close its group and nothing else (agents REQ-58)"
    assert o["inputKept"] == [True, True, "ad"]
    assert o["chipKept"] == [True, True, "false"]
    assert o["projectChipKept"] is True
    assert o["rowFocus"] == "Bruno, Marketing, waiting for you, 1 decision, waiting for a reply"
    assert calls[16:] == [["tab", "places"], ["clear"], ["tab", "rooms"], ["place", "northwind-site", "p9"]]
    assert o["focusSearch"] is True


@needs_node
def test_the_parts_alone(tmp_path):
    o = run_node(tmp_path, r"""
import "@FAKE@";
import { statusSquare, filterToggle, listHandle, areaHeader } from "@JS@/blocks/left-list.js";
const d = (n) => [n.attrs.class, n.attrs.role || null, n.attrs["aria-label"] || null];
console.log(JSON.stringify({
  squares: [["working", "working"], ["waiting", "waiting for you"], ["held", "held"], ["idle", "idle"], ["off", "off"]].map(([s, w]) => d(statusSquare(s, w))),
  toggles: [filterToggle("Working", false, () => {}), filterToggle("Held", true, () => {})].map((n) => [n.attrs.class, n.attrs["aria-pressed"], n.textContent, n.attrs.type]),
  handles: [listHandle(true), listHandle(false)].map((n) => [n.attrs["aria-label"], n.attrs["aria-expanded"]]),
  area: areaHeader("Engineering", 1).textContent,
}));
""")
    assert o["squares"] == [["wb-blk-ll-status is-working", "img", "working"], ["wb-blk-ll-status is-waiting", "img", "waiting for you"],
                            ["wb-blk-ll-status is-held", "img", "held"], ["wb-blk-ll-status", "img", "idle"], ["wb-blk-ll-status", "img", "off"]]
    assert o["toggles"] == [["pui-chip pui-outline pui-surface wb-blk-ll-toggle", "false", "Working", "button"], ["pui-chip pui-soft pui-theme wb-blk-ll-toggle", "true", "Held", "button"]]
    assert o["handles"] == [["Hide the list", "true"], ["Show the list", "false"]]
    assert o["area"] == "Engineering1"


# --- the gallery ---------------------------------------------------------------------------------------------------------------

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-04"]);
const section = main.querySelector("#ub-04");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => {
    const list = cell.querySelector(".wb-blk-ll-wrap");
    const card = list ? list.querySelector(".wb-blk-ll") : null;
    return {
      state: cell.attrs["data-state"], caption: cell.querySelector("figcaption").textContent,
      focus: cell.querySelectorAll(".is-focus").map((n) => n.attrs["aria-label"] || n.textContent),
      hover: cell.querySelectorAll(".is-hover").map((n) => n.attrs["aria-label"]),
      tab: card ? card.querySelectorAll(".wb-blk-ll-tab").filter((t) => t.attrs["aria-selected"] === "true").map((t) => t.textContent)[0] : null,
      empty: card ? card.querySelectorAll(".wb-blk-ll-empty").map((e) => e.textContent) : [],
      hidden: card ? card.hidden : null, height: list ? list.attrs.class.includes("wb-gal-h796") : null,
      world: !!cell.querySelector(".wb-gal-llworld"), standins: [...cell.querySelectorAll(".wb-gal-llbar"), ...cell.querySelectorAll(".wb-gal-llrail")].map((n) => n.textContent),
      selected: cell.querySelectorAll(".is-selected").map((n) => n.attrs["aria-label"]),
      text: cell.children[0].textContent,
    };
  });
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_gallery_draws_every_state_of_the_boards(tmp_path):
    assert STATES == list(CAPTIONS)
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["title"] == "UB-04 · Left list"
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = {c["state"]: c for c in o["cells"][mode]}
        assert list(cells) == STATES
        for state, c in cells.items():
            assert c["caption"] == CAPTIONS[state], state
        assert cells["ub-04/rooms"]["tab"] == "Rooms" and cells["ub-04/rooms"]["height"] is True and cells["ub-04/rooms"]["selected"] == [
            "Ada, Engineering, working, 1 decision, writing site/pricing.html"]
        assert cells["ub-04/places"]["tab"] == "Places"
        assert cells["ub-04/no-match"]["empty"] == ["no agent matchesClear search and filters"]
        assert cells["ub-04/link-places"]["empty"] == ["4 matches in PlacesClear search and filters"]
        assert cells["ub-04/link-rooms"]["empty"] == ["1 match in RoomsClear search and filters"]
        assert cells["ub-04/no-match-places"]["empty"] == ["No place matches.Clear search and filters"]
        assert "Northwind site, the redesign of the marketing pages for the spring launch" in cells["ub-04/long-name"]["text"]
        assert "Customer success and documentation" in cells["ub-04/long-name"]["text"]
        assert cells["ub-04/focus-back"]["focus"] == ["Back to the city"]
        assert cells["ub-04/focus-tab"]["focus"] == ["Places"] and cells["ub-04/focus-tab"]["tab"] == "Places"
        assert cells["ub-04/focus-row"]["focus"] == ["Ada, Engineering, working, 1 decision, writing site/pricing.html"]
        assert "Loading the agents..." in cells["ub-04/loading"]["text"]
        assert cells["ub-04/world-open"]["world"] and cells["ub-04/world-open"]["hidden"] is False
        assert cells["ub-04/world-open"]["standins"] == ["top bar (stand-in)", "rail"]
        assert cells["ub-04/world-hidden"]["hidden"] is True and cells["ub-04/world-hidden"]["focus"] == ["Show the list"]
        assert cells["ub-04/part-row-hover"]["hover"] == ["Ada, Engineering, working, 1 decision, writing site/pricing.html"]
        assert cells["ub-04/part-row-selected"]["selected"] == ["Ada, Engineering, working, 1 decision, writing site/pricing.html"]
        assert cells["ub-04/part-tabs"]["focus"] == ["Places"]
        assert "not in the configuration" in cells["ub-04/part-row-gone"]["text"]


def test_the_gallery_module_is_one_import_and_one_entry():
    gallery = (INTERFACE / "demo" / "gallery.js").read_text(encoding="utf-8")
    assert gallery.count("gallery-left_list.js") == 1 and '{ id: "ub-04", title: "UB-04 · Left list", draw: ub04 },' in gallery
    own = (INTERFACE / "demo" / "gallery-left_list.js").read_text(encoding="utf-8")
    assert "https://" not in own and "http://" not in own and "@" not in own, "no address and no handle in a gallery file"


# --- review fixes: the count of the open project, the focus by key, the look's key, what keepFocus counts --------------------------

OTHER_MATCH = r"""
import "@FAKE@";
import { listView } from "@JS@/blocks/left-list-model.js";
import { createLeftList } from "@JS@/blocks/left-list.js";
""" + DATA + r"""
const HARBOR = { id: "harbor-app", name: "Harbor app", areas: [{ name: "Engineering", agents: [{ name: "Dan", state: "working" }] }], places: [{ key: "dock", name: "Dock board" }] };
const projects = [NORTHWIND, HARBOR, { id: "atlas-docs", name: "Atlas docs" }];
const none = () => {};
const list = createLeftList({ onBack: none, onCounter: none, onTab: none, onSearch: none, onStateFilter: none, onProjectFilter: none, onClear: none, onGroup: none,
  onAgent: none, onDecision: none, onPlace: none, onToggleList: none });
const view = (changes) => { const r = listView({ ...BASE, projects, ...changes }); return [r.count, r.other, r.groups.map((g) => [g.project.id, g.expanded, g.areas.length])]; };
list.set({ ...BASE, projects, query: "dan" });
const drawn = [list.el.querySelectorAll(".wb-blk-ll-empty").length, list.el.querySelectorAll(".wb-blk-ll-project").length, list.el.querySelector(".wb-blk-ll-body").textContent];
list.set({ ...BASE, projects, chosen: "atlas-docs" });
const emptyProject = [list.el.querySelectorAll(".wb-blk-ll-empty").length, list.el.querySelectorAll(".wb-blk-ll-project").length];
console.log(JSON.stringify({ drawn, emptyProject,
  dan: view({ query: "dan" }), harbor: view({ query: "harbor" }), dock: view({ query: "dock" }), none: view({ chosen: null }),
  accordion: view({ group: "harbor-app" })[2].map((g) => g.slice(0, 2)), closed: view({ group: null })[2].map((g) => g.slice(0, 2)),
  cleared: view({ query: "" })[2].map((g) => g.slice(0, 2)),
}));
"""


@needs_node
def test_a_match_in_another_project_shows_that_group_open(tmp_path):
    o = run_node(tmp_path, OTHER_MATCH)
    # "dan" matches only an agent of Harbor app: while a search is on, every group with a match shows open (agents REQ-58), so no match is hidden
    assert o["dan"][0] == 1 and o["harbor"][0] == 1, "the count is the rows of the groups the search leaves, open or not by the accordion"
    assert [g[:2] for g in o["dan"][2]] == [["northwind-site", False], ["harbor-app", True], ["atlas-docs", False]], "only the group with a match opens"
    assert o["dock"][:2] == [0, 1], "the other tab is counted the same way: Harbor app's Dock board is a place, found though its group is closed"
    assert o["drawn"][0] == 0 and o["drawn"][1] == 3, "a match in another project is a list, never the empty state"
    assert o["none"][0] == 5, "with no group open the headers stand for every project the filters leave"
    assert o["emptyProject"] == [0, 3], "a chosen project that holds nothing, with nothing narrowed, keeps the headers: another can be chosen"
    assert o["accordion"] == [["northwind-site", False], ["harbor-app", True], ["atlas-docs", False]], "the group named opens, and only it"
    assert o["closed"] == [["northwind-site", False], ["harbor-app", False], ["atlas-docs", False]], "the group open can be closed, so none is open"
    assert o["cleared"] == [["northwind-site", True], ["harbor-app", False], ["atlas-docs", False]], "the accordion returns when the search is cleared"


FOCUS_PROJECT = r"""
import "@FAKE@";
import { createLeftList } from "@JS@/blocks/left-list.js";
""" + DATA + r"""
const HARBOR = { id: "harbor-app", name: "Harbor app", areas: [{ name: "Engineering", agents: [{ name: "Dan", state: "working" }] }] };
const projects = [NORTHWIND, HARBOR, { id: "atlas-docs", name: "Atlas docs" }];
let model = { ...BASE, projects };
const none = () => {};
// the screen keeps the open group: a press on a header opens it and draws the list again; a row of Harbor app chooses it, so it moves to the top
const list = createLeftList({ onBack: none, onCounter: none, onTab: none, onSearch: none, onStateFilter: none, onProjectFilter: none, onClear: none,
  onGroup: (id) => { model = { ...model, group: id }; list.set(model); },
  onAgent: (name, id) => { model = { ...model, chosen: id, group: id }; list.set(model); }, onDecision: none, onPlace: none, onToggleList: none });
list.set(model);
const header = (name) => Array.from(list.el.querySelectorAll(".wb-blk-ll-project")).find((n) => n.textContent === name);
const harbor = header("Harbor app");
harbor.focus();
harbor.click();
const now = document.activeElement;
const focused = [now.textContent, now.attrs["data-key"], list.el.contains(now), now.attrs["aria-expanded"], model.chosen];
const row = list.el.querySelector(".wb-blk-ll-row").attrs["data-key"];
list.el.querySelector(".wb-blk-ll-row").click();
const moved = [model.chosen, model.group, Array.from(list.el.querySelectorAll(".wb-blk-ll-project")).map((n) => n.textContent)];
const atlas = header("Atlas docs");
atlas.focus();
list.set({ ...model, chosen: "atlas-docs", group: "atlas-docs" });
console.log(JSON.stringify({
  focused, moved,
  atlas: [document.activeElement.textContent, document.activeElement.attrs["aria-expanded"]],
  keys: Array.from(list.el.querySelectorAll("[data-key]")).map((n) => n.attrs["data-key"]),
  row,
}));
"""


@needs_node
def test_a_pressed_project_header_keeps_the_focus_when_it_moves_to_the_top(tmp_path):
    o = run_node(tmp_path, FOCUS_PROJECT)
    assert o["focused"] == ["Harbor app", "project:harbor-app", True, "true", "northwind-site"], "a header press opens its group, keeps the focus on it and chooses nothing (agents REQ-58)"
    assert o["moved"][:2] == ["harbor-app", "harbor-app"] and o["moved"][2][0] == "Harbor app", "a row of the open group chooses its project, which moves to the top"
    assert o["atlas"] == ["Atlas docs", "true"]
    assert o["keys"] == ["project:atlas-docs", "project:northwind-site", "project:harbor-app"]
    assert o["row"] == "agent:harbor-app/Dan", "an agent row's key: its project and its id (the name when no id is given)"


KEEP_FOCUS = r"""
import "@FAKE@";
import { h } from "@JS@/dom.js";
import { keepFocus, syncChildren } from "@JS@/blocks/children.js";
const out = {};
// a textarea, a select and a summary take the focus: they count in the place the focus is given back to
for (const tag of ["textarea", "select", "summary"]) {
  const root = h("div", {});
  root.append(h("button", { type: "button", text: "first" }), h(tag, { "data-n": "old" }));
  root.children[1].focus();
  keepFocus(root, () => root.replaceChildren(h("button", { type: "button", text: "first" }), h(tag, { "data-n": "new" })));
  out[tag] = document.activeElement.tagName.toLowerCase() + ":" + document.activeElement.attrs["data-n"];
}
// a node the rebuild keeps but moves keeps the focus, never the node that takes its old place
const root = h("div", {});
const a = h("button", { type: "button", text: "a" }), b = h("button", { type: "button", text: "b" }), c = h("button", { type: "button", text: "c" });
root.append(a, b, c);
b.focus();
keepFocus(root, () => { syncChildren(root, [c, a, b]); document.activeElement = null; });   // a browser drops the focus of a moved node
out.moved = document.activeElement === b;
// a key wins over the place; with no key, the place
const keyed = h("div", {});
keyed.append(h("button", { type: "button", "data-key": "x", text: "x" }), h("button", { type: "button", "data-key": "y", text: "y" }));
keyed.children[1].focus();
keepFocus(keyed, () => keyed.replaceChildren(h("button", { type: "button", "data-key": "y", text: "y2" }), h("button", { type: "button", "data-key": "x", text: "x2" })));
out.byKey = document.activeElement.textContent;
keyed.children[1].focus();
keepFocus(keyed, () => keyed.replaceChildren(h("button", { type: "button", "data-key": "z", text: "z" }), h("button", { type: "button", text: "w" })));
out.byPlace = document.activeElement.textContent;
console.log(JSON.stringify(out));
"""


@needs_node
def test_keep_focus_counts_every_focusable_and_follows_the_node_or_its_key(tmp_path):
    o = run_node(tmp_path, KEEP_FOCUS)
    assert [o["textarea"], o["select"], o["summary"]] == ["textarea:new", "select:new", "summary:new"]
    assert o["moved"] is True, "a node kept by the rebuild gets the focus back, wherever it moved"
    assert o["byKey"] == "y2" and o["byPlace"] != "w", "a button with no key is never followed by its place"


LOOK_KEY = r"""
import "@FAKE@";
import { agentRow } from "@JS@/blocks/left-list.js";
const asked = [];
const agentLook = (key) => { asked.push(key); return undefined; };
agentRow({ name: "Ada", id: "ada-7", state: "working" }, "Engineering", { selected: false, agentLook, onAgent() {}, onDecision() {} });
agentRow({ name: "Ada", state: "working" }, "Engineering", { selected: false, agentLook, onAgent() {}, onDecision() {} });
console.log(JSON.stringify({ asked }));
"""


@needs_node
def test_the_look_is_asked_by_the_agents_id_unchanged(tmp_path):
    o = run_node(tmp_path, LOOK_KEY)
    assert o["asked"] == ["ada-7", "Ada"], "the agent's id, the key the inbox and the toasts pass; the name, unchanged, when no id is given"


LAYOUT = r"""
import "@FAKE@";
import { createLeftList } from "@JS@/blocks/left-list.js";
""" + DATA + r"""
const none = () => {};
const handlers = { onBack: none, onCounter: none, onTab: none, onSearch: none, onStateFilter: none, onProjectFilter: none, onClear: none, onProject: none,
  onAgent: none, onDecision: none, onPlace: none, onToggleList: none };
const shape = (list) => {
  list.set({ ...BASE, open: true });
  const head = list.el.children[0].children[0];
  return { wrap: list.el.attrs.class, children: list.el.children.length, back: head.querySelectorAll("button").some((b) => b.textContent === "Back to the city"),
    handle: list.el.querySelectorAll("button").some((b) => (b.attrs["aria-label"] || "").endsWith("the list")), first: head.children[0].attrs.class };
};
console.log(JSON.stringify({ plain: shape(createLeftList(handlers)), drawer: shape(createLeftList(handlers, { drawer: true, back: false })),
  city: shape(createLeftList(handlers, { back: false })), drawerBack: shape(createLeftList(handlers, { drawer: true })) }));
"""


@needs_node
def test_the_list_lays_out_as_a_drawer_and_leaves_out_the_way_back_when_asked(tmp_path):
    o = run_node(tmp_path, LAYOUT)
    assert o["plain"] == {"wrap": "wb-blk wb-blk-ll-wrap", "children": 2, "back": True, "handle": True, "first": "pui-btn pui-link pui-surface wb-blk-ll-back"}, \
        "without options the list is as before"
    assert o["drawer"] == {"wrap": "wb-blk wb-blk-ll-wrap is-drawer", "children": 1, "back": False, "handle": False, "first": "wb-blk-ll-counters"}, \
        "a phone's drawer (s26-p-list): the whole width, no handle, no Back to the city"
    assert o["city"]["back"] is False and o["city"]["handle"] is True and o["city"]["first"] == "wb-blk-ll-counters", "in the city (s2-c) the list starts with the counters"
    assert o["drawerBack"]["back"] is True and o["drawerBack"]["handle"] is False


WARN = r"""
import "@FAKE@";
import { placeRow } from "@JS@/blocks/left-list.js";
const calls = [];
const draw = (place) => placeRow(place, () => calls.push(place.key));
const quiet = draw({ key: "channel-telegram", name: "Telegram", logo: "telegram" });
const warned = draw({ key: "channel-telegram", name: "Telegram", logo: "telegram", warn: true });
const mark = warned.children[2];
warned.click();
console.log(JSON.stringify({ quiet: quiet.children.length, warned: warned.children.length, title: mark.attrs.title, cls: mark.attrs.class,
  icon: mark.children[0].attrs.class, name: [mark.children[1].attrs.class, mark.children[1].textContent], calls }));
"""


@needs_node
def test_a_place_with_a_warning_ends_in_a_mark_that_says_what_it_is(tmp_path):
    o = run_node(tmp_path, WARN)
    assert o["quiet"] == 2 and o["warned"] == 3
    assert o["icon"] == "wb-icon wb-icon-triangle-alert wb-i16" and o["cls"] == "wb-blk-ll-warn"
    assert o["title"] == "messages are not being delivered" and o["name"] == ["wb-blk-ll-sr", "messages are not being delivered"], "said, and not by colour alone"
    assert o["calls"] == ["channel-telegram"]
