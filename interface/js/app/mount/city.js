// @ts-check
// The mount of SCREEN-2, the city (`#/`, `#/city`, and the base of `#/inbox`), on a computer and on a phone. It draws the city screen with the chrome the
// shell gives (`ctx.chrome`) and the city's model (`models/city.js`): one building per project of the list, named as the list names it, the state the
// shell worked out from the reads (loading, empty, unreachable) or the canvas not available, and what the twin list says of each building (its agents and
// whether a decision of it waits). It reads each accepted project's agents and configuration (its areas are the building's floors) for as long as the city is shown, and lets them go when a project leaves the
// list or the city closes; the pending decisions are the read cache's own read of every project. A building opens its project's building (FLOW-1); Try
// again asks one reload of every read. The mount sends no write.
// Grounding (D-4): the empty city draws its sentence with no start command, since the service's start line in the project list (G-4) is not there yet.

import { h } from "../../dom.js";
import { createScreen } from "../../screens/city_view.js";
import { agentLook } from "../world.js";
import { buildingHash } from "../routes.js";
import { agentReadsOf, cityOf } from "../models/city.js";
import { cityPainter } from "../city-art.js";
import { browserClock, canvasWorks } from "./building.js";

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

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  const handlers = { ...first.handlers, onOpen: (/** @type {string} */ id) => ctx.go(buildingHash(id)), onRetry: () => ctx.reload() };
  const screen = createScreen({ layout: first.layout, backdrop: () => h("div"), handlers, agentLook: first.agentLook || agentLook, painter: cityPainter(first.layout) });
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

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    hold(next);
    /** @type {CityModel} */
    const model = cityOf({
      projects: next.projects, reads: answers(next), service: next.service, canvas, address: next.address, chrome: next.chrome, panel: next.panel,
      start: list ? startOf(list.state().value) : null,
      clock: (clock && clock.state().loaded && clock.state().value) || browserClock(), seasons: next.prefs.values().seasons !== false,
    });
    const key = JSON.stringify(model);
    if (key === drawn) return;
    drawn = key;
    screen.set(model);
  }

  function dispose() {
    if (list) list.release();
    if (clock) clock.release();
    for (const handle of agents.values()) handle.release();
    agents.clear();
    for (const handle of configs.values()) handle.release();
    configs.clear();
    screen.frame.destroy();     // the frame's listeners leave the document with it (the page builds a new frame per base)
  }

  return { el: screen.el, frame: screen.frame, update, dispose };
}
