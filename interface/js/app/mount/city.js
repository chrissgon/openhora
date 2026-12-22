// @ts-check
// The mount of SCREEN-2, the city (`#/`, `#/city`, and the base of `#/inbox`), on a computer and on a phone. It draws the city screen with the chrome the
// shell gives (`ctx.chrome`) and the city's model (`models/city.js`): one building per project of the list, named as the list names it, the state the
// shell worked out from the reads (loading, empty, unreachable) or the canvas not available, and what the twin list says of each building (its agents and
// whether a decision of it waits). It reads each accepted project's agents and configuration (its areas are the building's floors) for as long as the city is shown, and lets them go when a project leaves the
// list or the city closes; the pending decisions are the read cache's own read of every project. A building opens its project's building (FLOW-1); Try
// again asks one reload of every read. The mount sends no write.
// The world (CITY-WORLD, CW4): the city is the one world of the camera. The mount holds the paint service and the painter for the page's life (so that the pictures
// and the camera's rest outlive a visit to a building), holds the reads of each interior the world mounts or paints ahead, and gives the world its interiors' worlds.
// A click on an agent in an interior opens that agent's drawer on its own project's route (M16); the route stays the city's while zoomed in (CW5a ties them).
// Grounding (D-4): the empty city draws its sentence with no start command, since the service's start line in the project list (G-4) is not there yet.

import { h } from "../../dom.js";
import { createScreen } from "../../screens/city_view.js";
import { createStore } from "../../screens/city_view-world.js";
import { agentLook } from "../world.js";
import { buildingHash } from "../routes.js";
import { worldPainter } from "../city-art.js";
import { createPaintService } from "../paint-service.js";
import { paintPlan, lightOf } from "../dress.js";
import { agentReadsOf, cityOf, interiorOf } from "../models/city.js";
import { browserClock, canvasWorks, createProjectReads, settingOf, worldHandlers } from "./building.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../reads.js").ReadHandle} ReadHandle
 * @typedef {import("../models/chrome.js").ProjectReads} ProjectReads
 * @typedef {import("../../screens/city_view.js").CityModel} CityModel
 */

/**
 * The projects answer's `service_start` (G-4), or null when it gives none.
 * @param {unknown} answer
 * @returns {{ label?: string, command?: string } | null}
 */
export function startOf(answer) {
  const start = answer && typeof answer === "object" ? /** @type {{ service_start?: unknown }} */ (answer).service_start : null;
  return start && typeof start === "object" ? /** @type {{ label?: string, command?: string }} */ (start) : null;
}

/** The page's one paint service and painter, made at the first city: the pictures it holds stay while a building is visited. @type {{ service: ReturnType<typeof createPaintService>, painter: ReturnType<typeof worldPainter> } | null} */
let paint = null;
/** Where the camera last rested below the interior level, kept for the page's life so that the city comes back where it was. @type {{ x: number, y: number, zoom: number } | null} */
let rest = null;
/** The ground tiles' and facades' canvases, kept for the page's life so that a Back from a building repaints nothing (M2). */
const store = createStore();
/** The most interiors whose reads the city holds at once (the ones shown and the ones prefetched at rest). */
const HELD_MAX = 13;

function paintOf() {
  if (!paint) {
    const service = createPaintService({ worker: typeof Worker !== "undefined" });
    paint = { service, painter: worldPainter(service) };
  }
  return paint;
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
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
  const handlers = {
    ...first.handlers, onOpen: (/** @type {string} */ id) => ctx.go(buildingHash(id)),
    controls: {
      ...(first.handlers && first.handlers.controls), onZoomIn: () => world.zoomBy(1), onZoomOut: () => world.zoomBy(-1), onFit: () => world.fit(),
    },
    world: {
      onInteriors: (/** @type {{ wanted: string[], near: string[] }} */ next) => { interest = next; update(ctx); },
      onNear: (/** @type {string[]} */ ids) => { ahead = ids; update(ctx); },
      interiorHandlers: (/** @type {string} */ id) => worldHandlers(() => ctx, id),
    },
  };
  const screen = createScreen({
    layout: first.layout, backdrop: () => h("div"), handlers, agentLook: first.agentLook || agentLook, painter, service,
    dpr: () => (typeof window !== "undefined" && window.devicePixelRatio) || 1, glass: paintPlan.glass, cityRest: rest, view: { store },
  });
  const world = screen.city.world;
  world.setMeasure(() => (screen.frame && screen.frame.measure ? screen.frame.measure(world.el) : null));
  const canvas = canvasWorks();
  /** @type {Map<string, ReadHandle>} the agents read of each accepted project */
  const agents = new Map();
  /** @type {Map<string, ReadHandle>} the configuration read of each accepted project (its areas are the building's floors); the same registration as the building's mount, so one read */
  const configs = new Map();
  /** @type {string | null} */
  let drawn = null;
  // the shell's own projects read (the cache holds one entry for it): the city reads its `service_start` (G-4) for the empty state's start line
  const list = typeof first.api.projects === "function" ? first.reads.use({ read: "projects" }, first.api.projects) : null;

  // the service's clock (G-6), the read the building's mount holds under the same key: the city's dress is the calendar's on its day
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

  /** Hold the reads of the interiors shown and of the ones prefetched at rest, and let the others go (those asleep are let go: m13). @param {MountContext} next */
  function holdInteriors(next) {
    const ids = [...new Set([...interest.wanted, ...ahead])].slice(0, HELD_MAX);
    const accepted = new Set(agentReadsOf(next.projects));
    for (const [id, reads] of held) if (!ids.includes(id) || !accepted.has(id)) { reads.release(); held.delete(id); made.delete(id); }
    for (const id of ids) {
      if (!accepted.has(id)) continue;
      let reads = held.get(id);
      if (!reads) held.set(id, (reads = createProjectReads(id)));
      reads.hold(next);
    }
  }

  /** The interiors' worlds for the held ids. @param {MountContext} next @param {{ mode: "auto" | "day" | "night", offset: number | null }} light */
  function interiorsOf(next, light) {
    /** @type {Record<string, { key: string, world: any, ahead?: boolean }>} */
    const out = {};
    const setting = settingOf(next);
    const seasons = next.prefs.values().seasons !== false;
    const daylight = next.prefs.values().daylight;
    for (const [id, reads] of held) {
      const own = reads.answers(next);
      const entry = next.projects.find((p) => p.id === id);
      if (!own || !entry) continue;
      const refs = [entry, ...Object.values(own), setting, seasons, daylight, light.offset];
      const before = made.get(id);
      let made1 = before;
      if (!before || before.refs.length !== refs.length || before.refs.some((r, i) => r !== refs[i])) {
        made1 = { refs, entry: interiorOf({ entry, reads: own, setting, seasons, daylight, fallbackClock: browserClock() }) };
        made.set(id, made1);
      }
      if (made1 && made1.entry) out[id] = { ...made1.entry, ahead: !interest.wanted.includes(id) };
    }
    return out;
  }

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    hold(next);
    holdInteriors(next);
    const read = (clock && clock.state().loaded && clock.state().value) || browserClock();
    const light = lightOf(next.prefs.values().daylight, read, browserClock());
    /** @type {CityModel} */
    const model = cityOf({
      projects: next.projects, reads: answers(next), service: next.service, canvas, chrome: next.chrome, panel: next.panel,
      start: list ? startOf(list.state().value) : null,
      clock: read, seasons: next.prefs.values().seasons !== false, settled: settled(next), interiors: interiorsOf(next, light), light,
    });
    // what decides a draw: the model without the plan, the decor and the worlds themselves (their keys stand for them, m14)
    const key = JSON.stringify({
      ...model, plan: model.plan ? model.plan.key : null, decor: model.decor ? model.decor.length : 0,
      interiors: Object.fromEntries(Object.entries(model.interiors || {}).map(([id, e]) => [id, `${e.key}|${e.ahead ? 1 : 0}`])),
    });
    if (key === drawn) return;
    drawn = key;
    screen.set(model);
    world.reframe();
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
    el: screen.el, frame: screen.frame, update, dispose,
    pulse: () => world.pulse(),
    camera: {
      follow: (/** @type {string} */ _agent) => {},
      key: (/** @type {any} */ e, /** @type {unknown} */ target) => world.keyPress(e, target),
      holds: (/** @type {unknown} */ node) => node === world.el,
      remeasure: () => world.reframe(),
      /** what the world shows now (the fade, the level, the counts): a test reads it */
      stats: () => world.stats(),
      /** fly the camera to a building or an agent (CW5a ties it to the route) @param {import("../../office/camera-control.js").HomeTarget} target */
      flyTo: (target) => world.flyTo(target),
      showRoom: (/** @type {string} */ _room) => false,
      showAgent: (/** @type {string} */ _agent) => false,
    },
  };
}
