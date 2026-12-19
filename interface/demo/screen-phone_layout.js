// @ts-check
// The screens page's demo of SCREEN-26 Phone layout: the computer frame (the board's note), the phone frame by default, its five views (the list of projects
// open, the list drawer on Rooms and on Places, the next project and every meter at half) and its Christmas frame, each drawn as its board draws it, from
// the shared chrome of screens-data.js with only what the board changes. Every name and figure is made up.

import { createScreen } from "../js/screens/phone_layout.js";
import { CHROME, PROJECTS, agentLook } from "./screens-data.js";

/** @typedef {import("../js/screens/phone_layout.js").PhoneLayoutModel} PhoneLayoutModel */
/** @typedef {import("../js/screens/frame.js").Backdrop} Backdrop */

/** The board's captions, by frame id. */
export const CAPTIONS = Object.freeze({
  "s26-c": "1440 px, note frame",
  "s26-p": "390 px, default",
  "s26-p-projects": "390 px, the list of projects open",
  "s26-p-list": "390 px, the list drawer open",
  "s26-p-next": "390 px, the next project (Harbor app)",
  "s26-p-spend": "390 px, the spend sheet at half",
  "s26-p-places": "390 px, the list drawer open",   // the board's words, the same as s26-p-list's; its drawer is on Places
  "s26-p-christmas": "390 px, Christmas",
});

/** Northwind site, as s26-p draws it: the shared chrome with no toast standing (the board draws none). */
/** @type {PhoneLayoutModel} */
export const NORTHWIND = Object.freeze(/** @type {PhoneLayoutModel} */ ({
  phone: CHROME.phone, follow: CHROME.follow, rail: CHROME.rail, toasts: { ...CHROME.toasts, items: [] }, panel: CHROME.panel, list: CHROME.list,
  view: "default",
}));

/**
 * Harbor app, the next project (s26-p-next): its own spend ($0.64 today, main-key at 47 %), no request tracked, its agents (Reception, Ada working, Clara
 * waiting for you) and its feed (2 new, Ada writing app/signin.html). The inbox still counts every accepted project (4).
 * @type {PhoneLayoutModel}
 */
export const HARBOR = Object.freeze(/** @type {PhoneLayoutModel} */ ({
  phone: {
    ...CHROME.phone, selected: PROJECTS[1].id,
    // the button's total is the sum of the credentials it is given, so main-key stands at 47 % of a limit that keeps the board's $0.64 (open question)
    credentials: [{ name: "main-key", unit: "usd", usdRecorded: 0.64, usdReserved: 0, runs: 0, limit: 1.36 }],
  },
  follow: null,
  rail: {
    project: PROJECTS[1].name, selected: null,
    agents: [
      { id: "reception", room: "reception", state: "idle" },
      { id: "ada", room: "engineering", area: "Engineering", state: "working", task: { id: 7, number: 7, title: "Write the sign-in page" },
        step: { icon: "pencil", word: "writing", target: "app/signin.html" } },
      { id: "clara", room: "design", area: "Design", state: "waiting", decisions: 1 },
    ],
  },
  toasts: { ...CHROME.toasts, items: [] },
  panel: {
    ...CHROME.panel, newCount: 2,
    feed: { ...CHROME.panel.feed, lines: [{ id: "h1", time: "10:42", kind: "doing", agent: "Ada", area: "Engineering", state: "working", text: "writing app/signin.html" }] },
  },
  list: { ...CHROME.list, chosen: PROJECTS[1].id },
  view: "default",
}));

/**
 * The world dressed for a holiday. The backdrop contract has no dress yet (open question): until SCREEN-3's building takes one, the page's world is marked
 * with the holiday it should wear.
 * @param {Backdrop} backdrop
 * @param {string} dress
 * @returns {Backdrop}
 */
function dressed(backdrop, dress) {
  return (layout) => {
    const world = backdrop(layout);
    world.setAttribute("data-dress", dress);
    return world;
  };
}

/**
 * One phone frame: the screen built over the backdrop and drawn with `model`.
 * @param {Backdrop} backdrop
 * @param {PhoneLayoutModel} model
 * @param {{ outsideClose?: boolean }} [options] `outsideClose: false` keeps a list drawn open as its board draws it
 */
function phone(backdrop, model, { outsideClose = true } = {}) {
  const screen = createScreen({ layout: "phone", backdrop, agentLook, handlers: { phone: { outsideClose } } });
  screen.set(model);
  return screen.el;
}

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  desk.set({ buildingHref: "#screen-03" });
  /** @type {Record<string, HTMLElement>} */
  const drawn = {
    "s26-c": desk.el,
    "s26-p": phone(backdrop, NORTHWIND),
    "s26-p-projects": phone(backdrop, { ...NORTHWIND, view: "projects" }, { outsideClose: false }),
    "s26-p-list": phone(backdrop, { ...NORTHWIND, view: "list" }),
    "s26-p-next": phone(backdrop, HARBOR),
    "s26-p-spend": phone(backdrop, { ...NORTHWIND, view: "spend" }),
    "s26-p-places": phone(backdrop, { ...NORTHWIND, view: "list", list: { ...NORTHWIND.list, tab: "places" } }),
    "s26-p-christmas": phone(dressed(backdrop, "christmas"), NORTHWIND),
  };
  /** @type {Record<string, import("./screens.js").DrawnFrame>} */
  const out = {};
  for (const [id, el] of Object.entries(drawn)) out[id] = { el, caption: CAPTIONS[/** @type {keyof typeof CAPTIONS} */ (id)] };
  return out;
}
