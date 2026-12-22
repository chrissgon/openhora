// @ts-check
// The city's model (SCREEN-2, `#/`, `#/city`, and the base of `#/inbox`): what `city_view.js`'s `set` is given, built from the service's answers. Pure: no
// document, no client, no storage; the city's mount (`mount/city.js`) calls it on every draw with the answers the read cache holds and the state the shell
// worked out (the plan's section 3.5).
//
// One building per project of `GET /projects`, in the list's order and named as the list names it (flows.md SCREEN-2). What the twin list says of a
// building when the picture cannot be drawn (the canvas not available): its agents, counted from the project's `agents` answer, and whether a decision of
// it waits for the person, from its `pending` answer (or, before that is read, the list's own `open_pending`). A project whose configuration is not
// accepted is not read: its agents answer 412, so the twin list says nothing of them (D-4: never an invented figure).
//
// The world (CITY-WORLD, CW4): the model also holds the city's plan (null until every accepted project's Footprint read has answered or failed, so that the first
// view never reshuffles), its decor, the facades' data (the seed, the storeys, the bays and the bays lit at night, and the rooms each bay stands in) and the
// interiors the mount made worlds for, each with its key (the plan's key and a hash of the reads it was made from), never a JSON copy of the world (m14).
//
// Grounding (D-4): the empty city's start line (`startCommand`) comes from the service's `service_start` (G-4, T-rr-23), a field of `GET /projects` that
// today's service does not give; while the answer has none, the empty state draws its sentence with no start command.

import { areasOf, isAccepted } from "./chrome.js";
import { dressFor, dressWorld, lightOf } from "../dress.js";
import { worldOf } from "../world.js";
import { cityPlan } from "../../office/city/plan.js";
import { cityDecor } from "../../office/city/compose.js";
import { BUILDING, facadeMetrics, litBaysOf } from "../../office/art/city/facade.js";
import { hash32 } from "../../office/art/core/rng.js";
import { fnv1a32 } from "../../office/hash.js";

/**
 * @typedef {import("../../screens/city_view.js").CityModel} CityModel
 * @typedef {import("../../screens/city_view.js").CityProject} CityProject
 * @typedef {import("../../screens/city_view.js").CityState} CityState
 * @typedef {import("../../screens/city_view.js").FacadeData} FacadeData
 * @typedef {import("../../blocks/feed.js").PanelModel} PanelModel
 * @typedef {import("./chrome.js").ChromeModel} ChromeModel
 * @typedef {import("./chrome.js").ProjectEntry} ProjectEntry
 * @typedef {import("./chrome.js").ProjectReads} ProjectReads
 * @typedef {import("../mount/index.js").ServiceState} ServiceState
 * @typedef {CityProject & { cols?: number }} CityProjectCols a city project with its building's columns (`cols`, once its agents are read), which the city's plan takes
 */

/** The columns of a building's core (the Reception and the Archive; the control room and the break room): `CORE_COLS` of `office/building/constants.js`, which this pure model does not import (a test holds the two equal). */
const CORE_COLS = 2;

/** The last plan made, by what decides it (the list's ids and columns): the same object while they stay, so that the painter's memoised tile keys hold. @type {{ sig: string, plan: import("../../office/city/plan.js").CityPlan } | null} */
let lastPlan = null;
/** The last decor made, by the plan and the dress. @type {{ plan: import("../../office/city/plan.js").CityPlan, dress: string | null, decor: import("../../office/city/plan.js").DecorItem[] } | null} */
let lastDecor = null;

/**
 * The city's plan for the projects' columns, the same object while the list and the columns stay.
 * @param {CityProjectCols[]} projects
 */
export function planOf(projects) {
  const sig = projects.map((p) => `${p.id}:${p.cols ?? ""}`).join(",");
  if (!lastPlan || lastPlan.sig !== sig) lastPlan = { sig, plan: cityPlan(projects.map((p) => ({ id: p.id, ...(p.cols !== undefined ? { cols: p.cols } : {}) }))) };
  return lastPlan.plan;
}

/**
 * The decor of a plan for a dress, the same array while the plan and the dress stay.
 * @param {import("../../office/city/plan.js").CityPlan} plan @param {string | null} dress
 */
export function decorOf(plan, dress) {
  if (!lastDecor || lastDecor.plan !== plan || lastDecor.dress !== dress) lastDecor = { plan, dress, decor: cityDecor(plan, dress) };
  return lastDecor.decor;
}

/** @template T @param {T[] | null | undefined} list @returns {T[]} */
const listOf = (list) => (Array.isArray(list) ? list : []);

/**
 * The projects whose agents the city reads: those the list holds as accepted. A read of one that answers 412 is kept (its answer is the refusal, and the
 * project counts no agent), so that a refusal never makes the city let the read go and register it again on the next draw.
 * @param {ProjectEntry[]} projects
 * @returns {string[]}
 */
export function agentReadsOf(projects) {
  return listOf(projects).filter((entry) => isAccepted(entry, undefined)).map((entry) => String(entry.id));
}

/**
 * Whether a decision of a project waits for the person: its pending answer when read, else the list's own count, else unknown (left out).
 * @param {ProjectEntry} entry @param {ProjectReads | undefined} own
 * @returns {boolean | undefined}
 */
function waitingOf(entry, own) {
  if (own && own.pending && Array.isArray(own.pending.pending)) return own.pending.pending.length > 0;
  return typeof entry.open_pending === "number" ? entry.open_pending > 0 : undefined;
}

/**
 * The city's buildings: one per project, in the list's order, named as the list names it (its id when it has no name), with its agents counted and its floors (its area rooms, 1 to 4) when
 * the project is accepted and its agents answered, and its waiting signal when known.
 * Each also holds `cols`, the building's columns once its agents are read: the core's two plus one for every two area rooms (the Reception left out), at least one,
 * which is what `planBuilding` counts from the same areas, so `cols * 256` is the interior's width.
 * @param {ProjectEntry[]} projects @param {Record<string, ProjectReads>} [reads]
 * @returns {CityProjectCols[]}
 */
export function cityProjects(projects, reads = {}) {
  return listOf(projects).map((entry) => {
    const own = reads[entry.id];
    /** @type {CityProjectCols} */
    const project = { id: String(entry.id), name: entry.name || String(entry.id) };
    if (isAccepted(entry, own) && own && own.agents && Array.isArray(own.agents.agents)) {
      project.agents = own.agents.agents.length;
      // the building's floors: one per area room (the Reception left out), as the building counts its rooms, 1 to 4
      const areas = areasOf(own.agents.agents, own.configRead || null).filter((r) => !r.reception).length;
      project.floors = Math.max(1, Math.min(4, areas));
      // the building's columns: `planBuilding`'s count from the same areas
      project.cols = CORE_COLS + Math.max(1, Math.ceil(areas / 2));
    }
    const waiting = waitingOf(entry, own);
    if (waiting !== undefined) project.waiting = waiting;
    return project;
  });
}

/**
 * The city's state for the service's and the browser's: loading, empty and unreachable are the service's; the city has no not-accepted and no
 * unknown-project state (a building of a project not accepted is drawn like any other); else the canvas not available, or ready.
 * @param {ServiceState} service @param {boolean} canvas whether the browser draws on a canvas
 * @returns {CityState}
 */
export function cityStateOf(service, canvas) {
  const state = service.state;
  if (state === "loading" || state === "empty" || state === "unreachable") return state;
  return canvas ? "ready" : "no-canvas";
}

/**
 * What the world draws a building's facade from, for each building of the plan (3.6): its seed, floors, agents, width, bays, the y of each storey, the bays lit at
 * night.
 * @param {import("../../office/city/plan.js").CityPlan} plan @param {CityProjectCols[]} projects @param {Record<string, { key: string, world: any }>} interiors
 * @returns {Record<string, FacadeData>}
 */
export function facadesOf(plan, projects, interiors) {
  /** @type {Record<string, FacadeData>} */
  const out = {};
  for (const f of plan.buildings) {
    const own = projects.find((p) => p.id === f.id);
    const floors = (own && own.floors) || 1;
    const agents = (own && own.agents) || 0;
    const seed = hash32(f.id);
    const g = facadeMetrics(f.w, floors);
    out[f.id] = {
      seed, floors, agents, w: f.w, bays: g.bays, storeys: g.storeys, nightBays: litBaysOf(seed, g.bays, agents),
      geo: { h: BUILDING.h, ground: g.ground, bay: BUILDING.bay, winW: BUILDING.winW, winH: BUILDING.winH, doorX: g.doorX, doorW: BUILDING.doorW, yard: g.yard },
    };
  }
  return out;
}

/**
 * A mounted interior's world and its key: the world of the project's building in its own coordinates (origin 0, 0), dressed for the project's language and lit by
 * the day and night setting, and the plan's key with a hash of what it was made from, so that it is kept while those stay (m14). Null while the project's
 * agents are not read (a building with no agents has no interior to show).
 * @param {{ entry: ProjectEntry, reads: ProjectReads | null, setting?: import("../../blocks/world-labels.js").BubbleSetting, seasons?: boolean, daylight?: string,
 *   fallbackClock?: import("../dress.js").DressClock | null }} input
 * @returns {{ key: string, world: import("../../screens/building_view.js").BuildingWorld } | null}
 */
export function interiorOf({ entry, reads, setting = "important", seasons = true, daylight = "automatic", fallbackClock = null }) {
  if (!entry || !reads || !reads.agents || reads.notAccepted) return null;
  const dress = dressFor({ clock: reads.clock || fallbackClock, language: reads.configRead ? reads.configRead.language : null, seasons });
  const made = worldOf({ entry, reads, setting, dress, origin: { x: 0, y: 0 } });
  const dressed = dressWorld(made, dress);
  const world = /** @type {import("../../screens/building_view.js").BuildingWorld} */ ({ ...dressed, light: lightOf(daylight, reads.clock, fallbackClock) });
  const planKey = world.plan ? world.plan.key : "none";
  // the reads signature: a hash of what the world was made from (the answers, the dress, the bubbles and the light), not of the world itself (m14)
  const signature = fnv1a32(JSON.stringify([reads, dress, setting, world.light])).toString(16);
  return { key: `${planKey}|${signature}`, world };
}

/**
 * The city screen's model.
 * `start` is the projects answer's `service_start` (G-4) when it gives one. `settled` says that every accepted project's Footprint read (its agents and its
 * configuration) has answered or failed: until then the plan is null and the city is loading its shape. `interiors` are the worlds the mount made for the
 * buildings in view; `light` is the day and night setting.
 * @param {{ projects: ProjectEntry[], reads?: Record<string, ProjectReads>, service: ServiceState, canvas: boolean, chrome: ChromeModel,
 *   panel: PanelModel, start?: { label?: string, command?: string } | null, clock?: import("../dress.js").DressClock | null, seasons?: boolean,
 *   settled?: boolean, interiors?: Record<string, { key: string, world: import("../../screens/building_view.js").BuildingWorld, ahead?: boolean }>,
 *   light?: { mode: "auto" | "day" | "night", offset: number | null } }} input
 * @returns {CityModel}
 */
export function cityOf({ projects, reads = {}, service, canvas, chrome, panel, start = null, clock = null, seasons = true, settled = true, interiors = {}, light }) {
  const list = cityProjects(projects, reads);
  /** @type {CityModel} */
  const model = {
    state: cityStateOf(service, canvas), projects: list,
    top: chrome.top, list: chrome.list, toasts: chrome.toasts, controls: chrome.controls, panel, phone: chrome.phone,
  };
  // the city's dress: the season and the default region's festivities from the one calendar (no project language is read here)
  model.dress = dressFor({ clock, language: null, seasons });
  model.plan = settled && model.state !== "loading" && model.state !== "empty" && model.state !== "no-canvas" ? planOf(list) : null;
  model.decor = model.plan ? decorOf(model.plan, model.dress) : [];
  model.interiors = interiors;
  model.facades = model.plan ? facadesOf(model.plan, list, interiors) : {};
  if (light) model.light = light;
  if (start && typeof start.command === "string" && start.command) model.startCommand = start.command;
  return model;
}
