// @ts-check
// The new page's shell (the plan's section 3): `app.html` loads this module and nothing else. It applies the colour mode before the first draw, asks the
// service's token on the entry gate (SCREEN-1) while the page holds none, then opens the route the hash names: one persistent base screen at a time
// (the city, the building, its phone layout under 900 px, the audit screen; D-2), the overlay the route opens over it, and the parts that have no route
// (the bottom panel's feed, the settings popover, the tour, the pairing dialog). Which mount draws what is the registry's (`mount/index.js`); what the
// page reads is the read cache's (`reads.js`), kept current by the watcher (`watch.js`, through the cache) and by every write the page sends.
// The shell owns the frame's chrome: the top bar, the left list, the follow bar, the agent rail and the toasts are drawn from `models/chrome.js` over the
// project list, the chosen project's status, agents and costs (the route's, or on the city the one last chosen in this page's life), the agents of
// the other projects the city holds, and every project's pending decisions, and their handlers open routes, keep the
// preferences and keep the list's tab, search and filters, the request followed and the toasts closed, in memory for the session (agents ASSUMPTION-6).
// It works out the state the service lets the base draw (section 3.5: loading, unreachable, not accepted with the accept command, an unknown project,
// empty) and gives it to the base's mount; a 401 takes the page back to the entry gate with the refusal sentence.
// Routes: every link the page opens goes through `go` (a pushed entry) or `replace`; closing a layer goes to its parent by `layers.js`'s rule (Back
// when the app's own trail says the parent is the entry before, else a replace), and Escape closes one layer per press in world-layout REQ-19's order.
// The layout follows the width: at 899 px or less the phone layout (D-13); a change rebuilds the base and opens the route again.
// Everything the shell touches of the browser comes through `createApp(env)`, so a test drives it with a fake window, document and client; the module
// starts the page by itself only where the page's own element (#app) is there.

import * as realApi from "../api.js";
import { clearToken as realClearToken, getToken as realGetToken } from "../token.js";
import * as layers from "./layers.js";
import * as realPrefs from "./prefs.js";
import { createReads } from "./reads.js";
import * as routes from "./routes.js";
import { createUnsent } from "./unsent.js";
import { agentLook } from "./world.js";
import { PLANNING, agentIdOf, agentRowHash, chromeOf, decisionKey, decisionKeys, isAccepted, keptNotices, nextRequest, placeHash, lateNoticeOf, terminalNoticeOf, trackedRequest } from "./models/chrome.js";
import { CANNOT_BE_READ, waitsAcceptance } from "./models/panel-state.js";
import { openRows } from "./models/card.js";
import { BASES, ENTRY, OVERLAYS, PARTS, baseKey, besideDrawer, overlayKey } from "./mount/index.js";
import { REFUSED } from "./mount/entry.js";

/**
 * @typedef {import("./routes.js").Route} Route
 * @typedef {import("./layers.js").Layer} Layer
 * @typedef {import("./layers.js").Opener} Opener
 * @typedef {import("./layers.js").Trail} Trail
 * @typedef {import("./layers.js").EscapeStep} EscapeStep
 * @typedef {import("./models/chrome.js").ChromeModel} ChromeModel
 * @typedef {import("./models/chrome.js").ProjectEntry} ProjectEntry
 * @typedef {import("./models/chrome.js").ProjectReads} ProjectReads
 * @typedef {import("./models/chrome.js").ProjectsAnswer} ProjectsAnswer
 * @typedef {import("./models/chrome.js").StatusAnswer} StatusAnswer
 * @typedef {import("./mount/index.js").Mount} Mount
 * @typedef {import("./mount/index.js").Mounted} Mounted
 * @typedef {import("./mount/index.js").MountContext} MountContext
 * @typedef {import("./mount/index.js").ServiceState} ServiceState
 * @typedef {import("./mount/index.js").BaseKey} BaseKey
 * @typedef {import("./mount/index.js").OverlayKey} OverlayKey
 * @typedef {import("./mount/index.js").PartKey} PartKey
 * @typedef {import("./mount/index.js").Layout} Layout
 * @typedef {import("./reads.js").ReadState} ReadState
 * @typedef {import("./reads.js").ReadError} ReadError
 * @typedef {import("./reads.js").ReadHandle} ReadHandle
 * @typedef {import("../blocks/feed.js").PanelModel} PanelModel
 * @typedef {import("../screens/frame.js").FrameHandlers} FrameHandlers
 * @typedef {typeof import("../api.js")} Api
 * @typedef {typeof import("./prefs.js")} Prefs
 */

/**
 * What the shell takes of the browser. `matchMedia` and the listeners are the window's (`popstate` says a Back landed); `location.replace(url)` replaces
 * the current entry with a hash of this page; `history.state` marks the page's first entry; `setTimeout` and `clearTimeout` are the watcher's timers, the
 * search's rest and the end of the wait for a Back.
 * @typedef {{ matches: boolean, addEventListener?: (type: "change", fn: () => void) => void, removeEventListener?: (type: "change", fn: () => void) => void }} MediaLike
 * @typedef {{
 *   location: { hash: string, host?: string, replace: (url: string) => void }, history: { back: () => void, state?: unknown, replaceState?: (state: unknown, unused: string) => void },
 *   matchMedia?: (query: string) => MediaLike, addEventListener: (type: string, fn: (event: any) => void) => void,
 *   removeEventListener: (type: string, fn: (event: any) => void) => void, setTimeout: (fn: () => void, ms: number) => unknown,
 *   clearTimeout: (id: any) => void,
 * }} AppWindow
 * @typedef {{ hidden: boolean, activeElement: Element | null, addEventListener: (type: string, fn: (event: any) => void) => void,
 *   removeEventListener: (type: string, fn: (event: any) => void) => void }} AppDocument
 * @typedef {{ bases?: Partial<Record<BaseKey, Mount>>, overlays?: Partial<Record<OverlayKey, Mount>>, parts?: Partial<Record<PartKey, Mount>>,
 *   entry?: typeof ENTRY }} MountOverrides
 * @typedef {{
 *   root: HTMLElement, window: AppWindow, document: AppDocument, api?: Api, prefs?: Prefs,
 *   token?: { getToken: () => string | null, clearToken: () => void }, mounts?: MountOverrides, now?: () => number,
 * }} AppEnv
 */

/** The width at which the page draws the phone layout (D-13: 899 px or less). */
export const PHONE_QUERY = "(max-width: 899px)";
/** How long the app keeps a close for a Back to land; after it, closes replace until the Back is seen. */
const BACK_WAIT = 1000;

/** The bottom panel the bases draw when the feed part gives none: closed on its line, the feed's error state (its read is missing, G-15). */
const NO_PANEL = Object.freeze(/** @type {PanelModel} */ ({
  view: "closed", tab: "feed", newCount: 0, feed: { state: "error", days: [], day: "", lines: [] }, team: { items: [], canSend: false },
}));

/** @param {unknown} value @returns {value is Record<string, unknown>} */
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

/**
 * The page's layout for the width: the phone layout when the phone query matches.
 * @param {MediaLike | null | undefined} media
 * @returns {Layout}
 */
export function layoutOf(media) {
  return media && media.matches ? "phone" : "desk";
}

/**
 * The project list of a read of `GET /projects`, or null before it answered (an error with no earlier answer is no list).
 * @param {ReadState | null | undefined} state
 * @returns {ProjectsAnswer | null}
 */
export function projectsAnswerOf(state) {
  if (!state || !state.loaded || !isObject(state.value) || !Array.isArray(state.value.projects)) return null;
  return /** @type {ProjectsAnswer} */ (state.value);
}

/**
 * What the service lets the base draw for a route (the plan's section 3.5), from the reads. `list` is the project list's read; `failure` the error of
 * the last reload that could not reach the service (`reads.failure()`); `errors` the errors of the route's project's reads; `agents` whether the
 * project's agents read answered (or settled).
 * @param {{ route: Route, list: ReadState | null, failure: ReadError | null, errors?: (ReadError | null)[], agents?: boolean }} input
 * @returns {ServiceState}
 */
export function serviceStateOf({ route, list, failure, errors = [], agents = false }) {
  const answer = projectsAnswerOf(list);
  if (failure) return { state: "unreachable", command: null, message: failure.message || null };
  if (!answer) {
    const error = list ? list.error : null;
    if (error && error.status !== 401) return { state: "unreachable", command: null, message: error.message || null };
    return { state: "loading", command: null, message: null };
  }
  const projects = answer.projects || [];
  if (!route.project) return { state: projects.length ? "ready" : "empty", command: null, message: null };
  const entry = projects.find((p) => p.id === route.project);
  if (!entry) return { state: "unknown-project", command: null, message: null };
  // a project the service cannot read: its own sentence, and no command, whatever its reads answered
  if (entry.problem) return { state: "not-accepted", command: null, message: entry.message || CANNOT_BE_READ, problem: true };
  const accepted = Boolean(entry.config && entry.config.accepted);
  // the refusal that gives the command to accept the settings is the one to tell, when there is one
  const refused = errors.find((e) => Boolean(e && e.status === 412 && e.next)) || errors.find((e) => Boolean(e && e.status === 412)) || null;
  if (refused || !accepted) {
    const message = refused ? refused.message : (typeof (/** @type {{ message?: unknown }} */ (entry)).message === "string"
      ? String((/** @type {{ message?: unknown }} */ (entry)).message) : null);
    // `accepted`: listed as accepted and refused without that command, so what a panel could not read is not about acceptance
    return { state: "not-accepted", command: refused && refused.next ? refused.next : null, message, ...(accepted && !refused?.next ? { accepted: true } : {}) };
  }
  return { state: agents ? "ready" : "loading", command: null, message: null };
}

/**
 * The layers a route holds open, for Escape (world-layout REQ-19): the overlay of the route (a drawer content, the control room, the inbox; the team
 * channel; the replay), the audit screen and the edit mode, each closing to its parent route, and the building itself, which goes back to the city.
 * @param {Route} route
 * @returns {Layer[]}
 */
export function routeLayers(route) {
  /** @type {Layer[]} */
  const out = [];
  const parent = routes.parentHash(route);
  if (route.project) out.push({ kind: "building", parent: routes.cityHash() });
  if (parent === null) return out;
  if (route.name === "edit") out.push({ kind: "edit", parent, changed: false });
  else if (route.name === "timelapse") out.push({ kind: "replay", parent });
  else if (route.name === "team") out.push({ kind: "team", parent });
  else if (route.base === "audit") out.push({ kind: "audit", parent });
  else if (route.overlay) out.push({ kind: "drawer", parent });
  return out;
}

/** The names of the bottom panel's handlers, which the shell passes on to the feed part. */
const PANEL_HANDLERS = Object.freeze(["onTab", "onJumpNew", "onHandle", "onDay", "onSearch", "onOpenLine", "onBackToToday", "onRetry", "onCopy", "onErase",
  "onSend"]);

/**
 * The page. `start()` draws the entry gate or the route; `stop()` takes everything away (the reads, the watcher, the listeners). The returned object is
 * what a test looks at.
 * @param {AppEnv} env
 */
export function createApp(env) {
  const { root, window: win, document: doc } = env;
  const api = env.api || realApi;
  const prefs = env.prefs || realPrefs;
  const token = env.token || { getToken: realGetToken, clearToken: realClearToken };
  const overrides = env.mounts || {};
  /** @type {Record<BaseKey, Mount>} */
  const bases = { ...BASES, ...overrides.bases };
  /** @type {Record<OverlayKey, Mount>} */
  const overlays = { ...OVERLAYS, ...overrides.overlays };
  /** @type {Record<PartKey, Mount>} */
  const partMounts = { ...PARTS, ...overrides.parts };
  const entry = overrides.entry || ENTRY;
  const media = typeof win.matchMedia === "function" ? win.matchMedia(PHONE_QUERY) : null;

  /** @type {Layout} */
  let layout = layoutOf(media);
  let route = routes.parse(win.location.hash);
  /** @type {Trail} */
  let trail = layers.startTrail(routes.canonical(win.location.hash));
  /** @type {readonly Opener[]} */
  let openers = Object.freeze([]);
  /** @type {{ el: HTMLElement, dispose: () => void } | null} */
  let gate = null;
  /** @type {ReturnType<typeof createReads> | null} */
  let reads = null;
  /** @type {(() => void) | null} */
  let unsubscribe = null;
  /** @type {ReturnType<ReturnType<typeof createReads>["watch"]> | null} */
  let watcher = null;
  /** @type {string | null} the sentence under the gate's field, kept when the layout redraws the gate */
  let gateError = null;
  /** @type {ReadHandle | null} */
  let projectsHandle = null;
  /** @type {{ project: string | null, handles: Map<string, ReadHandle> }} */
  let projectReads = { project: null, handles: new Map() };
  /** @type {{ key: BaseKey, layout: Layout, mounted: Mounted } | null} */
  let base = null;
  /** The page's clock ticked: the base's view that shows the time checks it. A view that throws never stops the page's reads: it is reported and the clock goes on. */
  const pulse = () => {
    try {
      if (base && base.mounted.pulse) base.mounted.pulse();
    } catch (error) {
      console.error(error);
    }
  };
  /** @type {{ key: OverlayKey, project: string | null, under: Mounted, mounted: Mounted } | null} an overlay is one project's: another project gets a new one */
  let overlay = null;
  /** @type {Partial<Record<PartKey, Mounted>>} */
  let parts = {};
  /** @type {ChromeModel | null} */
  let chrome = null;
  let scheduled = false;
  let started = false;
  let draws = 0;
  // what was typed on a decision's card (`mount/card.js`): kept past `closeApp`, so that the token asked again takes nothing away; in memory only
  const typed = /** @type {Map<string, Record<string, string>>} */ (new Map());
  // what was typed elsewhere and not sent or saved (KEEP-TYPED), kept the same way
  const unsent = createUnsent({ changed: () => schedule() });

  // the chrome's memory for the session (never stored): the list's tab, search, filters and whether it is open, the request followed, the decisions open
  // when the page first read them (they raise no toast) and the toasts the person closed
  const memory = {
    tab: /** @type {"rooms" | "places"} */ ("rooms"), query: "", stateFilters: /** @type {string[]} */ ([]), projectFilters: /** @type {string[]} */ ([]),
    open: true, follow: /** @type {number | null} */ (null), baseline: /** @type {string[] | null} */ (null), closed: new Set(/** @type {string[]} */ ([])),
    // the terminal notices the person closed (TERM-TOAST): forgotten when their state ends, kept in page memory only (decisions NFR-4)
    closedNotices: new Set(/** @type {string[]} */ ([])),
    // the project last chosen in this page's life (decisions REQ-45): the city's counters and list group show it; null before any is chosen
    last: /** @type {string | null} */ (null),
    // the project whose group is open in the list's accordion (agents REQ-58): the shown project's group, until the person presses a header; `shown` is the
    // project the group last followed, so a change of the shown project opens its group in place of the open one
    group: /** @type {string | null} */ (null), shown: /** @type {string | null} */ (null),
  };

  // --- routes ------------------------------------------------------------------------------------------------------------------------------------

  const current = () => routes.canonical(win.location.hash);

  /** Open a route: a pushed entry of the browser's history and of the app's own trail. @param {string} hash */
  function go(hash) {
    const next = routes.canonical(hash);
    if (next === current()) { schedule(); return; }
    if (pending) pending.next = null;
    late = false;
    trail = layers.pushTrail(trail, next);
    write(() => { win.location.hash = next; });
    changed();
  }

  /** Open a route in place of the current one. @param {string} hash */
  function replace(hash) {
    const next = routes.canonical(hash);
    if (pending) pending.next = null;
    trail = layers.replaceTrail(trail, next);
    if (next !== current()) {
      const first = isFirst();
      write(() => win.location.replace(next));
      if (first) markFirst();   // a replaced entry comes without its state
    }
    changed();
  }

  // --- Back, one at a time (W2-140) --------------------------------------------------------------------------------------------------------------
  // `history.back()` lands later: until it does, the trail and the route still say what they said, and a second close would ask for a second Back and
  // could leave the page. So while one is on its way there is never another; the close asked meanwhile is asked again once it has landed. A `popstate`
  // says it landed: `hashchange` cannot, because a `replace` made meanwhile fires its own first.

  /** True while the app writes the location itself: the `popstate` of that write is not a Back landing. */
  let writing = false;
  /** @param {() => void} fn */
  function write(fn) { writing = true; try { fn(); } finally { writing = false; } }

  /** The Back on its way: the parent of the close asked meanwhile, and the timer that ends the wait. */
  let pending = /** @type {{ next: string | null, timer: unknown } | null} */ (null);
  /** True once a wait ended with no `popstate`: that Back may still land, so no other is asked until a `popstate` comes or a `go` moves the route. */
  let late = false;
  function waitOver() {
    const next = pending ? pending.next : null;
    pending = null;
    late = true;
    if (next !== null && next !== current()) replace(next);   // the close kept meanwhile is not lost
  }
  function endWait() {
    if (pending) win.clearTimeout(pending.timer);
    pending = null;
  }

  // the page's first entry carries a mark in its state: a Back from it would leave the page, whatever the trail says is behind
  const isFirst = () => Boolean(/** @type {any} */ (win.history.state)?.wbFirst);
  function markFirst() { if (win.history.replaceState) win.history.replaceState({ wbFirst: true }, ""); }

  /** Go to `parent` the way a close does: Back when the trail's entry before is that parent, else a replace. @param {string} parent */
  function closeTo(parent) {
    if (pending) { pending.next = parent; return; }
    const how = layers.closeTo(trail, parent);
    if (how.how !== "back" || late || isFirst()) { replace(parent); return; }
    pending = { next: null, timer: win.setTimeout(waitOver, BACK_WAIT) };
    win.history.back();
  }

  /**
   * Close the open overlay (or the audit screen, the editor, the building) to its parent route, or to `to` when the layer goes back to the one that
   * opened it (a panel's "Back to <opener>"), by the same rule. @param {unknown} [to]
   */
  function close(to) {
    const parent = typeof to === "string" ? routes.canonical(to) : routes.parentHash(route);
    if (parent !== null) closeTo(parent);
  }

  /** The route moved (a link of the page, or the browser's Back, Forward or address bar): the trail, the opener stack and the drawing follow. */
  function changed() {
    const hash = current();
    trail = layers.seenTrail(trail, hash);
    openers = layers.sync(openers, hash);
    route = routes.parse(win.location.hash);
    schedule();
  }

  // --- the frame's handlers: each reads the shell's state when it is called --------------------------------------------------------------------

  const project = () => route.project;
  const projectIds = () => (reads ? reads.projects().map((p) => String(p.id)) : []);

  /** The project after the one the bar shows (the route's, in the city the last chosen) in the list's order, round; null when there is no other. */
  function nextProject() {
    const ids = projectIds();
    const at = ids.indexOf(project() || memory.last || "");
    // the only project, already shown: there is no other (from anywhere else it is opened; the bars draw the arrow with two projects or more)
    if (ids.length < 2 && ids[0] === project()) return null;
    return ids.length ? ids[(at + 1) % ids.length] : null;
  }

  /**
   * The same place in another project (FLOW-2 step 3): an agent's drawer stays open when the chosen project's agents hold that agent, else its building.
   * The chosen project's `agents` read is asked first (the cache answers at once when it holds it); a route left while it is read is not followed.
   * @param {string} id
   * @returns {Promise<void>}
   */
  async function switchTo(id) {
    const from = route;
    const at = current();
    const name = from.name === "agent" ? from.agent : null;
    // choosing the project already shown frames its building again; from one of its overlays (an agent's drawer, say) it is the choice of the building (W2-147)
    if (from.project === id) {
      if (from.name !== "building") go(routes.buildingHash(id));
      // asked of the mount either way: the focus is this project already, so the route's change alone would move nothing
      if (base && base.mounted.camera && base.mounted.camera.reframe) base.mounted.camera.reframe(id);
      return;
    }
    if (!name || !reads) { go(routes.switchHash(from, id, false)); return; }
    const handle = reads.use({ project: id, read: "agents" }, api.agents, id);
    let has = false;
    try {
      await handle.ready;
      const answer = /** @type {{ agents?: unknown } | null | undefined} */ (handle.state().value);
      has = Boolean(answer && Array.isArray(answer.agents) && answer.agents.some((a) => a && typeof a === "object" && a.name === name));
    } catch (e) {
      has = false;   // the read failed: the chosen project's building opens
    } finally {
      handle.release();
    }
    if (current() !== at) return;
    go(routes.switchHash(from, id, has));
  }

  /** @param {string} key @param {boolean} on @param {string[]} list */
  const toggle = (key, on, list) => (on ? [...new Set([...list, key])] : list.filter((k) => k !== key));

  /** @type {FrameHandlers} */
  const handlers = {
    top: {
      onSwap: () => { const next = nextProject(); if (next) switchTo(next); },
      onChoose: (id) => switchTo(id),
      onAdd: () => {},
      onLeave: () => {},
      meterHref: () => (project() ? routes.controlHash(/** @type {string} */ (project()), "costs") : "#"),
      onInbox: () => go(routes.inboxHash(project())),
      onSettingsChange: (key, value) => setPref(key, value),
      onHelp: () => { const p = project(); if (p) go(routes.guideHash(p)); },
      pairHref: "#",
      onForgetToken: () => { typed.clear(); unsent.forget(); token.clearToken(); showGate(null); },
    },
    list: {
      onBack: () => go(routes.cityHash()),
      onCounter: () => {},
      onTab: (tab) => { memory.tab = tab; schedule(); },
      onSearch: (text) => { memory.query = text; schedule(); },
      onStateFilter: (state, on) => { memory.stateFilters = toggle(state, on, memory.stateFilters); schedule(); },
      onProjectFilter: (id, on) => { memory.projectFilters = toggle(id, on, memory.projectFilters); schedule(); },
      onClear: () => { memory.query = ""; memory.stateFilters = []; memory.projectFilters = []; schedule(); },
      onGroup: (id) => { memory.group = memory.group === id ? null : id; schedule(); },
      onAgent: (name, id) => { memory.group = id; openAgentRow(name, id); },
      onDecision: (name, id) => { memory.group = id; openRowDecision(name, id); },
      onPlace: (id, key) => { memory.group = id; const hash = placeHash(id, key); if (hash) go(hash); else schedule(); },
      onToggleList: () => { memory.open = !memory.open; schedule(); },
    },
    follow: {
      onPrevious: () => followStep(-1),
      onNext: () => followStep(1),
      onRoom: () => {},
      onStep: () => {},
      requestHref: (id) => (project() ? routes.requestHash(/** @type {string} */ (project()), id) : "#"),
    },
    rail: {
      onOpen: (id) => { const p = project(); if (p) go(routes.agentHash(p, id)); },
      agentHref: (id) => (project() ? routes.agentHash(/** @type {string} */ (project()), id) : "#"),
      taskHref: (task) => (project() ? routes.taskHash(/** @type {string} */ (project()), task.number) : "#"),
    },
    toasts: {
      onAnswer: (item) => go(routes.cardHash(item.project, item.id)),
      onClose: (item) => { memory.closed.add(decisionKey(item.project, item.id)); schedule(); },
      // a late refusal dismissed stays at its place with its reason; only its notice goes
      onCloseNotice: (notice) => { if (notice.kind === "late") unsent.seen(notice.of); else memory.closedNotices.add(notice.key); schedule(); },
      onOpenNotice: (notice) => {
        if (notice.kind !== "late") return;
        const { hash, agent, tab } = notice;
        go(hash);
        // as `open-chat.js`: the shell draws in a microtask queued by `go`, before this one
        if (agent && tab) Promise.resolve().then(() => { if (overlay && overlay.mounted.showTab) overlay.mounted.showTab(agent, tab, true); });
      },
      onRetry: () => { if (reads) reads.reload("retry"); },
      agentHref: (agent, id) => routes.agentHash(id, agent),
    },
    controls: {
      onEdit: () => { const p = project(); if (p) go(routes.editHash(p)); },
    },
    panel: Object.fromEntries(PANEL_HANDLERS.map((name) => [name, (/** @type {any[]} */ ...args) => {
      const feed = parts.feed;
      const fn = feed && feed.handlers ? /** @type {Record<string, unknown>} */ (feed.handlers)[name] : undefined;
      if (typeof fn === "function") fn(...args);
    }])),
    phone: {
      onHelp: () => { const p = project(); if (p) go(routes.guideHash(p)); },
      onSettings: () => { const settings = parts.settings; if (settings && settings.open) settings.open(); },
      onNext: () => { const next = nextProject(); if (next) switchTo(next); },
      onChoose: (id) => switchTo(id),
      onInbox: () => go(routes.inboxHash(project())),
    },
  };

  /** A list row's agent: its drawer, in the row's project, which becomes the shown one. @param {string} name @param {string | null} [of] the row's project; the shown one when not given */
  function openAgentRow(name, of = null) {
    const p = of || project();
    if (!p || !chrome) return;
    const hash = agentRowHash(chrome.list.projects, p, name);
    if (hash) go(hash);
  }

  /**
   * A list row's decision count (FLOW-4 step 6, Q-25): the card of that agent's oldest open decision in the chosen project; its drawer when the pending
   * decisions hold none of it (not read yet, or answered meanwhile). @param {string} name the row's name @param {string | null} [of] the row's project; the shown one when not given
   */
  function openRowDecision(name, of = null) {
    const p = of || project();
    if (!p || !chrome || !reads) return;
    const agent = agentIdOf(chrome.list.projects, p, name);
    const pending = reads.pending(p);
    const rows = agent && pending && pending.loaded ? openRows(pending.value) : [];
    const oldest = rows.find((row) => {
      const owner = /** @type {{ agent?: unknown }} */ (row).agent;
      return (typeof owner === "string" && owner ? owner : PLANNING) === agent;
    });
    if (oldest) go(routes.cardHash(p, oldest.id));
    else openAgentRow(name, p);
  }

  /** The follow bar's previous (-1) or next (1) request. @param {1 | -1} delta */
  function followStep(delta) {
    const handle = projectReads.handles.get("status");
    const status = handle ? /** @type {StatusAnswer | null} */ (handle.state().value || null) : null;
    const tracked = trackedRequest(status, memory.follow);
    memory.follow = nextRequest(status, tracked ? tracked.id : null, delta);
    schedule();
  }

  /** A choice of the settings popover: one of the five preferences (the colour mode is applied at once). @param {string} key @param {string | boolean} value */
  function setPref(key, value) {
    if (!(/** @type {readonly string[]} */ (prefs.NAMES)).includes(key)) return;
    const word = prefs.set(/** @type {import("./prefs.js").PrefName} */ (key), value);
    if (key === "mode") prefs.applyMode(word);
    schedule();
  }

  // --- the reads ---------------------------------------------------------------------------------------------------------------------------------

  /**
   * The reads a project's rows need in the list: its status, agents, agent states, doing-now, platforms and configuration (the chrome's row reads;
   * the costs, credentials and live figure are the chosen project's alone). Only the reads the client has.
   * @param {string} id @returns {[string, string, unknown][]}
   */
  const rowReadsOf = (id) => /** @type {[string, string, unknown][]} */ ([["status", "status", api.status], ["agents", "agents", api.agents],
    ["agentStates", "agent-states", api.agentStates], ["doingNow", "doing-now", api.doingNow], ["platforms", "platforms", api.platforms],
    ["configRead", "config-read", api.configRead]]).filter(([, , fn]) => typeof fn === "function" && id);

  /** The most projects whose row reads the list has in flight at once for a search. */
  const GROUP_CAP = 4;
  /**
   * The row reads of the other projects the list needs (agents REQ-58): the open group's at once, and, once a search or a filter has rested, every other
   * project's, started in stages: at most `GROUP_CAP` in flight, each finished read letting the next project's start, each project once. A project read stays
   * held while the search lasts, so its rows stay; all go when the search is cleared. A read a mount (the city's) holds is shared.
   * @type {Map<string, Map<string, { release: () => void, state: () => { loaded?: boolean, error?: unknown } }>>}
   */
  const groupReads = new Map();
  /** @param {string} id */
  function startGroup(id) {
    if (!reads) return;
    const handles = new Map();
    for (const [name, read, fn] of rowReadsOf(id)) handles.set(name, reads.use({ project: id, read }, /** @type {import("./reads.js").ReadFunction} */ (fn), id));
    groupReads.set(id, handles);
  }
  /** Whether a project's agents read is still on its way. @param {string} id */
  function inFlight(id) {
    const handle = (groupReads.get(id) || new Map()).get("agents");
    const state = handle ? handle.state() : null;
    return Boolean(state && !state.loaded && !state.error);
  }
  /** @param {string | null} open the open group's project, when it is not the chosen one @param {string[]} rest the other projects, to be read when `staged` @param {boolean} staged */
  function holdGroups(open, rest, staged) {
    if (!reads) return;
    const keep = new Set([...(open ? [open] : []), ...(staged ? rest : [])]);
    for (const [id, handles] of [...groupReads]) {
      if (keep.has(id) && (id === open || groupReads.has(id))) continue;
      for (const handle of handles.values()) handle.release();
      groupReads.delete(id);
    }
    if (open && !groupReads.has(open)) startGroup(open);
    if (!staged) return;
    let flying = [...groupReads.keys()].filter(inFlight).length;
    for (const id of rest) {
      if (flying >= GROUP_CAP) break;
      if (groupReads.has(id)) continue;
      startGroup(id);
      flying += 1;
    }
  }

  // a search or filter reads the other projects only after it has rested 300 ms: one timer, started by a change, ended by its own firing
  let searchSign = "";
  let searchRested = false;
  /** @type {unknown} */
  let searchTimer = null;
  /** @param {boolean} narrowed @param {string} sign what the search and the filters are now */
  function searchRest(narrowed, sign) {
    if (!narrowed) {
      if (searchTimer !== null) win.clearTimeout(searchTimer);
      searchTimer = null; searchSign = ""; searchRested = false;
      return false;
    }
    if (sign !== searchSign) {
      if (searchTimer !== null) win.clearTimeout(searchTimer);
      searchSign = sign; searchRested = false;
      searchTimer = win.setTimeout(() => { searchTimer = null; searchRested = true; schedule(); }, 300);
    }
    return searchRested;
  }

  /** Hold the route's project's chrome reads (its status, agents and costs, and the gap reads the chrome draws), and let the earlier project's go. @param {string | null} id */
  function holdProject(id) {
    if (!reads || projectReads.project === id) return;
    for (const handle of projectReads.handles.values()) handle.release();
    projectReads = { project: id, handles: new Map() };
    if (!id) return;
    projectReads.handles.set("status", reads.use({ project: id, read: "status" }, api.status, id));
    projectReads.handles.set("agents", reads.use({ project: id, read: "agents" }, api.agents, id));
    projectReads.handles.set("costs", reads.use({ project: id, read: "costs" }, api.costs, id));
    // the chrome's reads of the routes the service does not have yet (the mock rule of api.js): a 404 leaves the part as v1 drew it (models/chrome.js)
    // (each only when the client has it: a test's stand-in client may not)
    for (const [name, read, fn] of /** @type {[string, string, unknown][]} */ ([["agentStates", "agent-states", api.agentStates],
      ["doingNow", "doing-now", api.doingNow], ["platforms", "platforms", api.platforms], ["credentials", "credentials", api.credentials],
      ["live", "live", api.live], ["configRead", "config-read", api.configRead]])) {
      if (typeof fn === "function") projectReads.handles.set(name, reads.use({ project: id, read }, /** @type {import("./reads.js").ReadFunction} */ (fn), id));
    }
  }

  /**
   * Every project's answers as the chrome reads them: the pending decisions of each, the chosen project's status, agents and costs, and the agents of
   * any other project a mount holds now (the city's), so that the list draws each project's rooms the page reads.
   */
  function answers() {
    /** @type {Record<string, ProjectReads>} */
    const out = {};
    if (!reads) return out;
    for (const entry of reads.projects()) {
      const id = String(entry.id);
      // of a project the service cannot read, what was read before is not drawn: the list's entry says what there is to say
      if (entry.problem) { out[id] = {}; continue; }
      const pending = reads.pending(id);
      /** @type {ProjectReads} */
      const own = { pending: pending && pending.loaded ? /** @type {ProjectReads["pending"]} */ (pending.value || null) : null };
      // a 412 of a project listed as accepted speaks of acceptance only with the command that accepts (models/panel-state.js)
      const listed = Boolean(entry.config && /** @type {{ accepted?: unknown }} */ (entry.config).accepted === true);
      /** @param {{ error: ReadError | null } | null | undefined} state */
      const waits = (state) => Boolean(state && state.error && waitsAcceptance(state.error, listed));
      if (waits(pending)) own.notAccepted = true;
      if (id === projectReads.project) {
        for (const [name, handle] of projectReads.handles) {
          const state = handle.state();
          if (waits(state)) own.notAccepted = true;
          if (state.loaded && state.value) /** @type {Record<string, unknown>} */ (own)[name] = state.value;
          else if (name === "agents") own.agentsError = state.error;
        }
      } else if (typeof reads.held === "function") {
        // another project: the rows' reads a group of the list or a mount (the city's) holds
        for (const [name, read] of [["agents", "agents"], ["status", "status"], ["agentStates", "agent-states"], ["doingNow", "doing-now"],
          ["platforms", "platforms"], ["configRead", "config-read"]]) {
          const state = reads.held({ project: id, read }, id);
          if (waits(state)) own.notAccepted = true;
          if (state && state.loaded && state.value) /** @type {Record<string, unknown>} */ (own)[name] = state.value;
        }
      }
      out[id] = own;
    }
    return out;
  }

  /** Whether every accepted project's pending decisions answered: then the decisions open now are the toasts' baseline. @param {ProjectsAnswer} list @param {Record<string, ProjectReads>} own */
  function pendingRead(list, own) {
    return (list.projects || []).every((entry) => {
      if (!isAccepted(entry, own[entry.id])) return true;
      const state = reads ? reads.pending(entry.id) : null;
      return Boolean(state && state.loaded);
    });
  }

  // --- drawing -----------------------------------------------------------------------------------------------------------------------------------

  /** Draw once, after what asked for it (a burst of answers is one draw). */
  function schedule() {
    if (scheduled || !reads) return;
    scheduled = true;
    Promise.resolve().then(() => { scheduled = false; draw(); });
  }

  /** @param {Mounted | null | undefined} mounted */
  const dispose = (mounted) => { if (mounted) mounted.dispose(); };

  function draw() {
    if (!reads || !projectsHandle) return;
    draws += 1;
    route = routes.parse(win.location.hash);
    const list = projectsHandle.state();
    const answer = projectsAnswerOf(list);
    // the chosen project: the route's, or on the city the one last chosen in this page's life while the list still holds it
    const listed = (/** @type {string | null} */ id) => Boolean(id && answer && (answer.projects || []).some((p) => p.id === id));
    if (route.project && listed(route.project)) memory.last = route.project;
    const chosen = route.project || (listed(memory.last) ? memory.last : null);
    holdProject(chosen);
    // the shown project's group opens when the shown project changes, by any way (agents REQ-58)
    if (chosen !== memory.shown) { memory.shown = chosen; memory.group = chosen; }
    const narrowed = Boolean(memory.query.trim() || memory.stateFilters.length || memory.projectFilters.length);
    const rested = searchRest(narrowed, `${memory.query.trim()}|${memory.stateFilters.join()}|${memory.projectFilters.join()}`);
    const others = (answer ? (answer.projects || []).map((p) => String(p.id)) : []).filter((id) => id !== chosen);
    holdGroups(others.includes(String(memory.group)) ? String(memory.group) : null, others, rested);
    const own = answers();
    if (answer && memory.baseline === null && pendingRead(answer, own)) memory.baseline = decisionKeys(answer, own);
    const baseline = memory.baseline === null ? decisionKeys(answer, own) : memory.baseline;
    chrome = chromeOf({
      projects: answer, reads: own, chosen, city: !route.project, unreachable: Boolean(!answer && list.error && list.error.status !== 401),
      memory: {
        tab: memory.tab, query: memory.query, stateFilters: memory.stateFilters, projectFilters: memory.projectFilters, group: memory.group, open: memory.open,
        selected: route.name === "agent" ? route.agent : null, inboxOpen: route.name === "inbox", follow: memory.follow, baseline, closed: memory.closed,
        shifted: besideDrawer(route, layout),
      },
      prefs: prefs.values(),
    });
    const handles = [...projectReads.handles.values()].map((h) => h.state());
    const agents = projectReads.handles.get("agents");
    const service = serviceStateOf({
      route, list, failure: reads.failure(), errors: handles.map((s) => s.error),
      agents: Boolean(agents && agents.state().loaded),
    });
    // the terminal toast: the service's state as a notice in the toasts stack, unless the person closed it (a closed one is forgotten when its state ends)
    memory.closedNotices = keptNotices(memory.closedNotices, { service, projects: answer, reads: own });
    // the service's own state comes first in the stack's one place for a notice; a late refusal waits for it
    const notice = terminalNoticeOf(service, { project: route.project, layout, address: win.location.host || "", closed: memory.closedNotices })
      || lateNoticeOf(unsent.late(), answer);
    chrome = { ...chrome, toasts: { ...chrome.toasts, notice } };
    const feed = parts.feed;
    const panel = feed && feed.panel ? feed.panel() : NO_PANEL;
    /** @param {MountContext["frame"]} frame @returns {MountContext} */
    const ctxOf = (frame) => ({
      route, layout, reads: /** @type {NonNullable<typeof reads>} */ (reads), api, prefs, service, chrome: /** @type {ChromeModel} */ (chrome), panel,
      projects: answer ? answer.projects || [] : [], address: win.location.host || "", frame, handlers, agentLook,
      go, replace, close, reload: () => (reads ? reads.reload("retry") : undefined), typed, unsent,
      can: (op, kind) => Boolean(reads && route.project && reads.can(route.project, op, kind)),
      follow: (project, agent) => { if (base && base.mounted.camera) base.mounted.camera.follow(project, agent); },
      // the tour's hooks (onboarding REQ-35): they only show what is already there
      showRoom: (room) => Boolean(base && base.mounted.camera && base.mounted.camera.showRoom && base.mounted.camera.showRoom(room)),
      showAgent: (agent) => Boolean(base && base.mounted.camera && base.mounted.camera.showAgent && base.mounted.camera.showAgent(agent)),
      setListOpen: (open) => {
        // the phone holds its list drawer in its own view; a computer's list is the chrome's memory
        if (base && base.mounted.showList) {
          const changed = base.mounted.showList(open);
          if (changed) schedule();
          return changed;
        }
        if (memory.open === open) return false;
        memory.open = open;
        schedule();
        return true;
      },
      showTab: (agent, tab, write) => Boolean(overlay && overlay.mounted.showTab && overlay.mounted.showTab(agent, tab, write)),
    });

    const key = baseKey(route, layout);
    if (!base || base.key !== key || base.layout !== layout) {
      if (overlay) dispose(overlay.mounted);
      overlay = null;
      if (base) dispose(base.mounted);
      base = { key, layout, mounted: bases[key](ctxOf(null)) };
      root.replaceChildren(...(base.mounted.el ? [base.mounted.el] : []));
    }
    const ctx = ctxOf(base.mounted.frame || null);
    const drawn = route;
    base.mounted.update(ctx);
    // the camera's focus wrote another route in this draw: the draw it asked for shows it, and no part draws the old one over it
    if (route !== drawn) return;

    const wanted = overlayKey(route);
    if (overlay && (overlay.key !== wanted || overlay.project !== route.project || overlay.under !== base.mounted)) {
      dispose(overlay.mounted);
      overlay = null;
    }
    if (wanted && !overlay) overlay = { key: wanted, project: route.project, under: base.mounted, mounted: overlays[wanted](ctx) };
    if (overlay) overlay.mounted.update(ctx);
    for (const part of Object.values(parts)) if (part) part.update(ctx);
    // after the overlay and the parts are updated: a drawer opened or closed this draw is measured in the same draw (WP-7, review M3)
    if (base && base.mounted.camera) base.mounted.camera.remeasure();
  }

  // --- Escape ------------------------------------------------------------------------------------------------------------------------------------

  /** The mounted controllers, the overlay first: the one whose layer is on top answers a press first. */
  const mounteds = () => /** @type {Mounted[]} */ ([overlay ? overlay.mounted : null, ...Object.values(parts), base ? base.mounted : null].filter(Boolean));

  /**
   * What one press of Escape does now, and do it. Returns the step (for a test).
   * @param {{ key?: string, preventDefault?: () => void, defaultPrevented?: boolean }} event
   * @returns {EscapeStep | null}
   */
  function onKey(event) {
    if (!event || event.key !== "Escape" || event.defaultPrevented || !reads) return null;
    const open = [...routeLayers(route)];
    for (const mounted of mounteds()) if (mounted.layers) open.push(...mounted.layers());
    const draft = layers.keepsEscape(/** @type {any} */ (doc.activeElement));
    const step = layers.escapeStep({ layers: open, openers, hash: current(), draft });
    if (step.step === "none" || step.step === "field") return step;
    if (event.preventDefault) event.preventDefault();
    if (step.step === "held") return step;
    if (step.step === "opener") {
      const popped = layers.popOpener(openers, current());
      openers = popped.openers;
      if (popped.hash) closeTo(popped.hash);
      return step;
    }
    // a step a mount holds (a dialog, a replay, an edit, a follow) is its own to close; the route's own layers close to their parent
    for (const mounted of mounteds()) if (mounted.escape && mounted.escape(step)) return step;
    if (step.hash) closeTo(step.hash);
    return step;
  }

  /**
   * A key for the building's camera (WP-7): Habblaud's key map (world-input.js keyAction) and F, through the mounted base. The event is passed as it is (a
   * real KeyboardEvent's fields are getters: never spread it); the focused element is its target. Returns what was done (for a test).
   * @param {{ key: string, defaultPrevented?: boolean, target?: unknown }} event
   */
  function onCameraKey(event) {
    const cam = base && base.mounted.camera;
    if (!event || event.defaultPrevented || !cam || !reads) return null;
    return cam.key(/** @type {any} */ (event), event.target === undefined ? doc.activeElement : event.target) || null;
  }

  // --- the gate and the app ----------------------------------------------------------------------------------------------------------------------

  /** Take the app away: its reads, its watcher, its mounts. */
  function closeApp() {
    if (pending) late = true;
    endWait();
    if (reads) reads.stop();
    watcher = null;
    if (unsubscribe) unsubscribe();
    unsubscribe = null;
    for (const handle of projectReads.handles.values()) handle.release();
    projectReads = { project: null, handles: new Map() };
    if (projectsHandle) projectsHandle.release();
    projectsHandle = null;
    if (overlay) dispose(overlay.mounted);
    overlay = null;
    if (base) dispose(base.mounted);
    base = null;
    for (const part of Object.values(parts)) dispose(part);
    parts = {};
    reads = null;
    chrome = null;
  }

  /** The entry gate in place of everything, with `error` under its field (the refusal of a token), or none. @param {string | null} error */
  function showGate(error) {
    closeApp();
    if (gate) gate.dispose();
    gateError = error;
    gate = entry({ layout, api, prefs, error, host: win.location.host || undefined, onToken: () => openApp() });
    root.replaceChildren(gate.el);
  }

  /** The page with a token: the read cache, its watcher, the parts, and the route. */
  function openApp() {
    if (gate) gate.dispose();
    gate = null;
    closeApp();
    root.replaceChildren();
    const cache = createReads({ api });
    reads = cache;
    cache.defer();   // what the first draw registers is read by the first reload, not once alone before it and again by it
    projectsHandle = cache.use({ read: "projects" }, api.projects);
    unsubscribe = cache.subscribe(() => schedule());
    /** @type {MountContext} */
    const first = {
      route, layout, reads: cache, api, prefs, service: { state: "loading", command: null, message: null },
      chrome: chromeOf({ projects: null, prefs: prefs.values() }), panel: NO_PANEL, projects: [], address: win.location.host || "", frame: null,
      handlers, agentLook, go, replace, close, reload: () => { cache.reload("retry"); }, can: () => false, typed, unsent,
    };
    for (const name of /** @type {PartKey[]} */ (Object.keys(partMounts))) parts[name] = partMounts[name](first);
    draw();
    // the page has one clock, the watcher's: each of its timers, once it has run, tells the base that shows the time (a hand-off, never a timer of its own)
    const watching = cache.watch({
      hidden: () => Boolean(doc.hidden), setTimer: (fn, ms) => win.setTimeout(() => { fn(); pulse(); }, ms), clearTimer: (id) => win.clearTimeout(id),
      now: env.now || (() => Date.now()),
    });
    watcher = watching;
    // the signal is read first (the baseline), then everything: a write that lands in between is seen by the next read
    watching.start().then(() => { if (reads === cache) cache.reload("start"); });
  }

  // --- the browser's events ----------------------------------------------------------------------------------------------------------------------

  const onHash = () => changed();
  const onPop = () => {
    if (writing) return;
    late = false;
    if (!pending) return;
    const { next } = pending;
    endWait();
    changed();
    if (next !== null && next !== current()) closeTo(next);
  };
  // the tab came back or was hidden: the watcher reads nothing while hidden and reloads once on return
  const onVisibility = () => { if (watcher) watcher.visibilityChanged(); pulse(); };
  const onLayout = () => {
    const next = layoutOf(media);
    if (next === layout) return;
    layout = next;
    if (gate) { showGate(gateError); return; }
    schedule();
  };
  const onKeydown = (/** @type {KeyboardEvent} */ event) => { onKey(event); onCameraKey(event); };
  const onResize = () => { if (base && base.mounted.camera) base.mounted.camera.remeasure(); };

  return {
    /** Draw the page: the colour mode first, then the entry gate or the route. */
    start() {
      if (started) return;
      started = true;
      prefs.applyMode();
      api.onAuthFailure(() => { token.clearToken(); showGate(REFUSED); });
      api.onWrite(() => { if (reads) reads.reload("write"); });
      if (win.history.state == null) markFirst();
      win.addEventListener("hashchange", onHash);
      win.addEventListener("popstate", onPop);
      win.addEventListener("keydown", onKeydown);
      win.addEventListener("resize", onResize);
      doc.addEventListener("visibilitychange", onVisibility);
      if (media && media.addEventListener) media.addEventListener("change", onLayout);
      if (token.getToken()) openApp();
      else showGate(null);
    },
    /** Take everything away. */
    stop() {
      closeApp();
      if (gate) gate.dispose();
      gate = null;
      win.removeEventListener("hashchange", onHash);
      win.removeEventListener("popstate", onPop);
      win.removeEventListener("keydown", onKeydown);
      win.removeEventListener("resize", onResize);
      doc.removeEventListener("visibilitychange", onVisibility);
      if (media && media.removeEventListener) media.removeEventListener("change", onLayout);
      started = false;
    },
    go, replace, close, onKey, onCameraKey, switchTo,
    /** What the page shows now (for a test). */
    state: () => ({
      gate: Boolean(gate), layout, route, base: base ? base.key : null, overlay: overlay ? overlay.key : null, chrome, memory, trail, draws,
      parts: Object.keys(parts),
    }),
    /** Draw now, without waiting for the next draw (for a test). */
    drawNow: () => draw(),
  };
}

// The page: where its own element is there (app.html), the shell starts. A test imports the module over a fake document that has no such element.
const page = typeof document !== "undefined" && typeof document.getElementById === "function" ? document.getElementById("app") : null;
if (page && typeof window !== "undefined") createApp({ root: page, window, document }).start();
