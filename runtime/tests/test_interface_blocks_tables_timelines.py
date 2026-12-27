"""Tests of the tables and timelines block (UB-10): the table box and its states, the kinds of cell, the compact pager, the one tooltip of a cut value,
the date-range field and its calendar, the two looks of the timeline, their rules and icons, and their section of the gallery. Offline: Node and the shared
fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_tables_timelines.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, needs_node, rule, run_node, strip_comments

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
NEW_ICONS = ["calendar", "circle", "circle-check", "circle-x", "power", "search"]
MODULES = ["cells.js", "tip.js", "table.js", "pager.js", "date-range-model.js", "date-range.js", "timeline.js"]


def ub10_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-10 tables and timelines --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules and the icons ---------------------------------------------------------------------------------------------------


def test_the_section_is_one_line_rules_of_tokens_in_the_namespace():
    section = strip_comments(ub10_section())
    lines = [ln.strip() for ln in section.splitlines() if ln.strip()]
    assert len(lines) > 80
    for line in lines:
        line = re.sub(r"^@media[^{]*\{\s*", "", line)
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}( \})?", line), f"not a one-line rule: {line}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-blk" in selector, selector
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|data:", line), f"a colour literal or a data url: {line}"


def test_the_key_rules_of_the_boards():
    assert rule(".wb-blk-tbox")["overflow-x"] == "auto"
    assert rule(".wb-blk-tbox")["border"] == "1px solid var(--pui-border)"
    assert rule(".wb-blk-td-num")["text-align"] == "end"
    assert rule(".wb-blk-td-num")["font-variant-numeric"] == "tabular-nums"
    assert rule(".wb-blk-cut-s")["max-width"] == "88px" and rule(".wb-blk-cut-m")["max-width"] == "140px" and rule(".wb-blk-cut-l")["max-width"] == "200px"
    assert rule(".wb-blk-pg")["height"] == "28px" and rule(".wb-blk-copy")["height"] == "28px"
    assert rule(".wb-blk-empty-block")["border"] == "1px dashed var(--pui-border)"
    assert rule(".wb-blk-tip")["left"] == "var(--wb-x, 0px)" and rule(".wb-blk-tip")["top"] == "var(--wb-y, 0px)"
    assert rule(".wb-blk-daterange")["height"] == "var(--wb-control-h)"
    assert rule(".wb-blk-dc.is-rl")["border-start-start-radius"] == "16px" and rule(".wb-blk-dc.is-rr")["border-end-end-radius"] == "16px"
    assert "44px" in ub10_section() and "@media (pointer: coarse)" in ub10_section(), "Copy keeps its 28 px and gets a 44 px hit area on a touch screen"


def test_the_six_new_icons_are_files_classes_and_names():
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    names = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    for name in NEW_ICONS:
        svg = (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8")
        assert svg.startswith(WRAPPER) and svg.endswith("</svg>\n") and len(svg.encode()) < 1000, name
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base, name
        assert f'"{name}"' in names, name


def test_every_module_is_checked_and_imports_only_what_a_block_may():
    for name in MODULES:
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), name
        for target in re.findall(r"""from\s+["']([^"']+)["']""", text):
            assert target in {"../dom.js", "../format.js", "../frame/icons.js"} or re.fullmatch(r"\./[a-z-]+\.js", target), f"{name} imports {target}"
        assert ".style." not in text.replace(".style.setProperty", ""), name


# --- the pager -----------------------------------------------------------------------------------------------------------------


PAGER = r"""
import "@FAKE@";
import { pageSlots, pageCount, rangeText, createPager } from "@JS@/blocks/pager.js";
const out = {};
out.slots = [pageSlots(1, 4), pageSlots(8, 20), pageSlots(5, 5), pageSlots(1, 20), pageSlots(20, 20), pageSlots(2, 20)];
out.counts = [pageCount(183, 50), pageCount(0, 50), pageCount(483, 100)];
out.ranges = [rangeText(1, 50, 183), rangeText(8, 25, 483), rangeText(5, 100, 483), rangeText(1, 50, 0), rangeText(1, 100, 1234)];
const calls = [];
const byName = (root, name) => root.querySelectorAll("button").find((b) => b.attrs["aria-label"] === name);   // the fake document splits a selector on spaces
const p = createPager({ label: "Pages of runs", onPage: (n) => calls.push(["page", n]), onPerPage: (n) => calls.push(["per", n]) });
const names = () => p.el.querySelectorAll("button").map((b) => [b.attrs["aria-label"], b.attrs["aria-current"] || "", "disabled" in b.attrs]);
p.set({ page: 1, perPage: 50, total: 183 });
out.first = { names: names(), count: p.el.querySelector(".wb-blk-pager-count").textContent, nav: p.el.tagName, label: p.el.attrs["aria-label"] };
byName(p.el, "Page 3").click();
byName(p.el, "Next page").click();
byName(p.el, "Page 1").click();
const select = p.el.querySelector("select");
select.value = "25";
select.listeners.change[0]({});
out.calls = calls;
p.set({ page: 3, perPage: 50, total: 183, busy: true });
out.busy = { names: names(), count: p.el.querySelector(".wb-blk-pager-count").textContent, select: "disabled" in select.attrs, aria: p.el.attrs["aria-busy"] };
p.set({ page: 8, perPage: 25, total: 483 });
out.gaps = p.el.querySelectorAll(".wb-blk-pager-gap").map((g) => [g.textContent, g.attrs["aria-hidden"]]);
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_pager_shows_at_most_five_slots_and_disables_while_busy(tmp_path):
    out = run_node(tmp_path, PAGER)
    assert out["slots"] == [[1, 2, 3, 4], [1, "gap", 8, "gap", 20], [1, 2, 3, 4, 5], [1, "gap", 20], [1, "gap", 20], [1, 2, "gap", 20]]
    assert out["counts"] == [4, 1, 5]
    assert out["ranges"] == ["1–50 of 183", "176–200 of 483", "401–483 of 483", "0 of 0", "1–100 of 1,234"]
    first = out["first"]
    assert first["nav"] == "NAV" and first["label"] == "Pages of runs" and first["count"] == "1–50 of 183"
    assert first["names"] == [["Previous page", "", True], ["Page 1", "page", False], ["Page 2", "", False], ["Page 3", "", False], ["Page 4", "", False], ["Next page", "", False]]
    assert out["calls"] == [["page", 3], ["page", 2], ["per", 25]], "the current page calls nothing; a per-page choice calls its handler"
    busy = out["busy"]
    assert busy["count"] == "Loading page 3..." and busy["select"] and busy["aria"] == "true"
    assert all(disabled for _, _, disabled in busy["names"]), "busy: every control is disabled"
    assert out["gaps"] == [["…", "true"], ["…", "true"]]


# --- the date range ------------------------------------------------------------------------------------------------------------


DATES_MODEL = r"""
import * as m from "@JS@/blocks/date-range-model.js";
const t = "2026-11-29";
const cls = (from, to, days) => days.map((d) => { const l = m.dayLook(d, { from, to }); return [d.slice(8), l.cls.join(" "), l.solid, l.suffix]; }).filter((x) => x[1] || x[2]);
const nov = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => m.isoOf(2026, 11, a + i));
console.log(JSON.stringify({
  presets: m.PRESETS.map((p) => [p.label, m.presetRange(p.key, t)]),
  field: [m.fieldText({ from: "2026-11-27", to: "2026-11-29" }), m.fieldText({ from: "2026-11-27", to: null }), m.fieldText({ from: null, to: null })],
  long: m.longDay("2026-11-03"), title: m.monthTitle(2026, 12), lead: [m.monthCells(2026, 11).lead, m.monthCells(2026, 12).lead, m.monthCells(2026, 11).days.length],
  picks: [m.pick({ from: null, to: null }, "2026-11-24"), m.pick({ from: "2026-11-24", to: null }, "2026-11-28"), m.pick({ from: "2026-11-24", to: null }, "2026-11-20"), m.pick({ from: "2026-11-24", to: "2026-11-28" }, "2026-11-02")],
  oneRow: cls("2026-11-24", "2026-11-28", nov(1, 30)),
  rows: cls("2026-11-19", "2026-11-27", nov(1, 30)),
  single: cls("2026-11-27", "2026-11-27", nov(1, 30)),
  start: cls("2026-11-27", null, nov(1, 30)),
  dec: cls("2026-11-24", "2026-12-03", Array.from({ length: 31 }, (_, i) => m.isoOf(2026, 12, i + 1))),
  moves: ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Enter"].map((k) => m.moveDay("2026-11-01", k)),
}));
"""


@needs_node
def test_the_date_model_draws_one_band_per_week_row(tmp_path):
    out = run_node(tmp_path, DATES_MODEL)
    assert out["presets"] == [["Today", {"from": "2026-11-29", "to": "2026-11-29"}], ["Last 7 days", {"from": "2026-11-23", "to": "2026-11-29"}],
                              ["Last 30 days", {"from": "2026-10-31", "to": "2026-11-29"}], ["This month", {"from": "2026-11-01", "to": "2026-11-29"}]]
    assert out["field"] == ["27 Nov 2026 – 29 Nov 2026", "27 Nov 2026 – ", ""]
    assert out["long"] == "3 November 2026" and out["title"] == "December 2026" and out["lead"] == [6, 1, 30]
    assert out["picks"] == [{"from": "2026-11-24", "to": None}, {"from": "2026-11-24", "to": "2026-11-28"}, {"from": "2026-11-20", "to": None}, {"from": "2026-11-02", "to": None}]
    # the boards' drawings: 24 to 28 November in one row; 19 to 27 across two rows; a single day; a start alone; the December side of 24 Nov to 3 Dec
    assert out["oneRow"] == [["24", "is-from", True, ", start"], ["25", "is-band", False, ""], ["26", "is-band", False, ""], ["27", "is-band", False, ""], ["28", "is-to", True, ", end"]]
    assert out["rows"] == [["19", "is-from", True, ", start"], ["20", "is-band", False, ""], ["21", "is-band", False, ""], ["22", "is-band is-rr", False, ""],
                           ["23", "is-band is-rl", False, ""], ["24", "is-band", False, ""], ["25", "is-band", False, ""], ["26", "is-band", False, ""], ["27", "is-to", True, ", end"]]
    assert out["single"] == [["27", "", True, ""]]
    assert out["start"] == [["27", "", True, ", start"]]
    assert out["dec"] == [["01", "is-band is-rl", False, ""], ["02", "is-band", False, ""], ["03", "is-to", True, ", end"]]
    assert out["moves"] == ["2026-10-31", "2026-11-02", "2026-10-25", "2026-11-08", None]


DATES = r"""
import "@FAKE@";
import { createDateRange } from "@JS@/blocks/date-range.js";
const applied = [];
const d = createDateRange({ id: "dates", today: "2026-11-29", onApply: (r) => applied.push(r) });
d.set({ from: "2026-10-31", to: "2026-11-29" });
const out = {};
const field = d.field;
out.closed = { text: field.textContent, expanded: field.attrs["aria-expanded"], popup: field.attrs["aria-haspopup"], label: d.el.querySelector("label").textContent };
field.click();
const cal = d.el.querySelector(".wb-blk-cal");
out.open = { expanded: field.attrs["aria-expanded"], hidden: cal.hidden, name: cal.attrs["aria-label"], role: cal.attrs.role,
  presets: cal.querySelectorAll(".wb-blk-toggle").map((b) => b.textContent), month: cal.querySelector("h4").textContent,
  nav: cal.querySelectorAll(".wb-blk-pg").map((b) => b.attrs["aria-label"]), foot: cal.querySelectorAll(".wb-blk-cal-foot button").map((b) => b.textContent),
  dows: cal.querySelectorAll(".wb-blk-cal-dow").map((x) => x.textContent).join(" "), focused: document.activeElement.attrs["aria-label"],
  today: cal.querySelector(".is-today").attrs["aria-current"] };
const day = (n) => cal.querySelectorAll(".wb-blk-day").find((b) => b.textContent === String(n));
day(19).click();
out.hint = cal.querySelector(".wb-blk-cal-hint")?.textContent;
out.halfField = field.textContent;
const grid = cal.querySelector(".wb-blk-cal-grid");
grid.listeners.keydown[0]({ key: "ArrowDown", preventDefault() {} });
out.afterDown = document.activeElement.attrs["aria-label"];
document.activeElement.click();
out.ranged = { field: field.textContent, hint: cal.querySelector(".wb-blk-cal-hint") ? "shown" : "none",
  start: day(19).attrs["aria-label"], end: day(26).attrs["aria-label"], selected: cal.querySelectorAll("[aria-selected=\"true\"]").length };
cal.querySelectorAll(".wb-blk-cal-foot button")[1].click();
out.applied = [...applied];
out.afterApply = { hidden: cal.hidden, focus: document.activeElement === field, text: field.textContent };
field.click();
let stopped = false;
cal.listeners.keydown[0]({ key: "Escape", stopPropagation() { stopped = true; } });
out.escape = { hidden: cal.hidden, focus: document.activeElement === field, stopped };
field.click();
cal.querySelectorAll(".wb-blk-cal-foot button")[0].click();
cal.querySelectorAll(".wb-blk-cal-foot button")[1].click();
out.cleared = applied[applied.length - 1];
d.set({ from: "2026-08-01", to: "2026-11-29", error: "Date refused: the oldest run kept is 1 Sep 2026." });
const msg = d.el.querySelector("small");
out.error = { invalid: field.attrs["aria-invalid"], described: field.attrs["aria-describedby"], id: msg.attrs.id, text: msg.textContent, hidden: msg.hidden };
d.set({ from: "2026-10-31", to: "2026-11-29", disabled: true });
out.disabled = ["disabled" in field.attrs, "aria-invalid" in field.attrs, msg.hidden];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_date_range_field_picks_a_start_then_an_end_and_returns_the_focus(tmp_path):
    out = run_node(tmp_path, DATES)
    assert out["closed"] == {"text": "31 Oct 2026 – 29 Nov 2026", "expanded": "false", "popup": "dialog", "label": "Dates"}
    opened = out["open"]
    assert opened["expanded"] == "true" and opened["hidden"] is False and opened["name"] == "Choose the dates" and opened["role"] == "dialog"
    assert opened["presets"] == ["Today", "Last 7 days", "Last 30 days", "This month"] and opened["month"] == "November 2026"
    assert opened["nav"] == ["Previous month", "Next month"] and opened["foot"] == ["Clear", "Apply"] and opened["dows"] == "Mo Tu We Th Fr Sa Su"
    assert opened["focused"] == "29 November 2026, end" and opened["today"] == "date"
    assert out["hint"] == "Pick the end day." and out["halfField"] == "19 Nov 2026 – "
    assert out["afterDown"] == "26 November 2026", "the arrow keys move a week down"
    assert out["ranged"] == {"field": "19 Nov 2026 – 26 Nov 2026", "hint": "none", "start": "19 November 2026, start", "end": "26 November 2026, end", "selected": 8}
    assert out["applied"] == [{"from": "2026-11-19", "to": "2026-11-26"}]
    assert out["afterApply"] == {"hidden": True, "focus": True, "text": "19 Nov 2026 – 26 Nov 2026"}
    assert out["escape"] == {"hidden": True, "focus": True, "stopped": True}
    assert out["cleared"] == {"from": None, "to": None}
    assert out["error"] == {"invalid": "true", "described": "dates-d", "id": "dates-d", "text": "Date refused: the oldest run kept is 1 Sep 2026.", "hidden": False}
    assert out["disabled"] == [True, False, True]


DATES_BUBBLE = r"""
import "@FAKE@";
import { createDateRange } from "@JS@/blocks/date-range.js";
const d = createDateRange({ id: "dates", today: "2026-11-29", onApply() {} });
const outside = document.createElement("main");
document.append(d.el, outside);
// a browser's click: its path is fixed before any listener runs, then it goes up from the target to the document
const send = (target) => {
  const path = [];
  for (let x = target; x; x = x.parent) path.push(x);
  const event = { target, composedPath: () => path, preventDefault() {}, stopPropagation() {} };
  for (const node of path) for (const fn of node.listeners.click || []) fn(event);
};
const cal = d.el.querySelector(".wb-blk-cal");
const day = (n) => cal.querySelectorAll(".wb-blk-day").find((b) => b.textContent === String(n));
const out = {};
send(d.field);
out.opened = d.isOpen();
const first = day(19);
send(first);
out.afterStart = { open: d.isOpen(), hidden: cal.hidden, hint: cal.querySelector(".wb-blk-cal-hint")?.textContent || null, redrawn: !d.el.contains(first) };
send(day(26));
out.afterEnd = { open: d.isOpen(), field: d.field.textContent };
send(outside);
out.outside = d.isOpen();
// destroy takes the field's listener off the document
const listening = [];
document.addEventListener = (type, fn, options) => {
  listening.push(fn);
  if (options && options.signal) options.signal.addEventListener("abort", () => listening.splice(listening.indexOf(fn), 1));
};
const live = createDateRange({ id: "live", today: "2026-11-29", onApply() {} });
const before = listening.length;
live.destroy();
out.listeners = [before, listening.length];
console.log(JSON.stringify(out));
"""


@needs_node
def test_picking_a_day_keeps_the_popover_open_when_a_click_outside_closes_it(tmp_path):
    out = run_node(tmp_path, DATES_BUBBLE)
    assert out["opened"] is True
    assert out["afterStart"] == {"open": True, "hidden": False, "hint": "Pick the end day.", "redrawn": True}, \
        "the picked day's button is redrawn away before the click reaches the document, and the click was still inside the popover"
    assert out["afterEnd"] == {"open": True, "field": "19 Nov 2026 – 26 Nov 2026"}
    assert out["outside"] is False, "a click outside the field and the popover closes it"
    assert out["listeners"] == [1, 0], "destroy removes the document's listener"


CAL_ROWS = r"""
import "@FAKE@";
import { createDateRange } from "@JS@/blocks/date-range.js";
const d = createDateRange({ id: "dates", today: "2026-11-29", onApply() {}, outsideClose: false });
d.open();
const grid = d.el.querySelector(".wb-blk-cal-grid");
console.log(JSON.stringify({ rows: grid.children.map((r) => [r.attrs.role, r.attrs.class, r.children.map((c) => c.attrs.role || null)]),
  hidden: grid.querySelectorAll(".wb-blk-cal-dow").filter((x) => "aria-hidden" in x.attrs).length }));
"""


@needs_node
def test_the_calendar_grid_holds_rows_of_cells_under_a_row_of_column_heads(tmp_path):
    out = run_node(tmp_path, CAL_ROWS)
    rows = out["rows"]
    assert all(role == "row" and cls == "wb-blk-cal-row" for role, cls, _ in rows), "every child of the grid is a row"
    assert rows[0][2] == ["columnheader"] * 7 and out["hidden"] == 0, "the weekdays are the columns' heads, read by a screen reader"
    assert [len(cells) for _, _, cells in rows[1:]] == [7, 7, 7, 7, 7, 1], "November 2026: six leading blanks, then 30 days, a row a week"
    assert all(set(cells) == {"gridcell"} for _, _, cells in rows[1:])
    assert rule(".wb-blk-cal-row") == {"display": "contents"}, "a row adds no box: the cells stay in the grid's seven columns"


# --- the tooltip ---------------------------------------------------------------------------------------------------------------


TIP = r"""
import "@FAKE@";
import { cutValue, TIP_DELAY, refreshCuts } from "@JS@/blocks/tip.js";
const host = cutValue([{ text: "build-page" }, " ", { text: "1.2.0", muted: true }], { size: "m" });
const [value, tip] = host.children;
const out = { delay: TIP_DELAY, text: tip.textContent, role: tip.attrs.role, described: value.attrs["aria-describedby"] === tip.attrs.id, hiddenAtFirst: tip.hidden,
  cls: value.attrs.class };
host.listeners.mouseenter[0]({});
out.beforeDelay = tip.hidden;
await new Promise((r) => setTimeout(r, TIP_DELAY + 50));
out.afterDelay = tip.hidden;
let stopped = false;
value.listeners.keydown[0]({ key: "Escape", stopPropagation() { stopped = true; } });
out.escape = [tip.hidden, stopped];
value.listeners.focus[0]({});
out.focus = tip.hidden;
value.listeners.blur[0]({});
out.blur = tip.hidden;
// a value that is not cut shows nothing and takes no focus
const whole = cutValue("3 / 15 per M", { size: "l" });
whole.children[0].scrollWidth = 80; whole.children[0].clientWidth = 200;
whole.children[0].listeners.focus[0]({});
const cut = cutValue("a long value", { size: "s" });
cut.children[0].scrollWidth = 300; cut.children[0].clientWidth = 88;
const root = document.createElement("div");
root.append(whole, cut);
refreshCuts(root);
out.uncut = [whole.children[1].hidden, "tabindex" in whole.children[0].attrs, cut.children[0].attrs.tabindex];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_tooltip_opens_after_the_delay_and_closes_on_escape_and_blur(tmp_path):
    out = run_node(tmp_path, TIP)
    assert out["delay"] == 400 and out["text"] == "build-page 1.2.0" and out["role"] == "tooltip" and out["described"] and out["hiddenAtFirst"]
    assert out["cls"] == "wb-blk-cut wb-blk-cut-m wb-blk-tipcell"
    assert out["beforeDelay"] is True and out["afterDelay"] is False
    assert out["escape"] == [True, True]
    assert out["focus"] is False and out["blur"] is True
    assert out["uncut"] == [True, False, "0"]


# --- the table and its cells ---------------------------------------------------------------------------------------------------


TABLE = r"""
import "@FAKE@";
import { tableBox, createTableView, skillName, proofNotice, emptyBlock, keyValues } from "@JS@/blocks/table.js";
import { atLeast, unknownFigure, notAvailable, commandCell, commandBox, badge, avatar } from "@JS@/blocks/cells.js";
const out = {};
const box = tableBox({ label: "Runs", caption: "Runs of the last 30 days, newest first", columns: [{ head: "Start", time: true }, { head: "Agent" }, { head: "Input", num: true }, { head: "Spend", num: true, srOnly: true }],
  rows: [{ cells: ["10:42", "Ada", "12,480", "-"], hover: true }], foot: { label: "Total for 183 runs", span: 2, cells: ["214", null] } });
out.box = { role: box.attrs.role, tab: box.attrs.tabindex, name: box.attrs["aria-label"], caption: box.querySelector("caption").textContent,
  captionCls: box.querySelector("caption").attrs.class, heads: box.querySelectorAll("th").map((t) => [t.textContent, t.attrs.class || ""]),
  tds: box.querySelectorAll("tbody td").map((t) => t.attrs.class || ""), hover: box.querySelector("tbody tr").attrs.class,
  foot: [box.querySelector("tfoot th").attrs.colspan, box.querySelectorAll("tfoot td").map((t) => t.attrs.class || "")] };
let retried = 0;
const view = createTableView({ label: "Runs", caption: "Runs, loading", columns: [{ head: "Start" }, { head: "Agent" }], loadingText: "Loading the runs...", onRetry: () => { retried += 1; } });
view.set({ state: "loading" });
out.loading = { busy: view.el.attrs["aria-busy"], heads: view.el.querySelectorAll("th").map((t) => t.textContent), text: view.el.textContent.endsWith("Loading the runs..."),
  rows: view.el.querySelectorAll("tbody tr").length, stop: "tabindex" in view.el.querySelector(".wb-blk-tbox").attrs };
view.set({ state: "error" });
out.error = { alert: view.el.querySelector("[role=\"alert\"]").textContent, empty: view.el.querySelectorAll(".wb-blk-empty-block").length, busy: "aria-busy" in view.el.attrs };
view.el.querySelector("button").click();
out.retried = retried;
view.set({ state: "empty", emptyText: "No run from 27 Nov 2026 to 29 Nov 2026." });
out.empty = [view.el.querySelector(".wb-blk-empty-block").attrs.role, view.el.textContent];
const toggled = [];
const closed = skillName("check-links", { expanded: false, onToggle: (n) => toggled.push(n) });
const open = skillName("build-page", { expanded: true, onToggle: (n) => toggled.push(n) });
closed.querySelector("button").click();
out.disclosure = [closed, open].map((s) => { const b = s.querySelector("button"); return [b.attrs["aria-expanded"], b.attrs["aria-label"], b.attrs.title]; });
out.toggled = toggled;
out.proof = [proofNotice({ measurement: "ok", image: "ok" }), proofNotice({ measurement: "ok", image: "the eval image is not the one the evidence was measured in" })]
  .map((n) => [n.attrs.class, n.querySelector(".wb-icon").attrs.class, n.textContent]);
out.marks = [atLeast("8,900", "an attempt did not report its tokens"), unknownFigure("the run reported no token counts")].map((n) => [n.textContent, n.attrs["aria-label"] || "", n.attrs.title]);
out.na = notAvailable().textContent;
const copied = [];
const cmd = commandCell("openhora grant agent-chains --starter page --project northwind-site", { copyLabel: "Copy the command for the page", onCopy: (c) => copied.push(c) });
cmd.querySelector("button").click();
out.cmd = [cmd.querySelector("button").attrs["aria-label"], cmd.querySelector("button").textContent, cmd.querySelector("button").attrs.class, copied];
out.cmdBox = commandBox("openhora skill-import ./my-skill --project northwind-site", { copyLabel: "Copy the command that brings in a skill", onCopy: () => {} }).querySelector("code").textContent;
out.badge = badge("failed", "error", { state: true }).attrs.class;
const av = avatar("Ada", "working", {});
out.avatar = [av.attrs["aria-label"], av.attrs.role, av.querySelector(".wb-blk-avatar-mark").attrs.class];
out.kv = keyValues([["Status", "off"]]).querySelectorAll("dt").map((x) => x.textContent);
out.emptyAction = emptyBlock("No phone is paired.").textContent;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_table_box_its_states_and_its_cells(tmp_path):
    out = run_node(tmp_path, TABLE)
    box = out["box"]
    assert box["role"] == "region" and box["tab"] == "0" and box["name"] == "Runs, scrolls sideways"
    assert box["caption"] == "Runs of the last 30 days, newest first" and box["captionCls"] == "wb-blk-sr-only"
    assert box["heads"][:4] == [["Start", ""], ["Agent", ""], ["Input", "wb-blk-td-num"], ["Spend", "wb-blk-td-num"]]
    assert box["tds"] == ["wb-blk-td-time", "", "wb-blk-td-num", "wb-blk-td-num"] and box["hover"] == "is-hover"
    assert box["foot"] == ["2", ["wb-blk-td-num", "wb-blk-td-num"]]
    assert out["loading"] == {"busy": "true", "heads": ["Start", "Agent"], "text": True, "rows": 0, "stop": False}
    assert out["error"] == {"alert": "This could not be read.", "empty": 0, "busy": False} and out["retried"] == 1
    assert out["empty"] == ["status", "No run from 27 Nov 2026 to 29 Nov 2026."]
    assert out["disclosure"] == [["false", "Show the models of check-links", "Show the models"], ["true", "Hide the models of build-page", "Hide the models"]]
    assert out["toggled"] == ["check-links"]
    assert out["proof"][0][2] == "Proof checks. Measurement: ok. Image: ok." and "pui-success" in out["proof"][0][0] and "wb-icon-circle-check" in out["proof"][0][1]
    assert out["proof"][1][2] == "Proof checks. Measurement: ok. Image: the eval image is not the one the evidence was measured in."
    assert "pui-error" in out["proof"][1][0] and "wb-icon-circle-x" in out["proof"][1][1]
    assert out["marks"] == [["≥ 8,900", "at least 8,900: an attempt did not report its tokens", "at least 8,900: an attempt did not report its tokens"],
                            ["Unknown", "", "the run reported no token counts"]]
    assert out["na"] == "- not available"
    assert out["cmd"][:2] == ["Copy the command for the page", "Copy"] and "wb-blk-hit" in out["cmd"][2] and "wb-blk-copy" in out["cmd"][2]
    assert out["cmd"][3] == ["openhora grant agent-chains --starter page --project northwind-site"]
    assert out["cmdBox"] == "openhora skill-import ./my-skill --project northwind-site"
    assert out["badge"] == "pui-badge pui-soft pui-error wb-blk-state-badge"
    assert out["avatar"] == ["Ada, working", "img", "wb-blk-avatar-mark is-working"]
    assert out["kv"] == ["Status"] and out["emptyAction"] == "No phone is paired."


# --- the timeline --------------------------------------------------------------------------------------------------------------


TIMELINE = r"""
import "@FAKE@";
import { stepsTimeline, stepMarker, entryMarker, agentTimeline, showMore, noSteps, headLine } from "@JS@/blocks/timeline.js";
const ada = { name: "Ada", state: "working", href: "#/agent/ada" };
const bruno = { name: "Bruno", state: "waiting", href: "#/agent/bruno" };
const out = {};
const steps = stepsTimeline({ label: "Steps of request 12", steps: [
  { title: "Write the pricing copy", href: "#/s/1", state: "done", agent: bruno, room: "Marketing" },
  { title: "Post the pricing launch on Telegram", href: "#/s/3", state: "waiting", agent: bruno, room: "Marketing" },
  { title: "Send the launch mail", href: "#/s/5", state: "failed", agent: bruno, room: "Marketing" },
] });
out.steps = { name: steps.attrs["aria-label"], tag: steps.tagName, links: steps.querySelectorAll("a").map((a) => [a.attrs["aria-label"], a.querySelector(".wb-blk-row-title").textContent]),
  nested: steps.querySelectorAll("a a").length };
out.stepMarkers = ["done", "running", "waiting", "not-started", "failed"].map((s) => { const m = stepMarker(s); return [m.attrs.class, m.querySelector(".wb-icon").attrs.class.split(" ")[1]]; });
out.entryMarkers = [{ state: "working", kind: "writing" }, { state: "working", kind: "reading" }, { state: "working", kind: "checking" }, { state: "queued", kind: "waiting-reply" },
  { state: "idle" }, { state: "held" }, { state: "off" }, { state: "failed", kind: "checking" }].map((e) => { const m = entryMarker(e); return [m.attrs.class, m.querySelector(".wb-icon").attrs.class.split(" ")[1]]; });
out.loading = agentTimeline({ state: "loading" }).textContent;
out.empty = agentTimeline({ state: "ready", days: [{ heading: "Today", entries: [] }] }).textContent;
let more = 0;
const list = agentTimeline({ state: "ready", days: [{ heading: "Today", entries: [{ agent: ada, state: "failed", kind: "checking", room: "Engineering", time: "10:05",
  task: { text: "#12 · Build the pricing page", href: "#/request/12" }, step: "running a check" }] }, { heading: "Yesterday", entries: [] }], more: { onMore: () => { more += 1; } } });
out.list = { days: list.querySelectorAll(".wb-blk-tl-day").map((d) => [d.textContent, d.attrs.role, d.attrs["aria-level"]]), state: list.querySelector(".wb-blk-tl-state").attrs.class,
  word: list.querySelector(".wb-blk-tl-word").textContent, task: list.querySelector(".wb-blk-tl-task").textContent, step: list.querySelector(".wb-blk-tl-step").textContent,
  avatar: list.querySelector(".wb-blk-avatar").attrs["aria-label"], more: list.querySelector(".wb-blk-tl-more").textContent };
list.querySelector(".wb-blk-tl-more").click();
out.more = more;
const busy = showMore({ busy: true, onMore: () => { more += 1; } });
busy.click();
out.busy = [busy.textContent, "disabled" in busy.attrs, more];
out.noSteps = noSteps("12").textContent;
const head = headLine({ agent: bruno, state: "waiting", room: "Engineering", time: "10:31" });
out.head = [head.querySelector(".wb-blk-name-link").textContent, head.querySelector(".wb-blk-tl-word").textContent, head.querySelector(".wb-blk-tl-room").textContent, head.querySelector(".wb-blk-age").textContent];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_two_looks_of_the_timeline(tmp_path):
    out = run_node(tmp_path, TIMELINE)
    assert out["steps"]["name"] == "Steps of request 12" and out["steps"]["tag"] == "OL" and out["steps"]["nested"] == 0
    assert out["steps"]["links"] == [["Write the pricing copy, Bruno, Marketing, done", "Bruno · Marketing"],
                                     ["Post the pricing launch on Telegram, Bruno, Marketing, waiting for you", "Bruno · Marketing · waits for you"],
                                     ["Send the launch mail, Bruno, Marketing, failed", "Bruno · Marketing · failed"]]
    assert out["stepMarkers"] == [["pui-checkpoint-icon pui-success pui-soft", "wb-icon-check"], ["pui-checkpoint-icon pui-theme pui-outline", "wb-icon-activity"],
                                  ["pui-checkpoint-icon pui-warn pui-soft", "wb-icon-circle-alert"], ["pui-checkpoint-icon pui-muted pui-outline", "wb-icon-clock"],
                                  ["pui-checkpoint-icon pui-error pui-soft", "wb-icon-circle-x"]]
    neutral = "pui-checkpoint-icon wb-blk-mk-neutral"
    assert out["entryMarkers"] == [[neutral, "wb-icon-pencil"], [neutral, "wb-icon-file-text"], [neutral, "wb-icon-circle-check"], [neutral, "wb-icon-clock"],
                                   [neutral, "wb-icon-circle"], [neutral, "wb-icon-circle-alert"], [neutral, "wb-icon-power"], ["pui-checkpoint-icon pui-error pui-soft", "wb-icon-circle-x"]]
    assert out["loading"] == "Loading the timeline..." and out["empty"] == "Nothing happened today or yesterday."
    lst = out["list"]
    assert lst["days"] == [["Today", "heading", "3"]], "a day with no entry has no heading"
    assert "is-failed" in lst["state"] and lst["word"] == "failed" and lst["avatar"] == "Ada, failed"
    assert lst["task"] == "#12 · Build the pricing page" and lst["step"] == "running a check" and lst["more"] == "Show more"
    assert out["more"] == 1 and out["busy"] == ["Loading...", True, 1]
    assert out["noSteps"] == "No steps yetRequest 12 has no steps yet."
    assert out["head"] == ["Bruno", "waiting for you", "Engineering", "10:31"]


# --- the gallery ---------------------------------------------------------------------------------------------------------------


UB10_STATES = [s for s in EXPECTED_STATES if s.startswith("ub-10/")]

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-10"]);
const cells = main.querySelectorAll(".wb-gal-dark .wb-gal-cell").filter((c) => c.attrs["data-state"].startsWith("ub-10/"));
const light = main.querySelectorAll(".wb-gal-light .wb-gal-cell").filter((c) => c.attrs["data-state"].startsWith("ub-10/"));
const section = main.querySelectorAll(".wb-gal-block").find((s) => s.attrs.id === "ub-10");
console.log(JSON.stringify({ dark: cells.map((c) => c.attrs["data-state"]), light: light.map((c) => c.attrs["data-state"]), title: section.querySelector("h2").textContent,
  captions: Object.fromEntries(cells.map((c) => [c.attrs["data-state"], c.querySelector("figcaption").textContent])),
  text: Object.fromEntries(cells.map((c) => [c.attrs["data-state"], c.querySelector(".wb-blk").textContent])) }));
"""


@needs_node
def test_the_gallery_draws_every_state_of_both_boards_in_both_modes(tmp_path):
    out = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert len(UB10_STATES) == 55
    assert out["dark"] == UB10_STATES and out["light"] == UB10_STATES and out["title"] == "UB-10 · Tables and timelines"
    captions, text = out["captions"], out["text"]
    assert captions["ub-10/tip-focus"] == "Keyboard focus on the same cell (it has tabindex 0): the same tooltip and the ordinary focus ring"
    assert captions["ub-10/cal-preset-hover"] == "A preset hovered (Last 7 days: one full week row)"
    assert "Total for 183 runs" in text["ub-10/costs"] and "1–50 of 183" in text["ub-10/costs"]
    assert "Loading the runs..." in text["ub-10/loading"] and "Loading page 3..." in text["ub-10/pager-busy"]
    assert "Date refused: the oldest run kept is 1 Sep 2026." in text["ub-10/dates-refused"]
    assert "Pick the end day." in text["ub-10/cal-start"] and "December 2026" in text["ub-10/cal-december"]
    assert "Proof checks. Measurement: ok. Image: ok." in text["ub-10/skills"]
    assert "No phone is paired.Pair a phone" in text["ub-10/phones-empty"]
    assert "Request 12 has no steps yet." in text["ub-10/timeline-states"]


def test_the_gallery_module_is_fictional_and_names_no_handle():
    text = (INTERFACE / "demo" / "gallery-tables_timelines.js").read_text(encoding="utf-8")
    assert "https://" not in text and "http://" not in text and "@" not in text
    for domain in set(re.findall(r"\b(?:[a-z0-9-]+\.)+(?:com|org|net|io|dev|app|ai|co|example|test)\b", text)):
        assert domain == "northwind.example", domain
