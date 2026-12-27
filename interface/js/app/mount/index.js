// @ts-check
// The registry of the page's mounts (the plan's D-3 and section 3.1): which mount draws the base of a route, which one puts its content over that base,
// and the parts that have no route of their own (the bottom panel's feed, the settings popover, the guided tour, the pairing dialog). A mount is the one
// controller of a screen or a group of screens: it creates the screen, calls its `set` with a model built from the reads it registered (`reads.use`), and
// wires the screen's handlers to the client's functions. The shell (`js/app/main.js`) owns the frame's chrome, the routes, the token and the reads; a mount
// owns what its screen draws. Every mount file of wave 4 is imported here, so that no package of that wave edits this file: each fills its own file.
//
// The contract a mount keeps:
//   mount(ctx) -> Mounted       called once, when its route (or, for a base, its base and its layout) opens; `ctx` is the context of that moment
//   Mounted.update(ctx)         called on every draw of the shell (a route inside the same mount, a reload, a preference); the newest context
//   Mounted.dispose()           called when its route closes or the page leaves its base: it releases its reads and takes away what it put in the frame
//   Mounted.el, Mounted.frame   a base's element (the shell puts it in the page) and its frame (the overlays put their content in it, D-2)
//   Mounted.layers()            what it holds open now that Escape closes first (a dialog, a popover, the tour, an edit, a replay, a follow), if any
//   Mounted.escape(step)        what it does for one press of Escape whose step is its own (`layers.js`); true when it closed something
//   Mounted.panel()             the bottom panel's model (the feed part only), drawn by the base in its frame's panel
//   Mounted.handlers            the feed part's handlers of the bottom panel, which the shell's frame handlers call
//   Mounted.open()              a part with no route opens (the settings popover from the phone's icon bar, the tour, the pairing dialog)
//   Mounted.camera              a base's camera (follow, keys, and the tour's `showRoom` and `showAgent`); Mounted.showList (the phone's list drawer) and
//                               Mounted.showTab (the drawer's tab) are what the tour's context hooks reach: they only show something already there
// A mount that has nothing to draw yet (its read is missing from the service, D-4) draws its screen's "not available" or error state, never invented data.

import * as audit from "./audit.js";
import * as board from "./board.js";
import * as card from "./card.js";
import * as chain from "./chain.js";
import * as control from "./control.js";
import * as day from "./day.js";
import * as detail from "./detail.js";
import * as drawer from "./drawer.js";
import * as entry from "./entry.js";
import * as feed from "./feed.js";
import * as guide from "./guide.js";
import * as inbox from "./inbox.js";
import * as longform from "./longform.js";
import * as pair from "./pair.js";
import * as phone from "./phone.js";
import * as places from "./places.js";
import * as replay from "./replay.js";
import * as settings from "./settings.js";
import * as team from "./team.js";
import * as tour from "./tour.js";
import * as world from "./world.js";

/**
 * @typedef {import("../routes.js").Route} Route
 * @typedef {import("../routes.js").ObjectKind} ObjectKind
 * @typedef {import("../layers.js").Layer} Layer
 * @typedef {import("../layers.js").EscapeStep} EscapeStep
 * @typedef {import("../models/chrome.js").ChromeModel} ChromeModel
 * @typedef {import("../models/chrome.js").ChromeMemory} ChromeMemory
 * @typedef {import("../models/chrome.js").ProjectEntry} ProjectEntry
 * @typedef {import("../../screens/frame.js").Frame} Frame
 * @typedef {import("../../screens/frame.js").FrameHandlers} FrameHandlers
 * @typedef {import("../../screens/frame.js").LookOf} LookOf
 * @typedef {import("../../blocks/feed.js").PanelModel} PanelModel
 * @typedef {ReturnType<typeof import("../reads.js").createReads>} Reads
 * @typedef {typeof import("../../api.js")} Api
 * @typedef {typeof import("../prefs.js")} Prefs
 * @typedef {"desk" | "phone"} Layout
 */

/**
 * What the service lets the base draw for the route (the plan's section 3.5), worked out by the shell from the reads: `loading` before the project list
 * answered (or, on a building, before the project's agents answered); `unreachable` when the last reload could not reach the service; `not-accepted` when
 * the route's project is listed as not accepted or one of its reads answered 412 (`command` is the service's `next`, the terminal command that accepts
 * it, or null when no read gave it yet); `unknown-project` when the list answered and does not hold the route's project; `empty` on the city when the
 * service holds no project; `ready` otherwise. `message` is the service's own sentence of the refusal, when it gave one; `problem` that it is what the panels
 * say in place of "wait to be accepted": the project cannot be read, and there is nothing to accept.
 * @typedef {{ state: "loading" | "ready" | "empty" | "unreachable" | "not-accepted" | "unknown-project", command: string | null, message: string | null, problem?: boolean }}
 *   ServiceState
 */

/**
 * The context a mount is given, built again on every draw. `go(hash)` opens a route (a pushed entry); `replace(hash)` opens it in place of the current
 * one; `close()` closes the open overlay to its parent route by the rule of `layers.js` (Back when the trail says the parent is the entry before, else a
 * replace), and `close(hash)` goes back to `hash` (the layer's opener) by the same rule; `reload()` asks one reload of every read (`reads.reload`); `can(op, kind)` answers from the route's project's permissions. `frame` is the
 * base's frame (null before the base is built, and for a base itself); `handlers` are the frame's handlers the shell wires (a base passes them to its
 * screen); `chrome` the chrome's models (`models/chrome.js`; their loading forms before the project list answered); `panel` the bottom panel's model from the feed part;
 * `projects` the projects of the last list that answered; `address` the address the page was opened on (`host:port`), which the phone's notice names.
 * The tour's hooks are optional and only show what is already there (they press no control, send nothing): `showRoom` and `showAgent` move the base's
 * camera to a room (by its id) or an agent, `setListOpen` shows or hides the left list (true when it changed), `showTab` opens a tab of the open drawer of
 * that agent (false while the drawer does not hold that agent).
 * @typedef {{
 *   route: Route, layout: Layout, reads: Reads, api: Api, prefs: Prefs, service: ServiceState, chrome: ChromeModel, panel: PanelModel,
 *   projects: ProjectEntry[], address: string, frame: Frame | null, handlers: FrameHandlers, agentLook: LookOf | undefined,
 *   go: (hash: string) => void, replace: (hash: string) => void, close: (to?: string) => void, reload: () => void, can: (op: string, kind?: string) => boolean,
 *   follow?: (project: string, agent: string) => void, clock?: import("../../screens/building_view.js").Clock,
 *   showRoom?: (room: string) => boolean, showAgent?: (agent: string) => boolean, setListOpen?: (open: boolean) => boolean,
 *   showTab?: (agent: string, tab: "Chat" | "Profile" | "Settings", write?: boolean) => boolean,
 *   typed?: Map<string, Record<string, string>>, unsent?: import("../unsent.js").Unsent,
 * }} MountContext
 */

/**
 * What a mount returns (see the contract above). Every member but `update` and `dispose` is optional. `pulse` is called when the page's clock ticked (the watcher's
 * timer fired, the tab came back): a view that shows the time checks it, and keeps no timer of its own.
 * @typedef {{
 *   el?: HTMLElement | null, frame?: Frame | null, update: (ctx: MountContext) => void, dispose: () => void, layers?: () => Layer[],
 *   escape?: (step: EscapeStep) => boolean, pulse?: () => void, panel?: () => PanelModel, handlers?: Partial<FeedHandlers>, open?: () => void,
 *   camera?: { follow: (project: string, agent: string) => void, key: (e: KeyboardEvent, target: unknown) => unknown, holds: (node: unknown) => boolean, remeasure: () => void, reframe?: (project: string) => void,
 *     showRoom?: (room: string) => boolean, showAgent?: (agent: string) => boolean, stats?: () => Record<string, unknown>,
 *     flyTo?: (target: import("../../office/camera-control.js").HomeTarget) => void },
 *   showTab?: (agent: string, tab: "Chat" | "Profile" | "Settings", write?: boolean) => boolean, showList?: (open: boolean) => boolean,
 * }} Mounted
 * @typedef {Parameters<typeof import("../../blocks/feed.js").createFeed>[0]} FeedHandlers
 * @typedef {(ctx: MountContext) => Mounted} Mount
 */

/** The base screens (D-2): one persistent frame each. The world (CITY-WORLD) draws the city and every building of it on a computer; the editor's route draws it until the layout read lands (G-27, C-10). */
export const BASES = Object.freeze({
  world: world.mount,
  phone: phone.mount,
  audit: audit.mount,
});

/** @typedef {keyof typeof BASES} BaseKey */

/** The overlays, by the key `overlayKey` gives a route. */
export const OVERLAYS = Object.freeze({
  inbox: inbox.mount,
  drawer: drawer.mount,
  card: card.mount,
  places: places.mount,
  board: board.mount,
  longform: longform.mount,
  control: control.mount,
  guide: guide.mount,
  team: team.mount,
  replay: replay.mount,
  detail: detail.mount,
  chain: chain.mount,
  day: day.mount,
});

/** @typedef {keyof typeof OVERLAYS} OverlayKey */

/** The parts with no route of their own (the plan's section 2.1, "Routes with no hash of their own"): built once with the app, kept across routes. */
export const PARTS = Object.freeze({
  feed: feed.mount,
  settings: settings.mount,
  tour: tour.mount,
  pair: pair.mount,
});

/** @typedef {keyof typeof PARTS} PartKey */

/** The entry gate (SCREEN-1), drawn in place of every base while the page holds no token. */
export const ENTRY = entry.mount;

/** The mount of each object kind's place panel (`#/p/<id>/object/<kind>/<id>`). */
export const OBJECT_MOUNTS = Object.freeze(/** @type {Record<ObjectKind, OverlayKey>} */ ({
  channel: "places", archive: "places", source: "places", reminders: "places",
  board: "board",
  instructions: "longform", "held-files": "longform", routines: "longform", videos: "longform",
}));

/** The overlay of each route that opens one, by the route's name. */
const OVERLAY_OF = Object.freeze(/** @type {Partial<Record<import("../routes.js").RouteName, OverlayKey>>} */ ({
  inbox: "inbox", agent: "drawer", card: "card", control: "control", guide: "guide", team: "team", timelapse: "replay", request: "detail", task: "detail",
  chain: "chain", "agent-decisions": "day",
}));

/**
 * The base of a route at a layout: the audit screen; every route of a phone, which draws the world in the phone layout (SCREEN-26, CW5b: the city too); else the world on a
 * computer, which draws the city and every building of it. The editor's route draws the
 * world (the editor is not offered until the layout read works, flows.md SCREEN-3 regions; under 900 px it is never offered, D-13).
 * @param {Route} route
 * @param {Layout} layout
 * @returns {BaseKey}
 */
export function baseKey(route, layout) {
  if (route.base === "audit") return "audit";
  return layout === "phone" ? "phone" : "world";
}

/**
 * The overlay a route opens over its base, or null when it opens none (the city, the building, the editor, the audit screen).
 * @param {Route} route
 * @returns {OverlayKey | null}
 */
export function overlayKey(route) {
  if (route.name === "object") return route.kind ? OBJECT_MOUNTS[route.kind] : null;
  return OVERLAY_OF[route.name] || null;
}

/**
 * The overlays a computer draws in the frame's narrow right drawer. The decision toasts stand left of an open one (UB-06's `shifted`); the control room's
 * wide drawer places the stack by its own rule (css/screens.css, SCREEN-18), and the bottom panel's tabs (team, replay) open no drawer.
 * @type {ReadonlySet<OverlayKey>}
 */
const NARROW_DRAWERS = new Set(/** @type {OverlayKey[]} */ (["inbox", "drawer", "card", "guide", "detail", "chain", "day", "places", "board", "longform"]));

/**
 * Whether the route opens the narrow right drawer at this layout, so that the toasts stand beside it (never on the phone, whose overlays open in the sheet).
 * @param {Route} route
 * @param {Layout} layout
 * @returns {boolean}
 */
export function besideDrawer(route, layout) {
  const key = overlayKey(route);
  return layout === "desk" && key !== null && NARROW_DRAWERS.has(key);
}
