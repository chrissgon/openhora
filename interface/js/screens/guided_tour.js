// @ts-check
// SCREEN-25 Guided tour: the building view's chrome with the tour over it, as the boards s25-c and s25-p draw it. The owl's bubble (UB-13) speaks a step
// beside a spotlight on the real element, here the inbox icon with its count: the top bar's (UB-01) on a computer, the phone icon bar's (UB-19) on the
// phone. The top bar keeps its inbox inside itself, so the screen does not move it: it puts its own empty box of the icon's size over the icon, lit by the
// block's spotlight (the ring dims everything else, and the real icon shows through the hole), and hangs the bubble under it. The screen keeps no step of
// its own and writes nothing: Back, Next, Finish and Close call the handlers, and the caller draws the next step, or ends the tour with `tour: null`.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: the spotlight and the bubble stand in that
// frame's overlay, the frame's handlers stay the host's, and the chrome's parts are drawn only from the parts the model gives. Ending the tour takes away
// only what the screen put there: the spot, while the overlay still holds it, and the frame's class of a running tour.

import { h } from "../dom.js";
import { createTour, spotlight } from "../blocks/tour.js";
import { createDesktopFrame, createPhoneFrame, backdropOf } from "./frame.js";

/**
 * One step of the tour. `target` is the element the step lights: the boards draw the inbox icon (step 2 of 5).
 * @typedef {{ step: number, count: number, text: string, target: "inbox" }} TourStep
 */

/**
 * The screen's model: the chrome's parts (each drawn by its block's own `set`, those given only) and the tour's step, or null when no tour runs.
 * `phone` is the phone shell's model and is read on the phone only; `top`, `list` and `controls` on a computer only.
 * @typedef {{
 *   top?: Parameters<ReturnType<typeof import("../blocks/topbar.js").createTopBar>["set"]>[0],
 *   list?: Parameters<ReturnType<typeof import("../blocks/left-list.js").createLeftList>["set"]>[0],
 *   follow?: import("../blocks/follow-bar-model.js").FollowModel,
 *   rail?: Parameters<ReturnType<typeof import("../blocks/agent-rail.js").createAgentRail>["set"]>[0],
 *   toasts?: Parameters<ReturnType<typeof import("../blocks/toasts.js").createToasts>["set"]>[0],
 *   controls?: Parameters<ReturnType<typeof import("../blocks/world-controls.js").createWorldControls>["set"]>[0],
 *   panel?: import("../blocks/feed.js").PanelModel,
 *   phone?: Parameters<ReturnType<typeof import("../blocks/phone-shell.js").createPhoneShell>["set"]>[0],
 *   tour: TourStep | null,
 * }} GuidedTourModel
 */

/**
 * The tour's handlers: Back, Next, Finish (Next on the last step) and Close (or Escape in the bubble). Close opens the setup guide again (SCREEN-24).
 * @typedef {{ onBack: () => void, onNext: () => void, onFinish: () => void, onClose: () => void }} TourHandlers
 * @typedef {import("./frame.js").FrameHandlers & { tour?: Partial<TourHandlers> }} GuidedTourHandlers
 */

const none = () => {};

/**
 * `frame`, when given, is the host's frame the tour runs over (its layout is the frame's; `backdrop` and the frame's handlers are then not used); without it
 * the screen builds its own over `backdrop`.
 * @param {{ layout?: import("./frame.js").Layout, backdrop?: import("./frame.js").Backdrop, handlers?: GuidedTourHandlers, agentLook?: import("./frame.js").LookOf,
 *   frame?: import("./frame.js").Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  const built = host || (layout === "phone" ? createPhoneFrame({ backdrop: backdropOf(backdrop), handlers, agentLook })
    : createDesktopFrame({ backdrop: backdropOf(backdrop), handlers, agentLook }));
  const phone = "shell" in built;
  const desk = "shell" in built ? null : built;
  const mobile = "shell" in built ? built : null;
  const frame = built;

  const tour = createTour({ onBack: none, onNext: none, onFinish: none, onClose: none, ...handlers.tour });
  // on the phone the bubble takes the screen's width less the gutters, so it is moved along the icon to the column's right gutter
  if (phone) tour.el.classList.add("wb-scr-25-pb");
  // the box over the inbox icon, the spotlight round it and the bubble under it; the screen's section places it at the icon of its layout
  const hole = h("span", { class: "wb-scr-25-hole", "aria-hidden": "true" });
  const lit = spotlight(hole);
  lit.append(tour.el);
  const spot = h("div", { class: phone ? "wb-scr-25-spot is-phone" : "wb-scr-25-spot is-desk" }, lit);

  const el = frame.el;
  let shown = /** @type {TourStep | null} */ (null);

  /** @param {GuidedTourModel} model */
  function set(model) {
    if (desk) {
      if (desk.top && model.top) desk.top.set(model.top);
      if (desk.list && model.list) desk.list.set(model.list);
      if (desk.controls && model.controls) desk.controls.set(model.controls);
      if (desk.panel && model.panel) { desk.panel.set(model.panel); desk.setPanel(model.panel.view); }
    }
    if (mobile) {
      if (model.phone) mobile.shell.set(model.phone);
      if (mobile.panel && model.panel) mobile.panel.set(model.panel);
    }
    if (frame.follow && model.follow) frame.follow.set(model.follow);
    if (frame.rail && model.rail) frame.rail.set(model.rail);
    if (frame.toasts && model.toasts) frame.toasts.set(model.toasts);

    const step = model.tour;
    frame.el.classList.toggle("wb-scr-25-on", Boolean(step));
    if (!step) {
      shown = null;
      if (frame.overlay.children[0] === spot) frame.setOverlay(null);
      return;
    }
    tour.set({ step: step.step, count: step.count, text: step.text, side: phone ? "below" : "below-end", phone });
    // the spot goes into the overlay once, when the tour starts (or again if another screen of a host was given the overlay meanwhile): placing it again
    // would take it out of the page and back, and drop the focus of a keyboard user on Back, Next or Close whenever the chrome changes under the same step
    const starts = !shown || frame.overlay.children[0] !== spot;
    const opened = starts || !shown || shown.step !== step.step;
    shown = step;
    if (starts) frame.setOverlay(spot, "free");
    // a step that opens moves the focus into the bubble, on its text
    if (opened) tour.focusText();
  }

  return { el, set, frame, tour };
}
