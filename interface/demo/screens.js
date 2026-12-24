// @ts-check
// The screens page: the 29 screens of the boards in order, each in its section "SCREEN-N · Name", its computer frame (1440 x 900) and its phone frame
// (390 x 760) side by side, then its state frames, its view frames and its holiday frames. Each screen's frames come from its demo module, ./screen-<slug>.js, loaded when the
// page opens; a module that exports no `frames` yet, or a screen with no module, is shown as "not built yet", so that a screen is added by writing its own
// module and never by editing this file. A module that fails to load (a syntax error, a bad import) or to draw is shown as "could not be drawn". The world behind a screen is the backdrop this page passes: SCREEN-3's building (Northwind site in day light,
// as the boards draw it behind every screen from SCREEN-4 on); a screen with a world of its own (the city, the entry gate) does not draw it. The page loads its own files and nothing that reaches the network; it is served by the demo build, never by the service.

import { h } from "../js/dom.js";
import { buildingBackdrop } from "../js/screens/building_view.js";
import { paintBuilding } from "./screen-building_view.js";
import { NORTHWIND_WORLD } from "./screen-building_view-data.js";

/** @typedef {import("../js/screens/frame.js").Backdrop} Backdrop */
/** @typedef {import("../js/screens/frame.js").Layout} Layout */
/** @typedef {{ backdrop: Backdrop }} ScreenContext */
/** @typedef {{ el: HTMLElement, caption: string }} DrawnFrame */
/** @typedef {(context: ScreenContext) => Record<string, DrawnFrame>} FramesOf */
/** @typedef {{ frames?: FramesOf }} ScreenModule */
/** @typedef {{ n: number, slug: string, name: string, frames: string[], states?: string[], views: string[], holidays: string[] }} ScreenEntry */

/** The screens of the index board, in order: the two frames of each, then its state frames (a screen that draws its states as frames), its view frames and
 * its holiday frames. */
/** @type {ReadonlyArray<ScreenEntry>} */
export const SCREENS = Object.freeze([
  { n: 1, slug: "entry_gate", name: "Entry gate", frames: ["s1-c", "s1-p"], views: [], holidays: [] },
  { n: 2, slug: "city_view", name: "City view", frames: ["s2-c", "s2-p"], views: ["s2-c-overview", "s2-c-half", "s2-c-fade", "s3-c-world", "s3-c-night", "s2-c-mark", "s3-c-mark-notready", "s2-c-night", "s2-p-overview", "s3-p-world", "s2-p-fade", "s2-p-375"], holidays: ["s2-c-christmas", "s2-c-carnival", "s2-c-dress-christmas", "s2-c-dress-carnival", "s2-c-dress-june", "s2-c-dress-halloween", "s2-c-dress-spring", "s2-c-dress-summer", "s2-c-dress-autumn", "s2-c-dress-winter"] },
  { n: 3, slug: "building_view", name: "Building view, the main screen", frames: ["s3-c", "s3-p"], states: ["s3-c-loading", "s3-c-empty", "s3-c-not-accepted", "s3-c-not-accepted-drawer", "s3-c-unreachable", "s3-c-no-canvas", "s3-c-unknown"], views: ["s3-c-projects", "s3-c-next", "s3-c-spend", "s3-c-places"], holidays: ["s3-c-christmas", "s3-c-halloween", "s3-c-carnival", "s3-c-junina", "s3-c-spring", "s3-c-summer", "s3-c-autumn", "s3-c-winter"] },
  { n: 4, slug: "agent_drawer", name: "Agent drawer", frames: ["s4-c", "s4-p"], views: ["s4-c-chat", "s4-p-chat"], holidays: [] },
  { n: 5, slug: "decision_card", name: "Decision card", frames: ["s5-c", "s5-p"], views: [], holidays: [] },
  { n: 6, slug: "activity_feed", name: "Activity feed, the bottom panel's Feed tab opened", frames: ["s6-c", "s6-p"], views: [], holidays: [] },
  { n: 7, slug: "team_channel", name: "Team channel, the bottom panel's Team tab", frames: ["s7-c", "s7-p"], views: [], holidays: [] },
  { n: 8, slug: "task_detail", name: "Request and task detail", frames: ["s8-c", "s8-p"], views: [], holidays: [] },
  { n: 9, slug: "chain_audit", name: "Chain audit view", frames: ["s9-c", "s9-p"], views: [], holidays: [] },
  { n: 10, slug: "audit", name: "Audit screen", frames: ["s10-c", "s10-p"], views: [], holidays: [] },
  { n: 11, slug: "timelapse", name: "Timelapse", frames: ["s11-c", "s11-p"], views: ["s11-c-mini", "s11-p-mini"], holidays: [] },
  { n: 12, slug: "channel_panel", name: "Channel panel", frames: ["s12-c", "s12-p"], views: [], holidays: [] },
  { n: 13, slug: "archive_panel", name: "Archive panel", frames: ["s13-c", "s13-p"], views: [], holidays: [] },
  { n: 14, slug: "source_panel", name: "Source panel", frames: ["s14-c", "s14-p"], views: [], holidays: [] },
  { n: 15, slug: "room_board", name: "Room board", frames: ["s15-c", "s15-p"], views: [], holidays: [] },
  { n: 16, slug: "long_form_panel", name: "Long-form panel (instructions, held files, routines, videos)", frames: ["s16-c", "s16-p"], views: [], holidays: [] },
  { n: 17, slug: "reminders_panel", name: "Reminders panel", frames: ["s17-c", "s17-p"], views: [], holidays: [] },
  { n: 18, slug: "control_skills", name: "Control room, Skills tab", frames: ["s18-c", "s18-p"], views: [], holidays: [] },
  { n: 19, slug: "control_costs", name: "Control room, Costs tab", frames: ["s19-c", "s19-p"], views: [], holidays: [] },
  { n: 20, slug: "control_connections", name: "Control room, Connections tab", frames: ["s20-c", "s20-p"], views: [], holidays: [] },
  { n: 21, slug: "settings_popover", name: "Settings popover", frames: ["s21-c", "s21-p"], views: [], holidays: [] },
  { n: 22, slug: "pair_phone", name: "Pair a phone dialog", frames: ["s22-c", "s22-p"], views: [], holidays: [] },
  { n: 23, slug: "editor", name: "Editor", frames: ["s23-c", "s23-p"], views: [], holidays: [] },
  { n: 24, slug: "setup_guide", name: "Setup guide", frames: ["s24-c", "s24-p"], views: [], holidays: [] },
  { n: 25, slug: "guided_tour", name: "Guided tour", frames: ["s25-c", "s25-p"], views: [], holidays: [] },
  { n: 26, slug: "phone_layout", name: "Phone layout", frames: ["s26-c", "s26-p"], views: ["s26-p-projects", "s26-p-list", "s26-p-next", "s26-p-spend", "s26-p-places"], holidays: ["s26-p-christmas"] },
  { n: 27, slug: "demo_copy_frame", name: "Demo copy frame", frames: ["s27-c", "s27-p"], views: [], holidays: [] },
  { n: 28, slug: "day_decisions", name: "Decisions agents took on a day", frames: ["s28-c", "s28-p"], views: [], holidays: [] },
  { n: 29, slug: "inbox", name: "Inbox", frames: ["s29-c", "s29-p"], views: [], holidays: [] },
]);

/** The demo module of each screen, by its slug. Each import names its file, so the demo build and its checks see every one. */
/** @type {Record<string, () => Promise<ScreenModule>>} */
const LOADERS = {
  entry_gate: () => import("./screen-entry_gate.js"),
  city_view: () => import("./screen-city_view.js"),
  building_view: () => import("./screen-building_view.js"),
  agent_drawer: () => import("./screen-agent_drawer.js"),
  decision_card: () => import("./screen-decision_card.js"),
  activity_feed: () => import("./screen-activity_feed.js"),
  team_channel: () => import("./screen-team_channel.js"),
  task_detail: () => import("./screen-task_detail.js"),
  chain_audit: () => import("./screen-chain_audit.js"),
  audit: () => import("./screen-audit.js"),
  timelapse: () => import("./screen-timelapse.js"),
  channel_panel: () => import("./screen-channel_panel.js"),
  archive_panel: () => import("./screen-archive_panel.js"),
  source_panel: () => import("./screen-source_panel.js"),
  room_board: () => import("./screen-room_board.js"),
  long_form_panel: () => import("./screen-long_form_panel.js"),
  reminders_panel: () => import("./screen-reminders_panel.js"),
  control_skills: () => import("./screen-control_skills.js"),
  control_costs: () => import("./screen-control_costs.js"),
  control_connections: () => import("./screen-control_connections.js"),
  settings_popover: () => import("./screen-settings_popover.js"),
  pair_phone: () => import("./screen-pair_phone.js"),
  editor: () => import("./screen-editor.js"),
  setup_guide: () => import("./screen-setup_guide.js"),
  guided_tour: () => import("./screen-guided_tour.js"),
  phone_layout: () => import("./screen-phone_layout.js"),
  demo_copy_frame: () => import("./screen-demo_copy_frame.js"),
  day_decisions: () => import("./screen-day_decisions.js"),
  inbox: () => import("./screen-inbox.js"),
};

/** @param {string} slug */
export function loadScreen(slug) {
  const load = LOADERS[slug];
  return load ? load() : Promise.reject(new Error(`no screen ${slug}`));
}

/**
 * The width a frame is drawn at, read from its id: `s<N>-c...` is the computer's 1440 px, `s<N>-p...` the phone's 390 px.
 * @param {string} id
 * @returns {Layout}
 */
export function layoutOf(id) {
  return /^s\d+-p/.test(id) ? "phone" : "desk";
}

/**
 * The world behind the screens: SCREEN-3's building, Northwind site as the boards' default (s3-c), painted once by the art's code for the whole page.
 * @type {Backdrop}
 */
export const worldBackdrop = buildingBackdrop({ world: NORTHWIND_WORLD, paint: paintBuilding });

/**
 * A plain ground that says what stands there, for a page drawn without the art (a test of the page).
 * @type {Backdrop}
 */
export function placeholderBackdrop(layout) {
  return h("div", { class: "wb-spg-backdrop", "data-layout": layout }, h("span", { text: "The building (SCREEN-3) is drawn here" }));
}

/**
 * One frame's place: its box at the frame's size, its id and caption under it. Empty until the module draws it.
 * @param {string} id
 */
function slot(id) {
  const box = h("div", { class: `wb-spg-box is-${layoutOf(id)}` });
  const caption = h("figcaption", { class: "wb-spg-caption" }, h("code", { text: id }));
  const el = h("figure", { class: "wb-spg-frame", "data-frame": id }, box, caption);
  return { el, box, caption };
}

/** @param {string} label @param {ReturnType<typeof slot>[]} slots */
function group(label, slots) {
  if (!slots.length) return null;
  return h("div", { class: "wb-spg-group" }, label ? h("h3", { class: "wb-spg-group-label", text: label }) : null, h("div", { class: "wb-spg-row" }, ...slots.map((s) => s.el)));
}

/** @param {number} n */
function sectionId(n) {
  return `screen-${String(n).padStart(2, "0")}`;
}

/** @param {unknown} error */
const messageOf = (error) => (error instanceof Error ? error.message : String(error));

/**
 * Fill a screen's slots from what its module drew; a frame it did not draw is "not built yet", and every frame of a module that failed to load (`loadError`)
 * or to draw "could not be drawn".
 * @param {Map<string, ReturnType<typeof slot>>} slots
 * @param {ScreenModule | null} module
 * @param {Backdrop} backdrop
 * @param {unknown} [loadError]
 */
function fill(slots, module, backdrop, loadError) {
  /** @type {Record<string, DrawnFrame>} */
  let drawn = {};
  /** @type {string | null} */
  let failed = loadError === undefined ? null : messageOf(loadError);
  if (module && typeof module.frames === "function") {
    try { drawn = module.frames({ backdrop }) || {}; } catch (error) { failed = messageOf(error); }
  }
  for (const [id, place] of slots) {
    const frame = drawn[id];
    if (frame && frame.el) {
      place.box.replaceChildren(frame.el);
      place.caption.append(` · ${frame.caption}`);
      place.el.classList.add("is-built");
    } else {
      const words = failed ? `could not be drawn: ${failed}` : "not built yet";
      place.box.replaceChildren(h("p", { class: "wb-spg-missing", role: "status", text: words }));
      place.el.classList.add(failed ? "is-failed" : "is-missing");
    }
  }
}

/**
 * Draw the page into `root`: the contents, then one section per screen, filled as each module loads. Resolves when every screen is filled.
 * @param {HTMLElement} root
 * @param {{ load?: (slug: string) => Promise<ScreenModule>, backdrop?: Backdrop }} [options]
 */
export function buildScreens(root, { load = loadScreen, backdrop = worldBackdrop } = {}) {
  const contents = h("nav", { class: "wb-spg-contents", "aria-label": "Screens" },
    h("ol", {}, ...SCREENS.map((s) => h("li", {}, h("a", { href: `#${sectionId(s.n)}`, text: `SCREEN-${s.n} · ${s.name}` })))));
  root.append(contents);
  const pending = SCREENS.map((screen) => {
    /** @type {Map<string, ReturnType<typeof slot>>} */
    const slots = new Map();
    const states = screen.states || [];
    for (const id of [...screen.frames, ...states, ...screen.views, ...screen.holidays]) slots.set(id, slot(id));
    const pick = (/** @type {string[]} */ ids) => ids.map((id) => /** @type {ReturnType<typeof slot>} */ (slots.get(id)));
    root.append(h("section", { class: "wb-spg-screen", id: sectionId(screen.n), "data-slug": screen.slug },
      h("h2", { text: `SCREEN-${screen.n} · ${screen.name}` }),
      group("", pick(screen.frames)), group("States", pick(states)), group("Views", pick(screen.views)), group("Holidays", pick(screen.holidays))));
    // a screen with no module is not built yet; a module that is listed and fails to load is a failure, shown as one
    return load(screen.slug).then((module) => fill(slots, module, backdrop), (error) => fill(slots, null, backdrop, screen.slug in LOADERS ? error : undefined));
  });
  return Promise.all(pending).then(() => undefined);
}

/** The page's light switch: the boards are dark; Light shows every frame in the light scheme. */
function lightSwitch() {
  const page = document.querySelector("#screens");
  const button = document.querySelector("#wb-spg-light");
  if (!page || !button) return;
  button.addEventListener("click", () => {
    const on = button.getAttribute("aria-pressed") !== "true";
    button.setAttribute("aria-pressed", String(on));
    page.classList.toggle("wb-spg-dark", !on);
    page.classList.toggle("wb-spg-light", on);
  });
}

const host = /** @type {HTMLElement | null} */ (document.querySelector("#screens"));
if (host) { lightSwitch(); buildScreens(host); }
