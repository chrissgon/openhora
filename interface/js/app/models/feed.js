// @ts-check
// The bottom panel's models (SCREEN-6, the feed; the panel the bases draw, UB-05): pure functions from the page's memory of the panel, the route and the
// service's state to the `PanelModel` the frame's bottom panel draws and the `FeedModel` of its Feed column. No DOM, no client, no storage.
// What the panel shows is memory only (activity REQ-1): open, closed or hidden, on its Feed or its Team tab, the day picked and the text searched. Two
// routes open it on their own: the team route (`#/p/<id>/team`) opens it on Team, and leaving that route by anything but the Feed tab closes it again
// (world-layout REQ-19, step 3); the replay route (`#/p/<id>/timelapse`) puts its own panel in its place and leaves the memory as it stood.
// The feed's lines are not read in v1: the service has no feed read yet (G-15, `GET …/feed`; G-16, `POST …/feed/search`), so the Feed column draws its
// read-failed state, never an invented line (D-4); a project whose configuration is not accepted draws the not-accepted band with the service's command
// instead, which is what the service answers for every read of it. The page switch PS-G15 turns the lines on here.

import { cardHash, chainHash, dayHash, requestHash, taskHash, teamHash, timelapseHash } from "../routes.js";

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

/**
 * The Feed column's model. The service has no feed read yet (G-15), so the column is the block's read-failed state; a project whose configuration is not
 * accepted, with the service's command to accept it, draws the not-accepted band instead. The day picker holds no day (no day's lines were read) and the
 * search field keeps the text the person typed.
 * @param {{ state: string, command?: string | null, search?: string }} input `state` and `command` are the shell's service state for the route
 * @returns {FeedModel}
 */
export function feedModel({ state, command = null, search = "" }) {
  if (state === "not-accepted" && command) return { state: "ready", days: [], day: "", search, lines: [], notAccepted: { command } };
  return { state: "error", days: [], day: "", search, lines: [] };
}

/**
 * The panel the base draws. On a phone the panel is always its closed line (the phone's sheet holds the open column, SCREEN-6 phone); on a computer it
 * stands as the memory says. `newCount` is 0 while no line is read.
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
