// @ts-check
// SCREEN-9, the chain audit view: every message of one chain between agents, oldest first, read only. On the computer (s9-c) the chain view (UB-17) is the
// right drawer of the building's chrome, under the top bar and the follow bar, left of the agent rail, above the closed bottom panel; the list stays open at
// the left and the decision toasts stand beside the drawer. On the phone (s9-p) the same view fills the bottom sheet at full, over the world, the follow bar
// and the agents' row. The screen composes the frame and the block and draws the model it is given; it answers, approves and fetches nothing.
// Close (and Escape when the view was not opened from another drawer content) closes the view where it stands: the drawer leaves the computer frame, the sheet
// goes back to its one line on the phone; then `onClose` tells the caller, which goes back to the building (SCREEN-3, or SCREEN-26 on the phone).
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: the view stands in that frame's drawer place
// or sheet, the frame's handlers and classes stay the host's, and the screen takes away only the view it put there.

import { createDesktopFrame, createPhoneFrame, backdropOf, shows, heldLast } from "./frame.js";
import { createChainView } from "../blocks/chain-view.js";

/**
 * @typedef {import("../blocks/audit-model.js").Chain} Chain
 * @typedef {import("../blocks/audit-model.js").Message} Message
 * @typedef {import("./frame.js").Backdrop} Backdrop
 * @typedef {import("./frame.js").LookOf} LookOf
 * @typedef {import("./frame.js").FrameHandlers} FrameHandlers
 * @typedef {import("./frame.js").Frame} Frame
 */

/**
 * The screen's model: the chain view's, and whether the view is open. `back` is the opener's words ("#12 · Add the pricing page") when the view was opened
 * from another drawer content, else null; `auditHref` is the drawer link's route to the audit screen with this chain as its filter.
 * @typedef {{ open?: boolean, state?: "ready" | "error", back?: string | null, auditHref: string, chain?: Chain, messages?: Message[] }} ChainAuditModel
 */

/**
 * The chain view's handlers. `onClose` is called after the screen closed the view (Close, Escape, or the phone's sheet brought down); `onBack` by
 * "Back to <opener>"; `onRetry` by Try again; the hrefs give each agent's drawer and each artifact's viewer.
 * @typedef {{ onClose: () => void, onBack: () => void, onRetry: () => void, agentHref: (agent: string) => string, pathHref: (path: string) => string }} ChainHandlers
 * @typedef {FrameHandlers & { chain?: Partial<ChainHandlers> }} ScreenHandlers
 */

/** The name the phone's sheet gives the view in its region name ("Messages of this chain, full"). */
export const SHEET_NAME = "Messages of this chain";

const none = () => {};
const nowhere = () => "#";

/**
 * The drawer leaves the computer frame. When it held the focus, the focus goes back to what opened it, else to the feed's selected tab (UB-17: Escape closes
 * it and the focus returns to the feed's line), else to the frame itself, never to the page's body.
 * @param {ReturnType<typeof createDesktopFrame>} frame
 * @param {HTMLElement | null} opener
 */
function focusBack(frame, opener) {
  const at = document.activeElement;
  if (!at || !frame.overlay.contains(at)) return;
  const usable = (/** @type {HTMLElement | null | undefined} */ node) => Boolean(node) && frame.el.contains(/** @type {Node} */ (node)) && !frame.overlay.contains(/** @type {Node} */ (node));
  const tabs = frame.panel && !frame.el.classList.contains("is-panel-hidden") ? frame.panel.tabs.tabs : [];
  const tab = tabs.find((t) => t.getAttribute("aria-selected") === "true") || tabs[0];
  /** @type {HTMLElement} */
  let target = frame.el;
  if (usable(opener)) target = /** @type {HTMLElement} */ (opener);
  else if (usable(tab)) target = tab;
  else frame.el.setAttribute("tabindex", "-1");
  target.focus({ preventScroll: true });
}

/**
 * What has the focus as a drawer opens, when it is in the frame and not in the drawer place: where the focus goes back when the drawer closes.
 * @param {ReturnType<typeof createDesktopFrame>} frame
 */
function openerIn(frame) {
  const at = /** @type {HTMLElement | null} */ (document.activeElement);
  return at && frame.el.contains(at) && !frame.overlay.contains(at) ? at : null;
}

/**
 * Build SCREEN-9 in one layout. The frame's parts are the board's: on the computer every part of the chrome, the bottom panel closed; on the phone the shell
 * with the follow bar, the agents' row and the feed's line, and no toast (the phone boards draw none). `frame`, when given, is the host's frame the view
 * opens in (its layout is the frame's; `backdrop` and the frame's handlers are then not used).
 * @param {{ layout?: "desk" | "phone", backdrop?: Backdrop, handlers?: ScreenHandlers, agentLook?: LookOf, frame?: Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  /** @type {ChainHandlers} */
  const chainOn = { onClose: none, onBack: none, onRetry: none, agentHref: nowhere, pathHref: nowhere, ...handlers.chain };
  let shown = false;
  /** What Close and Escape do: the layout sets it below. */
  let close = none;

  const view = createChainView({
    onClose: () => close(),
    onBack: () => chainOn.onBack(),
    onRetry: () => chainOn.onRetry(),
    agentHref: (agent) => chainOn.agentHref(agent),
    pathHref: (path) => chainOn.pathHref(path),
    agentLook,
  });

  /**
   * The screen's set: the view draws the model; an open model opens the view once (a later set redraws it where it stands), a closed one closes it without
   * calling onClose. An open view whose place a hosting frame gave to another screen meanwhile is put back.
   * @param {() => void} show
   * @param {() => void} hide
   * @param {() => boolean} held whether the view stands in its place now
   */
  function setter(show, hide, held) {
    /** @param {ChainAuditModel} model */
    return function set({ open = true, state = "ready", ...rest }) {
      view.set({ state, ...rest });
      if (open && (!shown || !held())) { shown = true; show(); }
      if (!open && shown) { shown = false; hide(); }
    };
  }

  if (host ? "shell" in host : layout === "phone") {
    const frame = host && "shell" in host ? host : createPhoneFrame({ backdrop: backdropOf(backdrop), agentLook, parts: { toasts: false }, handlers });
    if (!host) frame.el.classList.add("wb-scr-09");
    // the sheet going down, however it comes (Close, its handle, a drag, Escape), tells the caller once, when it held this view
    const unhook = frame.onSheetClose(() => {
      if (!shown || !heldLast(frame, view.el)) return;
      shown = false;
      chainOn.onClose();
    });
    const show = () => frame.shell.sheet.open({ el: view.el, name: SHEET_NAME, kind: "list" });
    const hide = () => { if (shows(frame, view.el)) frame.shell.sheet.close(); };
    // Close brings the sheet down and puts the focus on its handle; the sheet's close, however it comes (Close, its handle, a drag, Escape), reaches
    // onSheetClose above, which tells the caller once
    close = () => {
      if (shown && shows(frame, view.el)) hide(); else { shown = false; chainOn.onClose(); }
      frame.shell.sheet.grip.focus({ preventScroll: true });
    };
    return { el: frame.el, frame, view, set: setter(show, hide, () => shows(frame, view.el)), dispose: () => unhook() };
  }

  const frame = host && !("shell" in host) ? host : createDesktopFrame({ backdrop: backdropOf(backdrop), agentLook, handlers });
  if (!host) frame.el.classList.add("wb-scr-09");
  /** @type {HTMLElement | null} */
  let opener = null;
  const show = () => { opener = openerIn(frame); frame.setOverlay(view.el, "drawer"); };
  const hide = () => { if (!shows(frame, view.el)) return; focusBack(frame, opener); frame.setOverlay(null); };
  close = () => {
    shown = false;
    hide();
    chainOn.onClose();
  };
  return { el: frame.el, frame, view, set: setter(show, hide, () => shows(frame, view.el)), dispose: () => {} };      // a computer has no sheet to hear
}
