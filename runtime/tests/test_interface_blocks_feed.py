"""Tests of the feed block (UB-05): the bottom panel with the Feed and the Team side by side, its tabs, pill, handle, closed marquee and hidden handle,
the feed's lines and states, the team channel's rows, notes and composer, their rules and icons, and the block's section of the gallery. Offline: Node
and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_feed.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, DEMO, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

MODULES = ["feed.js", "feed-line.js", "feed-avatar.js", "feed-model.js", "team.js"]

# The selectors of the UB-05 section, in order (one rule per line; the @container lines carry the feed column's two-row layout at 560 px or less, written in the range form so that no stylesheet holds a
# max-width query other than the phone's, M-3).
SELECTORS = [
    ".wb-blk-feed-wrap", ".wb-blk-feed-wrap.is-hidden", ".wb-blk-feed", ".wb-blk-feed.is-open", ".wb-blk-feed-head", ".wb-blk-feed.is-open .wb-blk-feed-head",
    ".wb-blk-feed-tabs", ".wb-blk-feed-head .wb-blk-feed-tabs", ".wb-blk-feed-tab", '.wb-blk-feed-tab[aria-selected="true"]', ".wb-blk-feed-head .wb-blk-feed-tab",
    ".wb-blk-feed-head .wb-blk-feed-tab:focus-visible", ".wb-blk-feed-pill", ".wb-blk-marquee", ".wb-blk-marquee > .wb-blk-fav", ".wb-blk-feed-handle",
    ".wb-blk-feed-handle.is-attached", ".wb-blk-feed-handle.is-closed", ".wb-blk-feed-cols", ".wb-blk-feed-cols.is-one", ".wb-blk-feed-col", ".wb-blk-feed-div",
    ".wb-blk-feedcol", ".wb-blk-feed-tools", ".wb-blk-feed-col > .wb-blk-feed-tools", ".wb-blk-feed-day", ".wb-blk-feed-search", ".wb-blk-feed-search .pui-addon",
    ".wb-blk-feed-body", ".wb-blk-feed-body > .wb-blk-note", ".wb-blk-feed-body > .wb-blk-feed-cmd", ".wb-blk-feed-list", ".wb-blk-feed-list.is-dim",
    ".wb-blk-feed-list > .pui-list-item", ".wb-blk-feed-line", ".wb-blk-feed-line:hover", ".wb-blk-feed-line:hover .wb-blk-name-link",
    "@media (prefers-reduced-motion: reduce)", ".wb-blk-feed-time", ".wb-blk-feed-who", ".wb-blk-feed-who > .wb-blk-fav", ".wb-blk-feed-arrow", ".wb-blk-feed-text",
    ".wb-blk-feed-text > .pui-badge, .wb-blk-feed-text > .wb-icon", ".wb-blk-feed-say", ".wb-blk-ic-doing", ".wb-blk-ic-decision", ".wb-blk-feedcol .wb-blk-feed-who",
    ".wb-blk-feedcol .wb-blk-feed-who > .wb-blk-name-link, .wb-blk-feedcol .wb-blk-feed-who > .wb-blk-fav", ".wb-blk-feedcol .wb-blk-feed-who > .wb-blk-name-link",
    ".wb-blk-feedcol .wb-blk-feed-who > .wb-blk-feed-area", *["@container (width <= 560px)"] * 8, ".wb-blk-fav", ".wb-blk-feed-line:hover .wb-blk-fav, .wb-blk-fav.is-sunken",
    ".wb-blk-fav > .wb-blk-avatar-mark", ".wb-blk-fav > .wb-blk-avatar-mark.is-working", ".wb-blk-fav > .wb-blk-avatar-mark.is-held, .wb-blk-fav > .wb-blk-avatar-mark.is-not-accepted",
    ".wb-blk-fav > .wb-blk-avatar-mark.is-loading", ".wb-blk-fav.is-20", ".wb-blk-fav.is-20 > .wb-blk-avatar-art", ".wb-blk-feed-sw.is-working",
    ".wb-blk-feed-sw.is-waiting, .wb-blk-feed-sw.is-held, .wb-blk-feed-sw.is-not-accepted", ".wb-blk-feed-empty", ".wb-blk-feed-empty > p", ".wb-blk-feed-btn",
    ".wb-blk-feed-cmd", ".wb-blk-feed-cmd-code", ".wb-blk-feed-copy", ".wb-blk-team-body", ".wb-blk-team-chat", ".wb-blk-team-chat > .pui-list-item",
    ".wb-blk-team-chat > li:has(> .wb-blk-tmsg.is-person)", ".wb-blk-tmsg", ".wb-blk-tmsg.is-person", ".wb-blk-tmsg-head", ".wb-blk-tmsg-text", ".wb-blk-tmsg-text > .pui-chip",
    ".wb-blk-tmsg-foot", ".wb-blk-tmsg-state", ".wb-blk-tmsg-state.is-error", ".wb-blk-tmsg-system", ".wb-blk-tmsg-tomb", ".wb-blk-team-link", ".wb-blk-team-link:hover",
    ".wb-blk-team-sr", ".wb-blk-team-foot", ".wb-blk-team-off", ".wb-blk-tcomp", ".wb-blk-tcomp:has(.wb-blk-tcomp-text:focus-visible)", ".wb-blk-tcomp-text",
    ".wb-blk-tcomp-text.is-grown", ".wb-blk-tcomp-text.is-max", ".wb-blk .wb-blk-tcomp-text:focus-visible", ".wb-blk-tcomp .wb-blk-tcomp-send",
]

# The canvas's values (openhora-bridge.css 207-215, 285-319, 1637, 2038-2043, 2394-2412, 2439-2444, 2450-2457, 2564-2579, 256-269, 452-475, 540-553, 597-604),
# for the rules a reviewer most wants to compare.
RULES = {
    ".wb-blk-feed": "box-sizing: border-box; display: flex; flex-direction: column; background-color: var(--wb-raised); box-shadow: var(--wb-elev); color: var(--pui-text);",
    ".wb-blk-feed.is-open": "height: var(--wb-blk-feed-h, calc((100vh - var(--wb-bar-h) - 3 * var(--wb-edge)) / 2));",
    ".wb-blk-feed-head": "box-sizing: border-box; flex: none; display: flex; align-items: center; gap: 8px; height: calc(var(--wb-control-h) - 2 * var(--pui-border-width)); padding: 0 8px; background-color: transparent; color: var(--pui-text);",
    ".wb-blk-feed-tab": "box-sizing: border-box; height: 28px; padding: 0 12px; border: 0; border-bottom: 2px solid transparent; border-radius: 0; color: var(--pui-text-muted);",
    '.wb-blk-feed-tab[aria-selected="true"]': "border-bottom-color: var(--pui-theme); color: var(--pui-text); font-weight: 600;",
    ".wb-blk-feed-pill": "box-sizing: border-box; height: 24px; padding: 0 10px; font-size: 12px; cursor: pointer;",
    ".wb-blk-marquee": "flex: 1 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; line-height: 1.5;",
    ".wb-blk-feed-handle": "position: absolute; z-index: 2; box-sizing: border-box; width: 48px; height: 24px; padding: 0; justify-content: center; left: calc(50% - 24px); background-color: var(--wb-raised); box-shadow: var(--wb-elev);",
    ".wb-blk-feed-handle.is-attached": "top: -12px;",
    ".wb-blk-feed-handle.is-closed": "bottom: 6px;",
    ".wb-blk-feed-cols": "flex: 1 1 auto; min-height: 0; display: grid; grid-template-columns: minmax(0, 1fr) 1px minmax(0, 1fr);",
    ".wb-blk-feed-div": "background-color: var(--pui-border);",
    ".wb-blk-feed-line": "box-sizing: border-box; width: 100%; min-height: 32px; display: flex; align-items: center; gap: 8px; padding: 4px 8px; border: 1px solid transparent; border-radius: var(--pui-radius); background-color: transparent; color: var(--pui-text); font: inherit; font-size: 13px; line-height: 1.5; text-align: left; cursor: pointer; transition: background-color 0.12s, border-color 0.12s;",
    ".wb-blk-feed-line:hover": "background-color: var(--wb-sunken);",
    ".wb-blk-feed-list.is-dim": "opacity: 0.5;",
    ".wb-blk-ic-doing": "color: var(--wb-kind-doing);",
    ".wb-blk-ic-decision": "color: var(--pui-warn-ink, var(--wb-ink-warn));",
    ".wb-blk-fav > .wb-blk-avatar-mark.is-working": "background-color: var(--pui-success);",
    ".wb-blk-fav > .wb-blk-avatar-mark.is-held, .wb-blk-fav > .wb-blk-avatar-mark.is-not-accepted": "background-color: var(--wb-blk-ring); border: 2px solid var(--pui-warn);",
    ".wb-blk-fav > .wb-blk-avatar-mark.is-loading": "background-color: var(--wb-blk-ring); border: 2px solid var(--pui-muted);",
    ".wb-blk-feed-line:hover .wb-blk-fav, .wb-blk-fav.is-sunken": "--wb-blk-ring: var(--wb-sunken);",
    ".wb-blk-fav.is-20": "display: inline-grid; vertical-align: middle; width: 20px; height: 20px; margin: -4px 4px -4px 0;",
    ".wb-blk-tmsg.is-person": "position: relative; box-sizing: border-box; width: fit-content; max-width: 80%; margin-left: auto; padding: 8px 10px 6px; border-radius: var(--pui-radius) var(--pui-radius) 4px var(--pui-radius); background: var(--wb-sunken);",
    ".wb-blk-tcomp": "box-sizing: border-box; display: flex; align-items: flex-end; gap: 12px; padding: 0 4px 4px 0; min-width: 0; background-color: var(--wb-sunken); border: var(--pui-border-width) solid var(--pui-border); border-radius: var(--pui-radius);",
    ".wb-blk-tcomp .wb-blk-tcomp-send": "flex: none; width: 32px; height: 32px; margin: 0;",
    ".wb-blk-team-body": "flex-direction: column-reverse; overflow-x: hidden;",
}

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the canvas's own drawings of the three new icons (UB-05 boards), as files of icons/
ICONS = {
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>',   # the file UB-11 added first
    "circle-check": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/></svg>',
    "trash-2": '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/></svg>',
}


def ub05_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-05 feed --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules, the icons and the modules -------------------------------------------------------------------------------------------


def test_the_feed_rules():
    section = strip_comments(ub05_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert [ln.split(" {", 1)[0] for ln in lines] == SELECTORS, "the section holds exactly the rules of the table, in order, one per line"
    for selector, text in RULES.items():
        assert rule(selector) == declarations(text), selector
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", section), "tokens only: no colour literal, no url"
    containers = [ln for ln in lines if ln.startswith("@container")]
    assert len(containers) == 8 and all(re.fullmatch(r"@container \(width <= 560px\) \{ \.wb-blk-feedcol [^{}]+ \{ [^{}]+ \} \}", ln) for ln in containers)
    assert "@container (width <= 560px) { .wb-blk-feedcol .wb-blk-feed-line { display: grid; grid-template-columns: 40px auto minmax(0, 1fr); column-gap: 8px; row-gap: 2px; align-items: center; } }" in lines
    assert "@media (prefers-reduced-motion: reduce) { .wb-blk-feed-line { transition: none; } }" in lines


def test_the_three_new_icons_are_files_and_names():
    for name, shape in ICONS.items():
        assert (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8") == WRAPPER + shape + "\n", name
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name in (*ICONS, "clock", "activity", "circle-alert", "message-square", "file-text", "check", "info", "send", "chevron-up", "chevron-down"):
        assert f'"{name}"' in listed
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base


def test_the_modules_draw_with_icon_files_and_reach_nothing():
    for name in MODULES:
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), name
        assert "<svg" not in text and "innerHTML" not in text and "location" not in text, name
        for target in re.findall(r"""from\s+["']([^"']+)["']""", text):
            assert target in {"../dom.js", "../frame/icons.js", "../frame/arrows.js"} or re.fullmatch(r"\./[a-z-]+\.js", target), f"{name} imports {target}"


# --- the panel ----------------------------------------------------------------------------------------------------------------------

PANEL = r"""
import "@FAKE@";
import { createFeed } from "@JS@/blocks/feed.js";
import { FEED, TEAM } from "@DEMO@/gallery-feed.js";
const calls = [];
const rec = (name) => (...args) => calls.push([name, ...args]);
const f = createFeed({ onTab: rec("tab"), onJumpNew: rec("jump"), onHandle: rec("handle"), onDay: rec("day"), onSearch: rec("search"), onOpenLine: rec("open"),
  onBackToToday: rec("back"), onRetry: rec("retry"), onCopy: rec("copy"), onErase: rec("erase"), onSend: rec("send"), agentHref: (a) => `#/p/x/agent/${a.toLowerCase()}`,
  agentLook: () => undefined });
const base = { view: "open", tab: "feed", newCount: 3, feed: { state: "ready", days: FEED.days, day: "today", search: "", heading: "Today", lines: FEED.lines }, team: { items: TEAM.items, draft: "" } };
const A = (n, k) => (n && n.attrs ? n.attrs[k] : undefined);
const q = (s, root = f.el) => root.querySelector(s);
const qa = (s, root = f.el) => root.querySelectorAll(s);
const out = {};
f.set(base);
out.root = A(f.el, "class");
out.card = [A(q(".wb-blk-feed"), "class"), A(q(".wb-blk-feed"), "role"), A(q(".wb-blk-feed"), "aria-label")];
out.tablist = [A(q(".wb-blk-feed-tabs"), "role"), A(q(".wb-blk-feed-tabs"), "aria-label")];
out.tabs = qa(".wb-blk-feed-tab").map((t) => [t.textContent, A(t, "role"), A(t, "aria-selected"), A(t, "tabindex"), t.children[0] && t.children[0].attrs ? A(t.children[0], "class") : null]);
out.pill = [q(".wb-blk-feed-pill").textContent, A(q(".wb-blk-feed-pill"), "aria-label"), A(q(".wb-blk-feed-pill"), "class")];
out.cols = q(".wb-blk-feed-cols").children.map((c) => [A(c, "class"), A(c, "role") || null, A(c, "aria-label") || null]);
out.tools = [A(q(".wb-blk-feed-day"), "aria-label"), qa(".wb-blk-feed-day option").map((o) => o.textContent), A(q('input[type="search"]'), "placeholder"), A(q('input[type="search"]'), "aria-label")];
out.heading = [q(".wb-blk-group-label").textContent, A(q(".wb-blk-group-label"), "role"), A(q(".wb-blk-group-label"), "aria-level")];
out.list = A(q(".wb-blk-feed-list"), "aria-label");
out.lines = qa(".wb-blk-feed-line").map((b) => A(b, "aria-label"));
out.avatars = qa(".wb-blk-feed-line")[2].querySelectorAll(".wb-blk-fav").map((a) => [A(a, "role"), A(a, "aria-label"), A(a, "title"), A(a.children[1], "class")]);
out.names = qa(".wb-blk-feed-line")[2].querySelectorAll(".wb-blk-name-link").map((n) => [n.tagName, n.textContent]);
out.badges = qa(".wb-blk-feed-line .pui-badge").map((b) => [b.textContent, A(b, "class"), A(b, "aria-label") || null]);
out.icons = qa(".wb-blk-feed-text").map((t) => A(t.children[0], "class"));
out.summary = [qa(".wb-blk-feed-line")[8].querySelectorAll(".wb-blk-fav").length, qa(".wb-blk-feed-line")[8].querySelector(".wb-blk-feed-time").textContent];
out.handle = [A(q(".wb-blk-feed-handle"), "aria-label"), A(q(".wb-blk-feed-handle"), "title"), A(q(".wb-blk-feed-handle"), "aria-expanded"), A(q(".wb-blk-feed-handle"), "class"), A(q(".wb-blk-feed-handle").children[0], "class")];
out.team = [A(q(".wb-blk-team"), "aria-label"), q(".wb-blk-team-head .wb-blk-t-name").textContent, A(q(".wb-blk-team-head .wb-blk-icon-sm"), "aria-label"), A(q(".wb-blk-team-head .wb-blk-icon-sm"), "title")];
const handleNode = q(".wb-blk-feed-handle"), inputNode = q('input[type="search"]'), feedCol = q(".wb-blk-feedcol");
qa(".wb-blk-feed-line")[1].click();
q(".wb-blk-feed-pill").click();
qa(".wb-blk-feed-tab")[2].click();
handleNode.click();
inputNode.value = "grid"; inputNode.listeners.input.forEach((fn) => fn({}));
q(".wb-blk-feed-day").value = "yesterday"; q(".wb-blk-feed-day").listeners.change.forEach((fn) => fn({}));
q(".wb-blk-team-head .wb-blk-icon-sm").click();
out.calls = calls;
f.set({ ...base, tab: "team" });
out.teamFirst = [A(q(".wb-blk-feed"), "class"), q(".wb-blk-feed-cols").children.map((c) => A(c, "class")), qa(".wb-blk-feed-tab").map((t) => [A(t, "aria-selected"), A(t, "tabindex")])];
f.set({ ...base, view: "closed", newCount: 0 });
out.closed = [A(q(".wb-blk-feed"), "class"), A(q(".wb-blk-feed"), "aria-label"), qa(".wb-blk-feed-cols").length, qa(".wb-blk-feed-pill").length, qa(".wb-blk-feed-tab").length,
  A(q(".wb-blk-marquee"), "role"), A(q(".wb-blk-marquee"), "aria-label"), q(".wb-blk-marquee").textContent, A(q(".wb-blk-marquee .wb-blk-fav"), "class"), A(q(".wb-blk-marquee a"), "href"),
  A(q(".wb-blk-feed-handle"), "aria-label"), A(q(".wb-blk-feed-handle"), "aria-expanded"), A(q(".wb-blk-feed-handle"), "class"), A(q(".wb-blk-feed-handle").children[0], "class")];
f.set({ ...base, view: "hidden" });
out.hidden = [A(f.el, "class"), f.el.children.map((c) => A(c, "class")), A(q(".wb-blk-feed-handle"), "aria-label")];
out.same = [q(".wb-blk-feed-handle") === handleNode, f.tools.input === inputNode];
inputNode.value = "grid";
f.set({ ...base, feed: { ...base.feed, search: "grid" } });
out.back = [q(".wb-blk-feedcol") === feedCol, inputNode.value, f.tools.input === inputNode];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_open_panel_its_tabs_lines_and_handlers(tmp_path):
    o = run_node(tmp_path, PANEL.replace("@DEMO@", DEMO.as_uri()))
    assert o["root"] == "wb-blk wb-blk-feed-wrap"
    assert o["card"] == ["pui-card wb-blk-feed is-open", "region", "Feed and Team"]
    assert o["tablist"] == ["tablist", "Bottom panel"]
    assert o["tabs"] == [["Feed", "tab", "true", "0", None], ["Team", "tab", "false", "-1", None], ["Replay", "tab", "false", "-1", "wb-icon wb-icon-clock wb-i16"]]
    assert o["pill"] == ["3 new", "3 new, jump to the newest", "pui-chip pui-soft pui-theme wb-blk-feed-pill"]
    assert o["cols"] == [["wb-blk-feed-col wb-blk-feedcol", "region", "Feed"], ["wb-blk-feed-div", "separator", None], ["wb-blk-feed-col wb-blk-team", "region", "Team"]]
    assert o["tools"] == ["Day", ["Today", "Yesterday"], "Search the feed", "Search the feed"]
    assert o["heading"] == ["Today", "heading", "3"] and o["list"] == "Feed lines"
    assert o["lines"] == [
        "10:42, Ada, Engineering: writing site/pricing.html",
        "10:41, Bruno, Marketing: opened · effect · Post the pricing launch on Telegram",
        "10:38, Ada, Engineering → Clara, question: Which grid does the pricing page use?",
        "10:36, Clara, Design → Ada, delivery: Pricing cards in three sizes",
        "10:31, Bruno, Marketing → Ada, request: Add the launch date to the pricing page",
        "10:24, Ada, Engineering → Bruno, notice: The pricing page is staged on the preview",
        "10:12, Ada, Engineering: Write the pricing copy · done, 3 identical lines",
        "10:05, Reception, Reception: #12 Add the pricing page · created",
        "Decisions agents took today: 2 reviews approved, 12 decided under a delegation",
    ]
    assert o["avatars"] == [["img", "Ada, working", "Ada, working", "wb-blk-avatar-mark is-working"], ["img", "Clara, idle", "Clara, idle", "wb-blk-avatar-mark is-idle"]]
    assert o["names"] == [["SPAN", "Ada"], ["SPAN", "Clara"]], "in a row that is a button the names are spans; the row is the one target"
    assert o["badges"] == [["question", "pui-badge pui-soft pui-theme", None], ["delivery", "pui-badge pui-soft pui-success", None], ["request", "pui-badge pui-soft pui-inverse", None],
                           ["notice", "pui-badge pui-soft pui-muted", None], ["×3", "pui-badge pui-soft pui-muted", "3 identical lines"]]
    assert o["icons"] == ["wb-icon wb-icon-activity wb-i16 wb-blk-ic-doing", "wb-icon wb-icon-circle-alert wb-i16 wb-blk-ic-decision"] + ["wb-icon wb-icon-message-square wb-i16 wb-blk-t-muted"] * 4 + [
        "wb-icon wb-icon-circle-check wb-i16 wb-blk-t-muted", "wb-icon wb-icon-file-text wb-i16 wb-blk-t-muted", "wb-icon wb-icon-check wb-i16 wb-blk-t-muted"]
    assert o["summary"] == [0, "Today"]
    assert o["handle"] == ["Hide the feed", "Hide the feed", "true", "pui-btn pui-outline pui-surface wb-blk-feed-handle is-attached", "wb-icon wb-icon-chevron-down wb-i16"]
    assert o["team"] == ["Team", "Team", "Erase the team channel", "Erase the team channel"]
    assert o["calls"] == [["open", "l2"], ["jump"], ["tab", "replay"], ["handle"], ["search", "grid"], ["day", "yesterday"], ["erase"]]
    # Team selected: the same two columns, the Team first in the page's order as on screen
    assert o["teamFirst"][0] == "pui-card wb-blk-feed is-open is-team-first"
    assert o["teamFirst"][1] == ["wb-blk-feed-col wb-blk-team", "wb-blk-feed-div", "wb-blk-feed-col wb-blk-feedcol"]
    assert o["teamFirst"][2] == [["false", "-1"], ["true", "0"], ["false", "-1"]]
    # closed: one line, the tabs, no pill at 0, the newest line as a still marquee with the 20 px avatar; the handle shows the feed
    assert o["closed"] == ["pui-card wb-blk-feed", "Feed, closed", 0, 0, 3, "group", "Newest line: Ada, Engineering, writing site/pricing.html",
                           "10:42  Ada Engineering · writing site/pricing.html", "wb-blk-avatar wb-blk-fav is-20", "#/p/x/agent/ada",
                           "Show the feed", "false", "pui-btn pui-outline pui-surface wb-blk-feed-handle is-attached", "wb-icon wb-icon-chevron-up wb-i16"]
    # hidden: the handle alone, 6 px above the world's bottom edge
    assert o["hidden"] == ["wb-blk wb-blk-feed-wrap is-hidden", ["pui-btn pui-outline pui-surface wb-blk-feed-handle is-closed"], "Show the feed"]
    assert o["same"] == [True, True], "a re-render never replaces the handle or the search field"
    assert o["back"] == [True, "grid", True], "the search field is the model's, kept in place while the person types"


STATES = r"""
import "@FAKE@";
import { createFeed } from "@JS@/blocks/feed.js";
import { FEED, TEAM } from "@DEMO@/gallery-feed.js";
const calls = [];
const rec = (name) => (...args) => calls.push([name, ...args]);
const f = createFeed({ onTab: rec("tab"), onJumpNew: rec("jump"), onHandle: rec("handle"), onDay: rec("day"), onSearch: rec("search"), onOpenLine: rec("open"),
  onBackToToday: rec("back"), onRetry: rec("retry"), onCopy: rec("copy"), onErase: rec("erase"), onSend: rec("send"), agentHref: (a) => `#${a}` });
const body = () => f.el.querySelector(".wb-blk-feed-body");
const show = (feed) => {
  f.set({ view: "open", tab: "feed", newCount: 3, feed: { state: "ready", days: FEED.days, day: "today", search: "", heading: "Today", lines: FEED.lines, ...feed }, team: { items: TEAM.items } });
  const b = body();
  const d = (n) => n.isText ? n.data : { cls: n.attrs.class || "", role: n.attrs.role || null, text: n.textContent };
  return { busy: b.attrs["aria-busy"] || null, kids: b.children.map(d) };
};
const out = {};
out.loading = show({ state: "loading", lines: [] });
out.error = show({ state: "error", lines: [] });
body().querySelector(".wb-blk-feed-btn").click();
out.noMatch = show({ search: "pricing grid", lines: [] });
out.searchKept = f.tools.input.value;
out.emptyDay = show({ day: "yesterday", heading: "Yesterday", lines: [] });
out.daySelected = f.tools.day.value;
body().querySelector(".wb-blk-feed-btn").click();
out.emptyToday = show({ day: "today", lines: [] });
out.filtered = show({ filter: "waiting for you", lines: [] });
out.older = show({ days: FEED.olderDays, day: "2026-11-24", heading: "Mon 24 Nov", older: true, lines: FEED.older });
out.olderDays = f.tools.day.children.map((o) => o.textContent);
out.notAccepted = show({ lines: FEED.lines.slice(0, 2), notAccepted: { command: FEED.command } });
body().querySelector(".wb-blk-feed-copy").click();
out.filteredSome = show({ filter: "idle", lines: FEED.lines.slice(0, 1) });
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_feed_states_carry_the_boards_copy(tmp_path):
    o = run_node(tmp_path, STATES.replace("@DEMO@", DEMO.as_uri()))
    assert o["loading"]["busy"] == "true"
    assert o["loading"]["kids"] == [{"cls": "wb-blk-loading", "role": "status", "text": "Loading the feed..."}]
    assert o["error"]["kids"] == [{"cls": "wb-blk-note pui-soft pui-error", "role": "alert", "text": "The feed could not be read."},
                                  {"cls": "wb-blk-feed-empty", "role": None, "text": "Try again"}]
    assert o["noMatch"]["kids"] == [{"cls": "wb-blk-feed-empty", "role": "status", "text": "No line matches."}] and o["searchKept"] == "pricing grid"
    assert o["emptyDay"]["kids"] == [{"cls": "wb-blk-feed-empty", "role": "status", "text": "Nothing happened on this day.Back to today"}] and o["daySelected"] == "yesterday"
    assert o["emptyToday"]["kids"] == [{"cls": "wb-blk-feed-empty", "role": "status", "text": "Nothing happened on this day."}], \
        "today itself empty: no Back to today, a button that would do nothing"
    assert o["filtered"]["kids"] == [{"cls": "wb-blk-note pui-soft pui-muted", "role": "status", "text": "Without waiting for you (side list filter)"}]
    older = o["older"]["kids"]
    assert [k["cls"] for k in older] == ["wb-blk-group-label", "wb-blk-note pui-soft pui-muted", "pui-list wb-blk-feed-list"]
    assert older[0]["text"] == "Mon 24 Nov" and older[1]["text"] == "Doing-now lines are kept for today and yesterday."
    assert o["olderDays"] == ["Today", "Yesterday", "Mon 24 Nov"]
    na = o["notAccepted"]["kids"]
    assert [k["cls"] for k in na] == ["wb-blk-group-label", "pui-list wb-blk-feed-list is-dim", "wb-blk-note pui-soft pui-error", "wb-blk-feed-cmd"]
    assert na[2]["role"] == "alert" and na[2]["text"] == "This project's settings wait to be accepted. Until then its agents do not work."
    assert na[3]["text"] == "openhora accept-config --project northwind-siteCopy"
    assert [k["cls"] for k in o["filteredSome"]["kids"]] == ["wb-blk-note pui-soft pui-muted", "wb-blk-group-label", "pui-list wb-blk-feed-list"]
    assert o["calls"] == [["retry"], ["back"], ["copy", "openhora accept-config --project northwind-site"]]


KEYS = r"""
import "@FAKE@";
import { createFeed } from "@JS@/blocks/feed.js";
import { FEED, TEAM } from "@DEMO@/gallery-feed.js";
const f = createFeed({ onTab() {}, onJumpNew() {}, onHandle() {}, onDay() {}, onSearch() {}, onOpenLine() {}, onBackToToday() {}, onRetry() {}, onCopy() {}, onErase() {}, onSend() {}, agentHref: (a) => `#${a}` });
f.set({ view: "open", tab: "feed", newCount: 0, feed: { state: "ready", days: FEED.days, day: "today", heading: "Today", lines: FEED.lines }, team: { items: TEAM.items } });
const tabs = f.el.querySelectorAll(".wb-blk-feed-tab"), list = f.el.querySelector(".wb-blk-tablist, .wb-blk-feed-tabs");
const key = (el, k) => { let prevented = false; el.listeners.keydown.forEach((fn) => fn({ key: k, preventDefault() { prevented = true; }, stopPropagation() {} })); return prevented; };
const at = () => tabs.indexOf(document.activeElement);
const stops = () => tabs.map((t) => t.attrs.tabindex);
const seq = [];
tabs[0].focus();
for (const k of ["ArrowRight", "ArrowRight", "ArrowRight", "ArrowLeft", "Home", "End", "ArrowLeft"]) { key(list, k); seq.push([k, at(), stops().join("")]); }
const other = key(list, "a");
const ul = f.el.querySelector(".wb-blk-feed-list"), lines = f.el.querySelectorAll(".wb-blk-feed-line");
lines[0].focus(); key(ul, "ArrowDown"); const down = lines.indexOf(document.activeElement);
key(ul, "End"); const end = lines.indexOf(document.activeElement);
console.log(JSON.stringify({ seq, other, down, end, n: lines.length, insetFocus: lines.every((l) => l.attrs.class.includes("wb-blk-inset-focus")), types: lines.every((l) => l.attrs.type === "button") }));
"""


@needs_node
def test_the_tabs_and_the_lines_move_by_keyboard(tmp_path):
    o = run_node(tmp_path, KEYS.replace("@DEMO@", DEMO.as_uri()))
    # the arrow keys move the focus among the tabs, wrapping, Home and End jump; the focused tab is the one Tab stop (roving)
    assert o["seq"] == [["ArrowRight", 1, "-10-1"], ["ArrowRight", 2, "-1-10"], ["ArrowRight", 0, "0-1-1"], ["ArrowLeft", 2, "-1-10"], ["Home", 0, "0-1-1"],
                        ["End", 2, "-1-10"], ["ArrowLeft", 1, "-10-1"]]
    assert o["other"] is False, "a key that is not an arrow, Home or End is left to the page"
    assert o["down"] == 1 and o["end"] == o["n"] - 1, "Down and End move between the feed lines"
    assert o["insetFocus"] and o["types"], "a line is a button whose ring is drawn 2 px inside"


TEAM_CHECK = r"""
import "@FAKE@";
import { createTeam, TEAM_WORDS } from "@JS@/blocks/team.js";
import { TEAM } from "@DEMO@/gallery-feed.js";
const calls = [];
const t = createTeam({ onErase: () => calls.push(["erase"]), onSend: (x) => calls.push(["send", x]), onDraft: (x) => calls.push(["draft", x]), agentHref: (a) => `#/p/x/agent/${a.toLowerCase()}` });
const A = (n, k) => (n && n.attrs ? n.attrs[k] : undefined);
const q = (s) => t.el.querySelector(s), qa = (s) => t.el.querySelectorAll(s);
const foot = () => q(".wb-blk-team-foot").children.map((c) => [A(c, "class"), A(c, "role") || null, c.textContent]);
const out = {};
t.set({ items: [], draft: "" });
out.empty = [q(".wb-blk-team-body").children.map((c) => [A(c, "class"), A(c, "role"), c.textContent]), t.send.disabled, foot()];
out.field = [A(t.field, "placeholder"), A(t.field, "aria-label"), A(t.field, "rows"), A(q(".wb-blk-tcomp"), "role"), A(q(".wb-blk-tcomp"), "aria-label"), A(t.send, "aria-label"), A(t.send, "title"), A(t.send.children[0], "class")];
t.set({ items: TEAM.items, draft: "" });
const rows = q(".wb-blk-team-chat").children;
out.chat = A(q(".wb-blk-team-chat"), "aria-label");
out.person = [A(rows[0].children[0], "class"), A(rows[0].children[0], "role"), A(rows[0].children[0], "aria-label"), rows[0].children[0].children[0].textContent, A(rows[0].children[0].children[0], "class")];
out.chips = rows[0].querySelectorAll(".pui-chip").map((c) => [c.tagName, c.textContent, A(c, "href"), A(c, "class")]);
out.personText = rows[0].querySelector(".wb-blk-tmsg-text").textContent;
out.agent = [A(rows[1].querySelector(".wb-blk-fav"), "aria-label"), rows[1].querySelector(".wb-blk-name-link").tagName, A(rows[1].querySelector(".wb-blk-name-link"), "href"),
  rows[1].querySelector(".wb-blk-tmsg-text").textContent, rows[1].querySelector(".wb-blk-team-link").textContent];
out.system = [rows[2].textContent, A(rows[2].children[0], "class"), rows[2].querySelector("a") ? A(rows[2].querySelector("a"), "class") : null];
out.queued = [rows[4].querySelector(".wb-blk-tmsg-foot").textContent, A(rows[4].querySelector(".wb-blk-tmsg-state").children[0], "class")];
const fieldNode = t.field, sendNode = t.send;
t.field.value = "hello team"; t.field.listeners.input.forEach((fn) => fn({}));
out.enabled = t.send.disabled;
t.send.click();
q(".wb-blk-icon-sm").click();
out.calls = calls;
t.set({ items: TEAM.notSent, error: "not-sent", draft: TEAM.drafts.notSent });
out.notSent = [foot(), t.field.value, t.send.disabled, q(".wb-blk-tmsg-state").textContent, A(q(".wb-blk-tmsg-state"), "class")];
t.set({ items: [], error: "too-long", draft: TEAM.drafts.tooLong });
out.tooLong = [foot()[0], qa(".wb-blk-team-chat li").length, qa(".wb-blk-feed-empty").length];
t.set({ items: [], error: "queue-full", draft: TEAM.drafts.queueFull });
out.queueFull = foot()[0];
t.set({ items: [], error: { said: "Your message is too long: shorten it." }, draft: "x" });
out.said = foot()[0];
const saidNode = q(".wb-blk-team-foot .wb-blk-note");
t.set({ items: [], error: { said: "Your message is too long: shorten it." }, draft: "x" });
out.saidKept = q(".wb-blk-team-foot .wb-blk-note") === saidNode;
t.set({ items: [], error: { said: "Another sentence." }, draft: "x" });
out.saidChanged = [q(".wb-blk-team-foot .wb-blk-note") !== saidNode, foot()[0][2]];
t.set({ items: [], error: "refused", draft: "x" });
out.refusedSend = foot()[0][2];
out.ends = ["no room left", "Which one?", "Stop!", "Wait\u2026", "Done. "].map((said) => { t.set({ items: [], error: { said }, draft: "x" }); return foot()[0][2]; });
t.set({ items: TEAM.erased });
out.erased = q(".wb-blk-team-chat").children.map((li) => [A(li.children[0], "class"), li.textContent]);
t.set({ items: TEAM.refused });
out.refused = q(".wb-blk-team-chat").children[1].querySelector(".wb-blk-tmsg-text").textContent;
t.set({ items: TEAM.unmatched });
out.unmatched = [q(".wb-blk-team-chat").children[0].querySelectorAll(".pui-chip").length, q(".wb-blk-team-chat").children[0].querySelector(".wb-blk-tmsg-text").textContent,
  q(".wb-blk-team-chat").children[1].querySelector(".wb-blk-tmsg-text").textContent];
t.set({ items: TEAM.hidden, canSend: false });
out.hidden = [foot(), qa(".wb-blk-icon-sm").length];
t.set({ items: TEAM.items, draft: "" });
out.same = [t.field === fieldNode, t.send === sendNode, q(".wb-blk-tcomp-text") === fieldNode];
out.words = TEAM_WORDS;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_team_channel_rows_notes_and_composer(tmp_path):
    o = run_node(tmp_path, TEAM_CHECK.replace("@DEMO@", DEMO.as_uri()))
    assert o["empty"][0] == [["wb-blk-feed-empty", "status", "No message yet. Write to the team and mention agents with @."]]
    assert o["empty"][1] is True, "Send is disabled while the field is empty"
    assert o["field"] == ["Write to the team", "Write to the team", "1", "group", "Write to the team", "Send", "Send", "wb-icon wb-icon-send wb-i16"]
    assert o["chat"] == "Team channel"
    assert o["person"] == ["wb-blk-tmsg is-person", "group", "You", "You: ", "wb-blk-team-sr"]
    assert o["chips"] == [["A", "@Ada", "#/p/x/agent/ada", "pui-chip pui-soft pui-theme"], ["A", "@Clara", "#/p/x/agent/clara", "pui-chip pui-soft pui-theme"]]
    assert o["personText"] == "@Ada add the Pro plan to the pricing page, and ask @Clara for the cards in three sizes."
    assert o["agent"] == ["Reception, idle", "A", "#/p/x/agent/reception",
                          "I made one plan for request #12, Add the pricing page: a task for Ada. Clara is not in the plan: it has no design task.", "one plan"]
    assert o["system"] == ["10:05 · plan approved", "wb-blk-tmsg-system wb-blk-t-small wb-blk-t-muted", "wb-blk-team-link"]
    assert o["queued"] == ["queued10:42", "wb-icon wb-icon-clock wb-i12"]
    assert o["enabled"] is False
    assert o["calls"] == [["draft", "hello team"], ["send", "hello team"], ["erase"]]
    assert o["notSent"][0] == [["wb-blk-note pui-soft pui-error", "alert", "Not sent: the service is unreachable. Your text is kept below."], ["wb-blk-tcomp", "group", ""]]
    assert o["notSent"][1] == "@Ada add the Pro plan to the pricing page." and o["notSent"][2] is False
    assert o["notSent"][3] == "not sent" and o["notSent"][4] == "wb-blk-tmsg-state is-error"
    assert o["tooLong"] == [["wb-blk-note pui-soft pui-error", "alert", "Too long: shorten the message to send it. Your text is kept below."], 0, 0]
    assert o["queueFull"] == ["wb-blk-note pui-soft pui-error", "alert", "20 lines or requests already wait for the end of the run: nothing was stored"]
    assert o["said"] == ["wb-blk-note pui-soft pui-error", "alert", "Your message is too long: shorten it. Your text is kept below."]
    assert o["saidKept"] is True, "one alert over two redraws of an equal sentence, though the value is a new object"
    assert o["saidChanged"] == [True, "Another sentence. Your text is kept below."]
    assert o["refusedSend"] == "Not sent. Your text is kept below.", "a refusal with no sentence"
    assert [e.removesuffix(" Your text is kept below.") for e in o["ends"]] == ["no room left.", "Which one?", "Stop!", "Wait\u2026", "Done."], "the service's sentence ends before the next one"
    assert o["erased"] == [["wb-blk-tmsg-tomb wb-blk-t-small wb-blk-t-muted", "erased on 23 Nov by Dana"]] * 3 + [["wb-blk-tmsg-system wb-blk-t-small wb-blk-t-muted", "10:30 · the team channel was erased"]]
    assert o["refused"] == "I did not start a request for this message: the reception may not start one now."
    assert o["unmatched"] == [0, "@Dora add the Pro plan to the pricing page.", "I found no agent named Dora in this project, so I made no plan. The mention stayed as plain text."]
    assert o["hidden"] == [[["wb-blk-t-small wb-blk-t-muted wb-blk-team-off", None, "This page may not send messages to the team."]], 1]
    assert o["same"] == [True, True, True], "a re-render never replaces the field the person types in"


AVATAR = r"""
import "@FAKE@";
import { feedAvatar, stateWord } from "@JS@/blocks/feed-avatar.js";
const looks = { ada: { skin: "#7a4a2b", hair: "#1d1d22", hairStyle: "side_part", eyes: "#6b5b8c", top: "#39c68b", topAccent: "#94dbbe", topStyle: "sweater", bottom: "#2b3445", shoes: "#e8e6e0", accessory: "glasses", accessoryColor: "#2e7d6b", lanyard: null, look: "f", facialHair: "none", bottomStyle: "shorts" } };
const d = (a) => [a.attrs.class, a.attrs["aria-label"], a.attrs.title, a.children[0].tagName, a.children[0].attrs.class, a.children[1].attrs.class, a.children[1].attrs["aria-hidden"]];
const states = ["working", "waiting", "held", "queued", "idle", "off", "not-accepted", "loading"];
console.log(JSON.stringify({
  ada: d(feedAvatar("Ada", "working", { agentLook: (n) => looks[n], id: "ada" })),
  owl: d(feedAvatar("Reception", "idle", { agentLook: (n) => looks[n] })),
  small: feedAvatar("Ada", "working", { small: true, sunken: true }).attrs.class,
  names: states.map((s) => feedAvatar("Clara", s).attrs["aria-label"]),
  words: states.map((s) => [stateWord(s).textContent, stateWord(s).attrs.class]),
}));
"""


@needs_node
def test_the_avatar_its_state_mark_and_the_state_word(tmp_path):
    o = run_node(tmp_path, AVATAR)
    assert o["ada"] == ["wb-blk-avatar wb-blk-fav", "Ada, working", "Ada, working", "CANVAS", "wb-blk-avatar-art wb-blk-bust", "wb-blk-avatar-mark is-working", "true"]
    assert o["owl"][3:5] == ["SPAN", "wb-blk-avatar-art"], "without a look (the reception's owl has none yet) the empty art slot"
    assert o["small"] == "wb-blk-avatar wb-blk-fav is-20 is-sunken"
    assert o["names"] == ["Clara, working", "Clara, waiting for you", "Clara, held", "Clara, queued", "Clara, idle", "Clara, off", "Clara, not accepted", "Clara, state loading"]
    assert [w for w, _ in o["words"]] == ["working", "waiting for you", "held", "queued", "idle", "off", "not accepted", "state not read yet"]
    assert o["words"][0][1] == "wb-blk-t-small wb-blk-t-muted wb-blk-feed-sw is-working"


# --- the gallery --------------------------------------------------------------------------------------------------------------------

CAPTIONS = {
    "ub-05/open-feed": "Open: the Feed and Team tabs, both showing the two columns, Feed selected: the Feed on the left with the day picker and the search field, the Team on the right",
    "ub-05/closed": "Closed: one line high, the marquee",
    "ub-05/hidden": 'Hidden: the handle alone, "Show the feed"',
    "ub-05/no-match": "Search with no match",
    "ub-05/loading": "Loading",
    "ub-05/empty-day": "Empty day: the chosen day holds no line (activity REQ-53, REQ-30; brief SCREEN-6 states; copy approved by the maintainer 2026-12-01)",
    "ub-05/filtered": "Filtered out: the side list's state filter hides every line, so the note takes the place of the empty state (activity REQ-30; copy approved by the maintainer 2026-12-01)",
    "ub-05/older-day": "Older day: the day picked by its date; no doing-now line, with the note that they are kept for today and yesterday (activity REQ-36, EDGE-26, REQ-53; copy approved by the maintainer 2026-12-01)",
    "ub-05/not-accepted": "Not accepted: the last lines it read, dimmed, and the band with the command to copy; no new day is read (activity EDGE-10; copy approved by the maintainer 2026-12-01)",
    "ub-05/read-failed": "Read failed: the feed could not read the day (activity REQ-53; copy approved by the maintainer 2026-12-01)",
    "ub-05/part-tabs": "Tabs on the computer: Feed selected, Team, Replay",
    "ub-05/part-pill": 'Pill "N new" after the tabs (Replay always shown, no clock button)',
    "ub-05/part-tools": "Day picker and search field",
    "ub-05/part-handles": 'Panel handles: "Hide the feed", "Show the feed"',
    "ub-05/part-line-doing": "Feed line: doing-now, and decision",
    "ub-05/part-line-messages": "Feed line: a message in each kind, the kind badge in its colour",
    "ub-05/open-team": "Open: the Feed and Team tabs, Team selected: the Team on the left, the Feed with the day picker and the search field on the right",
    "ub-05/team-empty": "Empty: no message yet, the words of the brief; the composer is ready",
    "ub-05/team-erased": "Erased: the erased lines stay as tombstones with the day and who erased them; the channel is otherwise empty",
    "ub-05/team-not-sent": "Error, not sent: the service is unreachable; the line is marked not sent and the text stays in the composer",
    "ub-05/team-too-long": "Error, too long: the text stays in the composer and the note says so",
    "ub-05/team-refused": "Error, the reception may not start: the refusal in the channel, in the reception’s own line",
    "ub-05/team-service-refused": "Error, the service refused the line: its own sentence, then that the text is kept below; the text stays in the composer",
    "ub-05/team-queue-full": "Error, 20 lines already wait: the words of the brief in a note, nothing was stored and the text stays in the composer",
    "ub-05/team-unmatched": "Unmatched mention: the name shows as plain text, not a chip, and the reception’s reply names it",
    "ub-05/team-composer-hidden": "Composer hidden: the page’s permissions withhold sending, so the channel can be read and nothing can be written",
}
LONG_CAPTIONS = {"ub-05/part-name-link": "Agent name link: rest, hover, focus-visible.", "ub-05/part-avatar-mark": "Avatar state mark (32 px, the size where the avatar leads a row;"}

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-05"]);
const cells = main.querySelectorAll(".wb-gal-dark .wb-gal-cell").filter((c) => c.attrs["data-state"].startsWith("ub-05/"));
const section = main.querySelector("#ub-05");
console.log(JSON.stringify({ title: section ? section.children[0].textContent : null, cells: cells.map((c) => [c.attrs["data-state"], c.children[1].textContent]) }));
"""


@needs_node
def test_the_gallery_draws_every_state_with_the_boards_captions(tmp_path):
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", DEMO.as_uri()))
    assert o["title"] == "UB-05 · Feed"
    states = [s for s, _ in o["cells"]]
    assert states == [s for s in EXPECTED_STATES if s.startswith("ub-05/")]
    for state, caption in o["cells"]:
        if state in LONG_CAPTIONS:
            assert caption.startswith(LONG_CAPTIONS[state]), state
        else:
            assert caption == CAPTIONS[state], state


ALLOWED_NAMES = {"Northwind", "Ada", "Bruno", "Clara", "Dana", "Dora", "Reception", "Engineering", "Marketing", "Design", "Telegram", "Pro"}


def test_the_gallery_feed_data_is_fictional():
    text = (DEMO / "gallery-feed.js").read_text(encoding="utf-8")
    assert "https://" not in text and "http://" not in text and "@" not in text.replace('"@"', ""), "no address and no handle: a mention is written from its parts"
    assert not re.findall(r"\b(?:[a-z0-9-]+\.)+(?:com|org|net|io|dev|app|ai|co|example|test)\b", text)
    data = text[text.index("export const FEED"):text.index("/** One state")]
    for value in re.findall(r'"([^"\n]*)"', data):
        for word in re.findall(r"\b[A-Z][a-z]+\b", value):
            assert word in ALLOWED_NAMES or value.split()[0] == word or word in {"Mon", "Nov", "Today", "Yesterday", "Write", "Add", "Which", "Pricing", "The",
                                                                             "Decisions", "Post", "Clara", "Mon"}, f"{word!r} in {value!r} is not a known fictional name"


# --- review fixes: the alerts kept, the focus by line, the look's key, the names ------------------------------------------------

ALERTS = r"""
import "@FAKE@";
import { createFeed } from "@JS@/blocks/feed.js";
import { FEED, TEAM } from "@DEMO@/gallery-feed.js";
const none = () => {};
const f = createFeed({ onTab: none, onJumpNew: none, onHandle: none, onDay: none, onSearch: none, onOpenLine: none, onBackToToday: none, onRetry: none, onCopy: none,
  onErase: none, onSend: none, agentHref: (a) => `#${a}` });
const feed = (extra) => ({ state: "ready", days: FEED.days, day: "today", heading: "Today", lines: FEED.lines, ...extra });
const set = (fd, team, newCount = 0) => f.set({ view: "open", tab: "feed", newCount, feed: fd, team });
const alerts = () => f.el.querySelectorAll('[role="alert"]');
const out = {};
// the read failure stands while the panel redraws (a pill count changes): the same alert node, never taken out of the page
set(feed({ state: "error", lines: [] }), { items: TEAM.items });
const failed = alerts()[0], failedDrops = failed.dropped || 0;
set(feed({ state: "error", lines: [] }), { items: TEAM.items }, 2);
out.readFailed = [alerts().length, alerts()[0] === failed, (failed.dropped || 0) === failedDrops];
// the configuration not accepted while a line arrives
set(feed({ lines: FEED.lines.slice(1, 3), notAccepted: { command: FEED.command } }), { items: TEAM.items });
const na = alerts()[0], naDrops = na.dropped || 0;
set(feed({ lines: FEED.lines.slice(0, 3), notAccepted: { command: FEED.command } }), { items: TEAM.items });
out.notAccepted = [alerts().length, alerts()[0] === na, (na.dropped || 0) === naDrops];
// the team's error while a message arrives; a new node when the error changes, none when it clears
set(feed({}), { items: TEAM.notSent, error: "not-sent" });
const team = alerts()[0], teamDrops = team.dropped || 0;
set(feed({}), { items: [...TEAM.notSent, ...TEAM.notSent], error: "not-sent" });
out.team = [alerts().length, alerts()[0] === team, (team.dropped || 0) === teamDrops];
set(feed({}), { items: TEAM.notSent, error: "too-long" });
out.teamChanged = [alerts().length, alerts()[0] !== team, alerts()[0].textContent];
set(feed({}), { items: TEAM.notSent });
out.teamCleared = alerts().length;
console.log(JSON.stringify(out));
"""


@needs_node
def test_an_alert_that_stands_is_kept_and_never_announced_again(tmp_path):
    o = run_node(tmp_path, ALERTS.replace("@DEMO@", DEMO.as_uri()))
    assert o["readFailed"] == [1, True, True], "the read failure's alert is the same node, left in place, across redraws"
    assert o["notAccepted"] == [1, True, True], "the not-accepted alert is the same node, left in place, when a line arrives"
    assert o["team"] == [1, True, True], "the team's error alert is the same node while the error stands"
    assert o["teamChanged"][:2] == [1, True] and o["teamChanged"][2].startswith("Too long"), "a new error is a new alert"
    assert o["teamCleared"] == 0


FOCUS_LINE = r"""
import "@FAKE@";
import { createFeed } from "@JS@/blocks/feed.js";
import { FEED, TEAM } from "@DEMO@/gallery-feed.js";
const none = () => {};
const f = createFeed({ onTab: none, onJumpNew: none, onHandle: none, onDay: none, onSearch: none, onOpenLine: none, onBackToToday: none, onRetry: none, onCopy: none,
  onErase: none, onSend: none, agentHref: (a) => `#${a}` });
const set = (lines) => f.set({ view: "open", tab: "feed", newCount: 0, feed: { state: "ready", days: FEED.days, day: "today", heading: "Today", lines }, team: { items: TEAM.items } });
const lines = () => Array.from(f.el.querySelectorAll(".wb-blk-feed-line"));
set(FEED.lines.slice(1));
lines()[2].focus();   // the person is on line l4
const before = document.activeElement.attrs["data-line"];
// a newer line arrives on top: the list is redrawn newest first, so every line moves one place down
set(FEED.lines);
const after = document.activeElement;
console.log(JSON.stringify({ before, after: after.attrs["data-line"], inList: lines().includes(after), key: after.attrs["data-key"] }));
"""


@needs_node
def test_the_focus_stays_on_its_line_when_a_newer_line_arrives(tmp_path):
    o = run_node(tmp_path, FOCUS_LINE.replace("@DEMO@", DEMO.as_uri()))
    assert o["before"] == "l4"
    assert o["after"] == "l4" and o["inList"], "the focus follows the line by its key, not the place it held"
    assert o["key"] == "line:l4"


LOOK_KEY = r"""
import "@FAKE@";
import { feedAvatar } from "@JS@/blocks/feed-avatar.js";
import { feedLine, marquee } from "@JS@/blocks/feed-line.js";
import { createTeam } from "@JS@/blocks/team.js";
const asked = [];
const agentLook = (key) => { asked.push(key); return undefined; };
feedAvatar("Ada", "working", { agentLook, id: "ada-7" });
feedAvatar("Ada", "working", { agentLook });
feedLine({ id: "x", time: "10:38", kind: "message", agent: "Ada", agentId: "ada-7", area: "Engineering", state: "working", to: { agent: "Clara", id: "clara-2", state: "idle" },
  word: "question", text: "t" }, { onOpen() {}, agentLook });
marquee({ id: "y", time: "10:42", kind: "doing", agent: "Ada", agentId: "ada-7", area: "Engineering", state: "working", text: "t" }, { agentHref: () => "#", agentLook });
createTeam({ onErase() {}, onSend() {}, agentHref: () => "#", agentLook }).set({ items: [{ kind: "agent", agent: "Reception", agentId: "reception-1", state: "idle", time: "10:02", parts: ["hi"] }] });
console.log(JSON.stringify({ asked }));
"""


@needs_node
def test_the_look_is_asked_by_the_agents_id_unchanged(tmp_path):
    o = run_node(tmp_path, LOOK_KEY)
    # one key in every block, the one the inbox and the toasts pass: the agent's id as the service gives it, never a lowercased name
    assert o["asked"] == ["ada-7", "Ada", "ada-7", "clara-2", "ada-7", "reception-1"]


NAMES = r"""
import { lineName, marqueeName } from "@JS@/blocks/feed-model.js";
console.log(JSON.stringify({
  noArea: lineName({ id: "a", time: "10:42", kind: "doing", agent: "Ada", text: "writing" }),
  noWord: lineName({ id: "b", time: "10:38", kind: "message", agent: "Ada", area: "Engineering", to: { agent: "Clara", state: "idle" }, text: "hi" }),
  bare: lineName({ id: "c", time: "10:38", kind: "message", agent: "Ada", to: { agent: "Clara", state: "idle" }, text: "hi" }),
  repeat: lineName({ id: "d", time: "10:12", kind: "task", agent: "Ada", area: "Engineering", text: "done", repeat: 3 }),
  once: lineName({ id: "e", time: "10:12", kind: "task", agent: "Ada", area: "Engineering", text: "done", repeat: 1 }),
  marqueeNoArea: marqueeName({ id: "f", time: "10:42", kind: "doing", agent: "Ada", text: "writing" }),
  marqueeSummary: marqueeName({ id: "g", time: "Today", kind: "summary", text: "Decisions" }),
}));
"""


@needs_node
def test_a_name_leaves_out_the_parts_not_given_and_says_the_repeat(tmp_path):
    o = run_node(tmp_path, NAMES)
    assert o["noArea"] == "10:42, Ada: writing", "no empty slot between commas"
    assert o["noWord"] == "10:38, Ada, Engineering → Clara: hi", "a message without its kind word never reads undefined"
    assert o["bare"] == "10:38, Ada → Clara: hi"
    assert o["repeat"] == "10:12, Ada, Engineering: done, 3 identical lines", "the folded count reaches a screen reader through the row's name"
    assert o["once"] == "10:12, Ada, Engineering: done"
    assert o["marqueeNoArea"] == "Newest line: Ada, writing" and o["marqueeSummary"] == "Newest line: Decisions"


COLUMN_ALONE = r"""
import "@FAKE@";
import { createFeed, createFeedColumn } from "@JS@/blocks/feed.js";
import { FEED, TEAM } from "@DEMO@/gallery-feed.js";
const said = [];
const none = () => {};
const col = createFeedColumn({ onDay: (d) => said.push(["day", d]), onSearch: none, onOpenLine: (id) => said.push(["line", id]), onBackToToday: () => said.push(["today"]),
  onRetry: () => said.push(["retry"]), onCopy: (c) => said.push(["copy", c]) });
const ready = { state: "ready", days: FEED.days, day: "today", heading: "Today", lines: FEED.lines };
col.set(ready);
const out = { cls: col.el.attrs.class, role: col.el.attrs.role, name: col.el.attrs["aria-label"], lines: col.el.querySelectorAll(".wb-blk-feed-line").length,
  tools: col.el.children[0] === col.tools.el };
col.el.querySelectorAll(".wb-blk-feed-line")[0].click();
col.set({ ...ready, state: "error", lines: [] });
const alert = col.el.querySelectorAll("[role=alert]")[0];
col.set({ ...ready, state: "error", lines: [] });
out.kept = col.el.querySelectorAll("[role=alert]")[0] === alert;
col.el.querySelectorAll("button").filter((b) => b.textContent === "Try again")[0].click();
col.set({ ...ready, day: FEED.days[1].value, lines: [] });
col.el.querySelectorAll("button").filter((b) => b.textContent === "Back to today")[0].click();
col.set({ ...ready, notAccepted: { command: "openhora accept" } });
col.el.querySelectorAll("button").filter((b) => b.textContent === "Copy")[0].click();
out.said = said;
// the panel holds the same column: its Feed region is the column's markup
const f = createFeed({ onTab: none, onJumpNew: none, onHandle: none, onDay: none, onSearch: none, onOpenLine: none, onBackToToday: none, onRetry: none, onCopy: none,
  onErase: none, onSend: none, agentHref: (a) => `#${a}` });
f.set({ view: "open", tab: "feed", newCount: 0, feed: ready, team: { items: TEAM.items } });
const region = f.el.querySelectorAll("[role=region]").filter((r) => r.attrs["aria-label"] === "Feed")[0];
out.panelCls = region.attrs.class;
out.panelLines = region.querySelectorAll(".wb-blk-feed-line").length;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_feed_column_is_made_alone_with_its_states_and_the_panel_holds_the_same(tmp_path):
    o = run_node(tmp_path, COLUMN_ALONE.replace("@DEMO@", DEMO.as_uri()))
    assert o["cls"] == "wb-blk-feed-col wb-blk-feedcol", "the column keeps the container its two-row phone layout reads"
    assert o["role"] == "region" and o["name"] == "Feed" and o["tools"] and o["lines"] > 0
    assert o["kept"], "the read failure's alert is one node across redraws"
    assert o["said"][0][0] == "line" and o["said"][1:] == [["retry"], ["today"], ["copy", "openhora accept"]]
    assert o["panelCls"] == o["cls"] and o["panelLines"] == o["lines"], "the panel's Feed column is the same block"


TEAM_HEAD = r"""
import "@FAKE@";
import { createTeam } from "@JS@/blocks/team.js";
const said = [];
const handlers = { onErase: () => said.push("erase"), onSend() {}, agentHref: () => "#" };
const plain = createTeam(handlers);
const bare = createTeam(handlers, { head: false });
bare.erase.click();
console.log(JSON.stringify({ plain: plain.el.children.map((c) => c.attrs.class), bare: bare.el.children.map((c) => c.attrs.class),
  plainErase: plain.el.contains(plain.erase), bareErase: bare.el.contains(bare.erase), label: bare.erase.attrs["aria-label"], said }));
"""


@needs_node
def test_the_team_column_may_leave_out_its_head_and_hands_its_erase_control_over(tmp_path):
    o = run_node(tmp_path, TEAM_HEAD)
    assert o["plain"][0] == "wb-blk-feed-tools wb-blk-team-head" and o["plainErase"], "without options the head is drawn as before"
    assert "wb-blk-feed-tools wb-blk-team-head" not in o["bare"] and not o["bareErase"], "head: false draws no head row (s7-p, R2-5)"
    assert o["label"] == "Erase the team channel" and o["said"] == ["erase"], "the caller places the erase control, which still calls onErase"


OWL_AVATAR = r"""
import "@FAKE@";
import { feedAvatar } from "@JS@/blocks/feed-avatar.js";
import { avatar } from "@JS@/blocks/agent-parts.js";
import { agentRow } from "@JS@/blocks/left-list.js";
import { agentLook } from "@JS@/app/world.js";
import { owlBuf, bust, BUST_ART } from "@JS@/blocks/bust.js";
const first = (el) => { const a = el.children[0]; return [a.tagName, a.attrs.class, a.attrs.width, a.attrs.height]; };
const row = agentRow({ name: "Reception", id: "planning", state: "idle" }, "Reception", { selected: false, agentLook, onAgent() {}, onDecision() {} });
const holder = (el) => { const q = (n) => (n.children || []).flatMap((c) => [c, ...q(c)]); return q(el).find((n) => n.tagName === "CANVAS" || (n.attrs && n.attrs.class === "wb-blk-avatar-art")); };
const buf = owlBuf();
const opaque = (b) => { let n = 0; for (let i = 3; i < b.data.length; i += 4) if (b.data[i] > 0) n++; return n; };
let painted = null;
bust(agentLook("planning"), { paint: (c, b) => { painted = [c.attrs.width, c.attrs.height, b.w, b.h]; } });
console.log(JSON.stringify({
  feed: first(feedAvatar("Reception", "idle", { agentLook, id: "planning" })),
  drawer: first(avatar({ name: "Reception", state: "idle", look: agentLook("planning") })),
  list: [holder(row).tagName, holder(row).attrs.class],
  human: first(feedAvatar("Ada", "working", { agentLook, id: "ada" })),
  size: [buf.w, buf.h, BUST_ART], opaque: opaque(buf) > 150, corner: buf.data[3] === 0, painted,
}));
"""


@needs_node
def test_the_reception_avatar_draws_the_owl_where_the_avatar_block_is_used_and_a_human_keeps_its_bust(tmp_path):
    o = run_node(tmp_path, OWL_AVATAR)
    for key in ("feed", "drawer"):
        assert o[key] == ["CANVAS", "wb-blk-avatar-art wb-blk-bust", "20", "20"], "the owl is a canvas of the bust's frame, not an empty span"
    assert o["list"] == ["CANVAS", "wb-blk-avatar-art wb-blk-bust"]
    assert o["human"][:2] == ["CANVAS", "wb-blk-avatar-art wb-blk-bust"], "a human's look is unchanged"
    assert o["size"] == [20, 20, 20] and o["opaque"] is True, "20 x 20 art pixels, shown at the bust's 30 px by its stylesheet (1.5x, pixelated)"
    assert o["painted"] == [20, 20, 20, 20] or o["painted"] == ["20", "20", 20, 20]


TEAM_QUIET = r"""
import "@FAKE@";
import { createTeam } from "@JS@/blocks/team.js";
const team = createTeam({ agentHref: () => "#", onSend() {}, onErase() {}, onDraft() {} });
const look = () => ({ text: team.el.textContent, empty: team.el.querySelectorAll(".wb-blk-feed-empty").length });
team.set({ items: [], canSend: false, unavailable: "The team channel is not available." });
const off = look();
team.set({ items: [], canSend: false });
console.log(JSON.stringify({ off, withheld: look() }));
"""


@needs_node
def test_a_team_channel_that_is_not_available_invites_nobody_to_write(tmp_path):
    off = run_node(tmp_path, TEAM_QUIET)["off"]
    assert off["empty"] == 0 and off["text"].count("The team channel is not available.") == 1 and "Write to the team" not in off["text"]


@needs_node
def test_a_team_that_may_not_send_is_not_told_to_write(tmp_path):
    out = run_node(tmp_path, TEAM_QUIET)["withheld"]
    assert "No message yet." in out["text"] and "Write to the team" not in out["text"]


@needs_node
def test_a_sentence_both_columns_would_say_is_said_once(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import { createFeed } from "@JS@/blocks/feed.js";
const f = createFeed({ onTab() {}, onJumpNew() {}, onHandle() {}, onDay() {}, onSearch() {}, onOpenLine() {}, onBackToToday() {}, onRetry() {}, onCopy() {}, onErase() {}, onSend() {}, agentHref: () => "#" });
const newer = "This needs a newer openhora service.";
const set = (tab, unavailable) => f.set({ view: "open", tab, newCount: 0, feed: { state: "error", days: [], day: "", lines: [], error: newer }, team: { items: [], canSend: false, unavailable } });
const times = () => f.el.textContent.split(newer).length - 1;
const cols = () => f.el.querySelector(".wb-blk-feed-cols");
const out = {};
for (const tab of ["team", "feed"]) { set(tab, newer); out[tab] = [times(), cols().children.length, cols().attrs.class]; }
set("team", null); out.back = [cols().children.length, cols().attrs.class];
console.log(JSON.stringify(out));
""")
    assert out["team"] == out["feed"] == [1, 1, "wb-blk-feed-cols is-one"], out
    assert out["back"] == [3, "wb-blk-feed-cols"]
