// @ts-check
// The phone layout's model (SCREEN-26: every building route at 899 px wide or less, D-13): what `phone_layout.js`'s `set` is given, the shell's notice for
// whether the column is dimmed for the service's state, and the building drawn in the phone's camera. Pure: no document, no client, no storage; the phone's mount (`mount/phone.js`) calls it
// on every draw.
//
// The phone has no band: the service unreachable and a project not accepted are the terminal toast, in the toasts place (`models/chrome.js`
// `terminalNoticeOf`, drawn by `blocks/toasts.js`); this model only says that the column is dimmed meanwhile. The follow bar is drawn only while a request is tracked. The view open over the column (the
// list drawer, the projects, every meter) is the mount's memory, kept across draws and given back here, so that a reload never closes what the person opened.

import { worldOf } from "../world.js";
import { dressFor, dressWorld, lightOf } from "../dress.js";

/**
 * @typedef {import("../../screens/phone_layout.js").PhoneLayoutModel} PhoneLayoutModel
 * @typedef {import("../../screens/phone_layout.js").View} View
 * @typedef {import("../../screens/building_view.js").BuildingWorld} BuildingWorld
 * @typedef {import("../../blocks/world-labels.js").BubbleSetting} BubbleSetting
 * @typedef {import("../../blocks/feed.js").PanelModel} PanelModel
 * @typedef {import("./chrome.js").ChromeModel} ChromeModel
 * @typedef {import("./chrome.js").ProjectEntry} ProjectEntry
 * @typedef {import("./chrome.js").ProjectReads} ProjectReads
 * @typedef {import("../mount/index.js").ServiceState} ServiceState
 */

/**
 * Whether the column is dimmed: the service cannot be reached, or the project is not accepted (with its command or without it).
 * @param {ServiceState} service
 * @returns {boolean}
 */
export function dimmedOf(service) {
  return service.state === "unreachable" || service.state === "not-accepted";
}

/**
 * The phone layout's model, whether it is dimmed and the world: the route's project's (`entry`, null when the list does not hold it) once its agents answered, else
 * null, and the mount then draws no world (never another project's).
 * @param {{ entry: ProjectEntry | null, reads?: ProjectReads | null, service: ServiceState, setting?: BubbleSetting, view?: View,
 *   chrome: ChromeModel, panel: PanelModel, seasons?: boolean, daylight?: string, fallbackClock?: import("../dress.js").DressClock | null }} input
 * @returns {{ model: PhoneLayoutModel, dim: boolean, world: BuildingWorld | null }}
 */
export function phoneOf({ entry, reads = null, service, setting = "important", view = "default", chrome, panel, seasons = true, daylight = "automatic", fallbackClock = null }) {
  const dress = dressFor({ clock: (reads && reads.clock) || fallbackClock, language: reads && reads.configRead ? reads.configRead.language : null, seasons });
  /** @type {PhoneLayoutModel} */
  const model = {
    phone: chrome.phone, follow: chrome.follow.request ? chrome.follow : null, rail: chrome.rail, toasts: chrome.toasts, panel, list: chrome.list,
    view,
  };
  const dressed = entry ? dressWorld(worldOf({ entry, reads, setting, dress }), dress) : null;
  return { model, dim: dimmedOf(service), world: dressed ? { ...dressed, light: lightOf(daylight, reads && reads.clock, fallbackClock) } : null };
}
