// @ts-check
// The mount of the world base (CITY-WORLD 7.2, CW5a): the city and every building are one world with one camera, so one mount draws `#/`, `#/inbox` and every
// route of a project on a computer; the phone base (`mount/phone.js`) is this same mount with the phone layout's screen (`mountWith`, CW5b).
// It draws the screen with the chrome the shell gives (`ctx.chrome`) and the city's model (`models/city.js`): one building per project of the list, the state the
// shell worked out from the reads (loading, empty, unreachable, not accepted, an unknown project) or the canvas not available, and what the twin list says of each
// building. It reads each accepted project's agents and configuration (the Footprint) for as long as the world is shown, holds the full reads of each interior the
// world shows, prefetches those of the buildings near the view at rest and paints their interiors ahead, and gives the world its interiors' worlds.
// The camera and the route are tied here (6.3): a settle that reads another focus moves the route (a push into the city's zoom-in, a replace between buildings, a
// close out of it), and a route the person opens (a click, Back, a link, the switcher) moves the camera to its project or its agent. An overlay of the focused
// project pins the focus. A click on an agent or a room in an interior opens that project's route (M16). The mount sends no write.
// Also here, from the old building mount, what the other mounts share: the browser's clock, the canvas check, the route's project reads and the world's handlers.
// Grounding (D-4): the empty city draws its sentence with no start command, since the service's start line in the project list (G-4) is not there yet.

import { h } from "../../dom.js";
import { createScreen as createBuildingScreen } from "../../screens/building_view.js";
import { createStore, createWorld } from "../../screens/city_view-world.js";
import { modalOpen } from "../../blocks/world-input.js";
import { agentLook, roomHash } from "../world.js";
import { agentHash, build, buildingHash, cardHash, cityFormOf, focusHash } from "../routes.js";
import { openChat } from "../open-chat.js";
import { worldPainter } from "../city-art.js";
import { createPaintService } from "../paint-service.js";
import { paintPlan, lightOf } from "../dress.js";
import { agentReadsOf, cityOf, interiorOf } from "../models/city.js";
import { hasAreaAgent, inviteOf } from "../models/building.js";
import { inviteCard } from "../../blocks/world-marks.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("./index.js").Reads} Reads
 * @typedef {import("../reads.js").ReadHandle} ReadHandle
 * @typedef {import("../models/chrome.js").ProjectEntry} ProjectEntry
 * @typedef {import("../models/chrome.js").ProjectReads} ProjectReads
 * @typedef {import("../../screens/city_view.js").CityModel} CityModel
 * @typedef {import("../../screens/building_view.js").BuildingModel} BuildingModel
 * @typedef {import("../../screens/building_view.js").BuildingState} BuildingState
 * @typedef {import("../../screens/building_view.js").WorldHandlers} WorldHandlers
 * @typedef {import("../../blocks/world-labels.js").BubbleSetting} BubbleSetting
 */

/**
 * The browser's own clock in the shape of GET /clock (G-6), for the dress while the service gives none. `approximate` is true: it is the browser's day, not
 * the runtime's.
 * @param {Date} [d] the time; the page passes nothing
 * @returns {{ zone: string | null, approximate: boolean, offset_minutes: number, now: string }}
 */
export function browserClock(d = new Date()) {
  return { zone: Intl.DateTimeFormat().resolvedOptions().timeZone || null, approximate: true, offset_minutes: -d.getTimezoneOffset(), now: d.toISOString() };
}

/**
 * Whether the browser draws on a canvas: false when its 2D context is refused (the canvas not available, flows.md SCREEN-2 and SCREEN-3 states). A
 * document with no canvas API at all (a test's fake document) is drawn as one that has it.
 * @param {{ createElement: (tag: string) => unknown } | null} [doc]
 * @returns {boolean}
 */
export function canvasWorks(doc = typeof document === "undefined" ? null : document) {
  if (!doc || typeof doc.createElement !== "function") return true;
  const canvas = /** @type {{ getContext?: unknown }} */ (doc.createElement("canvas"));
  if (!canvas || typeof canvas.getContext !== "function") return true;
  try {
    return Boolean(/** @type {(kind: string) => unknown} */ (canvas.getContext).call(canvas, "2d"));
  } catch (e) {
    return false;
  }
}

/**
 * The reads of a project the world shows (an interior's): its status and agents, and the reads of the routes the service does not have yet that the world draws
 * (the live states, G-21; the doing-now steps, G-24; the configuration's areas and language, G-1; the runtime's clock, G-6, read once for the service; today's feed, G-15,
 * whose message lines drive the agents' hand-overs, ADR-0703), registered when the project changes and let go when it changes again or the mount is disposed.
 * `answers` gives them as the chrome and the world take them, with the cache's pending decisions of the project; a gap read that failed (an older service's 404) is
 * left out, so the world is v1's. With `fixed` (an interior of the world, one set for each mounted interior) the set is that project's, whatever the route says.
 * @param {string | null} [fixed]
 */
export function createProjectReads(fixed = null) {
  /** @type {string | null} */
  let project = null;
  /** @type {Map<string, ReadHandle>} */
  let handles = new Map();

  function release() {
    for (const handle of handles.values()) handle.release();
    handles = new Map();
    project = null;
  }

  return {
    /** Hold the reads of the context's route's project. @param {MountContext} ctx */
    hold(ctx) {
      const id = fixed || ctx.route.project;
      if (id === project) return;
      release();
      if (!id) return;
      project = id;
      handles.set("status", ctx.reads.use({ project: id, read: "status" }, ctx.api.status, id));
      handles.set("agents", ctx.reads.use({ project: id, read: "agents" }, ctx.api.agents, id));
      // the gap reads, when the client has them (a test's stand-in client may not): a read missing leaves the world as v1 drew it
      const api = ctx.api;
      if (typeof api.agentStates === "function") handles.set("agentStates", ctx.reads.use({ project: id, read: "agent-states" }, api.agentStates, id));
      if (typeof api.doingNow === "function") handles.set("doingNow", ctx.reads.use({ project: id, read: "doing-now" }, api.doingNow, id));
      if (typeof api.configRead === "function") handles.set("configRead", ctx.reads.use({ project: id, read: "config-read" }, api.configRead, id));
      if (typeof api.clock === "function") handles.set("clock", ctx.reads.use({ project: null, read: "clock" }, api.clock));
      // today's feed (G-15): its message lines drive the hand-overs (ADR-0703). The same registration as the feed panel's read of today, so one read
      if (typeof api.feedDay === "function") handles.set("feedDay", ctx.reads.use({ project: id, read: "feed-day" }, api.feedDay, id));
    },
    /** The held project's answers, or null when none is held. @param {MountContext} ctx @returns {ProjectReads | null} */
    answers(ctx) {
      if (!project) return null;
      /** @type {ProjectReads} */
      const own = {};
      const pending = ctx.reads.pending(project);
      if (pending && pending.loaded && pending.value) own.pending = /** @type {ProjectReads["pending"]} */ (pending.value);
      if (pending && pending.error && pending.error.status === 412) own.notAccepted = true;
      for (const [name, handle] of handles) {
        const state = handle.state();
        if (state.error && state.error.status === 412) own.notAccepted = true;
        if (state.loaded && state.value) /** @type {Record<string, unknown>} */ (own)[name] = state.value;
      }
      return own;
    },
    release,
  };
}

/** The route's project's entry of the list, or null. @param {MountContext} ctx @returns {ProjectEntry | null} */
export function entryOf(ctx) {
  return ctx.projects.find((p) => p.id === ctx.route.project) || null;
}

/** The bubbles preference. @param {MountContext} ctx @returns {BubbleSetting} */
export function settingOf(ctx) {
  return /** @type {BubbleSetting} */ (ctx.prefs.values().bubbles);
}

/**
 * A building's next step as its card takes it: the sentence and the one link; the link to Reception opens its chat.
 * @param {MountContext} ctx @param {NonNullable<ReturnType<typeof inviteOf>>} invite
 */
function linkOf(ctx, invite) {
  if (!invite.link) return { text: invite.text };
  const project = /** @type {string} */ (ctx.route.project);
  const href = invite.to === "chat" ? agentHash(project, "planning") : build({ name: "guide", project });
  return { text: invite.text, link: { label: invite.link, href, onOpen: () => { if (invite.to === "chat") openChat(ctx, href); else ctx.go(href); } } };
}

/**
 * The world's handlers over the newest context: each opens a route of the route's project.
 * With `fixed` (an interior of the world) they open the routes of that project, whatever the route says (M16).
 * @param {() => MountContext} now @param {string | null} [fixed]
 * @returns {Required<WorldHandlers>}
 */
export function worldHandlers(now, fixed = null) {
  /** @param {(project: string) => string | null} hashOf */
  const open = (hashOf) => {
    const ctx = now();
    const project = fixed || ctx.route.project;
    const hash = project ? hashOf(project) : null;
    if (hash) ctx.go(hash);
  };
  return {
    onRoom: (id) => open((p) => roomHash(p, id)),
    onAgent: (id) => open((p) => agentHash(p, id)),
    onFollow: (id) => open((p) => agentHash(p, id)),
    onCard: (decision) => open((p) => cardHash(p, decision)),
  };
}

/**
 * The projects answer's `service_start` (G-4), or null when it gives none.
 * @param {unknown} answer
 * @returns {{ label?: string, command?: string } | null}
 */
export function startOf(answer) {
  const start = answer && typeof answer === "object" ? /** @type {{ service_start?: unknown }} */ (answer).service_start : null;
  return start && typeof start === "object" ? /** @type {{ label?: string, command?: string }} */ (start) : null;
}

/** The page's one paint service and painter, made at the first world: the pictures it holds stay while the base is mounted again. @type {{ service: ReturnType<typeof createPaintService>, painter: ReturnType<typeof worldPainter> } | null} */
let paint = null;
/** Where the camera last rested below the interior level, kept for the page's life so that the city comes back where it was. @type {{ x: number, y: number, zoom: number } | null} */
let rest = null;
/** The ground tiles' and facades' canvases, kept for the page's life so that a remount repaints nothing (M2). */
const store = createStore();
/** The most interiors whose reads the world holds at once (the ones shown). */
const HELD_MAX = 13;
/** The reads of an interior that a building near the view prefetches (5.1): the ones the Footprint does not hold. [name in the answers, read, client function]. */
const NEAR_READS = /** @type {const} */ ([["status", "status", "status"], ["agentStates", "agent-states", "agentStates"], ["doingNow", "doing-now", "doingNow"], ["feedDay", "feed-day", "feedDay"]]);
/** The names of a route that leave the focus where it is: the building itself, the city and the inbox (6.2); every other is an overlay and pins it. */
const UNPINNED = new Set(["building", "city", "inbox"]);

function paintOf() {
  if (!paint) {
    const service = createPaintService({ worker: typeof Worker !== "undefined" });
    paint = { service, painter: worldPainter(service) };
  }
  return paint;
}

/** What a clock's answer decides of an interior: its local day, its offset and its zone. Its `now` itself moves at every read. @param {any} clock */
const dayOf = (clock) => {
  const at = Date.parse(clock && clock.now);
  return Number.isFinite(at) ? `${new Date(at + (Number(clock.offset_minutes) || 0) * 60000).toISOString().slice(0, 10)}|${clock.offset_minutes}|${clock.zone}` : "";
};

/** The route as the page names it, for telling a move to another route from a draw of the same one. @param {MountContext} ctx */
const routeKey = (ctx) => JSON.stringify(ctx.route);

/**
 * What a layout adds to the world mount (CW5b): its screen, the handlers that screen's blocks call, how a draw of the model reaches that screen, and what a draw depends on besides
 * the model. The desk's is below; the phone base's is in `mount/phone.js`.
 * @typedef {{
 *   screen: (el: HTMLElement, handlers: any, look: any) => { el: HTMLElement, frame: any, set: (model: any) => void },
 *   handlers?: Record<string, unknown>, key?: () => string, update?: (next: MountContext) => void, extra?: Record<string, unknown>,
 *   draw: (given: { screen: any, next: MountContext, model: CityModel, state: BuildingState, place: "city" | "building", route: MountContext["route"],
 *     footprint: Record<string, ProjectReads>, refusedAt: string | null, own: { world: any } | null, el: HTMLElement,
 *     invite: ReturnType<typeof linkOf> | false | null }) => void,
 * }} Host
 * @typedef {{ world: () => ReturnType<typeof createWorld>, ctx: () => MountContext }} HostLink
 */

/** The desk's screen: the building view's frame around the world, drawing the model as the states of 7.5 say. @param {MountContext} _first @param {HostLink} _link @returns {Host} */
function deskHost(_first, _link) {
  return {
    screen: (el, handlers, look) => createBuildingScreen({ layout: "desk", backdrop: () => el, handlers, agentLook: look }),
    draw({ screen, next, model, state, place, refusedAt, own, invite }) {
      const chrome = next.chrome;
      screen.set(/** @type {BuildingModel} */ ({
        top: chrome.top, list: chrome.list, follow: chrome.follow, rail: chrome.rail, toasts: place === "city" ? { ...chrome.toasts, items: [] } : chrome.toasts, controls: chrome.controls, panel: next.panel, phone: chrome.phone,
        state, place, invite, ...(own ? { world: own.world } : {}),
        city: { projects: refusedAt ? model.projects.filter((p) => p.id !== refusedAt) : model.projects, ...(model.startCommand ? { startCommand: model.startCommand } : {}) },
      }));
    },
  };
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  return mountWith(first, deskHost);
}

/**
 * The world base's mount for a layout's host (the desk's, or the phone base's): the reads, the interiors, the route and the camera tied to each other (6.3), and the draw
 * of the model, which the host's screen takes.
 * @param {MountContext} first @param {(first: MountContext, link: HostLink) => Host} makeHost
 * @returns {ReturnType<import("./index.js").Mount>}
 */
export function mountWith(first, makeHost) {
  /** @type {MountContext} */
  let ctx = first;
  const { painter, service } = paintOf();
  /** The interiors the world shows now (awake), as it told the mount last. @type {{ wanted: string[], near: string[] }} */
  let interest = { wanted: [], near: [] };
  /** The buildings near the view, at rest at the half interior level: their reads are prefetched and their interiors painted ahead, until the camera moves (5.1, 5.2). @type {string[]} */
  let ahead = [];
  /** The reads of each interior held: its project's status, agents, states, doing-now and feed. @type {Map<string, ReturnType<typeof createProjectReads>>} */
  const held = new Map();
  /** The worlds made for the interiors, by project, with what they were made from (so that an unchanged answer makes no new world). @type {Map<string, { refs: unknown[], entry: { key: string, world: any } | null }>} */
  const made = new Map();
  /** The route the camera moved (a push, a replace or a close): the route-to-camera sync waits until the route is another one. @type {string | null} */
  let suspended = null;
  /** The route the camera was last tied to (null before the first: a deep link jumps). @type {string | null} */
  let synced = null;
  /** Whether a route has been seen: the first is a jump, the others fly. */
  let seen = false;
  let wasPinned = false;
  let fitted = false;

  /** Whether a project's agents answer holds the agent. @param {string} id @param {string} agent */
  const hasAgentIn = (id, agent) => {
    const own = agents.get(id);
    const answer = own ? /** @type {any} */ (own.state().value) : null;
    return Boolean(answer && Array.isArray(answer.agents) && answer.agents.some((/** @type {any} */ a) => a && a.name === agent));
  };
  const pinned = () => Boolean(ctx.route.project && !UNPINNED.has(ctx.route.name));
  const hooks = {
    onOpen: (/** @type {string} */ id) => ctx.go(buildingHash(id)),
    pinned,
    project: () => ctx.route.project || null,
    onZoomedOut: () => { suspended = routeKey(ctx); ctx.close(); },
    onFocus: (/** @type {string | null} */ id, /** @type {string | null} */ before) => {
      suspended = routeKey(ctx);
      if (id === null) { if (before !== null) ctx.close(cityFormOf(ctx.route)); return; }
      const hasAgent = Boolean(ctx.route.agent && hasAgentIn(id, ctx.route.agent));
      const hash = focusHash(ctx.route, id, hasAgent);
      if (before === null) ctx.go(hash); else ctx.replace(hash);
    },
    onInteriors: (/** @type {{ wanted: string[], near: string[] }} */ next) => { interest = next; update(ctx); },
    onNear: (/** @type {string[]} */ ids) => { ahead = ids; prefetch(ctx, ids); update(ctx); },
    interiorHandlers: (/** @type {string} */ id) => worldHandlers(() => ctx, id),
  };
  const dpr = () => (typeof window !== "undefined" && window.devicePixelRatio) || 1;

  /** @type {ReturnType<typeof createWorld>} */
  let world;
  const host = makeHost(first, { world: () => world, ctx: () => ctx });
  const handlers = {
    ...first.handlers, onOpen: hooks.onOpen,
    controls: { ...(first.handlers && first.handlers.controls), onZoomIn: () => world.zoomBy(1), onZoomOut: () => world.zoomBy(-1), onFit: () => world.fit() },
    follow: {
      ...(first.handlers && first.handlers.follow),
      onRoom: (/** @type {string} */ room) => { if (ctx.route.project) world.showRoom(ctx.route.project, room); },
      onStep: (/** @type {{ room: string }} */ step) => { if (ctx.route.project) world.showRoom(ctx.route.project, step.room); },
    },
    ...host.handlers,
  };

  world = createWorld({ layout: first.layout, hooks, painter, service, dpr, glass: paintPlan.glass, cityRest: rest, store, ...(first.clock ? { clock: first.clock } : {}) });
  /** the city's element: the world and the twin list of the projects, the screen's backdrop */
  const cityEl = h("div", { class: `wb-scr-02-city is-${first.layout}`, "data-state": "ready" }, world.el, world.twinPlace);
  const screen = host.screen(cityEl, handlers, first.agentLook || agentLook);
  world.setMeasure(() => (screen.frame && screen.frame.measure ? screen.frame.measure(world.el) : null));
  const canvas = canvasWorks();
  /** @type {Map<string, ReadHandle>} the agents read of each accepted project */
  const agents = new Map();
  /** @type {Map<string, ReadHandle>} the configuration read of each accepted project (its areas are the building's floors); the same registration as an interior's, so one read */
  const configs = new Map();
  /** @type {string | null} */
  let drawn = null;
  /** @type {string | null} the same without the interiors: what decides a measure */
  let drawnRound = null;
  // the shell's own projects read (the cache holds one entry for it): the world reads its `service_start` (G-4) for the empty state's start line
  const list = typeof first.api.projects === "function" ? first.reads.use({ read: "projects" }, first.api.projects) : null;

  // the service's clock (G-6), the read an interior holds under the same key: the city's dress is the calendar's on its day
  const clock = typeof first.api.clock === "function" ? first.reads.use({ project: null, read: "clock" }, first.api.clock) : null;

  /** Hold the agents of the projects the list holds as accepted, and let the others go. @param {MountContext} next */
  function hold(next) {
    const wanted = new Set(agentReadsOf(next.projects));
    for (const [id, handle] of agents) {
      if (!wanted.has(id)) { handle.release(); agents.delete(id); }
    }
    for (const id of wanted) {
      if (!agents.has(id)) agents.set(id, next.reads.use({ project: id, read: "agents" }, next.api.agents, id));
    }
    for (const [id, handle] of configs) {
      if (!wanted.has(id)) { handle.release(); configs.delete(id); }
    }
    const api = next.api;
    if (typeof api.configRead === "function") {
      for (const id of wanted) {
        if (!configs.has(id)) configs.set(id, next.reads.use({ project: id, read: "config-read" }, api.configRead, id));
      }
    }
  }

  /** Every project's answers as the city reads them: its pending decisions and, when held, its agents. @param {MountContext} next */
  function answers(next) {
    /** @type {Record<string, ProjectReads>} */
    const out = {};
    for (const entry of next.projects) {
      const id = String(entry.id);
      if (entry.problem) { out[id] = {}; continue; }      // a project the service cannot read: nothing read before is drawn
      /** @type {ProjectReads} */
      const own = {};
      const pending = next.reads.pending(id);
      if (pending && pending.loaded && pending.value) own.pending = /** @type {ProjectReads["pending"]} */ (pending.value);
      if (pending && pending.error && pending.error.status === 412) own.notAccepted = true;
      const handle = agents.get(id);
      const state = handle ? handle.state() : null;
      if (state && state.error && state.error.status === 412) own.notAccepted = true;
      if (state && state.loaded && state.value) own.agents = /** @type {ProjectReads["agents"]} */ (state.value);
      const config = configs.get(id);
      const configState = config ? config.state() : null;
      if (configState && configState.error && configState.error.status === 412) own.notAccepted = true;
      if (configState && configState.loaded && configState.value) own.configRead = /** @type {ProjectReads["configRead"]} */ (configState.value);
      out[id] = own;
    }
    return out;
  }

  /** Whether every accepted project's agents and configuration have answered or failed (the first plan never reshuffles). @param {MountContext} next */
  function settled(next) {
    const done = (/** @type {ReadHandle | undefined} */ handle) => {
      if (!handle) return true;
      const state = handle.state();
      return Boolean(state.loaded || state.error);
    };
    return agentReadsOf(next.projects).every((id) => done(agents.get(id)) && done(configs.get(id)));
  }

  /** Hold the reads of the interiors shown, and let the others go (those asleep are let go: m13). @param {MountContext} next */
  function holdInteriors(next) {
    const ids = [...new Set(interest.wanted)].slice(0, HELD_MAX);
    const accepted = new Set(agentReadsOf(next.projects));
    for (const [id, reads] of held) if (!ids.includes(id) || !accepted.has(id)) { reads.release(); held.delete(id); made.delete(id); }
    for (const id of ids) {
      if (!accepted.has(id)) continue;
      let reads = held.get(id);
      if (!reads) held.set(id, (reads = createProjectReads(id)));
      reads.hold(next);
    }
  }

  /**
   * Prefetch the reads of the buildings near the view (5.1): at rest at the half interior level, once per rest, a parked read that a registration of the interior draws at
   * once. Never held, so a later reload of the watcher asks nothing for them (R2-m11).
   * @param {MountContext} next @param {string[]} ids
   */
  function prefetch(next, ids) {
    if (typeof next.reads.prefetch !== "function") return;
    const accepted = new Set(agentReadsOf(next.projects));
    for (const id of ids) {
      if (!accepted.has(id) || interest.wanted.includes(id)) continue;
      for (const [, read, fn] of NEAR_READS) {
        const call = /** @type {any} */ (next.api)[fn];
        if (typeof call === "function") next.reads.prefetch({ project: id, read }, call, id);
      }
    }
  }

  /**
   * The answers of a building near the view, from its parked reads (a registration made and let go at once reads nothing the cache holds current) and the Footprint's.
   * @param {MountContext} next @param {string} id @param {ProjectReads} footprint
   * @returns {ProjectReads}
   */
  function peeked(next, id, footprint) {
    /** @type {ProjectReads} */
    const own = { ...footprint };
    for (const [name, read, fn] of NEAR_READS) {
      const call = /** @type {any} */ (next.api)[fn];
      if (typeof call !== "function" || typeof next.reads.peek !== "function") continue;
      const state = next.reads.peek({ project: id, read }, id);
      if (!state) continue;
      if (state.error && state.error.status === 412) own.notAccepted = true;
      if (state.loaded && state.value) /** @type {Record<string, unknown>} */ (own)[name] = state.value;
    }
    const read = clock ? clock.state() : null;
    if (read && read.loaded && read.value) /** @type {Record<string, unknown>} */ (own).clock = read.value;
    return own;
  }

  /** The interiors' worlds for the held ids and the ones near the view. @param {MountContext} next @param {{ mode: "auto" | "day" | "night", offset: number | null }} light @param {Record<string, ProjectReads>} footprint */
  function interiorsOf(next, light, footprint) {
    /** @type {Record<string, { key: string, world: any, ahead?: boolean }>} */
    const out = {};
    const setting = settingOf(next);
    const seasons = next.prefs.values().seasons !== false;
    const daylight = next.prefs.values().daylight;
    /** @param {string} id @param {ProjectReads | null} own @param {boolean} isAhead */
    const one = (id, own, isAhead) => {
      const entry = next.projects.find((p) => p.id === id);
      if (!own || !entry) return;
      // the clock is read again every 30 s: the day it names holds the entry, not the answer's object (W2-145)
      const { clock: read, ...answers } = /** @type {Record<string, any>} */ (own);
      const refs = [entry, ...Object.values(answers), dayOf(read), setting, seasons, daylight, light.offset];
      const before = made.get(id);
      let made1 = before;
      if (!before || before.refs.length !== refs.length || before.refs.some((r, i) => r !== refs[i])) {
        made1 = { refs, entry: interiorOf({ entry, reads: own, setting, seasons, daylight, fallbackClock: browserClock() }) };
        made.set(id, made1);
      }
      if (made1 && made1.entry) out[id] = { ...made1.entry, ahead: isAhead };
    };
    for (const [id, reads] of held) one(id, reads.answers(next), !interest.wanted.includes(id));
    for (const id of ahead) {
      if (held.has(id) || !footprint[id] || !footprint[id].agents) continue;
      one(id, peeked(next, id, footprint[id]), true);
    }
    return out;
  }

  /**
   * The service's state as the world draws it (7.5): the project list's loading is the world's, the focused project's agents loading is not (its facade stays), and the
   * not accepted and unknown project states are the focus's.
   * @param {MountContext} next @returns {MountContext["service"]}
   */
  function worldService(next) {
    const s = next.service;
    if (s.state === "loading" && next.route.project && next.projects.length) return { state: "ready", command: null, message: null };
    return s;
  }

  /** @param {MountContext} next @param {string} cityState @param {Record<string, ProjectReads>} footprint @returns {BuildingState} */
  function stateOf(next, cityState, footprint) {
    const s = next.service.state;
    if (s === "unreachable") return "unreachable";
    if (s === "unknown-project") return "unknown-project";
    if (s === "not-accepted") return "not-accepted";
    if (cityState === "empty") return "empty";
    if (cityState === "loading") return "loading";
    if (cityState === "no-canvas") return "no-canvas";
    // the focused building has no agent of an area: its empty state, a state of that building alone (the supervisor's ruling W2-54)
    const own = next.route.project ? footprint[next.route.project] : null;
    if (own && own.agents && !hasAreaAgent(own)) return "empty";
    return "ready";
  }

  /** Tie the camera to the route (6.3): the route's project, or its agent, or the city. @param {MountContext} next */
  function sync(next) {
    const route = next.route;
    const key = routeKey(next);
    if (suspended !== null) { if (key === suspended) return; suspended = null; }
    // the route is the truth only when it changes: a camera the person moved (a button, the wheel, a flight of the camera's own) is left where it is until the route is another
    if (key === synced) return;
    synced = key;
    const target = route.project || null;
    world.select(route.name === "agent" ? route.project : null, route.name === "agent" ? route.agent : null);
    // an unknown project: the camera fits the city and the band shows
    if (next.service.state === "unknown-project") {
      if (!fitted) { fitted = true; world.setFocus(null); world.fit(); }
      return;
    }
    fitted = false;
    // the overlay closed: the pin ends, and on the same project the focus is read where the camera rests (6.2); a focus that changed has told the route. A route that names another place is obeyed.
    const pinnedNow = pinned();
    const unpinned = wasPinned && !pinnedNow;
    wasPinned = pinnedNow;
    if (unpinned && target === world.focus() && world.evaluate()) return;
    // already there, or already on its way: nothing flies (a flight's end makes its target the focus, and an agent's drawer follows the figure by itself)
    const flying = world.flyingTo();
    const animate = seen;
    seen = true;
    if (target === (flying !== undefined ? flying : world.focus())) return;
    if (target === null) world.backToCity();
    else if (route.name === "agent" && route.agent) world.flyTo({ kind: "agent", project: target, agent: route.agent }, { animate });
    else world.flyTo({ kind: "building", id: target }, { animate });
  }

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    if (host.update) host.update(next);
    hold(next);
    holdInteriors(next);
    const read = (clock && clock.state().loaded && clock.state().value) || browserClock();
    const light = lightOf(next.prefs.values().daylight, read, browserClock());
    const footprint = answers(next);
    const route = next.route;
    /** @type {CityModel} */
    const model = cityOf({
      projects: next.projects, reads: footprint, service: worldService(next), canvas, chrome: next.chrome, panel: next.panel,
      start: list ? startOf(list.state().value) : null,
      clock: read, seasons: next.prefs.values().seasons !== false, settled: settled(next), interiors: interiorsOf(next, light, footprint), light,
    });
    const place = route.project ? "building" : "city";
    const state = stateOf(next, model.state, footprint);
    // the next step of the focused building, when its state leaves room for it (never over the city, which speaks of no project)
    const focused = route.project ? held.get(route.project) : null;
    // Reception's drawer is where its step leads: with it open, no card says it again (false: not even the empty state's own sentence)
    const atReception = route.name === "agent" && route.agent === "planning";
    const step = route.project && !atReception && (state === "ready" || state === "empty")
      ? inviteOf({ ...footprint[route.project], ...(focused ? focused.answers(next) : {}) }, next.can("say")) : null;
    const invite = atReception ? false : step ? linkOf(next, step) : null;
    // what decides a draw: the model without the plan and the worlds themselves (their keys stand for them, m14)
    const round = JSON.stringify({
      ...model, plan: model.plan ? model.plan.key : null, interiors: null,
      place, state, invite, follow: next.chrome.follow, rail: next.chrome.rail, host: host.key ? host.key() : "",
    });
    const key = `${round}|${Object.entries(model.interiors || {}).map(([id, e]) => `${id}:${e.key}|${e.ahead ? 1 : 0}`).join(",")}`;
    if (key !== drawn) {
      drawn = key;
      const showing = model.state === "ready" || model.state === "unreachable";
      cityEl.setAttribute("data-state", model.state);
      if (model.dress) cityEl.setAttribute("data-dress", model.dress); else cityEl.removeAttribute("data-dress");
      world.set({
        plan: showing && model.plan ? model.plan : null, dress: model.dress || null, facades: model.facades || {}, interiors: model.interiors || {},
        projects: model.projects, ...(model.light ? { light: model.light } : {}),
      });
      world.twinPlace.hidden = !showing;
      // the canvas refused at a building: its twin lists the focused building's rooms and agents, and the other projects follow
      const refusedAt = place === "building" && state === "no-canvas" ? route.project : null;
      const refusedEntry = refusedAt ? next.projects.find((p) => p.id === refusedAt) : null;
      const own = refusedAt && refusedEntry ? interiorOf({ entry: refusedEntry, reads: footprint[refusedAt] || null,
        setting: settingOf(next), seasons: next.prefs.values().seasons !== false, daylight: next.prefs.values().daylight, fallbackClock: browserClock() }) : null;
      host.draw({ screen, next, model, state, place, route, footprint, refusedAt, own, invite, el: cityEl });
      // measured again only when what stands round the world changed: an interior that came (asked for in the world's own frame) moves no panel (Z13)
      if (round !== drawnRound) { drawnRound = round; world.reframe(); }
    }
    const dim = state === "not-accepted" ? route.project : null;
    world.setDim(dim);
    if (dim) cityEl.setAttribute("data-dim", dim); else cityEl.removeAttribute("data-dim");
    sync(next);
  }

  function dispose() {
    if (list) list.release();
    if (clock) clock.release();
    for (const handle of agents.values()) handle.release();
    agents.clear();
    for (const handle of configs.values()) handle.release();
    configs.clear();
    for (const reads of held.values()) reads.release();
    held.clear();
    rest = world.control.cityRest();
    world.dispose();
    screen.frame.destroy();     // the frame's listeners leave the document with it (the page builds a new frame per base)
  }

  return {
    ...host.extra,
    el: screen.el, frame: screen.frame, update, dispose,
    pulse: () => world.pulse(),
    layers: () => (world.followingKey() !== null ? [{ kind: "follow" }] : []),
    escape: (/** @type {{ step: string }} */ step) => (step.step === "follow" ? world.unfollow() : false),
    camera: {
      follow: (/** @type {string} */ project, /** @type {string} */ agent) => world.follow(project, agent),
      // F follows the agent whose drawer is open (REQ-8, not Habblaud's); every other key is keyAction's
      key: (/** @type {any} */ e, /** @type {unknown} */ target) => {
        const t = /** @type {any} */ (target);
        const typing = t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName || ""));
        if ((e.key === "f" || e.key === "F") && !typing && !e.ctrlKey && !e.metaKey && !e.altKey && !modalOpen(t || null)) {
          const route = ctx.route;
          if (route.name !== "agent" || !route.agent || !route.project) return null;
          world.follow(route.project, route.agent);
          return { follow: route.agent };
        }
        return world.keyPress(e, target);
      },
      holds: (/** @type {unknown} */ node) => node === world.el,
      remeasure: () => world.reframe(),
      /** what the world shows now (the fade, the level, the counts): a test reads it */
      stats: () => world.stats(),
      /** fly the camera to a building, an agent or the city @param {import("../../office/camera-control.js").HomeTarget} target */
      flyTo: (target) => world.flyTo(target),
      /** the project already shown, chosen again, is framed again: no route changes, so `sync` would move nothing (W2-147) */
      reframe: (/** @type {string} */ id) => world.flyTo({ kind: "building", id }),
      /** the room of the route's project, by its id or name; false while there is no project or its building is not ready (the tour, 7.2) */
      showRoom: (/** @type {string} */ room) => Boolean(ctx.route.project) && world.showRoom(/** @type {string} */ (ctx.route.project), room),
      showAgent: (/** @type {string} */ agent) => Boolean(ctx.route.project) && world.showAgent(/** @type {string} */ (ctx.route.project), agent),
    },
  };
}
