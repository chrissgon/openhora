// @ts-check
// The building's model (SCREEN-3 on a computer, `#/p/<id>` and the base of every overlay of a project): what `building_view.js`'s `set` is given, built
// from the service's answers. Pure: no document, no client, no storage; the building's mount (`mount/building.js`) calls it on every draw with the
// project's answers the read cache holds, the state the shell worked out from them (the plan's section 3.5) and whether the browser draws on a canvas.
//
// The building's states (flows.md SCREEN-3 "States", line 85; package H-4 drew them): the service's state decides first (loading before the list or the
// project's agents answered, the service unreachable, the project not accepted (its `next` command, a 412's, is the terminal toast's), a project the list does not hold);
// then, for a project the service holds and has read, the canvas not available (the line and the twin list in full), no area agent in the configuration
// (the empty state: the Reception, the Archive, the control room and the break room alone, with the dashed markers), or ready.
//
// The world is `js/app/world.js`'s (D-12): built from the project's agents, status and pending decisions whenever its agents answered, so that the band of
// the service unreachable or of a project not accepted stands over the world last read. Its rooms are the default layout's (the art's fixed rooms, whatever
// the stored layout, G-27, holds); its dress is the calendar's (`app/dress.js`) on the clock's day: the runtime's (G-6), else the browser's (`fallbackClock`).

import { PLANNING, areasOf } from "./chrome.js";
import { worldOf } from "../world.js";
import { dressFor, dressWorld, lightOf } from "../dress.js";

/**
 * @typedef {import("../../screens/building_view.js").BuildingModel} BuildingModel
 * @typedef {import("../../screens/building_view.js").BuildingState} BuildingState
 * @typedef {import("../../screens/building_view.js").BuildingWorld} BuildingWorld
 * @typedef {import("../../blocks/world-labels.js").BubbleSetting} BubbleSetting
 * @typedef {import("../../blocks/feed.js").PanelModel} PanelModel
 * @typedef {import("./chrome.js").ChromeModel} ChromeModel
 * @typedef {import("./chrome.js").ProjectEntry} ProjectEntry
 * @typedef {import("./chrome.js").ProjectReads} ProjectReads
 * @typedef {import("../mount/index.js").ServiceState} ServiceState
 */

/**
 * Whether a project's agents hold an area agent (an agent of a room that is not the Reception).
 * @param {ProjectReads | null | undefined} reads
 */
export function hasAreaAgent(reads) {
  const agents = reads && reads.agents && Array.isArray(reads.agents.agents) ? reads.agents.agents : [];
  return areasOf(agents, (reads && reads.configRead) || null).some((room) => !room.reception);
}

/**
 * The building's state. `world` is the project's world, or null while its agents are not read.
 * @param {{ service: ServiceState, world: BuildingWorld | null, canvas: boolean, areas: boolean }} input
 * @returns {BuildingState}
 */
export function buildingStateOf({ service, world, canvas, areas }) {
  const state = service.state;
  if (state === "loading" || state === "unreachable" || state === "not-accepted" || state === "unknown-project") return state;
  // the service holds the project (the shell's `empty` is the city's alone: a building route of an empty service is an unknown project)
  if (!world) return "loading";
  if (!canvas) return "no-canvas";
  return areas ? "ready" : "empty";
}

/**
 * The building screen's model. `entry` is the route's project's entry of the list (null when the list does not hold it); `reads` its answers as the
 * chrome takes them; `setting` the bubbles preference; `seasons` the seasons and holidays preference (off: no dress); `daylight` the day and night preference (the settings block's word: automatic, day or night); `fallbackClock` the clock to use while the service's gives no value.
 * @param {{ entry: ProjectEntry | null, reads?: ProjectReads | null, service: ServiceState, canvas: boolean, setting?: BubbleSetting, chrome: ChromeModel,
 *   panel: PanelModel, seasons?: boolean, daylight?: string, fallbackClock?: import("../dress.js").DressClock | null }} input
 * @returns {BuildingModel}
 */
export function buildingOf({ entry, reads = null, service, canvas, setting = "important", chrome, panel, seasons = true, daylight = "automatic", fallbackClock = null }) {
  const dress = dressFor({ clock: (reads && reads.clock) || fallbackClock, language: reads && reads.configRead ? reads.configRead.language : null, seasons });
  const made = entry ? worldOf({ entry, reads, setting, dress }) : null;
  const dressed = made ? dressWorld(made, dress) : null;
  const world = dressed ? { ...dressed, light: lightOf(daylight, reads && reads.clock, fallbackClock) } : null;
  const state = buildingStateOf({ service, world, canvas, areas: hasAreaAgent(reads) });
  /** @type {BuildingModel} */
  const model = {
    top: chrome.top, list: chrome.list, follow: chrome.follow, rail: chrome.rail, toasts: chrome.toasts, controls: chrome.controls, panel,
    phone: chrome.phone, state,
  };
  if (world) model.world = world;
  return model;
}

/**
 * The first step a person can take in a project, said in its building: with no agent, nothing can be asked, and the way to start is the guide; with a
 * Reception and nothing ever asked (no request, no open decision, both read), writing to it; with a Reception alone otherwise, the guide. Null: nothing to
 * say (or not known yet). `say`: whether the page may write; with no, nobody is invited to.
 * @param {ProjectReads | null | undefined} reads @param {boolean} [say]
 * @returns {{ text: string, link?: string, to?: "guide" | "chat" } | null}
 */
export function inviteOf(reads, say = true) {
  const agents = reads && reads.agents && Array.isArray(reads.agents.agents) ? reads.agents.agents : null;
  if (!agents) return null;
  if (!agents.length) return { text: "This project has no agents yet. You can already add files and instructions.", link: "See how to start", to: "guide" };
  const status = reads && reads.status;
  const pending = reads && reads.pending && Array.isArray(reads.pending.pending) ? reads.pending.pending : status && status.pending;
  const quiet = status && Array.isArray(status.requests) && !status.requests.length && Array.isArray(pending) && !pending.length;
  const reception = agents.some((a) => a.name === PLANNING);
  if (quiet && reception) return say ? { text: "Nothing was asked here yet. Write to Reception what you need.", link: "Write to Reception", to: "chat" } : { text: "Nothing was asked here yet." };
  if (hasAreaAgent(reads)) return null;
  return { text: "This project has only Reception so far. You can already add files and instructions.", link: "See how to start", to: "guide" };
}
