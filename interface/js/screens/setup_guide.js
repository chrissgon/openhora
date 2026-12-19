// @ts-check
// SCREEN-24, the setup guide (boards s24-c and s24-p): the building's chrome with the setup guide (UB-13) open over it. On a computer the guide stands in
// the frame's drawer place, 380 px at the right under the follow bar, left of the agent rail, above the closed feed; on the phone it fills the bottom sheet
// at half, the sheet's own handle on top. The guide opens on the first tab with a part not done (Connections when the required parts are done), or on the
// tab of the part a tour started from. The screen keeps one view state, whether the guide is open: Close, Escape and the sheet going down close it, and
// the help tool of the top bar (the icon bar on the phone) opens it again with the guide it last drew. Every other control (Copy, the link to the panel that
// does the step, "Tour this part", Try again) goes to the caller's handlers: the screen copies nothing, opens no panel, starts no tour and reads nothing.

import { h } from "../dom.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";
import { createGuide } from "../blocks/guide.js";

/** @typedef {import("./frame.js").Backdrop} Backdrop */
/** @typedef {import("./frame.js").LookOf} LookOf */
/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */
/** @typedef {import("../blocks/guide-model.js").Part} Part */
/** @typedef {import("../blocks/guide-model.js").Lane} Lane */
/** @typedef {import("../blocks/guide.js").PartHandlers} PartHandlers */

/**
 * What the guide draws: the setup read's state, its parts and the quick conversation block; `at` is the part a tour started from (the guide opens on its
 * tab), `tab` names the open tab directly.
 * @typedef {{ state: "ready" | "loading" | "error", parts?: Part[], lane?: Lane | null, at?: string | null, tab?: string }} GuideModel
 */

/**
 * The screen's model. `guide` null: the guide is closed (the building view, SCREEN-3). `focus`: put the focus on the tour button of the part `guide.at`
 * names, as the end of a tour asks (FLOW-31).
 * @typedef {{ guide: GuideModel | null, focus?: boolean }} SetupGuideModel
 */

/**
 * The guide's handlers, merged over handlers that do nothing: `onClose` is called after the screen closed the guide, `onRetry` when the read failed and the
 * person asks again; `onCopy`, `onLink` and `onTour` as the block gives them.
 * @typedef {Partial<PartHandlers & { onClose: () => void, onRetry: () => void }>} GuideHandlers
 */

/** @typedef {FrameHandlers & { guide?: GuideHandlers }} SetupGuideHandlers */

const none = () => {};

/**
 * @param {{ layout: "desk" | "phone", backdrop: Backdrop, handlers?: SetupGuideHandlers, agentLook?: LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  const desk = layout === "desk";
  const own = handlers.guide || {};
  /** @type {SetupGuideModel} */
  let model = { guide: null };
  /** The guide last drawn, which the help tool opens again. @type {GuideModel | null} */
  let last = null;
  let open = false;

  function close() {
    if (!model.guide) return;
    set({ guide: null });
    if (own.onClose) own.onClose();
  }

  function help() {
    if (model.guide) close(); else if (last) set({ guide: last });
  }

  const top = { ...handlers.top, onHelp: () => { help(); if (handlers.top && handlers.top.onHelp) handlers.top.onHelp(); } };
  const phone = {
    ...handlers.phone,
    onHelp: () => { help(); if (handlers.phone && handlers.phone.onHelp) handlers.phone.onHelp(); },
    onSheetClose: () => { close(); if (handlers.phone && handlers.phone.onSheetClose) handlers.phone.onSheetClose(); },
  };
  // the phone board draws no toast over the world while the sheet holds the guide
  const frame = desk ? createDesktopFrame({ backdrop, handlers: { ...handlers, top }, agentLook })
    : createPhoneFrame({ backdrop, parts: { toasts: false }, handlers: { ...handlers, phone }, agentLook });

  // the phone's sheet brings its own handle, so the guide is drawn as the drawer there too, never with the block's sheet handle beside the shell's
  const guide = createGuide({
    onCopy: none, onLink: none, onTour: none, onRetry: none, agentHref: () => "#", agentLook,
    ...own,
    onClose: close,
  });

  const el = h("div", { class: `wb-scr-24 is-${layout}` }, frame.el);

  /** @param {SetupGuideModel} next */
  function set(next) {
    model = next;
    const g = model.guide;
    if (g) { last = g; guide.set(g); }
    if (Boolean(g) !== open) {
      open = Boolean(g);
      if ("setPanel" in frame) frame.setOverlay(g ? guide.el : null, "drawer");
      else if (g) frame.shell.sheet.open({ el: guide.el, name: "Setup guide", kind: "panel" });
      else frame.shell.sheet.close();
    }
    if (g && model.focus && g.at) guide.focusTour(g.at);
  }

  return { el, set, frame, guide };
}
