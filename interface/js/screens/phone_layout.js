// @ts-check
// SCREEN-26, the phone layout (boards s26-c, s26-p and its views s26-p-projects, s26-p-list, s26-p-next, s26-p-spend, s26-p-places, and its holiday
// s26-p-christmas). On a phone (899 px wide or less) the building is one column: the phone shell (UB-19) with the world, the icon bar, the spend-today row,
// the follow bar, the agents' row, the two zoom buttons and the feed's one line in the sheet, built by the phone frame. The screen composes them and opens,
// as the boards draw them, the list of projects under the name (projects), the list as a drawer from the left on its Rooms or Places tab (list; the follow
// bar is put away while it is open), and every meter in the sheet at half (spend). The next project (next) is the same screen with the other project's data;
// the holiday is the same screen over a dressed world, which the backdrop draws. At 1440 px the phone layout is not used: the computer frame (s26-c) is the
// board's note, which sends the reader to SCREEN-3.
// The screen holds which view is open and the list's tab, since the blocks it composes hold neither; every other figure comes from the model, and every
// press is passed on to the caller's handlers. It reaches no service and stores nothing.

import { h } from "../dom.js";
import { createPhoneMeters } from "../blocks/phone-spend.js";
import { createPhoneFrame } from "./frame.js";

/**
 * @typedef {import("./frame.js").Backdrop} Backdrop
 * @typedef {import("./frame.js").LookOf} LookOf
 * @typedef {import("./frame.js").FrameHandlers} FrameHandlers
 * @typedef {Parameters<ReturnType<typeof import("../blocks/phone-shell.js").createPhoneShell>["set"]>[0]} PhoneModel
 * @typedef {import("../blocks/follow-bar-model.js").FollowModel} FollowModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/agent-rail.js").createAgentRail>["set"]>[0]} RailModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/toasts.js").createToasts>["set"]>[0]} ToastsModel
 * @typedef {import("../blocks/feed.js").PanelModel} PanelModel
 * @typedef {import("../blocks/left-list.js").ListModel} ListModel
 * @typedef {import("../blocks/left-list-model.js").Tab} Tab
 */

/**
 * What stands open over the column: nothing (`default`), the list of projects under the name (`projects`), the list drawer (`list`) or every meter in the
 * sheet at half (`spend`).
 * @typedef {"default" | "projects" | "list" | "spend"} View
 */

/**
 * The phone's model. `follow` is null when no request is tracked (the next project's board draws no follow bar). `list.tab` says which tab the drawer
 * opens on.
 * @typedef {{
 *   phone: PhoneModel, follow: FollowModel | null, rail: RailModel, toasts: ToastsModel, panel: PanelModel, list: ListModel, view?: View,
 * }} PhoneLayoutModel
 */

/**
 * The computer's model: the link of the note to SCREEN-3's frame.
 * @typedef {{ buildingHref?: string }} DeskModel
 */

/**
 * The frame's handlers, and the screen's own: `onView` hears every change of view the screen makes on a press, and `meterHref` gives the link of a meter
 * row (the control room's Costs tab).
 * @typedef {FrameHandlers & { onView?: (view: View) => void, meterHref?: (name: string) => string }} ScreenHandlers
 */

/** The board's words for the computer frame (s26-c). */
export const DESK_NOTE = Object.freeze({
  first: "Note: SCREEN-26, the phone layout, is not used at 1440 px. It is chosen at 899 px wide or less, by the viewport's width alone; its 390 px frame is s26-p.",
  before: "At 1440 px the building is drawn by SCREEN-3: ",
  code: "s3-c",
  after: " · Building view · 1440 px.",
});

/** The views a model may ask for. */
export const VIEWS = Object.freeze(/** @type {View[]} */ (["default", "projects", "list", "spend"]));

/**
 * The computer frame: the board's note, centred on the ground.
 */
function deskNote() {
  const link = h("a", { class: "wb-scr-26-link", href: "#" }, h("code", { class: "wb-scr-26-code", text: DESK_NOTE.code }));
  const el = h("div", { class: "wb-scr-26-desk", role: "group", "aria-label": "SCREEN-26 Phone layout, 1440 px, note frame" },
    h("div", { class: "wb-scr-26-note" }, h("p", { class: "wb-scr-26-line", text: DESK_NOTE.first }),
      h("p", { class: "wb-scr-26-line" }, DESK_NOTE.before, link, DESK_NOTE.after)));
  return { el, link };
}

/**
 * The phone layout. On `layout: "desk"` it is the note frame and builds no frame; on `layout: "phone"` it builds the phone frame and draws the model.
 * @param {{ layout: "desk" | "phone", backdrop: Backdrop, handlers?: ScreenHandlers, agentLook?: LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  if (layout === "desk") {
    const note = deskNote();
    /** @param {PhoneLayoutModel | DeskModel} [model] */
    const set = (model = {}) => { note.link.setAttribute("href", ("buildingHref" in model && model.buildingHref) || "#"); };
    return { el: note.el, set, frame: null, view: () => /** @type {View} */ ("default") };
  }

  /** @type {PhoneLayoutModel | null} */
  let model = null;
  /** @type {View} */
  let view = "default";

  const phone = handlers.phone || {};
  const list = handlers.list || {};
  const meters = createPhoneMeters({ onClose: () => go("default"), meterHref: handlers.meterHref || (() => "#") });

  const frame = createPhoneFrame({
    backdrop, agentLook,
    handlers: {
      ...handlers,
      phone: {
        ...phone,
        onList() { go(view === "list" ? "default" : "list"); if (phone.onList) phone.onList(); },
        onSpend() { go(view === "spend" ? "default" : "spend"); if (phone.onSpend) phone.onSpend(); },
        onChoose(id) { if (view === "projects") go("default"); if (phone.onChoose) phone.onChoose(id); },
        // the sheet went back to its line (Close, Escape, the arrow down or a drag): what it held is closed
        onSheetClose() { if (view === "spend") go("default"); if (phone.onSheetClose) phone.onSheetClose(); },
      },
      list: {
        ...list,
        // on the phone the list's handle closes the drawer
        onToggleList() { go("default"); if (list.onToggleList) list.onToggleList(); },
        onTab(tab) { if (model) { model = { ...model, list: { ...model.list, tab } }; draw(); } if (list.onTab) list.onTab(tab); },
      },
    },
  });
  const el = h("div", { class: "wb-scr-26-phone", "data-view": view }, frame.el);

  /**
   * Open `next` after a press, and tell the caller.
   * @param {View} next
   */
  function go(next) {
    if (next === view) return;
    view = next;
    draw();
    if (handlers.onView) handlers.onView(next);
  }

  /** Is the sheet holding the meters? */
  const metersOpen = () => {
    const content = frame.shell.sheet.content();
    return Boolean(content && content.el === meters.el);
  };

  function draw() {
    if (!model) return;
    const listOpen = view === "list";
    el.setAttribute("data-view", view);
    frame.shell.set({ ...model.phone, listOpen });
    // the follow bar under the spend row while a request is tracked; the list drawer covers that place, and the board puts the bar away while it is open
    if (frame.follow && model.follow) frame.follow.set(model.follow);
    frame.shell.put("follow", frame.follow && model.follow && !listOpen ? frame.follow.el : null);
    if (frame.list) {
      frame.list.set({ ...model.list, open: true });
      frame.shell.put("drawer", listOpen ? frame.list.el : null);
    }
    if (frame.rail) frame.rail.set(model.rail);
    if (frame.toasts) frame.toasts.set(model.toasts);
    if (frame.panel) frame.panel.set(model.panel);

    const bar = frame.shell.bar;
    if (view === "projects" && !bar.isListOpen()) bar.openList();
    else if (view !== "projects" && bar.isListOpen()) bar.closeList();

    meters.set(model.phone.credentials);
    if (view === "spend" && !metersOpen()) frame.shell.sheet.open({ el: meters.el, name: meters.name, kind: "panel", view: "spend" });
    else if (view !== "spend" && metersOpen()) frame.shell.sheet.close();
  }

  /**
   * Draw `next`. A computer's model has nothing the phone draws, and leaves it as it stands.
   * @param {PhoneLayoutModel | DeskModel} next
   */
  function set(next) {
    if (!("phone" in next)) return;
    model = next;
    view = next.view && VIEWS.includes(next.view) ? next.view : "default";
    draw();
  }

  return { el, set, frame, view: () => view };
}
