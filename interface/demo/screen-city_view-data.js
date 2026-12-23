// @ts-check
// The fictional data of SCREEN-2, the City view: the three projects of the shared chrome as the city's buildings (Northwind site, Harbor app, Atlas docs,
// each with a decision waiting), and the screen's model in each state its boards list (s2-c, s2-p and UB-11c): the default, loading, one building, empty
// with no project, the service unreachable and the canvas not available. Every model starts from the shared chrome and changes only what the board
// changes. Every name is made up; nothing is fetched.

import { CHROME, PROJECT, PROJECTS } from "./screens-data.js";
import { cityProjects, facadesOf, interiorOf, planOf } from "../js/app/models/city.js";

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
    state: "ready", projects: [...CITY_PROJECTS], startCommand: START_COMMAND,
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

// --- the world's views (CW4): the city as the camera sees it at each level ------------------------------------------------------------------------------------

/** The measure of the desk frame and of the phone frame the boards' cameras are placed in (the free area is what the chrome leaves). */
export const DESK_MEASURE = Object.freeze({ w: 1440, h: 900, insets: Object.freeze({ top: 72, right: 0, bottom: 218, left: 322 }) });
export const PHONE_MEASURE = Object.freeze({ w: 390, h: 760, insets: Object.freeze({ top: 60, right: 0, bottom: 200, left: 0 }), sheet: true });

/** The agents of each project, one row per area room besides the Reception (the floors of its building). */
const AGENT_ROWS = {
  [PROJECTS[0].id]: [["planning", "planning"], ["ada", "engineering"], ["bruno", "marketing"], ["clara", "design"]],
  [PROJECTS[1].id]: [["planning", "planning"], ["ada", "engineering"], ["clara", "design"]],
  [PROJECTS[2].id]: [["planning", "planning"], ["ada", "engineering"], ["bruno", "marketing"]],
  "birch-shop": [["planning", "planning"], ["ada", "engineering"], ["clara", "design"]],
  "cedar-portal": [["planning", "planning"], ["bruno", "marketing"]],
  "juniper-kit": [["planning", "planning"], ["ada", "engineering"], ["bruno", "marketing"], ["clara", "design"]],
};

/** The projects of the overview's frames: the chrome's three, then three more, so that the overview shows a city that goes on past its first buildings. */
const OVERVIEW_PROJECTS = [...PROJECTS, { id: "birch-shop", name: "Birch shop" }, { id: "cedar-portal", name: "Cedar portal" }, { id: "juniper-kit", name: "Juniper kit" }];

/**
 * The views the page draws beyond the default: where the camera stands (`at`: the city, or the index of a building; `zoom`), the day or the night, and the board's caption.
 * @type {ReadonlyArray<{ id: string, caption: string, zoom: number | null, at: "city" | number, night?: boolean, marked?: boolean, bare?: boolean }>}
 */
export const WORLD_VIEWS = Object.freeze([
  { id: "s2-c-overview", caption: "1440 px · the first projects of the city", zoom: null, at: "city" },
  { id: "s2-c-half", caption: "1440 px · zoom 1/2: the buildings' facades", zoom: 1 / 2, at: 0 },
  { id: "s2-c-fade", caption: "1440 px · between the facades and the interiors", zoom: 0.7, at: 0 },
  { id: "s3-c-world", caption: "1440 px · a building's interior in the city, by day", zoom: 1, at: 0 },
  { id: "s3-c-night", caption: "1440 px · a building's interior in the city, at night", zoom: 1, at: 0, night: true },
  { id: "s2-c-mark", caption: "1440 px · a building pointed at, at zoom 1/2: the brackets round it", zoom: 1 / 2, at: 0, marked: true },
  { id: "s3-c-mark-notready", caption: "1440 px · a building pointed at whose interior is not ready, at zoom 1", zoom: 1, at: 0, marked: true, bare: true },
  { id: "s2-c-night", caption: "1440 px · the first projects of the city at night", zoom: null, at: "city", night: true },
]);

/**
 * The phone's views (CW5b, 10): the world in the phone frame at the overview, at the interior level 1/2 and in the fade at 0.3 (the interior's wrapper scaled into its
 * container, R3-M3). Each is a world view of the list above at the phone's layout, with the zoom the board names (null: the overview).
 * @type {ReadonlyArray<{ id: string, caption: string, view: string, zoom: number | null }>}
 */
/** The phone at 375 px and a pixel ratio of 2 (the board `s2-p-375`: the first projects of the city). */
export const PHONE_375 = Object.freeze({ w: 375, h: 760, insets: Object.freeze({ top: 60, right: 0, bottom: 200, left: 0 }), sheet: true });

export const PHONE_VIEWS = Object.freeze([
  { id: "s2-p-overview", caption: "390 px · the first projects of the city", view: "s2-c-overview", zoom: null },
  { id: "s3-p-world", caption: "390 px · a building's interior in the city at 1/2", view: "s3-c-world", zoom: 0.5 },
  { id: "s2-p-fade", caption: "390 px · between the facade and the interior, z = 0.3", view: "s3-c-world", zoom: 0.3 },
]);

/**
 * The world's model for a view: the city's plan, facades and the buildings' interiors, with the camera's board frame (null: the overview). The overview's frames hold six projects,
 * the others three.
 * @param {string} id a view's id of WORLD_VIEWS, or "fit"
 * @param {"desk" | "phone"} [layout] @param {string | null} [dress] @param {number} [count] how many projects the city holds @param {number | null} [zoom] a zoom of the board's camera in place of the view's (the phone's interior level is 1/2)
 * @returns {{ model: CityModel, given: { zoom: number, ox: number, oy: number } | null, marked?: string }} `marked`: the building the board points at
 */
export function worldView(id, layout = "desk", dress = null, count = undefined, zoom = null) {
  const view = WORLD_VIEWS.find((v) => v.id === id) || null;
  if (!view && id !== "fit") throw new Error(`no view of the city is named ${id}`);
  const held = OVERVIEW_PROJECTS.slice(0, count ?? (zoom === null && (!view || view.zoom === null) ? OVERVIEW_PROJECTS.length : PROJECTS.length));
  const night = Boolean(view && view.night);
  const entries = held.map((p, i) => ({ ...p, config: { accepted: true }, open_pending: i < PROJECTS.length ? 1 : 0 }));
  const reads = Object.fromEntries(held.map((p) => [p.id, { agents: { agents: AGENT_ROWS[p.id].map(([name, pack]) => ({ name, pack })) } }]));
  const list = cityProjects(/** @type {any} */ (entries), /** @type {any} */ (reads));
  const plan = planOf(list);
  const interiors = Object.fromEntries(entries.flatMap((entry) => {
    const made = interiorOf({ entry: /** @type {any} */ (entry), reads: /** @type {any} */ (reads[entry.id]), setting: "important", daylight: night ? "night" : "day" });
    return made ? [[entry.id, { ...made, ahead: false }]] : [];
  }));
  const base = cityModel("ready", layout);
  const model = {
    ...base, projects: list, dress, plan, facades: facadesOf(plan, list, interiors), interiors: view && view.bare ? {} : interiors,
    light: { mode: night ? "night" : "day", offset: 0 },
  };
  if (!view || (view.zoom === null && zoom === null)) return { model: /** @type {CityModel} */ (model), given: null };
  const z = zoom !== null ? zoom : /** @type {number} */ (view.zoom);
  const f = view.at === "city" ? { x: plan.extent.x + plan.extent.w / 2, y: plan.extent.y + plan.extent.h / 2 } : { x: plan.buildings[view.at].x + plan.buildings[view.at].w / 2, y: plan.buildings[view.at].y + plan.buildings[view.at].h / 2 };
  const m = layout === "phone" ? PHONE_MEASURE : DESK_MEASURE;
  const cx = m.insets.left + (m.w - m.insets.left - m.insets.right) / 2;
  const cy = m.insets.top + (m.h - m.insets.top - m.insets.bottom) / 2;
  return { model: /** @type {CityModel} */ (model), given: { zoom: z, ox: cx - f.x * z, oy: cy - f.y * z }, ...(view.marked && view.at !== "city" ? { marked: plan.buildings[view.at].id } : {}) };
}
