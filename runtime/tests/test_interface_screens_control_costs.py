"""Tests of SCREEN-19, the control room's Costs tab (interface/js/screens/control_costs.js), its demo module (interface/demo/screen-control_costs.js) and its
section of interface/css/screens.css: the boards s19-c and s19-p. On the computer the building's chrome with the control room in the 700 px drawer (the
toast beside it); on the phone the control room in the sheet at full. The control room is the place panel's shell with the tabs Skills, Costs and
Connections, and the Costs tab's six sections: Live figures, Runs (filters, Dates, the per-run table with its foot, the pager), Summary, Runs per day,
Totals and Caps. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_control_costs.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"
SECTION = "/* --- SCREEN-19 Control room, Costs tab --- */"

RUN_HEADS = ["Start", "Kind", "Agent", "Skill", "Model", "Adapter", "Credential", "Provider", "Billing", "Status", "Attempts", "Duration", "Input", "Output",
             "Cache read", "Cache write", "Price used", "Cost recorded", "Cost recomputed"]


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


# The screen built on the computer and the phone with the demo's data, each control pressed once, and what the handlers were called with.
SCREEN = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/control_costs.js";
import { COSTS } from "@DEMO@/screen-control_costs.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const calls = [];
const handlers = {
  onClose: () => calls.push(["close"]), onTab: (t) => calls.push(["tab", t]), onFilter: (n, v) => calls.push(["filter", n, v]),
  onPage: (p) => calls.push(["page", p]), onPerPage: (n) => calls.push(["perPage", n]), agentHref: (a) => `#/agent/${a.toLowerCase()}`,
};
const all = (root, sel) => Array.from(root.querySelectorAll(sel));
// the text a cell shows: a cut value's tooltip (hidden, the whole value again) is left out
const txt = (n) => n.isText ? n.data : n.getAttribute("role") === "tooltip" ? "" : n.children.map(txt).join("");
const byLabel = (root, sel, label) => all(root, sel).find((n) => n.getAttribute("aria-label") === label);

const desk = createScreen({ layout: "desk", backdrop, handlers });
desk.set(COSTS);
const room = desk.frame.overlay.children[0];
const sections = all(room, "section").filter((s) => s !== room).map((s) => s.getAttribute("aria-label"));
const runs = byLabel(room, "section", "Runs");
const runTable = byLabel(runs, "div", "Runs, scrolls sideways");
const rows = all(runTable, "tbody tr").map((tr) => tr.children.map(txt));
const foot = all(runTable, "tfoot tr")[0].children.map(txt);
const live = byLabel(room, "section", "Live figures");
const summary = byLabel(room, "section", "Summary");
const days = byLabel(room, "section", "Runs per day");
const caps = byLabel(room, "section", "Caps");
const totals = byLabel(room, "section", "Totals");
const tabs = all(room, "[role=tab]");
const pager = byLabel(room, "nav", "Pages of runs");
const agentLinks = all(runTable, "a").map((a) => [txt(a), a.getAttribute("href")]);
const read = {
  overlay: desk.frame.overlay.attrs.class, frame: desk.el.attrs.class.replace(" wb-scr-18-room", ""), room: desk.el.classList.contains("wb-scr-18-room"),
  panel: desk.panel.el === room,
  name: room.getAttribute("aria-label"), title: txt(room.querySelector("h2")), sections,
  tabs: tabs.map((t) => [txt(t), t.getAttribute("aria-selected")]), tabpanel: [room.querySelector("[role=tabpanel]").getAttribute("aria-labelledby"), tabs[1].attrs.id],
  tablist: room.querySelector("[role=tablist]").getAttribute("aria-label"),
  controls: tabs.map((t) => t.getAttribute("aria-controls")), panelId: room.querySelector("[role=tabpanel]").attrs.id,
  current: tabs.map((t) => t.getAttribute("aria-current")),
  runsCount: txt(runs.querySelector(".pui-badge")),
  filters: all(runs, "label").map(txt), selects: all(runs, "select").map((s) => all(s, "option").map(txt)),
  dates: txt(runs.querySelector("button[aria-haspopup]")),
  heads: all(runTable, "thead th").map(txt), rows, foot,
  marks: { atLeast: all(runTable, "tbody [role=img]").map((n) => n.getAttribute("aria-label")).filter((x) => x.startsWith("at least")).length,
    unknown: all(runTable, "tbody [title]").filter((n) => txt(n) === "Unknown").length, stale: all(runTable, "[title]").filter((n) => txt(n) === "stale").map((n) => n.getAttribute("title")) },
  agentLinks,
  pager: txt(pager), pages: all(pager, "button").map((b) => [b.getAttribute("aria-label"), "disabled" in b.attrs, b.getAttribute("aria-current")]),
  live: all(live, "tbody tr").map((tr) => tr.children.map(txt)), liveHeads: all(live, "thead th").map(txt), notLive: txt(live.children[live.children.length - 1]),
  summary: all(summary, "tbody tr").map((tr) => tr.children.map(txt)),
  days: all(days, "[aria-label]").filter((n) => n.parent && n.parent.attrs.class === "wb-scr-19-meters is-days").map((n) => [n.getAttribute("aria-label"), txt(n)]),
  dayShares: all(days, "[aria-label]").filter((n) => n.parent && n.parent.attrs.class === "wb-scr-19-meters is-days").map((n) => txt(n.children[n.children.length - 1])),
  caps: all(caps, "[aria-label]").filter((n) => n.parent && n.parent.attrs.class === "wb-scr-19-meters").map((n) => n.getAttribute("aria-label")),
  capsText: txt(caps), totals: all(totals, "dt").map((dt) => [txt(dt), txt(dt.parent.children[dt.parent.children.indexOf(dt) + 1])]),
};

// the controls
tabs[0].click(); tabs[1].click(); tabs[2].click();
room.querySelector("[role=tablist]").listeners.keydown.forEach((fn) => fn({ key: "Home", preventDefault() {} }));
const model = all(runs, "select")[1];
model.value = "example-model-b"; for (const fn of model.listeners.change || []) fn({});
Array.from(pager.querySelectorAll("button")).find((b) => b.getAttribute("aria-label") === "Page 2").click();
const perPage = byLabel(pager, "select", "Per page");
perPage.value = "100"; for (const fn of perPage.listeners.change || []) fn({});
room.querySelector("button[aria-label=Close]").click();
read.closed = { overlay: desk.frame.overlay.attrs.class, kids: desk.frame.overlay.children.length, room: desk.el.classList.contains("wb-scr-18-room") };
desk.set(COSTS);
read.reopened = { overlay: desk.frame.overlay.attrs.class, room: desk.el.classList.contains("wb-scr-18-room") };

const phone = createScreen({ layout: "phone", backdrop, handlers });
phone.set(COSTS);
const sheet = phone.frame.shell.sheet.el;
const phoneRoom = phone.panel.el;
console.log(JSON.stringify({
  read, calls,
  phone: { shell: phone.frame.shell.el.attrs.class, sheet: sheet.getAttribute("aria-label"), full: sheet.attrs.class, inSheet: sheet.contains(phoneRoom),
    grip: sheet.querySelector("button").getAttribute("aria-label"), name: phoneRoom.getAttribute("aria-label"), overlay: phone.frame.overlay.hidden,
    sections: all(phoneRoom, "section").filter((s) => s !== phoneRoom).map((s) => s.getAttribute("aria-label")),
    rows: all(phoneRoom, "tbody tr").length, phoneCal: all(phoneRoom, "[role=dialog]").map((d) => d.attrs.class) },
}));
"""


@needs_node
def test_the_computer_frame_draws_the_control_room_in_the_wide_drawer_on_its_costs_tab(tmp_path):
    r = node(tmp_path, SCREEN)["read"]
    assert r["overlay"] == "wb-scr-overlay is-wide" and r["panel"], "the control room is the 700 px drawer at the right"
    assert r["frame"] == "wb-scr-desk has-follow has-panel", "the building's chrome stays drawn around it"
    assert r["name"] == "Control room, Costs" and r["title"] == "Control room"
    assert r["tabs"] == [["Skills", "false"], ["Costs", "true"], ["Connections", "false"]]
    assert r["tabpanel"][0] == r["tabpanel"][1], "the Costs tab names the panel under it"
    assert r["tablist"] == "Control room", "the Control room's tabs, never the setup guide's"
    assert r["controls"] == [None, r["panelId"], None], "the open tab controls the tab panel"
    assert r["current"] == [None, None, None], "a tab is selected, never the current page"
    assert r["room"], "the frame carries the room's mark: the toasts stand left of the 700 px drawer"
    assert r["closed"] == {"overlay": "wb-scr-overlay", "kids": 0, "room": False} and r["reopened"] == {"overlay": "wb-scr-overlay is-wide", "room": True}
    assert r["sections"] == ["Live figures", "Runs", "Summary", "Runs per day", "Totals", "Caps"]


@needs_node
def test_the_runs_section_draws_the_filters_the_table_its_foot_and_the_pager(tmp_path):
    r = node(tmp_path, SCREEN)["read"]
    assert r["runsCount"] == "183"
    assert r["filters"] == ["Agent", "Model", "Billing", "Status", "Dates"]
    assert r["selects"][:4] == [["All agents", "Ada", "Bruno", "Clara", "Reception"], ["All models", "example-model-a", "example-model-b"],
                                ["All billing", "metered", "subscription", "free"], ["All statuses", "done", "failed"]]
    assert r["dates"] == "1 Nov 2026 – 30 Nov 2026"
    assert r["heads"] == RUN_HEADS
    assert [row[0] for row in r["rows"]] == ["10:42", "10:31", "10:12", "09:58", "09:40", "09:12"]
    assert r["rows"][0] == ["10:42", "task", "Ada", "build-page 1.2.0", "example-model-a", "adapter-a", "main-key", "provider-one", "metered", "done", "1", "4 min",
                            "12,480", "3,206", "80,210", "5,120", "3 / 15 / 0.30 / 3.75 per M · price list · read 2026-11-20", "$0.31", "$0.31"]
    assert r["rows"][3][9] == "failed" and r["rows"][3][12] == "≥ 8,900"
    assert r["rows"][4][3] == "-" and r["rows"][4][12:16] == ["Unknown"] * 4 and r["rows"][4][16:] == ["no price known", "Unknown", "Unknown"]
    assert r["marks"]["atLeast"] == 3 and r["marks"]["unknown"] == 6
    assert r["marks"]["stale"] == ["stale: the price was read 2026-07-02, over 90 days ago"]
    assert r["foot"] == ["Total for 183 runs", "214", "7 h 12 min", "≥ 1,204,310", "≥ 312,840", "≥ 5,880,120", "≥ 402,300", "", "$41.27", "≥ $41.80"]
    assert ["Bruno", "#/agent/bruno"] in r["agentLinks"] and ["Reception", "#/agent/reception"] in r["agentLinks"]
    assert "1–50 of 183" in r["pager"]
    assert [p[0] for p in r["pages"]] == ["Previous page", "Page 1", "Page 2", "Page 3", "Page 4", "Next page"]
    assert r["pages"][0][1] and r["pages"][1][2] == "page", "the first page is current and Previous is disabled"


@needs_node
def test_the_other_sections_draw_the_boards_figures(tmp_path):
    r = node(tmp_path, SCREEN)["read"]
    assert r["liveHeads"] == ["Agent", "Spend", "Tokens"] and r["live"] == [["Ada", "$0.03/min", "11k tok/min"]]
    assert r["notLive"] == "2 running runs not counted live"
    assert r["summary"] == [
        ["day", "30 Nov 2026", "14", "1,204,310", "$2.41", "$2.44", "0"], ["agent", "Ada", "96", "612,030", "$21.80", "$21.95", "0"],
        ["model", "example-model-a", "120", "902,500", "$30.10", "$30.40", "1"], ["adapter", "adapter-a", "150", "1,010,222", "$36.00", "$36.30", "1"]]
    assert [d[0].split(",")[0] for d in r["days"]] == ["27 Nov", "28 Nov", "29 Nov", "30 Nov"]
    # The board draws a day as its name, its count and its track, with no share under it: the screen gives no share. Open question of the meter row
    # (UB-08, agent-profile.js meterRow): it always draws the sub line with a key square for each part, so the screen cannot drop the empty key under
    # a day's track, nor the one under a cap whose sub text is empty (team-plan); the block should skip the key when a part's text is empty, and the sub
    # line when the share is empty too, and leave the share out of the row's name ("27 Nov, 31 of 31 runs, " ends with a comma today).
    assert r["dayShares"] == ["", "", "", ""], "no percentage under a day"
    assert all(f"{n} runs" in d[1] for d, n in zip(r["days"], [31, 22, 9, 14]))
    assert r["caps"] == ["main-key, $1.87 of $4.00 today, 47%", "team-plan, 5 of 12 runs today, 42%"]
    assert "$1.87 recorded" in r["capsText"] and "5 of 12 runs" in r["capsText"]
    # Open question of the agent profile block (UB-08): the board draws Totals as four small cards (an icon, the bold value, a muted word), the stats
    # section's cards; they are not exported alone (statsSection draws them under its own "Stats" and "Tasks" titles), so the screen draws names and values.
    assert r["totals"] == [["Runs", "183"], ["Duration", "7 h 12 min"], ["Recorded", "$41.27"], ["Recomputed", "$41.80"]]


@needs_node
def test_the_controls_call_the_screens_handlers(tmp_path):
    calls = node(tmp_path, SCREEN)["calls"]
    assert calls == [["tab", "skills"], ["tab", "connections"], ["tab", "skills"], ["filter", "model", "example-model-b"], ["page", 2], ["perPage", 100], ["close"]], \
        "the two other tabs (Costs is the tab shown) and Home, a filter, a page, the rows per page and Close"


@needs_node
def test_the_phone_frame_draws_the_control_room_in_the_sheet_at_full(tmp_path):
    p = node(tmp_path, SCREEN)["phone"]
    assert "is-sheet-full" in p["shell"] and "is-full" in p["full"] and p["inSheet"] and p["overlay"]
    assert p["sheet"] == "Control room, full" and p["grip"] == "Panel size, full"
    assert p["name"] == "Control room, Costs"
    assert p["sections"] == ["Live figures", "Runs", "Summary", "Runs per day", "Totals", "Caps"] and p["rows"] == 6 + 1 + 4
    assert all("is-phone" in c for c in p["phoneCal"]), "the calendar opens as wide as the panel on the phone"


@needs_node
def test_the_demo_draws_both_frames_of_the_board_with_their_captions(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-control_costs.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const got = frames({ backdrop });
const desk = got["s19-c"].el;
const toasts = Array.from(desk.querySelectorAll("[aria-label]")).find((n) => n.getAttribute("aria-label") === "Decisions waiting");
console.log(JSON.stringify({
  ids: Object.keys(got), captions: Object.values(got).map((f) => f.caption), classes: Object.values(got).map((f) => f.el.attrs.class),
  top: desk.textContent.includes("Northwind site") && desk.textContent.includes("Add the pricing page"),
  shifted: toasts ? toasts.attrs.class : null, phoneRoom: got["s19-p"].el.textContent.includes("Control room"), room: desk.classList.contains("wb-scr-18-room"),
}));
""")
    assert out["ids"] == ["s19-c", "s19-p"]
    assert out["captions"] == ["1440 px, default", "390 px, default"]
    assert out["classes"][0].startswith("wb-scr-desk") and out["classes"][1] == "wb-scr-phone"
    assert out["top"] and out["phoneRoom"]
    assert out["shifted"] and "is-beside-panel" in out["shifted"] and out["room"], \
        "the toast stands beside the open drawer: 16 px left of the 700 px drawer by the room's mark (test_interface_screens_control_skills.py checks the rule)"


FOCUS = r"""
import "@FAKE@";
import { FakeNode } from "@FAKE@";
import { createScreen } from "@JS@/screens/control_costs.js";
import { COSTS } from "@DEMO@/screen-control_costs.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const calls = [];
const phone = createScreen({ layout: "phone", backdrop, handlers: { onClose: () => calls.push("close"), frame: { phone: { onSheetClose: () => calls.push("sheet") } } } });
phone.set(COSTS);
const sheet = phone.frame.shell.sheet;
const opened = { position: sheet.position(), view: sheet.content() && sheet.content().view };
sheet.setPosition("collapsed");   // a drag down, the handle or the down arrow
const dragged = calls.splice(0);
phone.set(COSTS);
phone.panel.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
sheet.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
const escaped = calls.splice(0);

// the focus: a browser drops it from a node taken out of the page, so the fake document does the same
const leaves = (n) => { const a = document.activeElement; if (a && n && n.contains && n.parent && n.contains(a)) document.activeElement = null; };
const proto = FakeNode.prototype;
for (const name of ["append", "replaceChildren"]) {
  const was = proto[name];
  proto[name] = function (...items) { if (name === "replaceChildren") this.children.forEach(leaves); items.forEach(leaves); return was.apply(this, items); };
}
{ const was = proto.insertBefore; proto.insertBefore = function (node, ref) { leaves(node); return was.call(this, node, ref); }; }
{ const was = proto.remove; proto.remove = function () { leaves(this); return was.call(this); }; }
const desk = createScreen({ layout: "desk", backdrop });
desk.set(COSTS);
const room = desk.panel.el;
const kept = {};
const agent = Array.from(room.querySelectorAll("select"))[0];
agent.focus(); desk.set({ ...COSTS, runs: { ...COSTS.runs, chosen: { agent: "Ada" } } });
kept.filter = document.activeElement === Array.from(room.querySelectorAll("select"))[0];
const next = Array.from(room.querySelectorAll("button")).find((b) => b.getAttribute("aria-label") === "Next page");
next.focus(); desk.set({ ...COSTS, runs: { ...COSTS.runs, page: 2 } });
kept.pager = Boolean(document.activeElement) && document.activeElement.getAttribute("aria-label") === "Next page";   // the pager draws its buttons anew
const dates = Array.from(room.querySelectorAll("button[aria-haspopup]"))[0];
dates.focus(); desk.set(COSTS);
kept.dates = document.activeElement === dates;
console.log(JSON.stringify({ opened, dragged, escaped, kept }));
"""


@needs_node
def test_on_the_phone_the_sheet_brought_down_tells_the_caller_once(tmp_path):
    out = node(tmp_path, FOCUS)
    assert out["opened"] == {"position": "full", "view": "control-room"}, "the position is kept under the name the three tabs share"
    assert out["dragged"] == ["close", "sheet"], "a drag down tells the screen's onClose, then the caller's own sheet handler"
    assert out["escaped"] == ["close", "sheet"], "Escape reaches the panel and the sheet: the caller hears it once"


@needs_node
def test_a_redraw_keeps_the_focus_on_the_filter_the_pager_or_the_dates_field(tmp_path):
    kept = node(tmp_path, FOCUS)["kept"]
    assert kept == {"filter": True, "pager": True, "dates": True}, "the caller redraws after each onFilter, onPage or onPerPage: the control keeps the focus"


def test_the_screens_stylesheet_section_is_one_line_rules_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    assert SECTION in text
    body = text.split(SECTION + "\n", 1)[1].split("/* --- SCREEN-20", 1)[0]
    assert body.endswith("\n\n\n") or body.endswith(";\n}\n\n\n") or body.endswith("}\n\n\n")
    rules = [ln for ln in body.splitlines() if ln.strip()]
    assert rules, "the section holds the screen's rules"
    for line in rules:
        assert re.fullmatch(r"\.wb-scr-19-[^{}]+ \{ [^{}]+ \}", line), line
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-19-" in selector, selector


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-2) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "control_costs", 'import { COSTS } from "@DEMO@/screen-control_costs.js";', 'COSTS', 'null', "s.panel.el",
                 '{ onClose: () => calls.push("close") }')
    check_hosted(out, desk_place="wb-scr-overlay is-wide", phone_place="full")
