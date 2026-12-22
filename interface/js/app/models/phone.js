// @ts-check
// The phone layout's model (SCREEN-26: every route at 899 px wide or less, D-13, with the world of CITY-WORLD behind it): what `phone_layout.js`'s `set` is given, and the shell's
// notice for whether the column is dimmed for the service's state. Pure: no document, no client, no storage; the phone's mount (`mount/phone.js`) calls it on every draw.
//
// The phone has no band: the service unreachable and a project not accepted are the terminal toast, in the toasts place (`models/chrome.js`
// `terminalNoticeOf`, drawn by `blocks/toasts.js`); this model only says that the column is dimmed meanwhile. The follow bar is drawn only while a request is tracked. The view open over the column (the
// list drawer, the projects, every meter) is the mount's memory, kept across draws and given back here, so that a reload never closes what the person opened.
// Away from a project the model has its city form (7.6): the name in the icon bar is "City", the projects are in the drawer, and the follow bar, the agents' row and the
// decision toasts are away, as the city's board draws it (s2-p).

/**
 * @typedef {import("../../screens/phone_layout.js").PhoneLayoutModel} PhoneLayoutModel
 * @typedef {import("../../screens/phone_layout.js").View} View
 * @typedef {import("../../blocks/feed.js").PanelModel} PanelModel
 * @typedef {import("./chrome.js").ChromeModel} ChromeModel
 * @typedef {import("../mount/index.js").ServiceState} ServiceState
 */

/** The name the icon bar shows away from a project. */
export const CITY_TITLE = "City";

/** The agents' row away from a project: none (the shape `chromeOf` gives with no project chosen). */
const NO_RAIL = Object.freeze({ project: "", agents: [], accepted: true, statesRead: true, selected: null });

/**
 * Whether the column is dimmed: the service cannot be reached, or the project is not accepted (with its command or without it).
 * @param {ServiceState} service
 * @returns {boolean}
 */
export function dimmedOf(service) {
  return service.state === "unreachable" || service.state === "not-accepted";
}

/**
 * The phone layout's model and whether it is dimmed. `place` is `"city"` away from a project: the icon bar's title is "City", the list drawer holds the projects, and the follow
 * bar, the rail and the decision toasts are away (only the terminal toast stays).
 * @param {{ place?: "city" | "building", service: ServiceState, view?: View, chrome: ChromeModel, panel: PanelModel }} input
 * @returns {{ model: PhoneLayoutModel, dim: boolean }}
 */
export function phoneOf({ place = "building", service, view = "default", chrome, panel }) {
  const city = place === "city";
  /** @type {PhoneLayoutModel} */
  const model = {
    phone: city ? { ...chrome.phone, selected: null, title: CITY_TITLE } : chrome.phone,
    follow: !city && chrome.follow.request ? chrome.follow : null,
    rail: city ? NO_RAIL : chrome.rail, toasts: city ? { ...chrome.toasts, items: [] } : chrome.toasts, panel, list: chrome.list, view,
  };
  return { model, dim: dimmedOf(service) };
}
