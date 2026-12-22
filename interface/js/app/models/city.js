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
// Grounding (D-4): the empty city's start line (`startCommand`) comes from the service's `service_start` (G-4, T-rr-23), a field of `GET /projects` that
// today's service does not give; while the answer has none, the empty state draws its sentence with no start command.

import { areasOf, isAccepted } from "./chrome.js";
import { dressFor } from "../dress.js";

/**
 * @typedef {import("../../screens/city_view.js").CityModel} CityModel
 * @typedef {import("../../screens/city_view.js").CityProject} CityProject
 * @typedef {import("../../screens/city_view.js").CityState} CityState
 * @typedef {import("../../blocks/feed.js").PanelModel} PanelModel
 * @typedef {import("./chrome.js").ChromeModel} ChromeModel
 * @typedef {import("./chrome.js").ProjectEntry} ProjectEntry
 * @typedef {import("./chrome.js").ProjectReads} ProjectReads
 * @typedef {import("../mount/index.js").ServiceState} ServiceState
 * @typedef {CityProject & { cols?: number }} CityProjectCols a city project with its building's columns (`cols`, once its agents are read), which the city's plan takes
 */

/** The columns of a building's core (the Reception and the Archive; the control room and the break room): `CORE_COLS` of `office/building/constants.js`, which this pure model does not import (a test holds the two equal). */
const CORE_COLS = 2;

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
 * The city screen's model.
 * `start` is the projects answer's `service_start` (G-4) when it gives one.
 * @param {{ projects: ProjectEntry[], reads?: Record<string, ProjectReads>, service: ServiceState, canvas: boolean, chrome: ChromeModel,
 *   panel: PanelModel, start?: { label?: string, command?: string } | null, clock?: import("../dress.js").DressClock | null, seasons?: boolean }} input
 * @returns {CityModel}
 */
export function cityOf({ projects, reads = {}, service, canvas, chrome, panel, start = null, clock = null, seasons = true }) {
  /** @type {CityModel} */
  const model = {
    state: cityStateOf(service, canvas), projects: cityProjects(projects, reads),
    top: chrome.top, list: chrome.list, toasts: chrome.toasts, controls: chrome.controls, panel, phone: chrome.phone,
  };
  // the city's dress: the season and the default region's festivities from the one calendar (no project language is read here)
  model.dress = dressFor({ clock, language: null, seasons });
  if (start && typeof start.command === "string" && start.command) model.startCommand = start.command;
  return model;
}
