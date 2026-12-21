// @ts-check
// The phone layout's model (SCREEN-26: every building route at 899 px wide or less, D-13): what `phone_layout.js`'s `set` is given, the shell's notice for
// the service's state, and the building drawn in the phone's camera. Pure: no document, no client, no storage; the phone's mount (`mount/phone.js`) calls it
// on every draw.
//
// The phone has no band: the service unreachable is the shell's notice naming the address the page was opened on, and a project not accepted the notice
// with the `next` command a 412 gave, to copy (the plan's section 3.5; `blocks/phone-shell.js` `PhoneNotice`). The notice of a project not accepted waits
// for that command: the shell draws none before a read gave it. The follow bar is drawn only while a request is tracked. The view open over the column (the
// list drawer, the projects, every meter) is the mount's memory, kept across draws and given back here, so that a reload never closes what the person opened.

import { worldOf } from "../world.js";
import { dressFor, dressWorld, lightOf } from "../dress.js";

/**
 * @typedef {import("../../screens/phone_layout.js").PhoneLayoutModel} PhoneLayoutModel
 * @typedef {import("../../screens/phone_layout.js").View} View
 * @typedef {import("../../screens/building_view.js").BuildingWorld} BuildingWorld
 * @typedef {import("../../blocks/phone-shell.js").PhoneNotice} PhoneNotice
 * @typedef {import("../../blocks/world-labels.js").BubbleSetting} BubbleSetting
 * @typedef {import("../../blocks/feed.js").PanelModel} PanelModel
 * @typedef {import("./chrome.js").ChromeModel} ChromeModel
 * @typedef {import("./chrome.js").ProjectEntry} ProjectEntry
 * @typedef {import("./chrome.js").ProjectReads} ProjectReads
 * @typedef {import("../mount/index.js").ServiceState} ServiceState
 */

/**
 * The shell's notice for the service's state, or none.
 * @param {ServiceState} service @param {string} address the page's `host:port`
 * @returns {PhoneNotice | null}
 */
export function noticeOf(service, address) {
  if (service.state === "unreachable") return { kind: "unreachable", address };
  if (service.state === "not-accepted" && service.command) return { kind: "not-accepted", command: service.command };
  return null;
}

/**
 * The phone layout's model, the notice and the world: the route's project's (`entry`, null when the list does not hold it) once its agents answered, else
 * null, and the mount then draws no world (never another project's).
 * @param {{ entry: ProjectEntry | null, reads?: ProjectReads | null, service: ServiceState, address: string, setting?: BubbleSetting, view?: View,
 *   chrome: ChromeModel, panel: PanelModel, seasons?: boolean, daylight?: string, fallbackClock?: import("../dress.js").DressClock | null }} input
 * @returns {{ model: PhoneLayoutModel, notice: PhoneNotice | null, world: BuildingWorld | null }}
 */
export function phoneOf({ entry, reads = null, service, address, setting = "important", view = "default", chrome, panel, seasons = true, daylight = "automatic", fallbackClock = null }) {
  const dress = dressFor({ clock: (reads && reads.clock) || fallbackClock, language: reads && reads.configRead ? reads.configRead.language : null, seasons });
  /** @type {PhoneLayoutModel} */
  const model = {
    phone: chrome.phone, follow: chrome.follow.request ? chrome.follow : null, rail: chrome.rail, toasts: chrome.toasts, panel, list: chrome.list,
    view,
  };
  const dressed = entry ? dressWorld(worldOf({ entry, reads, setting, dress }), dress) : null;
  return { model, notice: noticeOf(service, address), world: dressed ? { ...dressed, light: lightOf(daylight, reads && reads.clock, fallbackClock) } : null };
}
