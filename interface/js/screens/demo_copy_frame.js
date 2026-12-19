// @ts-check
// SCREEN-27, the demo copy frame: the website's fictional copy of the interface. The ribbon (UB-20) stands at the very top, in the page's flow, and the
// redesigned screen stands in the height it leaves, so nothing is covered: on a computer the building view's chrome around the world (the frame's top
// bar, follow bar, left list, agent rail, decision toasts, world controls and closed feed), on the phone the phone frame (UB-19's shell). The ribbon
// shows the badge and Start over, and Next step between them only under reduced motion; it shows no step, autopilot state or timer, so playing and taken
// over look the same. The screen runs no autopilot and reads no media query: its caller says whether motion is reduced, gives the ribbon's words, and
// gives the chrome its data through the frame's blocks (`screen.frame.top.set(...)`). The world is the caller's backdrop.

import { h } from "../dom.js";
import { createRibbon, createRibbonFrame } from "../blocks/ribbon-frame.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";

/**
 * The ribbon's words: its accessible name, the badge and the two buttons.
 * @typedef {{ label: string, badge: string, next: string, startOver: string }} RibbonWords
 */

/**
 * What the screen draws. `reduced`: the page is under reduced motion, so the autopilot does not advance by itself and Next step shows the next step.
 * @typedef {{ reduced: boolean }} DemoCopyModel
 */

/**
 * The screen's handlers: the frame's, and the ribbon's two buttons.
 * @typedef {import("./frame.js").FrameHandlers & { ribbon?: { onNextStep?: () => void, onStartOver?: () => void } }} DemoCopyHandlers
 */

const none = () => {};

/**
 * The demo copy frame. `layout` picks the computer frame or the phone frame under the ribbon; `words` are the ribbon's.
 * @param {{ layout: import("./frame.js").Layout, backdrop: import("./frame.js").Backdrop, words: RibbonWords, handlers?: DemoCopyHandlers,
 *   agentLook?: import("./frame.js").LookOf }} options
 */
export function createScreen({ layout, backdrop, words, handlers = {}, agentLook }) {
  const { ribbon: ribbonHandlers = {}, ...frameHandlers } = handlers;
  const ribbon = createRibbon({ words, onNextStep: ribbonHandlers.onNextStep || none, onStartOver: ribbonHandlers.onStartOver || none });
  const phone = layout === "phone";
  const frame = phone
    ? createPhoneFrame({ backdrop, handlers: frameHandlers, agentLook })
    : createDesktopFrame({ backdrop, handlers: frameHandlers, agentLook });
  const page = h("div", { class: "wb-scr-27-page" }, frame.el);
  const ribboned = createRibbonFrame({ ribbon: ribbon.el, page, phone });
  const el = h("div", { class: phone ? "wb-scr-27-root is-phone" : "wb-scr-27-root" }, ribboned.el);

  /** @param {DemoCopyModel} model */
  function set(model) {
    ribbon.set({ reduced: model.reduced });
  }

  return { el, set, frame, ribbon };
}
