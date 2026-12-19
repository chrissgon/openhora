// @ts-check
// SCREEN-10, the audit screen: the whole record of messages between agents (FLOW-16, filter the whole record of agent conversations).
// On a computer (s10-c) it is the full view under the top bar: the world behind, the top bar (UB-01) and the agent rail (UB-21) of the frame, and the audit
// view (UB-17) centred, 960 px wide, in the frame's "full" place; the board draws no follow bar, no left list, no toasts, no world controls and no bottom panel.
// On the phone (s10-p) it is the bottom sheet at full: the icon bar above it, the audit view in the sheet; the shell hides the agents' row, the toasts and the
// zoom at full. The screen holds the chosen filters and gives them back with the route that holds them (`#/p/<project>/audit?agent=...`); the caller reads the
// messages again and sets them. It reaches no service and stores nothing: every word comes from the model it is given.

import { h } from "../dom.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";
import { createAuditView } from "../blocks/audit.js";
import { auditHref } from "../blocks/audit-model.js";

/**
 * @typedef {import("./frame.js").Backdrop} Backdrop
 * @typedef {import("./frame.js").LookOf} LookOf
 * @typedef {import("./frame.js").FrameHandlers} FrameHandlers
 * @typedef {import("../blocks/audit-model.js").FilterKey} FilterKey
 * @typedef {import("../blocks/audit-model.js").FilterOption} FilterOption
 * @typedef {Parameters<typeof import("../blocks/audit.js").delegationList>[0][number]} Delegation
 * @typedef {Parameters<typeof import("../blocks/audit.js").messageRows>[0][number]} Day
 * @typedef {Partial<Record<FilterKey, string | null>>} Chosen
 */

/**
 * The screen's model: the project the route names, the view's state and, when it is ready, the delegations in force, the values of the filters the data gives
 * (agent, chain or request, level, day), the chosen filters, the messages under each day's heading, whether "Show older" stands under the last row, and the
 * filter whose menu is open (a filter reopened after a reload, FLOW-16).
 * @typedef {{
 *   project: string,
 *   state: "loading" | "ready" | "empty" | "error",
 *   delegations?: Delegation[],
 *   options?: Partial<Record<FilterKey, FilterOption[]>>,
 *   chosen?: Chosen,
 *   days?: Day[],
 *   older?: boolean,
 *   open?: FilterKey | null,
 * }} AuditScreenModel
 */

/**
 * What the screen calls. `onFilter` gets the chosen filters after a choice and the route that holds them; `onClose` is Close, Escape, or the sheet put
 * down on the phone; `onOlder` reads the next 500 older messages; `onRetry` reads again after an error; `onCopy` copies a delegation's command and says
 * whether it did. `frame` is given to the frame's blocks as it is.
 * @typedef {{
 *   onClose?: () => void,
 *   onFilter?: (chosen: Chosen, href: string) => void,
 *   onOlder?: () => void,
 *   onRetry?: () => void,
 *   onCopy?: (command: string) => boolean | Promise<boolean>,
 *   agentHref?: (agent: string) => string,
 *   later?: (fn: () => void, ms: number) => unknown,
 *   frame?: FrameHandlers,
 * }} AuditHandlers
 */

/** The sheet's name on the phone, as the view's title says it. */
export const SHEET_NAME = "Messages between agents";

/** The view of the sheet, so that the phone reopens it at the position it had last (phone REQ-15). */
export const SHEET_VIEW = "audit";

/** The chrome the computer board draws around the view: the top bar and the agent rail only. */
const DESK_PARTS = Object.freeze({ follow: false, list: false, toasts: false, controls: false, panel: false });

/** The phone board's chrome: the icon bar over the sheet at full; no follow bar under it. */
const PHONE_PARTS = Object.freeze({ follow: false });

/**
 * The route of the screen with its chosen filters (world-layout's route table): `#/p/<project>/audit`, then the set filters in the bar's order.
 * @param {string} project
 * @param {Chosen} [chosen]
 */
export function routeOf(project, chosen = {}) {
  return auditHref(project, chosen);
}

/**
 * The audit screen. On a computer it builds the frame with the top bar and the rail and puts the view in the frame's full place; on the phone it builds the
 * phone frame and opens the view in the sheet, at full the first time.
 * @param {{ layout: "desk" | "phone", backdrop: Backdrop, handlers?: AuditHandlers, agentLook?: LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  const none = () => {};
  const phone = layout === "phone";
  const onClose = handlers.onClose || none;
  /** @type {AuditScreenModel} */
  let model = { project: "", state: "loading" };

  /** @param {FilterKey} key @param {string | null} value */
  function choose(key, value) {
    const chosen = { ...(model.chosen || {}), [key]: value };
    if (!value) delete chosen[key];
    model = { ...model, chosen, open: null };
    draw();
    if (handlers.onFilter) handlers.onFilter(chosen, routeOf(model.project, chosen));
  }

  // the view's Close and Escape: on the phone they put the sheet down, which tells the screen once (the sheet's own Escape then finds it collapsed), and the
  // focus goes to the sheet's handle rather than stay on a button in the hidden body
  const closeView = () => {
    if (!phone || !frame) { onClose(); return; }
    const sheet = /** @type {ReturnType<typeof createPhoneFrame>} */ (frame).shell.sheet;
    sheet.close();
    sheet.grip.focus({ preventScroll: true });
  };

  const view = createAuditView({
    onClose: () => closeView(),
    onFilter: choose,
    onOlder: handlers.onOlder || none,
    onRetry: handlers.onRetry || none,
    onCopy: handlers.onCopy || (() => false),
    agentHref: handlers.agentHref || (() => "#"),
    agentLook,
    later: handlers.later,
  });

  const frameHandlers = handlers.frame || {};
  /** @type {ReturnType<typeof createDesktopFrame> | ReturnType<typeof createPhoneFrame>} */
  let frame;
  if (phone) {
    const shellHandlers = { ...(frameHandlers.phone || {}), onSheetClose: () => onClose() };
    const phoneFrame = createPhoneFrame({ backdrop, parts: PHONE_PARTS, handlers: { ...frameHandlers, phone: shellHandlers }, agentLook });
    phoneFrame.el.classList.add("wb-scr-10-phone");
    phoneFrame.shell.sheet.open({ el: view.el, name: SHEET_NAME, kind: "list", view: SHEET_VIEW });
    frame = phoneFrame;
  } else {
    const deskFrame = createDesktopFrame({ backdrop, parts: DESK_PARTS, handlers: frameHandlers, agentLook });
    deskFrame.el.classList.add("wb-scr-10-desk");
    deskFrame.setOverlay(h("div", { class: "wb-scr-10-full" }, view.el), "full");
    frame = deskFrame;
  }

  function draw() {
    const { state, delegations = [], options = {}, chosen = {}, days = [], older = false } = model;
    view.set({ state, phone, delegations, options, chosen, days, older });
    if (state === "ready" && model.open) view.openFilter(model.open);
  }

  /** @param {AuditScreenModel} next */
  function set(next) {
    model = { ...next };
    draw();
  }

  return { el: frame.el, set, frame, view, route: () => routeOf(model.project, model.chosen || {}) };
}
