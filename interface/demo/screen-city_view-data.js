// @ts-check
// The fictional data of SCREEN-2, the City view: the three projects of the shared chrome as the city's buildings (Northwind site, Harbor app, Atlas docs,
// each with a decision waiting), and the screen's model in each state its boards list (s2-c, s2-p and UB-11c): the default, loading, one building, empty
// with no project, the service unreachable and the canvas not available. Every model starts from the shared chrome and changes only what the board
// changes. Every name is made up; nothing is fetched.

import { CHROME, PROJECT, PROJECTS } from "./screens-data.js";

/** @typedef {import("../js/screens/city_view.js").CityModel} CityModel */
/** @typedef {import("../js/screens/city_view.js").CityState} CityState */
/** @typedef {import("../js/screens/city_view.js").CityProject} CityProject */

/** The city's projects, in the shared chrome's order, with what the twin list says of each when the picture cannot be drawn. */
/** @type {ReadonlyArray<CityProject>} */
export const CITY_PROJECTS = Object.freeze([
  { ...PROJECTS[0], floors: 3, agents: 4, waiting: true },
  { ...PROJECTS[1], floors: 2, agents: 3, waiting: true },
  { ...PROJECTS[2], floors: 2, agents: 2, waiting: true },
]);

/** The service's start line the empty city shows (UB-11c's words). */
export const START_COMMAND = "openhora serve --project northwind-site";
/** The address the phone's terminal toast names when the service cannot be reached (a documentation address). */
export const ADDRESS = "192.0.2.10:8443";

/** The default: the chrome of the building view without the follow bar and the rail, the world controls without "Edit the office". */
/** @returns {CityModel} */
function base() {
  return {
    state: "ready", projects: [...CITY_PROJECTS], pointed: null, startCommand: START_COMMAND, address: ADDRESS,
    top: CHROME.top, list: CHROME.list, toasts: CHROME.toasts, controls: { canEdit: false }, panel: CHROME.panel, phone: CHROME.phone,
  };
}

/**
 * The screen's model in one of its states.
 * @param {CityState | "one"} state `one`: the default with the one project the service holds
 * @param {"desk" | "phone"} [layout] the terminal toast of the service unreachable: on a computer with Try again, on a phone with the address and no Try again
 * @returns {CityModel}
 */
export function cityModel(state, layout = "desk") {
  const model = base();
  if (state === "loading") {
    return { ...model, state, projects: [],
      top: { ...CHROME.top, inbox: { state: "loading", count: 0 } },
      list: { ...CHROME.list, state: "loading", counters: { rooms: null, agents: null, working: null } },
      toasts: { items: [], closed: [], shifted: false },
      panel: { ...CHROME.panel, newCount: 0, feed: { ...CHROME.panel.feed, state: "loading", lines: [] } },
      phone: { ...CHROME.phone, inbox: { state: "loading", count: 0 } } };
  }
  if (state === "empty") {
    return { ...model, state, projects: [],
      top: { ...CHROME.top, projects: [], selected: null, credentials: [], live: null, notLive: 0, inbox: { state: "ready", count: 0 } },
      list: { ...CHROME.list, projects: [], chosen: null, counters: { rooms: 0, agents: 0, working: 0 } },
      toasts: { items: [], closed: [], shifted: false },
      panel: { ...CHROME.panel, newCount: 0, feed: { ...CHROME.panel.feed, lines: [] } },
      phone: { ...CHROME.phone, projects: [], selected: null, credentials: [], inbox: { state: "ready", count: 0 } } };
  }
  if (state === "one") {
    const only = [CITY_PROJECTS[0]];
    return { ...model, projects: only,
      top: { ...CHROME.top, projects: [PROJECT] },
      list: { ...CHROME.list, projects: [CHROME.list.projects[0]] },
      phone: { ...CHROME.phone, projects: [PROJECT] } };
  }
  if (state === "unreachable") {
    return { ...model, state, toasts: { items: [], closed: [], shifted: false, notice: { key: "unreachable", kind: "unreachable", address: layout === "phone" ? ADDRESS : null, retry: layout !== "phone" } } };
  }
  return { ...model, state };
}
