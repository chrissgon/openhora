// @ts-check
// The bottom panel's models (SCREEN-6, the feed; the panel the bases draw, UB-05): pure functions from the page's memory of the panel, the route and the
// service's state to the `PanelModel` the frame's bottom panel draws and the `FeedModel` of its Feed column. No DOM, no client, no storage.
// What the panel shows is memory only (activity REQ-1): open, closed or hidden, on its Feed or its Team tab, the day picked and the text searched. Two
// routes open it on their own: the team route (`#/p/<id>/team`) opens it on Team, and leaving that route by anything but the Feed tab closes it again
// (world-layout REQ-19, step 3); the replay route (`#/p/<id>/timelapse`) puts its own panel in its place and leaves the memory as it stood.
// The feed's lines are the feed day read (`feed-day`, G-15, `GET …/feed`: today's when no day is picked, so the read of today is one read whatever the
// clock says) and the day's summary line is the activity summary read (`activity-summary`, G-25); a search is the feed search (`feed-search`, G-16,
// `POST …/feed/search`), its results grouped by day, newest day first. The days of the picker and the times of the lines are in the runtime's zone,
// from the clock read (G-6). Every text a line shows comes from the read (D-4); a read the service does not have (a 404 with no sentence of its own)
// draws the read-failed state with the sentence of decision Q-1; a project whose configuration is not accepted draws the not-accepted band with the
// service's command instead, which is what the service answers for every read of it.

import { cardHash, chainHash, dayHash, requestHash, taskHash, teamHash, timelapseHash } from "../routes.js";
import { NEWER, clockTime, missingRoute } from "./day.js";
import { shownName } from "./chrome.js";

/**
 * @typedef {import("../../blocks/feed.js").FeedModel} FeedModel
 * @typedef {import("../../blocks/feed.js").PanelModel} PanelModel
 * @typedef {import("../../blocks/team.js").TeamModel} TeamModel
 * @typedef {import("../../screens/activity_feed.js").LineTarget} LineTarget
 * @typedef {import("../routes.js").Route} Route
 * @typedef {import("../routes.js").RouteName} RouteName
 * @typedef {"desk" | "phone"} Layout
 * @typedef {"open" | "closed" | "hidden"} PanelView
 * @typedef {"feed" | "team"} PanelTab
 * @typedef {import("../../blocks/feed-model.js").FeedLine} FeedLine
 * @typedef {import("../../blocks/agent-rail-model.js").RailAgent} RailAgent
 * @typedef {import("./day.js").ReadState} ReadState
 */

/**
 * The page's memory of the panel for the session (never stored): how it stands, its tab, the day picked ("" for today) and the text in the search field.
 * @typedef {{ view: PanelView, tab: PanelTab, day: string, search: string }} PanelMemory
 */

/**
 * What a choice of the panel asks of the page besides its new memory: open a route (a pushed entry), close the route's layer to its parent, or nothing.
 * @typedef {{ kind: "go", hash: string } | { kind: "close" } | null} PanelMove
 */

/**
 * What a feed line names, for the route it opens (`lineHash`): the request, the task, the decision, the chain and the day it belongs to, as many as the
 * line's read gives (PS-G15 builds these from the feed answer's `id`, `pending_id`, `chain_id` and the day).
 * @typedef {{ request?: number | null, task?: number | null, decision?: number | null, chain?: number | null, day?: string | null }} LineRef
 */

/** The panel's memory when the page opens: closed on its line, on the Feed tab, today, nothing searched. */
export const START = Object.freeze(/** @type {PanelMemory} */ ({ view: "closed", tab: "feed", day: "", search: "" }));

/** The routes whose own panel stands in the bottom panel's place: the team channel's tab and the replay. */
export const PANEL_ROUTES = Object.freeze(/** @type {RouteName[]} */ (["team", "timelapse"]));

/**
 * The memory after the route moved from `before` to `after` (route names; `before` null when the page just opened): the team route opens the panel on
 * its Team tab; leaving it while the memory still says Team (Escape, Back, the handle, the sheet closed: anything but the Feed tab, which set the memory
 * first) closes the panel on its Feed tab. Every other move keeps the memory.
 * @param {PanelMemory} memory
 * @param {RouteName | null} before
 * @param {RouteName} after
 * @returns {PanelMemory}
 */
export function followRoute(memory, before, after) {
  if (after === "team" && before !== "team") return { ...memory, view: "open", tab: "team" };
  if (before === "team" && after !== "team" && memory.tab === "team") return { ...memory, view: "closed", tab: "feed" };
  return memory;
}

/**
 * A tab of the panel chosen (the Feed, Team and Replay tabs of the panel, of the phone's line and of the replay). Feed opens the panel on the Feed column
 * and closes the team route or the replay to the building; Team opens it on the Team column and, in a project, opens the team route; Replay opens the
 * replay's route in a project. Outside a project (the city) there is no team route and no replay: the memory alone changes.
 * @param {PanelMemory} memory
 * @param {string} tab
 * @param {Route} route
 * @returns {{ memory: PanelMemory, move: PanelMove }}
 */
export function chooseTab(memory, tab, route) {
  if (tab === "feed") {
    return { memory: { ...memory, view: "open", tab: "feed" }, move: PANEL_ROUTES.includes(route.name) ? { kind: "close" } : null };
  }
  if (tab === "team") {
    const move = route.project && route.name !== "team" ? /** @type {PanelMove} */ ({ kind: "go", hash: teamHash(route.project) }) : null;
    return { memory: { ...memory, view: "open", tab: "team" }, move };
  }
  if (tab === "replay" && route.project && route.name !== "timelapse") return { memory, move: { kind: "go", hash: timelapseHash(route.project) } };
  return { memory, move: null };
}

/**
 * The panel's handle pressed: an open panel closes to its line (on the team route the route closes too, to the building); a closed or hidden one opens.
 * @param {PanelMemory} memory
 * @param {Route} route
 * @returns {{ memory: PanelMemory, move: PanelMove }}
 */
export function toggleView(memory, route) {
  if (memory.view === "open") return { memory: { ...memory, view: "closed" }, move: route.name === "team" ? { kind: "close" } : null };
  return { memory: { ...memory, view: "open" }, move: null };
}

/** How many days the picker offers, today first. */
export const PICKER_DAYS = 7;

/** @param {unknown} v @returns {v is Record<string, any>} */
const isObject = (v) => typeof v === "object" && v !== null && !Array.isArray(v);

/** The day `n` days before `day` (`YYYY-MM-DD`). @param {string} day @param {number} n */
export function daysBefore(day, n) {
  return new Date(Date.parse(`${day}T00:00:00Z`) - n * 86400000).toISOString().slice(0, 10);
}

/**
 * The runtime's day and zone from the clock read (`GET /clock`): today's date in the runtime's zone and its offset in minutes; `today` is "" while the
 * clock is not read.
 * @param {unknown} clock
 * @returns {{ today: string, offset: number }}
 */
export function clockOf(clock) {
  if (!isObject(clock)) return { today: "", offset: 0 };
  const offset = Number(clock.offset_minutes) || 0;
  const now = typeof clock.now === "string" ? Date.parse(clock.now) : NaN;
  if (typeof clock.day === "string") return { today: clock.day, offset };
  return { today: Number.isFinite(now) ? new Date(now + offset * 60000).toISOString().slice(0, 10) : "", offset };
}

/** The word of a day: "Today", "Yesterday", else the date. @param {string} day @param {string} today */
export function dayWord(day, today) {
  if (!today || day === today) return "Today";
  return day === daysBefore(today, 1) ? "Yesterday" : day;
}

/**
 * The day picker's options: today (value "", the read of today) and the days before it, while the clock is read; the day picked is kept even when the
 * list does not hold it.
 * @param {string} today @param {string} picked
 * @returns {{ value: string, label: string }[]}
 */
export function pickerDays(today, picked) {
  if (!today) return picked ? [{ value: "", label: "Today" }, { value: picked, label: picked }] : [];
  const days = [{ value: "", label: "Today" }];
  for (let n = 1; n < PICKER_DAYS; n += 1) { const d = daysBefore(today, n); days.push({ value: d, label: dayWord(d, today) }); }
  if (picked && !days.some((d) => d.value === picked)) days.push({ value: picked, label: picked });
  return days;
}

/** The step kind's word ("running_check" → "running check"). @param {unknown} step */
const stepWord = (step) => String(step || "").replace(/_/g, " ");

/**
 * One line of the feed read as the feed draws it, and what it opens. `id` is unique in the day: the kind, the event, what it is about and its time.
 * @param {Record<string, any>} l a line of `feed-day` or `feed-search`
 * @param {{ offset: number, agents: Map<string, RailAgent>, day: string }} context
 * @returns {{ line: FeedLine, ref: LineRef }}
 */
export function lineOf(l, { offset, agents, day }) {
  const kinds = /** @type {Record<string, FeedLine["kind"]>} */ ({ request: "request", task: "task", decision: "decision", message: "message", "doing-now": "doing" });
  const kind = kinds[String(l.kind)] || "task";
  const title = l.title === null || l.title === undefined ? "" : String(l.title);
  const id = `${l.kind}:${l.event}:${l.id}:${l.pending_id ?? ""}:${l.at}`;
  /** @type {string} */
  let text;
  /** @type {LineRef} */
  let ref = {};
  if (kind === "doing") { text = [stepWord(l.step), l.target ? String(l.target) : ""].filter(Boolean).join(" "); }
  else if (kind === "decision") {
    const event = l.resolving_agent ? `${l.event} by ${shownName(String(l.resolving_agent))}` : String(l.event);
    text = [event, l.decision_kind ? String(l.decision_kind) : "", title].filter(Boolean).join(" · ");
    ref = { decision: typeof l.pending_id === "number" ? l.pending_id : null, task: typeof l.id === "number" ? l.id : null };
  } else if (kind === "message") { text = title; ref = { chain: typeof l.chain_id === "number" ? l.chain_id : null }; }
  else if (kind === "request") { text = `#${l.id} ${title} · ${l.event}`; ref = { request: typeof l.id === "number" ? l.id : null }; }
  else { text = `${title} · ${l.event}`; ref = { task: typeof l.id === "number" ? l.id : null }; }
  /** @type {FeedLine} */
  const line = { id, time: clockTime(l.at, offset), kind, text };
  if (typeof l.agent === "string" && l.agent) {
    const rail = agents.get(l.agent);
    line.agent = shownName(l.agent);   // the name shown (the planning agent is the Reception, agents REQ-85); its id stays in agentId
    line.agentId = l.agent;
    if (rail && rail.area) line.area = rail.area;
    line.state = /** @type {FeedLine["state"]} */ ((rail && rail.state) || "loading");
  }
  if (kind === "message") {
    const words = ["question", "delivery", "request", "notice"];
    if (words.includes(String(l.message_kind))) line.word = /** @type {FeedLine["word"]} */ (String(l.message_kind));
    if (typeof l.receiver === "string" && l.receiver) {
      const to = agents.get(l.receiver);
      line.to = { agent: shownName(l.receiver), id: l.receiver, state: /** @type {FeedLine["state"] & string} */ ((to && to.state) || "loading") };
    }
  }
  return { line, ref: { ...ref, day } };
}

/**
 * The lines of a read, newest first, a run of the same line one after another folded into one with its count (`repeat`), and what each line opens.
 * @param {unknown[]} rows @param {{ offset: number, agents: Map<string, RailAgent>, day: string }} context
 * @returns {{ lines: FeedLine[], refs: Record<string, LineRef> }}
 */
export function linesOf(rows, context) {
  /** @type {FeedLine[]} */
  const lines = [];
  /** @type {Record<string, LineRef>} */
  const refs = {};
  for (const row of rows.filter(isObject).slice().reverse()) {
    const { line, ref } = lineOf(row, context);
    const last = lines[lines.length - 1];
    if (last && last.kind === line.kind && last.agent === line.agent && last.text === line.text) { last.repeat = (last.repeat || 1) + 1; continue; }
    if (refs[line.id]) line.id = `${line.id}:${lines.length}`;
    lines.push(line);
    refs[line.id] = ref;
  }
  return { lines, refs };
}

/**
 * The day's summary line of the decisions agents took (activity REQ-41), from the activity summary read: none when they took none that day.
 * @param {unknown} summary @param {string} today
 * @returns {{ line: FeedLine, ref: LineRef } | null}
 */
export function summaryLineOf(summary, today) {
  if (!isObject(summary) || typeof summary.day !== "string") return null;
  const reviews = Array.isArray(summary.reviews_approved) ? summary.reviews_approved.length : 0;
  const delegated = Number(summary.delegated_total) || 0;
  if (!reviews && !delegated) return null;
  const word = dayWord(summary.day, today);
  const when = word === "Today" || word === "Yesterday" ? word.toLowerCase() : `on ${word}`;
  const text = `Decisions agents took ${when}: ${reviews} ${reviews === 1 ? "review" : "reviews"} approved, ${delegated} decided under a delegation`;
  return { line: { id: `summary:${summary.day}`, time: word, kind: "summary", text }, ref: { day: summary.day } };
}

/**
 * The Feed column's model and what each line opens. `read` is the feed day read's state for the day picked (null while it is not asked yet: loading),
 * `summary` the day's activity summary, `found` the search's (null while it is not asked yet), `clock` the clock read's answer, `agents`
 * the rail's agents (each line's area and state mark). A project whose configuration is not accepted, with the service's command, draws the band.
 * @param {{ state: string, command?: string | null, problem?: string | null, search?: string, day?: string, read?: ReadState | null, summary?: ReadState | null,
 *   found?: ReadState | null, clock?: unknown, agents?: RailAgent[] }} input `state` and `command` are the shell's service state for the route
 * @returns {{ feed: FeedModel, refs: Record<string, LineRef> }}
 */
export function feedView({ state, command = null, problem = null, search = "", day = "", read = null, summary = null, found = null, clock = null, agents = [] }) {
  const { today, offset } = clockOf(clock);
  const answer = read && isObject(read.value) ? read.value : null;
  const shownDay = day || today || (answer && typeof answer.day === "string" ? answer.day : "");
  const days = pickerDays(today || (answer && !day && typeof answer.day === "string" ? answer.day : ""), day);
  const base = { days, day, search };
  const byName = new Map(agents.map((a) => [String(a.id), a]));
  const context = { offset, agents: byName, day: shownDay };
  const drawn = answer ? linesOf(Array.isArray(answer.lines) ? answer.lines : [], context) : { lines: [], refs: {} };
  const sum = summary && !summary.error ? summaryLineOf(summary.value, today || shownDay) : null;
  if (sum) { drawn.lines.push(sum.line); drawn.refs[sum.line.id] = sum.ref; }
  const heading = shownDay ? dayWord(shownDay, today || shownDay) : "Today";
  // a project the service cannot read: its sentence, and no day is waited for
  if (problem) return { feed: { state: "error", ...base, lines: [], error: problem }, refs: {} };
  if (state === "not-accepted" && command) return { feed: { state: "ready", ...base, lines: drawn.lines, heading, notAccepted: { command } }, refs: drawn.refs };
  /** @param {ReadState | null} r @returns {FeedModel | null} */
  const failed = (r) => {
    if (!r || (!r.loaded && !r.error)) return { state: "loading", ...base, lines: [] };
    if (r.error && !isObject(r.value)) return { state: "error", ...base, lines: [], ...(missingRoute(r.error) ? { error: NEWER } : {}) };
    return null;
  };
  if (search.trim()) {
    const notYet = failed(found);
    if (notYet) return { feed: notYet, refs: {} };
    const value = /** @type {Record<string, any>} */ (found && found.value);
    /** @type {{ heading: string, lines: FeedLine[] }[]} */
    const groups = [];
    /** @type {Record<string, LineRef>} */
    const refs = {};
    for (const group of (Array.isArray(value.days) ? value.days : []).filter(isObject)) {
      const got = linesOf(Array.isArray(group.lines) ? group.lines : [], { ...context, day: String(group.day) });
      groups.push({ heading: dayWord(String(group.day), today || shownDay), lines: got.lines });
      Object.assign(refs, got.refs);
    }
    return { feed: { state: "ready", ...base, lines: groups.flatMap((g) => g.lines), groups }, refs };
  }
  const notYet = failed(read);
  if (notYet) return { feed: notYet, refs: {} };
  const older = Boolean(today && shownDay && shownDay < daysBefore(today, 1));
  return { feed: { state: "ready", ...base, heading, lines: drawn.lines, ...(older ? { older: true } : {}) }, refs: drawn.refs };
}

/**
 * The Feed column's model alone (`feedView` without what the lines open).
 * @param {Parameters<typeof feedView>[0]} input
 * @returns {FeedModel}
 */
export function feedModel(input) {
  return feedView(input).feed;
}

/**
 * The panel the base draws. On a phone the panel is always its closed line (the phone's sheet holds the open column, SCREEN-6 phone); on a computer it
 * stands as the memory says. `newCount` counts no line yet: the page draws a read's lines as they come.
 * @param {{ memory: PanelMemory, layout: Layout, feed: FeedModel, team: TeamModel, newCount?: number }} input
 * @returns {PanelModel}
 */
export function panelOf({ memory, layout, feed, team, newCount = 0 }) {
  return { view: layout === "phone" ? "closed" : memory.view, tab: memory.tab, newCount, feed, team };
}

/**
 * Whether the Feed column stands open by itself now: on a computer the panel open on its Feed tab; on a phone the column in the sheet, only on a route
 * that opens nothing over the base (a drawer content, the team channel or the replay holds the sheet then).
 * @param {PanelMemory} memory
 * @param {Layout} layout
 * @param {Route} route
 */
export function feedOpen(memory, layout, route) {
  if (memory.view !== "open" || memory.tab !== "feed") return false;
  return layout === "desk" ? !PANEL_ROUTES.includes(route.name) : route.overlay === null && route.base !== "audit";
}

/**
 * Whether the Team column is seen now, so its conversation is read: the team route, or on a computer the panel open on either tab (the two columns stand
 * side by side), in a project.
 * @param {PanelMemory} memory
 * @param {Layout} layout
 * @param {Route} route
 */
export function teamSeen(memory, layout, route) {
  if (!route.project) return false;
  if (route.name === "team") return true;
  return layout === "desk" && memory.view === "open" && route.name !== "timelapse";
}

/**
 * The route a feed line opens (activity REQ-3 to REQ-5, REQ-41): a decision its card, a task or a doing-now line its task (else its request), a request
 * its request, a message between agents its chain, the day's summary the decisions agents took that day. Null when the line names nothing it can open.
 * @param {string} project
 * @param {LineTarget} target the screen's `lineTarget` of the line
 * @param {LineRef | null | undefined} ref
 * @returns {string | null}
 */
export function lineHash(project, target, ref) {
  if (!ref) return null;
  const has = (/** @type {unknown} */ n) => typeof n === "number" && Number.isInteger(n) && n >= 0;
  if (target === "decision") return has(ref.decision) ? cardHash(project, /** @type {number} */ (ref.decision)) : null;
  if (target === "chain") return has(ref.chain) ? chainHash(project, /** @type {number} */ (ref.chain)) : null;
  if (target === "day-decisions") return typeof ref.day === "string" && ref.day ? dayHash(project, ref.day) : null;
  if (has(ref.task)) return taskHash(project, /** @type {number} */ (ref.task));
  return has(ref.request) ? requestHash(project, /** @type {number} */ (ref.request)) : null;
}
