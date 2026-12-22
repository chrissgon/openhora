// @ts-check
// The mount of SCREEN-3, the building on a computer (`#/p/<id>` and the base of every overlay of a project; the editor's route draws it until the layout
// read lands, G-27). It draws the building screen with the chrome the shell gives (`ctx.chrome`), the building's world (`js/app/world.js`, D-12) over the
// project's agents, status and pending decisions, and the building's state (`models/building.js`): the service's (the plan's section 3.5: loading, the
// service unreachable, not accepted, an unknown project; the first two notices are the terminal toast's), then the canvas not available, no area agent, or ready.
// The world's handlers open routes: a room's tab, or its twin entry, the room's board, the Archive panel or the control room (`roomHash`; the break room
// opens nothing); a figure, or its entry, the agent's drawer; a double-click on a figure (follow) the same drawer, the owl's raised wing the Reception's oldest decision (its card).
// The camera (WP-7, Habblaud's, ported) pans, zooms by whole steps, fits and follows a figure; the floating group, the follow bar's room chips and steps, and the page's keys reach it here.
// Try again asks one reload of every read. The mount sends no write. It holds the route's project's status and agents for as long as it shows that
// project (the read cache shares them with the shell's chrome), and the pending decisions are the cache's own read of every project.

import { createBuildingWorld, createScreen } from "../../screens/building_view.js";
import { modalOpen } from "../../blocks/world-input.js";
import { agentLook, roomHash } from "../world.js";
import { paintPlan } from "../dress.js";
import { agentHash, cardHash } from "../routes.js";
import { buildingOf } from "../models/building.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("./index.js").Reads} Reads
 * @typedef {import("../reads.js").ReadHandle} ReadHandle
 * @typedef {import("../models/chrome.js").ProjectEntry} ProjectEntry
 * @typedef {import("../models/chrome.js").ProjectReads} ProjectReads
 * @typedef {import("../../screens/building_view.js").BuildingModel} BuildingModel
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
 * The route's project's reads a building holds: its status and agents, and the reads of the routes the service does not have yet that the world draws
 * (the live states, G-21; the doing-now steps, G-24; the configuration's areas and language, G-1; the runtime's clock, G-6, read once for the service; today's feed, G-15,
 * whose message lines drive the agents' hand-overs, ADR-0703),
 * registered when the route's project changes and let go when it changes again or the mount is disposed. `answers` gives them as the chrome and the world
 * take them, with the cache's pending decisions of the project; a gap read that failed (an older service's 404) is left out, so the world is v1's.
 * With `fixed` (the city's world, one set for each mounted interior) the set is that project's, whatever the route says.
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
 * The world's handlers over the newest context: each opens a route of the route's project.
 * With `fixed` (an interior of the city's world) they open the routes of that project, whatever the route says.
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

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  const world = worldHandlers(() => ctx);
  /** the building views made: each is woken when the page has put the element in place (and when it comes back from away) @type {ReturnType<typeof createBuildingWorld>[]} */
  const views = [];
  const cam = () => views[0] || null;
  const backdrop = (/** @type {import("../../screens/frame.js").Layout} */ layout) => {
    const made = createBuildingWorld({ layout, paint: paintPlan, handlers: world });
    views.push(made);
    return made.el;
  };
  const handlers = {
    ...first.handlers, world,
    controls: { ...(first.handlers && first.handlers.controls), onZoomIn: () => cam()?.zoomBy(1), onZoomOut: () => cam()?.zoomBy(-1), onFit: () => cam()?.fit() },
    follow: { ...(first.handlers && first.handlers.follow), onRoom: (/** @type {string} */ room) => { cam()?.showRoom(room); },
      onStep: (/** @type {{ room: string }} */ step) => { cam()?.showRoom(step.room); } },
  };
  const screen = createScreen({ layout: "desk", backdrop, handlers, agentLook: first.agentLook || agentLook });
  for (const view of views) view.setMeasure(() => (screen.frame && screen.frame.measure ? screen.frame.measure(view.el) : null));
  if (first.from === "city" && views[0]) views[0].moveIn();
  const held = createProjectReads();
  const canvas = canvasWorks();
  /** @type {string | null} the model last drawn: a draw that changes nothing is not drawn again (the world is painted once per change) */
  let drawn = null;

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    held.hold(next);
    /** @type {BuildingModel} */
    const model = buildingOf({
      entry: entryOf(next), reads: held.answers(next), service: next.service, canvas, setting: settingOf(next), chrome: next.chrome, panel: next.panel,
      seasons: next.prefs.values().seasons !== false, daylight: next.prefs.values().daylight, fallbackClock: browserClock(),
    });
    const key = JSON.stringify(model);
    if (key !== drawn) {
      drawn = key;
      screen.set(model);
    }
    for (const view of views) { view.select(next.route.name === "agent" ? next.route.agent || null : null); view.reframe(); }
    // after the screen took its parts away or back: a view whose host came late, or returned from away, starts its loops again
    for (const view of views) view.wake();
  }

  // disposed, the frame's listeners leave the document with it (the page builds a new frame per base)
  return {
    el: screen.el, frame: screen.frame, update,
    dispose() { for (const view of views) view.dispose(); held.release(); screen.frame.destroy(); },
    pulse: () => { for (const view of views) view.pulse(); },
    layers: () => (cam() && cam().following() !== null ? [{ kind: "follow" }] : []),
    escape: (/** @type {{ step: string }} */ step) => (step.step === "follow" && cam() ? cam().unfollow() : false),
    camera: {
      follow: (/** @type {string} */ agent) => cam()?.follow(agent),
      // F follows the agent whose drawer is open (REQ-8, not Habblaud's); every other key is keyAction's
      key: (/** @type {any} */ e, /** @type {unknown} */ target) => {
        const t = /** @type {any} */ (target);
        const typing = t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName || ""));
        if ((e.key === "f" || e.key === "F") && !typing && !e.ctrlKey && !e.metaKey && !e.altKey && !modalOpen(t || null)) {
          if (ctx.route.name !== "agent" || !ctx.route.agent || !cam()) return null;
          cam().follow(ctx.route.agent);
          return { follow: ctx.route.agent };
        }
        return cam() ? cam().key(e, target) : null;
      },
      holds: (/** @type {unknown} */ node) => Boolean(cam() && node === cam().el),
      remeasure: () => { for (const view of views) view.reframe(); },
      showRoom: (/** @type {string} */ room) => (cam() ? cam().showRoom(room) : false),
      showAgent: (/** @type {string} */ agent) => (cam() ? cam().showAgent(agent) : false),
    },
  };
}
