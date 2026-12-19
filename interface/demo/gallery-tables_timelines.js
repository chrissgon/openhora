// The gallery's UB-10 section: tables and timelines, every state the two boards draw (10 and 10b), built once as a function and drawn for the dark column
// and again for the light one. The data is fictional; a panel around a table is a stand-in, since the control room and the channel panel are other blocks.

import { h } from "../js/dom.js";
import { icon } from "../js/frame/icons.js";
import { agentCell, avatar, nameLink, badge, figure, atLeast, unknownFigure, noFigure, notAvailable, dash, price, commandCell, commandBox } from "../js/blocks/cells.js";
import { cutValue, openTip } from "../js/blocks/tip.js";
import { section, toolbar, selectField, searchField, legend, tableBox, emptyBlock, readFailed, proofNotice, skillName, modelName, keyValues, createTableView } from "../js/blocks/table.js";
import { createPager } from "../js/blocks/pager.js";
import { createDateRange } from "../js/blocks/date-range.js";
import { stepsTimeline, stepsHead, noSteps, stepMarker, entryMarker, agentTimeline, dayHeading, headLine, taskLink, subLine, showMore, KIND_WORDS, STEP_LOOKS } from "../js/blocks/timeline.js";
import { LOOKS } from "./gallery-data.js";

const TODAY = "2026-11-29";
const nothing = () => {};
let ids = 0;
const nextId = (stem) => { ids += 1; return `${stem}-${ids}`; };

/** One state: a figure with its caption and the block inside an element of class wb-blk. */
function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

const label = (text) => h("p", { class: "wb-blk-t-micro wb-blk-t-muted wb-gal-sublabel", text });

/** The stand-in of a panel around a table: its width, a muted line naming what it stands for, then the content. */
function panel(width, standsFor, ...content) {
  return h("div", { class: `wb-gal-panel ${width}` }, h("div", { class: "wb-gal-panel-head" }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: standsFor })), h("div", { class: "wb-gal-panel-body" }, ...content));
}

// --- the data ---------------------------------------------------------------------------------------------------------------------

const AGENTS = {
  ada: { name: "Ada", state: "working", href: "#/agent/ada", look: LOOKS.ada },
  bruno: { name: "Bruno", state: "waiting", href: "#/agent/bruno", look: LOOKS.bruno },
  clara: { name: "Clara", state: "idle", href: "#/agent/clara", look: LOOKS.clara },
  reception: { name: "Reception", state: "idle", href: "#/agent/reception" },
};

const PRICE = "3 / 15 / 0.30 / 3.75 per M · price list · read 2026-11-20";
const NO_TOKENS = "an attempt did not report its tokens";
const SEL_TOKENS = "at least one run in the selection did not report its tokens";
const STALE = "stale: the price was read 2026-07-02, over 90 days ago";

const RUN_COLUMNS = [
  { head: "Start", time: true }, { head: "Kind" }, { head: "Agent" }, { head: "Skill" }, { head: "Model" }, { head: "Adapter" }, { head: "Credential" },
  { head: "Provider" }, { head: "Billing" }, { head: "Status" }, { head: "Attempts", num: true }, { head: "Duration", num: true }, { head: "Input", num: true },
  { head: "Output", num: true }, { head: "Cache read", num: true }, { head: "Cache write", num: true }, { head: "Price used" }, { head: "Cost recorded", num: true },
  { head: "Cost recomputed", num: true },
];

const code = (text) => cutValue(text, { size: "m", code: true });
const skill = (name, version) => cutValue([`${name} `, { text: version, muted: true }], { size: "m" });
const status = (word) => badge(word, word === "failed" ? "error" : "muted", { state: true });

function run(start, kind, agent, skillCell, model, adapter, key, provider, billing, word, figures, priceCell, recorded, recomputed) {
  return [start, kind, agentCell(AGENTS[agent]), skillCell, code(model), code(adapter), code(key), provider, billing, status(word), ...figures, priceCell, recorded, recomputed];
}

function runRows(count = 6) {
  const unknown = () => unknownFigure("the run reported no token counts");
  const rows = [
    run("10:42", "task", "ada", skill("build-page", "1.2.0"), "example-model-a", "adapter-a", "main-key", "provider-one", "metered", "done", ["1", "4 min", "12,480", "3,206", "80,210", "5,120"], price(PRICE), "$0.31", "$0.31"),
    run("10:31", "router", "reception", skill("route-request", "0.9.0"), "example-model-b", "adapter-b", "team-plan", "provider-two", "subscription", "done", ["1", "9 s", "1,840", "212", "0", "0"], price(PRICE), "$0.00", "$0.02"),
    run("10:12", "answer", "clara", skill("explain-plan", "0.4.0"), "example-model-b", "adapter-b", "team-plan", "provider-two", "subscription", "done", ["1", "12 s", "2,040", "410", "0", "0"], price(PRICE), "$0.00", "$0.03"),
    run("09:58", "contained", "bruno", skill("check-links", "1.0.1"), "example-model-a", "adapter-a", "main-key", "provider-one", "metered", "failed",
      ["3", "2 min", atLeast("8,900", NO_TOKENS), atLeast("2,150", NO_TOKENS), atLeast("41,300", NO_TOKENS), "0"], price(PRICE), "$0.12", "$0.12"),
    run("09:40", "lane_turn · summary", "ada", cutValue([{ text: "-", muted: true }], { size: "m" }), "example-model-d", "adapter-b", "main-key", "provider-two", "metered", "done",
      ["1", "3 s", unknown(), unknown(), unknown(), unknown()], price("no price known"), unknownFigure("no usage was recorded"), unknownFigure("no price is known for this model")),
    run("09:12", "task", "ada", skill("write-copy", "2.0.0"), "example-model-a", "adapter-a", "main-key", "provider-one", "metered", "done", ["1", "6 min", "21,030", "5,877", "120,400", "8,200"],
      price("3 / 15 / 0.30 / 3.75 per M · price list · read 2026-07-02", { stale: STALE }), "$0.58", "$0.58"),
  ];
  return rows.slice(0, count).map((cells) => ({ cells }));
}

function runFoot() {
  return {
    label: "Total for 183 runs", span: 10,
    cells: ["214", "7 h 12 min", atLeast("1,204,310", SEL_TOKENS), atLeast("312,840", SEL_TOKENS), atLeast("5,880,120", SEL_TOKENS), atLeast("402,300", SEL_TOKENS), null, "$41.27",
      atLeast("$41.80", "at least one run in the selection has no known price")],
  };
}

function runFilters(range, { phone = false, open = null } = {}) {
  const dates = createDateRange({ id: nextId("ub10-dates"), today: TODAY, onApply: nothing, phone, outsideClose: false });
  dates.set(range);
  if (open) { dates.open({ draft: open, focus: false }); dates.el.querySelector(".wb-blk-cal").classList.add("wb-gal-static"); }
  return toolbar(
    selectField({ id: nextId("ub10-agent"), label: "Agent", options: ["All agents", "Ada", "Bruno", "Clara", "Reception"] }),
    selectField({ id: nextId("ub10-model"), label: "Model", options: ["All models", "example-model-a", "example-model-b"] }),
    selectField({ id: nextId("ub10-billing"), label: "Billing", options: ["All billing", "metered", "subscription", "free"] }),
    selectField({ id: nextId("ub10-status"), label: "Status", options: ["All statuses", "done", "failed"] }),
    dates.el);
}

function pager(page, perPage, total, { busy = false } = {}) {
  const p = createPager({ label: "Pages of runs", onPage: nothing, onPerPage: nothing });
  p.set({ page, perPage, total, busy });
  return p.el;
}

const LAST_30 = { from: "2026-10-31", to: TODAY };
const LAST_3 = { from: "2026-11-27", to: TODAY };

function runsTable({ rows = 6, phone = false, page = 1, open = null } = {}) {
  return section("Runs", { count: 183 }, runFilters(LAST_30, { phone, open }),
    tableBox({ label: "Runs", caption: "Runs of the last 30 days, newest first", columns: RUN_COLUMNS, rows: runRows(rows), foot: runFoot() }),
    pager(page, 50, 183));
}

const STARTERS = [
  { who: ["the terminal ", "starter"], holds: true },
  { who: ["the page ", "starter"], holds: false, starter: "page", copy: "Copy the command for the page" },
  { who: ["the MCP mode ", "starter"], holds: false, starter: "mcp", copy: "Copy the command for the MCP mode" },
  { who: ["owner ", "profile"], holds: true },
  { who: ["weekly-digest ", "routine"], holds: false, starter: "weekly-digest", copy: "Copy the command for weekly-digest" },
];

function holdersTable({ hover = -1, focusCopy = -1, focusBox = false } = {}) {
  const rows = STARTERS.map((s, i) => {
    const command = s.holds ? dash() : commandCell(`openhora grant agent-chains --starter ${s.starter} --project northwind-site`, { copyLabel: s.copy, onCopy: nothing });
    if (i === focusCopy) command.querySelector("button").classList.add("is-focus");
    return {
      hover: i === hover,
      cells: [cutValue([s.who[0], { text: s.who[1], muted: true }], { size: "m" }), s.holds ? badge("holds", "theme") : badge("does not hold", "muted", { outline: true }), command],
    };
  });
  const box = tableBox({ label: "Holders of agent-chains", caption: "Holders of the group agent-chains", columns: [{ head: "Starter" }, { head: "Holds agent-chains" }, { head: "Command" }], rows });
  if (focusBox) box.classList.add("is-focus");
  return box;
}

function holdersSection() {
  return section("Holders of agent-chains", {}, holdersTable());
}

const TODAY_ENTRIES = [
  { agent: AGENTS.ada, state: "working", kind: "writing", room: "Engineering", time: "10:42", task: { text: "#12 · Build the pricing page", href: "#/request/12" }, step: "writing site/pricing.html" },
  { agent: AGENTS.ada, state: "queued", kind: "waiting-reply", room: "Engineering", time: "10:31", task: { text: "#12 · Build the pricing page", href: "#/request/12" }, step: "waiting for a reply", with: AGENTS.clara },
  { agent: AGENTS.ada, state: "failed", kind: "checking", room: "Engineering", time: "10:05", task: { text: "#12 · Build the pricing page", href: "#/request/12" }, step: "running a check" },
  { agent: AGENTS.ada, state: "idle", room: "Reception", time: "09:50" },
];
const YESTERDAY_ENTRIES = [
  { agent: AGENTS.ada, state: "working", kind: "reading", room: "Engineering", time: "17:02", task: { text: "#9 · Move the guides to the new layout", href: "#/request/9" }, step: "reading docs/plan.md" },
];
const DAYS = [{ heading: "Today", entries: TODAY_ENTRIES }, { heading: "Yesterday", entries: YESTERDAY_ENTRIES }];

const LONG_STEP = "running a check on site/pricing.html, site/plans.html and site/questions.html before it publishes";
const LONG_MODEL = "example-model-a-with-a-long-name";

/** A cut value with its bubble drawn open, alone on a stage with room for it. */
function tipAlone(text, place, { code: isCode = false, size = "s" } = {}) {
  const host = cutValue(text, { size, code: isCode, place });
  openTip(host, place);
  return h("div", { class: `wb-gal-tipstage ${place === "above" ? "is-up" : "is-down"}` }, host);
}

function calendar(draft, month, { preview = null } = {}) {
  const dates = createDateRange({ id: nextId("ub10-cal"), today: TODAY, onApply: nothing, outsideClose: false });
  dates.open({ draft, month, preview, focus: false });
  const cal = dates.el.querySelector(".wb-blk-cal");
  cal.classList.add("wb-gal-static");
  return cal;
}

function datesField(state, { focus = false } = {}) {
  const dates = createDateRange({ id: nextId("ub10-field"), today: TODAY, onApply: nothing, outsideClose: false });
  dates.set(state);
  if (focus) dates.field.classList.add("is-focus");
  return h("div", { class: "wb-gal-w320" }, dates.el);
}

const NOV = { y: 2026, m: 11 };
const DEC = { y: 2026, m: 12 };

// --- board 10 -----------------------------------------------------------------------------------------------------------------------

function boardA(col) {
  col.append(cell("ub-10/costs", "The per-run table in the Costs tab of the control room (the 700 px drawer): the toolbar with its four filters and the date-range field, the table in its own box that scrolls sideways inside itself, and the foot with pagination and totals. The drawing shows 6 of the 50 rows, each kind of cell and mark once",
    panel("wb-gal-w700", "control room, Costs tab", runsTable())));

  const kind = (name, content) => h("div", { class: "wb-gal-ckind" }, h("span", { class: "wb-blk-t-micro wb-blk-t-muted", text: name }), content);
  col.append(cell("ub-10/cell-kinds", "Each kind of cell alone, in a strip as wide as the panel: text (cut), link, badge, figure, time, code, mark, command with Copy",
    h("div", { class: "wb-gal-kinds wb-gal-w380" },
      kind("Text, cut", cutValue("example-model-a with a long name that does not fit", { size: "m" })),
      kind("Link, agent", agentCell(AGENTS.bruno)),
      kind("Badge", status("failed")),
      kind("Figure, right", h("span", { class: "wb-blk-td-num" }, figure("12,480"))),
      kind("Time", h("span", { class: "wb-blk-td-time", text: "10:42" })),
      kind("Code", code("main-key")),
      kind("Figure, at least", atLeast("8,900", NO_TOKENS)),
      kind("Figure, unknown", unknownFigure("the run reported no token counts")),
      kind("Price, stale", price("3 / 15 per M · read 2026-07-02", { size: "s", stale: STALE })),
      kind("Command", commandCell("openhora run-next --project northwind-site", { onCopy: nothing, size: "s" })))));

  const loading = createTableView({ label: "Runs", caption: "Runs, loading", columns: RUN_COLUMNS, loadingText: "Loading the runs...", onRetry: nothing });
  loading.set({ state: "loading" });
  col.append(cell("ub-10/loading", "Loading: the header kept, the spinner and one line", h("div", { class: "wb-gal-w700" }, label("Loading"), loading.el)));

  col.append(cell("ub-10/empty", "Empty: no run in the range",
    h("div", { class: "wb-gal-w700 wb-gal-stack" }, runFilters(LAST_3), emptyBlock("No run from 27 Nov 2026 to 29 Nov 2026."))));
  col.append(cell("ub-10/refused-range", "Error: a date is refused",
    datesField({ from: "2026-08-01", to: TODAY, error: "Date refused: the oldest run kept is 1 Sep 2026." })));
  col.append(cell("ub-10/read-failed", "Error: the read failed, with Try again", h("div", { class: "wb-gal-w380" }, label("Error: the read failed"), readFailed(nothing))));
  col.append(cell("ub-10/no-first-load", "Error: the read failed before a first load. There is no figure to show: each figure reads \"-\" with \"not available\" beside it, never a zero and never the empty state",
    h("div", { class: "wb-gal-w380" }, label("Live figures"), notAvailable(), label("Totals"), notAvailable())));
  col.append(cell("ub-10/live-missing", "Live figure missing or older than 5 seconds: the agent's row stays and its two figures show no number (\"-\"); an older figure is never shown as if it were current",
    h("div", { class: "wb-gal-w380 wb-gal-stack" }, label("Live figures"),
      tableBox({ label: "Live figures", caption: "Live figures, one figure missing", columns: [{ head: "Agent" }, { head: "Spend", num: true, srOnly: true }, { head: "Tokens", num: true, srOnly: true }],
        rows: [{ cells: [agentCell(AGENTS.ada), noFigure("no live figure in the last 5 seconds"), noFigure("no live figure in the last 5 seconds")] }] }),
      h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "2 running runs not counted live" }))));

  const priceTable = (focus) => {
    const long = cutValue("3 / 15 / 0.30 / 3.75 per M · price list of provider-one · read 2026-11-20 · long note kept whole", { size: "l" });
    openTip(long, "above");
    if (focus) long.querySelector(".wb-blk-tipcell").classList.add("is-focus");
    long.querySelector(".wb-blk-tipcell").setAttribute("tabindex", "0");
    const box = tableBox({ label: "Price used", caption: "Price used, cut", columns: [{ head: "Start", time: true }, { head: "Agent" }, { head: "Price used" }],
      rows: [{ cells: ["10:42", agentCell(AGENTS.ada), long], hover: !focus }, { cells: ["10:31", agentCell(AGENTS.clara), cutValue("3 / 15 per M", { size: "l" })] }] });
    box.classList.add("wb-gal-open");
    return h("div", { class: "wb-gal-w380" }, box);
  };
  col.append(cell("ub-10/tip-hover", "Hover: the pointer is over a cut value; after a short delay its whole value shows in the tooltip, above the cell, with an arrow", priceTable(false)));
  col.append(cell("ub-10/tip-focus", "Keyboard focus on the same cell (it has tabindex 0): the same tooltip and the ordinary focus ring", priceTable(true)));
  col.append(cell("ub-10/hover-focus", "Hover and focus-visible: a default row, a hovered row, the ring on the scroll box and on one Copy button",
    h("div", { class: "wb-gal-w700 wb-gal-stack" }, label("Default row, hover row (the reading aid, no row is a control), focus-visible on Copy and on the box"),
      holdersTable({ hover: 1, focusCopy: 2, focusBox: true }))));

  const w = (node) => h("div", { class: "wb-gal-w700" }, node);
  col.append(cell("ub-10/pager-first", "Pagination: first page, 50 rows (Previous page disabled)", w(pager(1, 50, 183))));
  col.append(cell("ub-10/pager-middle", "Pagination: middle page, 25 rows, with gaps (at most 5 slots)", w(pager(8, 25, 483))));
  col.append(cell("ub-10/pager-last", "Pagination: last page, 100 rows (Next page disabled)", w(pager(5, 100, 483))));
  const selectFocus = pager(2, 50, 183);
  selectFocus.querySelector("select").classList.add("is-focus");
  col.append(cell("ub-10/per-page-focus", "Per page: default (50), focus-visible", w(selectFocus)));
  const opened = pager(1, 50, 183);
  const opt = (n, on) => h("span", { class: "wb-blk-opt", role: "option", "aria-selected": String(on) }, on ? icon("check", 12) : h("span", { class: "wb-blk-opt-gap" }), n);
  opened.querySelector("select").setAttribute("aria-expanded", "true");
  opened.querySelector(".wb-blk-rpp").append(h("span", { class: "wb-gal-opts", role: "listbox", "aria-label": "Per page" }, opt("25", false), opt("50", true), opt("100", false)));
  col.append(cell("ub-10/per-page-open", "Per page: open (25, 50, 100; the choice returns to page 1)", h("div", { class: "wb-gal-w700 wb-gal-optroom" }, opened)));
  const pageFocus = pager(2, 50, 183);
  [...pageFocus.querySelectorAll("button")].find((b) => b.getAttribute("aria-label") === "Page 3").classList.add("is-focus");
  col.append(cell("ub-10/pager-focus", "Pagination: focus-visible on a page button", w(pageFocus)));
  col.append(cell("ub-10/pager-busy", "Pagination: busy (the spinner and one line, the controls disabled)", w(pager(3, 50, 183, { busy: true }))));

  col.append(cell("ub-10/tip-above-short", "Above, a short text", h("div", { class: "wb-gal-tipraised" }, tipAlone(LONG_MODEL, "above", { code: true }))));
  col.append(cell("ub-10/tip-above-long", "Above, a long text that wraps inside the bubble (never cut)", h("div", { class: "wb-gal-tipraised" }, tipAlone(LONG_STEP, "above", { size: "m" }))));
  col.append(cell("ub-10/tip-below-long", "Below, a long text that wraps", h("div", { class: "wb-gal-tipraised" }, tipAlone(LONG_STEP, "below", { size: "m" }))));
  col.append(cell("ub-10/tip-below-short", "Below, a short text", h("div", { class: "wb-gal-tipraised" }, tipAlone(LONG_MODEL, "below", { code: true }))));
  col.append(cell("ub-10/tip-ground", "Tooltip, alone, on the ground of the board: the same bubble, so it reads on the dark and the light surface",
    h("div", { class: "wb-gal-tipground wb-gal-inline" }, tipAlone(LONG_MODEL, "above", { code: true }), tipAlone(LONG_STEP, "above", { size: "m" }),
      tipAlone(LONG_MODEL, "below", { code: true }), tipAlone(LONG_STEP, "below", { size: "m" }))));

  col.append(cell("ub-10/dates-default", "Closed, default (the last 30 days)", datesField(LAST_30)));
  col.append(cell("ub-10/dates-range", "Closed, with a range", datesField(LAST_3)));
  col.append(cell("ub-10/dates-focus", "Focus-visible", datesField(LAST_3, { focus: true })));
  col.append(cell("ub-10/dates-disabled", "Disabled", datesField({ ...LAST_30, disabled: true })));
  col.append(cell("ub-10/dates-refused", "Error: a date is refused", datesField({ from: "2026-08-01", to: TODAY, error: "Date refused: the oldest run kept is 1 Sep 2026." })));

  const startPicked = createDateRange({ id: nextId("ub10-start"), today: TODAY, onApply: nothing, outsideClose: false });
  startPicked.open({ draft: { from: "2026-11-27", to: null }, focus: false });
  startPicked.el.querySelector(".wb-blk-cal").classList.add("wb-gal-static");
  col.append(cell("ub-10/cal-start", "Open, start day picked (the end day is asked for): the solid start, no band yet", h("div", { class: "wb-gal-w320" }, startPicked.el)));
  col.append(cell("ub-10/cal-one-row", "A range inside one row: one band, the solid start and end on it, rounded where it starts and stops", calendar({ from: "2026-11-24", to: "2026-11-28" }, NOV)));
  col.append(cell("ub-10/cal-rows", "A range across rows: each week row is its own band, rounded at the row's ends (Monday and Sunday)", calendar({ from: "2026-11-19", to: "2026-11-27" }, NOV)));
  col.append(cell("ub-10/cal-single", "A single day (start equals end): the solid day, no band", calendar({ from: "2026-11-27", to: "2026-11-27" }, NOV)));
  col.append(cell("ub-10/cal-november", "A range across two months, the month switched: November, the band runs to the month's last day", calendar({ from: "2026-11-24", to: "2026-12-03" }, NOV)));
  col.append(cell("ub-10/cal-december", "The same range, December: the band continues from the first day and stops at the solid end", calendar({ from: "2026-11-24", to: "2026-12-03" }, DEC)));
  col.append(cell("ub-10/cal-preset-hover", "A preset hovered (Last 7 days: one full week row)", calendar({ from: "2026-11-27", to: TODAY }, NOV, { preview: "last7" })));

  col.append(cell("ub-10/phone-costs", "Costs tab: the per-run table scrolls inside its box",
    panel("wb-gal-w390", "control room in the sheet at full, Costs tab", runsTable({ rows: 3, phone: true, page: 2, open: { from: "2026-11-19", to: "2026-11-27" } }))));
  const phoneHolders = holdersTable({ focusCopy: 1 });
  col.append(cell("ub-10/phone-holders", "Connections tab: the holders table, Copy compact (28 px) with a 44 px hit area, the ring on one button",
    panel("wb-gal-w390", "control room in the sheet at full, Connections tab", section("Holders of agent-chains", {}, phoneHolders))));
  col.append(cell("ub-10/phone-timeline", "The agent drawer's Timeline at the phone's width (the sheet at half): the same entry markup, 390 px",
    h("div", { class: "wb-gal-w390" }, agentTimeline({ state: "ready", days: DAYS }))));
}

// --- board 10b ----------------------------------------------------------------------------------------------------------------------

const SKILL_COLUMNS = [
  { head: "Skill or model" }, { head: "Version" }, { head: "Area" }, { head: "Band" }, { head: "Cause" }, { head: "Score", num: true }, { head: "Mean", num: true },
  { head: "Runs", num: true }, { head: "Evidence" }, { head: "Price" }, { head: "Expected cost", num: true },
];
const BAND_TONES = { reliable: "success", watch: "muted", "needs a test": "error" };
const band = (word) => badge(word, BAND_TONES[word]);
const blanks = (n) => Array.from({ length: n }, () => null);

function skillsSection() {
  const skillRow = (name, version, area, best, expanded) => ({ kind: "skill", cells: [skillName(name, { expanded, onToggle: nothing }), version, area, band(best), ...blanks(7)] });
  const model = (name, marks, best, cause, score, mean, runs, evidence, priceText, cost) => ({
    kind: "model",
    cells: [modelName(cutValue(name, { size: "l", code: true }), marks), null, null, band(best), cutValue(cause, { size: "m" }), score, mean, runs, evidence, cutValue(priceText, { size: "s" }), cost],
  });
  const unmeasured = () => noFigure("no run measured it yet");
  const rows = [
    skillRow("build-page", "1.2.0", "engineering", "reliable", true),
    model("example-model-a", ["recommended", "auto"], "reliable", "full test passed", "0.86", "0.91", "9", "lab", "3 / 15 per M", "$0.04"),
    model("example-model-b", [], "watch", "score under 0.70", "0.62", "0.78", "6", "local", "1 / 4 per M", "$0.01"),
    model("example-model-c", [], "needs a test", "no full test yet", unmeasured(), unmeasured(), "0", "community", "no price known", noFigure("no price is known for this model")),
    skillRow("check-links", "1.0.1", "marketing", "watch", false),
    skillRow("write-post", "0.3.0", "marketing", "needs a test", false),
  ];
  return section("Skills", { count: 3 },
    toolbar(
      selectField({ id: nextId("ub10-area"), label: "Area", options: ["All areas", "engineering", "design", "marketing"] }),
      selectField({ id: nextId("ub10-band"), label: "Band", options: ["All bands", "reliable", "watch", "needs a test"] }),
      searchField({ id: nextId("ub10-search"), label: "Search by name", placeholder: "Search skills" })),
    legend("The three bands", [band("reliable"), band("watch"), band("needs a test")], "best band of the skill's models"),
    tableBox({ label: "Skills", caption: "Skills in scope with their band on each model", columns: SKILL_COLUMNS, rows }),
    proofNotice({ measurement: "ok", image: "ok" }));
}

function sendersSection() {
  const may = (word, rest) => cutValue([{ text: word, strong: true }, ` ${rest}`], { size: "s" });
  const rows = [
    { cells: [cutValue("owner", { size: "s" }), "2", h("span", { class: "wb-blk-td-stack" }, may("release", "lets a held task go"), may("approve-effect-send", "approves an effect that sends"))] },
    { cells: [cutValue("the channel's default", { size: "s" }), "1", h("span", { class: "wb-blk-td-stack" }, may("release", "lets a held task go"))] },
  ];
  return section("Senders", {}, tableBox({ label: "Senders", caption: "Who speaks through Telegram, by profile", columns: [{ head: "Profile" }, { head: "Senders", num: true }, { head: "May use" }], rows }));
}

function boardB(col) {
  col.append(cell("ub-10/skills", "The skills table in the Skills tab: a skill row (chevron, name, version, area, best band) that opens a row for each model (band, cause, score, mean, runs, evidence, price, expected cost); the filters, the legend of the three bands",
    panel("wb-gal-w700", "control room, Skills tab", skillsSection())));
  col.append(cell("ub-10/senders", "The senders table in the channel panel (380 px): one line for each profile with its number of senders and the groups it may use, never a sender's id",
    panel("wb-gal-w380", "channel panel, Telegram", sendersSection())));
  col.append(cell("ub-10/proof-checks", "The proof-checks notice under the skills table (REQ-25): one line with the measurement check's word and the image check's word, or its reason. Passing, then failing with the image check's reason",
    h("div", { class: "wb-gal-w700 wb-gal-stack" }, label("Passing"), proofNotice({ measurement: "ok", image: "ok" }),
      label("Failing: the image check gives its reason"), proofNotice({ measurement: "ok", image: "the eval image is not the one the evidence was measured in" }))));
  col.append(cell("ub-10/skills-empty", "Empty: no imported skill. The sentence and the command that brings one in, with Copy",
    h("div", { class: "wb-gal-w380" }, section("Imported", {}, emptyBlock("No imported skill yet."),
      commandBox("openhora skill-import ./my-skill --project northwind-site", { copyLabel: "Copy the command that brings in a skill", onCopy: nothing })))));
  col.append(cell("ub-10/interpreter-off", "Interpreter off: the status says so and why (EDGE-14), and the section says what turns it back on: a new dated entry; no command is offered",
    h("div", { class: "wb-gal-w380" }, section("Interpreter", {},
      keyValues([["Status", badge("off", "muted"), " ", h("span", { class: "wb-blk-t-muted", text: "the checkout differs from its newest dated entry" })]]),
      h("p", { class: "wb-blk-t-small wb-blk-t-muted", text: "The interpreter does not read this project until a new dated entry is appended." })))));
  col.append(cell("ub-10/skills-error", "Error: the read failed, with Try again; the tab shows no older data and never the empty state",
    h("div", { class: "wb-gal-w380" }, label("Error: the read failed"), readFailed(nothing, { icon: "circle-x" }))));
  col.append(cell("ub-10/holders", "The agent-chains holders table in the Connections tab (SCREEN-20): every starter, whether it holds the group and the command that changes it, with Copy; a starter with no command shows a dash",
    panel("wb-gal-w700", "control room, Connections tab", holdersSection())));
  const pair = h("a", { class: "pui-btn pui-outline pui-surface", href: "#/pair", text: "Pair a phone" });
  col.append(cell("ub-10/phones-empty", "Empty: no phone is paired. The sentence and the button that starts pairing",
    h("div", { class: "wb-gal-w380" }, section("Phones", {}, emptyBlock("No phone is paired.", pair)))));
  col.append(cell("ub-10/connections-error", "Error: the read failed, with Try again; the tab shows no older data and never the empty state",
    h("div", { class: "wb-gal-w380" }, label("Error: the read failed"), readFailed(nothing, { icon: "circle-x" }))));

  const bruno = AGENTS.bruno, ada = AGENTS.ada;
  col.append(cell("ub-10/steps", "Steps look: the timeline of the follow bar's steps menu. The marker takes the step's state (done, running, waiting for you, not started); the step is the one control, so no link is nested in it",
    h("div", { class: "wb-gal-w380" }, stepsTimeline({ label: "Steps of request 12", steps: [
      { title: "Write the pricing copy", href: "#/request/12/step/1", state: "done", agent: bruno, room: "Marketing" },
      { title: "Build the pricing page", href: "#/request/12/step/2", state: "running", agent: ada, room: "Engineering" },
      { title: "Post the pricing launch on Telegram", href: "#/request/12/step/3", state: "waiting", agent: bruno, room: "Marketing" },
      { title: "Check the live page", href: "#/request/12/step/4", state: "not-started", agent: ada, room: "Engineering" },
      { title: "Send the launch mail", href: "#/request/12/step/5", state: "failed", agent: bruno, room: "Marketing" },
    ] }))));

  const focusMore = showMore({ onMore: nothing });
  focusMore.classList.add("is-focus");
  col.append(cell("ub-10/timeline-states", "Timeline states: loading, empty, \"Show more\" (default, focus-visible, busy), and the steps menu with no step",
    h("div", { class: "wb-gal-w380 wb-gal-stack" },
      label("Loading"), agentTimeline({ state: "loading" }),
      label("Empty"), agentTimeline({ state: "ready", days: [] }),
      label("Show more: default"), showMore({ onMore: nothing }),
      label("Show more: focus-visible"), focusMore,
      label("Show more: busy"), showMore({ busy: true, onMore: nothing }),
      label("Steps menu, no step"), noSteps("12"))));

  const mk = (marker, word) => h("div", { class: "wb-gal-inline wb-gal-mk" }, marker, h("span", { class: "wb-blk-t-small", text: word }));
  col.append(cell("ub-10/markers", "Marker alone, two looks: the steps look in the state's colour, and the drawer's neutral marker with the icon of its kind of step or of its state. Never a coloured square alone (rule 31)",
    h("div", { class: "wb-gal-w380 wb-gal-stack" },
      label("Steps look"), ...["done", "running", "waiting", "not-started", "failed"].map((s) => mk(stepMarker(s), STEP_LOOKS[s].word)),
      label("Entry look"), ...["writing", "reading", "checking", "waiting-reply"].map((k) => mk(entryMarker({ state: "working", kind: k }), KIND_WORDS[k])),
      ...["idle", "held", "off", "failed"].map((s) => mk(entryMarker({ state: s }), s)))));
  col.append(cell("ub-10/waits-on", "Body line with the agent a step waits on, alone: its avatar with its mark and its name as a link, last on the line with nothing after it",
    h("div", { class: "wb-gal-w380" }, subLine({ step: "waiting for a reply", with: AGENTS.clara }))));
  col.append(cell("ub-10/entries", "Entry look: the agent drawer's timeline. A neutral marker holds the icon of its kind of step; the state the entry records is the word on the head line, in its colour with no square before it, and the avatar's mark shows the same state. Day headings, then \"Show more\"",
    h("div", { class: "wb-gal-w380" }, agentTimeline({ state: "ready", days: DAYS, more: { onMore: nothing } }))));
  col.append(cell("ub-10/line", "Connecting line alone: it runs from below a marker to the next marker, drawn by the checkpoint itself, and the last marker has none",
    h("div", { class: "wb-gal-w320" }, h("ol", { class: "pui-timeline wb-blk-tl" },
      h("li", { class: "pui-checkpoint" }, entryMarker({ state: "working", kind: "writing" }), h("span", { class: "wb-blk-t-small", text: "first entry" })),
      h("li", { class: "pui-checkpoint" }, entryMarker({ state: "queued", kind: "waiting-reply" }), h("span", { class: "wb-blk-t-small", text: "second entry" })),
      h("li", { class: "pui-checkpoint" }, entryMarker({ state: "idle" }), h("span", { class: "wb-blk-t-small", text: "last entry, no line below" }))))));

  const clara = AGENTS.clara;
  const hoverLink = nameLink(clara.name, clara.href);
  hoverLink.classList.add("is-hover");
  const focusLink = nameLink(clara.name, clara.href);
  focusLink.classList.add("is-focus");
  const who = (link) => h("span", { class: "wb-blk-tl-who" }, avatar(clara.name, clara.state, { look: clara.look }), link);
  col.append(cell("ub-10/head-line", "Head line alone, and the day heading: avatar with its state mark and the name as a link, the state word in its colour, the room chip, the time at the right",
    h("div", { class: "wb-gal-w380 wb-gal-stack" },
      label("Day heading"), dayHeading("Today"),
      label("Head line"), headLine({ agent: bruno, state: "waiting", room: "Engineering", time: "10:31" }),
      label("Name link: hover"), who(hoverLink),
      label("Name link: focus-visible"), who(focusLink))));

  const longLine = subLine({ step: LONG_STEP });
  openTip(longLine.querySelector(".wb-blk-tip-host"), "below");
  const focusTask = taskLink({ text: "#12 · Build the pricing page", href: "#/request/12" });
  focusTask.classList.add("is-focus");
  col.append(cell("ub-10/body-lines", "Body lines alone: the request link, then the step and its target (cut with an ellipsis, whole in its tooltip)",
    h("div", { class: "wb-gal-w320 wb-gal-stack" },
      label("Request link, step"), h("div", { class: "wb-blk-tl-text" }, taskLink({ text: "#12 · Build the pricing page", href: "#/request/12" }), subLine({ step: "writing site/pricing.html" })),
      label("A long target is cut; its whole value shows in the tooltip"), h("div", { class: "wb-gal-tipdown" }, longLine),
      label("Request link: focus-visible"), focusTask)));
}

/** The gallery's entry for UB-10: board 10, then board 10b. */
export const TABLES_TIMELINES = {
  id: "ub-10",
  title: "UB-10 · Tables and timelines",
  draw(col) {
    boardA(col);
    boardB(col);
  },
};

