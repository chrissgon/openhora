// @ts-check
// SCREEN-19, the control room's Costs tab, as the boards s19-c and s19-p draw it. On the computer: the building's chrome (top bar, follow bar, the open left
// list, the agent rail, the decision toast beside the drawer, the world controls and the closed feed) with the control room in the 700 px drawer at the
// right. On the phone: the icon bar over the world and the control room in the bottom sheet at full.
// The control room is the place panel's shell (UB-18): the title "Control room" and Close, the tabs Skills, Costs and Connections under the head (the tab
// bar the three tabs share, control_skills-room.js), and the Costs tab's sections, each a section of UB-10: Live figures (a table of the agents' live rates and the runs not counted live),
// Runs (the four filters and the "Dates" field, the per-run table with its totals foot, the pager), Summary (a table by day, agent, model and adapter),
// Runs per day and Caps (meter rows, UB-08's), Totals (names and their values). The screen composes the blocks and gives them its data: it reads,
// sends and stores nothing, and every control calls a handler.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: the room stands in that frame's wide drawer
// or sheet, the frame's handlers stay the host's, and the screen takes away only the room it put there (control_skills-room.js, `roomFrame`).

import { h } from "../dom.js";
import { roomTabs, roomFrame, ROOM_TABS } from "./control_skills-room.js";
import { createPlacePanel } from "../blocks/place-panel.js";
import { keepFocus } from "../blocks/children.js";
import { section, toolbar, selectField, tableBox, keyValues } from "../blocks/table.js";
import { agentCell, badge, atLeast, unknownFigure, noFigure, price } from "../blocks/cells.js";
import { cutValue } from "../blocks/tip.js";
import { createPager } from "../blocks/pager.js";
import { createDateRange } from "../blocks/date-range.js";
import { meterRow } from "../blocks/agent-profile.js";
import { muted } from "../blocks/agent-parts.js";
import { meterOf, liveOf } from "../blocks/spend-model.js";

/** @typedef {import("./frame.js").Backdrop} Backdrop */
/** @typedef {import("./frame.js").LookOf} LookOf */
/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */
/** @typedef {import("../blocks/cells.js").AgentState} AgentState */
/** @typedef {import("../blocks/table.js").Column} Column */
/** @typedef {import("../blocks/table.js").Cell} Cell */
/** @typedef {import("../blocks/spend-model.js").Credential} Credential */
/** @typedef {import("../blocks/date-range-model.js").Range} Range */

/**
 * An agent as a cell shows it: its name and its state (the avatar's mark).
 * @typedef {{ name: string, state: AgentState }} AgentRef
 */
/**
 * A figure of a table: the text as it is shown, or a mark. `atLeast`: a lower bound ("≥ 8,900") and why; `unknown`: "Unknown" and why; `none`: "-" and why
 * (a live figure missing or older than 5 seconds).
 * @typedef {string | { atLeast: string, reason: string } | { unknown: string } | { none: string }} Figure
 */
/**
 * One run of the per-run table. `skill` null: the run had no skill ("-"). `price` null: no price is known ("no price known"); `stale`: the mark's reason.
 * @typedef {{ id?: number | string, start: string, kind: string, agent: AgentRef, skill: { name: string, version: string } | null, model: string, adapter: string, credential: string,
 *   provider: string, billing: string, status: "done" | "failed", attempts: string, duration: string, input: Figure, output: Figure, cacheRead: Figure,
 *   cacheWrite: Figure, price: { text: string, stale?: string } | null, recorded: Figure, recomputed: Figure }} Run
 */
/**
 * The foot of the per-run table: the totals of the selection.
 * @typedef {{ runs: number, attempts: string, duration: string, input: Figure, output: Figure, cacheRead: Figure, cacheWrite: Figure, recorded: Figure,
 *   recomputed: Figure }} RunsFoot
 */
/**
 * A row of the summary: by day (the name is the day), by agent (the agent's cell), by model or by adapter (the name in code).
 * @typedef {{ by: "day", name: string } | { by: "agent", name: AgentRef } | { by: "model" | "adapter", name: string }} SummaryName
 * @typedef {SummaryName & { runs: string, tokens: string, recorded: Figure, recomputed: Figure, unknown: string }} SummaryRow
 */
/**
 * The Costs tab's data. `live`: each running agent's live rate (`null` figures: none in the last 5 seconds) and the running runs not counted live.
 * `runs.filters`: the options of the four filters, the first of each being "all"; `runs.chosen`: the chosen option of each. `runs.range` is the applied
 * "Dates" range and `runs.today` the day the calendar opens on, both as ISO text. `days`: the runs of each day, the busiest one filling its track.
 * `caps`: each credential's cap today, as the top bar's spend meters read it.
 * @typedef {{
 *   live: { rows: { agent: AgentRef, usdPerMin: number | null, tokPerMin: number | null }[], notLive: number },
 *   runs: { total: number, filters: { agents: string[], models: string[], billing: string[], statuses: string[] }, chosen?: Partial<Record<FilterName, string>>,
 *     range: Range, today: string, rows: Run[], foot: RunsFoot, page: number, perPage: number },
 *   summary: SummaryRow[],
 *   days: { day: string, runs: number }[],
 *   totals: { runs: string, duration: string, recorded: string, recomputed: string },
 *   caps: Credential[],
 * }} CostsModel
 */
/** @typedef {"agent" | "model" | "billing" | "status"} FilterName */
/** @typedef {"skills" | "costs" | "connections"} ControlTab */
/**
 * What the screen's controls call. `onTab`: Skills or Connections was chosen (the screen stays on Costs until its caller draws another tab);
 * `agentHref`: the hash link of an agent's drawer.
 * @typedef {{ onClose?: () => void, onTab?: (tab: ControlTab) => void, onFilter?: (name: FilterName, value: string) => void, onDates?: (range: Range) => void,
 *   onPage?: (page: number) => void, onPerPage?: (perPage: number) => void, agentHref?: (agent: string) => string, frame?: FrameHandlers }} CostsHandlers
 */

/** The three tabs of the control room, in the boards' order. */
export const CONTROL_TABS = Object.freeze(/** @type {ReadonlyArray<{ key: ControlTab, label: string }>} */ (ROOM_TABS.map(([key, label]) => ({ key, label }))));

/** The per-run table's columns, as the board heads them. */
export const RUN_COLUMNS = Object.freeze(/** @type {Column[]} */ ([
  { head: "Start", time: true }, { head: "Kind" }, { head: "Agent" }, { head: "Skill" }, { head: "Model" }, { head: "Adapter" }, { head: "Credential" },
  { head: "Provider" }, { head: "Billing" }, { head: "Status" }, { head: "Attempts", num: true }, { head: "Duration", num: true }, { head: "Input", num: true },
  { head: "Output", num: true }, { head: "Cache read", num: true }, { head: "Cache write", num: true }, { head: "Price used" }, { head: "Cost recorded", num: true },
  { head: "Cost recomputed", num: true },
]));

const LIVE_COLUMNS = /** @type {Column[]} */ ([{ head: "Agent" }, { head: "Spend", num: true, srOnly: true }, { head: "Tokens", num: true, srOnly: true }]);
const SUMMARY_COLUMNS = /** @type {Column[]} */ ([
  { head: "By" }, { head: "Name" }, { head: "Runs", num: true }, { head: "Tokens", num: true }, { head: "Cost recorded", num: true },
  { head: "Cost recomputed", num: true }, { head: "Unknown", num: true },
]);
const NO_LIVE = "no live figure in the last 5 seconds";

let made = 0;
const none = () => {};

/** A figure as its cell shows it. @param {Figure} fig @returns {Cell} */
function figureCell(fig) {
  if (typeof fig === "string") return fig;
  if ("atLeast" in fig) return atLeast(fig.atLeast, fig.reason);
  if ("unknown" in fig) return unknownFigure(fig.unknown);
  return noFigure(fig.none);
}

/** A value in code, cut at the middle width and whole in its tooltip. @param {string} text */
const code = (text) => cutValue(text, { size: "m", code: true });

/**
 * The SCREEN-19 screen: the frame of its layout and the control room on its Costs tab, drawn by `set`.
 * `frame`, when given, is the host's frame the room opens in (its layout is the frame's; `backdrop` and `handlers.frame` are then not used).
 * @param {{ layout?: "desk" | "phone", backdrop?: Backdrop, handlers?: CostsHandlers, agentLook?: LookOf, frame?: import("./frame.js").Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  made += 1;
  const prefix = `wb-scr-19-${made}`;
  const phone = host ? "shell" in host : layout === "phone";
  const agentHref = handlers.agentHref || ((/** @type {string} */ name) => `#/agent/${encodeURIComponent(name.toLowerCase())}`);

  const room = roomFrame({ layout, backdrop, frameHandlers: handlers.frame, agentLook, onClose: handlers.onClose, frame: host });
  const panel = createPlacePanel({ onClose: () => room.close(), id: `${prefix}-room` });
  const tabs = roomTabs("costs", (key) => { if (handlers.onTab) handlers.onTab(key); });
  const pager = createPager({ label: "Pages of runs", onPage: handlers.onPage || none, onPerPage: handlers.onPerPage || none });
  /** @type {ReturnType<typeof createDateRange> | null} */
  let dates = null;
  let datesDay = "";

  /** @param {AgentRef} agent */
  const who = (agent) => agentCell({ name: agent.name, state: agent.state, href: agentHref(agent.name), look: agentLook ? agentLook(agent.name) : undefined });

  /** @param {CostsModel["live"]} live */
  function liveSection(live) {
    const rows = live.rows.map((r) => {
      const figures = r.usdPerMin === null || r.tokPerMin === null ? null : liveOf({ usdPerMin: r.usdPerMin, tokPerMin: r.tokPerMin }, 0);
      return { key: `agent ${r.agent}`, cells: [who(r.agent), figures ? figures.rate : noFigure(NO_LIVE), figures ? figures.tokens : noFigure(NO_LIVE)] };
    });
    const notLive = liveOf({ usdPerMin: 0, tokPerMin: 0 }, live.notLive);
    return section("Live figures", {}, tableBox({ label: "Live figures", caption: "Live figures", columns: LIVE_COLUMNS, rows }),
      notLive && notLive.notLive ? muted(notLive.notLive) : null);
  }

  /** @param {Run} run @returns {Cell[]} */
  const runCells = (run) => [
    run.start, run.kind, who(run.agent),
    run.skill ? cutValue([`${run.skill.name} `, { text: run.skill.version, muted: true }], { size: "m" }) : cutValue([{ text: "-", muted: true }], { size: "m" }),
    code(run.model), code(run.adapter), code(run.credential), run.provider, run.billing,
    badge(run.status, run.status === "failed" ? "error" : "muted", { state: true }),
    run.attempts, run.duration, figureCell(run.input), figureCell(run.output), figureCell(run.cacheRead), figureCell(run.cacheWrite),
    run.price ? price(run.price.text, run.price.stale ? { stale: run.price.stale } : {}) : price("no price known"),
    figureCell(run.recorded), figureCell(run.recomputed),
  ];

  /** @param {CostsModel["runs"]} runs */
  function runsSection(runs) {
    if (!dates || runs.today !== datesDay) {   // the field is given today when it is made: a new day makes a new field
      if (dates) dates.destroy();              // the field it replaces takes its document listener with it
      datesDay = runs.today;
      dates = createDateRange({ id: `${prefix}-dates`, today: runs.today, onApply: handlers.onDates || none, phone });
    }
    dates.set({ from: runs.range.from, to: runs.range.to });
    pager.set({ page: runs.page, perPage: runs.perPage, total: runs.total });
    const chosen = runs.chosen || {};
    /** @param {FilterName} name @param {string} label @param {string[]} options */
    const filter = (name, label, options) => selectField({ id: `${prefix}-${name}`, label, options, value: chosen[name],
      onChange: (value) => { if (handlers.onFilter) handlers.onFilter(name, value); } });
    const f = runs.foot;
    const foot = { label: `Total for ${f.runs} runs`, span: 10, cells: [f.attempts, f.duration, figureCell(f.input), figureCell(f.output), figureCell(f.cacheRead),
      figureCell(f.cacheWrite), null, figureCell(f.recorded), figureCell(f.recomputed)] };
    return section("Runs", { count: runs.total },
      toolbar(filter("agent", "Agent", runs.filters.agents), filter("model", "Model", runs.filters.models), filter("billing", "Billing", runs.filters.billing),
        filter("status", "Status", runs.filters.statuses), dates.el),
      tableBox({ label: "Runs", caption: "Runs", columns: [...RUN_COLUMNS], rows: runs.rows.map((run) => ({ key: `run ${run.id ?? `${run.start} ${run.agent ? run.agent.name : ""}`}`, cells: runCells(run) })), foot }),
      pager.el);
  }

  /** @param {SummaryRow} row @returns {Cell} */
  const summaryName = (row) => (row.by === "agent" ? who(row.name) : row.by === "day" ? row.name : code(row.name));

  /** @param {SummaryRow[]} summary */
  function summarySection(summary) {
    const rows = summary.map((r) => ({ key: `summary ${r.by} ${r.name}`, cells: [r.by, summaryName(r), r.runs, r.tokens, figureCell(r.recorded), figureCell(r.recomputed), r.unknown] }));
    return section("Summary", {}, tableBox({ label: "Summary", caption: "Summary", columns: SUMMARY_COLUMNS, rows }));
  }

  /** @param {CostsModel["days"]} days */
  function daysSection(days) {
    const most = Math.max(1, ...days.map((d) => d.runs));
    return section("Runs per day", {}, h("div", { class: "wb-scr-19-meters is-days" }, ...days.map((d) => {
      const share = Math.round((d.runs / most) * 100);
      return meterRow({ label: d.day, used: String(d.runs), cap: `${most} runs`, value: `${d.runs} runs`, pct: "", parts: [{ share, text: "" }] });
    })));
  }

  /** @param {CostsModel["totals"]} totals */
  function totalsSection(totals) {
    return section("Totals", {}, keyValues([["Runs", totals.runs], ["Duration", totals.duration], ["Recorded", totals.recorded], ["Recomputed", totals.recomputed]]));
  }

  /** @param {Credential[]} caps */
  function capsSection(caps) {
    return section("Caps", {}, h("div", { class: "wb-scr-19-meters" }, ...caps.map((c) => {
      const m = meterOf(c);
      const [used, of = "unknown"] = m.value.split(" of ");   // "$1.87 of $4.00", "5 of 12 runs": the meter is named "<used> of <cap> today"
      const cap = `${of} today`;
      return meterRow({ label: m.name, used, cap, value: m.value, pct: m.pct === null ? "" : `${m.pct}%`, parts: [{ share: m.recordedPct || 0, text: m.sub }] });
    })));
  }

  /**
   * Draw the tab; the room opens again when it was closed. The whole rebuild runs inside keepFocus: the filters, the Dates field and the pager are kept
   * nodes moved into new sections, and a node moved out of the page loses the focus, so the control the person was on gets it back. Null closes the room
   * as Close does (the live page's route left it).
   * @param {CostsModel | null} model
   */
  function set(model) {
    if (!model) { close(); return; }
    keepFocus(panel.el, () => panel.set({ title: "Control room", name: "Control room, Costs", under: tabs.el, body: [tabs.panel(liveSection(model.live),
      runsSection(model.runs), summarySection(model.summary), daysSection(model.days), totalsSection(model.totals), capsSection(model.caps))] }));
    room.show(panel.el);
  }

  /** Close the room, and drop the Dates field with its document listener (the next draw makes a new one). */
  function close() {
    room.close();
    if (dates) { dates.destroy(); dates = null; }
  }

  const frame = room.frame;
  return { el: frame.el, set, frame, panel, close };
}
