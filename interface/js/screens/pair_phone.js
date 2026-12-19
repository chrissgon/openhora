// @ts-check
// SCREEN-22, the "Pair a phone" dialog (boards s22-c and s22-p): the building's chrome as the frame draws it, dimmed, and over it the dialog of the forms
// and dialogs block (UB-09b's pairing body: the one-time code with its state and line, the check code, the two statements, the QR and the address under it,
// or the service's refusal when no code is made; Close at the foot). The dim leaves two things live, as the boards draw them: the decision toasts stand
// over it, and a hole is cut where the inbox button stands, so that a decision that arrives while a phone is paired can still be reached.
// The screen stores nothing and reaches no service: the code comes in through `set`, and Close, the cross and Escape call the screen's handler.

import { h } from "../dom.js";
import { createDialog } from "../blocks/dialog.js";
import { pairBody, PAIR_TITLE } from "../blocks/pairing.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";

/**
 * The screen's model: the code the service made, or the refusal it gave when it made none (phone access off, too many phones paired).
 * @typedef {{ code?: import("../blocks/pairing.js").PairCode, refusal?: import("../blocks/pairing.js").PairRefusal }} PairPhoneModel
 */

/**
 * The screen's own handlers: `onClose` is called by Close, the cross and Escape (the boards go back to the building); `copy` puts the refusal's start line
 * on the clipboard.
 * @typedef {{ onClose?: () => void, copy?: (text: string) => Promise<boolean> }} PairHandlers
 * @typedef {import("./frame.js").FrameHandlers & { pair?: PairHandlers }} PairPhoneHandlers
 */

/** The words the inbox button's name starts with, in the top bar (UB-01) and in the phone's icon bar (UB-19). */
const INBOX_NAME = "Waiting for you";

/**
 * @param {{ layout: import("./frame.js").Layout, backdrop: import("./frame.js").Backdrop, handlers?: PairPhoneHandlers,
 *   agentLook?: import("./frame.js").LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  const pair = handlers.pair || {};
  const desk = layout === "desk" ? createDesktopFrame({ backdrop, handlers, agentLook }) : null;
  const phone = desk ? null : createPhoneFrame({ backdrop, handlers, agentLook });
  const frame = /** @type {NonNullable<typeof desk> | NonNullable<typeof phone>} */ (desk || phone);
  const root = frame.el;
  root.classList.add("wb-scr-22-root", `wb-scr-22-${layout}`);

  // the toasts stand over the dim (the boards' "is-above-dim"): their stack is moved into a layer of this screen above the overlay
  if (desk && desk.toasts) root.append(h("div", { class: "wb-scr-22-above" }, desk.toasts.el));

  const dialog = createDialog({ title: PAIR_TITLE, safe: "Close", onClose: close, onSafe: close });
  const dim = h("div", { class: "wb-scr-22-dim", "aria-hidden": "true" });
  const holder = h("div", { class: "wb-scr-22-dialog" }, dialog.el);
  const stage = h("div", { class: "wb-scr-22-stage" }, dim, holder);
  holder.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => { if (event.key === "Escape") dialog.close.click(); });

  /** The inbox button of the chrome, whose place the dim leaves open. */
  function inbox() {
    if (phone) return phone.shell.bar.buttons.inbox;
    const top = desk && desk.top;
    if (!top) return null;
    return Array.from(top.el.querySelectorAll("button")).find((b) => (b.getAttribute("aria-label") || "").startsWith(INBOX_NAME)) || null;
  }

  /**
   * Cut the dim's hole over the inbox button: its top left corner, measured in the frame's own pixels (the screens page draws a frame scaled down to its
   * box), written as the dim's position properties; the hole's size is the button's, the control height of the style. Without a layout (no box measured)
   * the dim stays whole.
   */
  function measure() {
    const button = inbox();
    if (!button || typeof button.getBoundingClientRect !== "function" || typeof root.getBoundingClientRect !== "function") return false;
    const box = root.getBoundingClientRect();
    const at = button.getBoundingClientRect();
    if (!box.width || !at.width) return false;
    const scale = root.offsetWidth ? box.width / root.offsetWidth : 1;
    const px = (/** @type {number} */ n) => `${Math.round(n / scale)}px`;
    dim.style.setProperty("--wb-x", px(at.left - box.left));
    dim.style.setProperty("--wb-y", px(at.top - box.top));
    return true;
  }
  // measured again when the frame changes size and when the dim is laid out (shown in the overlay)
  if (typeof ResizeObserver === "function") {
    const watch = new ResizeObserver(() => measure());
    watch.observe(root);
    watch.observe(dim);
  }

  let shown = false;

  // The dialog is opened with the native show(), not the block's open() (showModal): a modal dialog makes everything else inert, and the boards keep the
  // toasts and the inbox live above the dim. It is still named modal, as the board marks it, and the focus goes to Close, the safe action, as open() does.
  // A dialog block that opens modal for its own content but leaves chosen parts of the page live is an open question of the dialog block (UB-09).
  dialog.el.setAttribute("aria-modal", "true");

  function show() {
    if (shown) return;
    shown = true;
    frame.setOverlay(stage, "dialog");
    if (!dialog.el.open) { if (typeof dialog.el.show === "function") dialog.el.show(); else dialog.el.setAttribute("open", ""); }
    measure();
    focus();
  }

  /** Close, the cross and Escape: the dialog leaves the screen and the handler is told (the boards go back to the building). */
  function close() {
    shown = false;
    frame.setOverlay(null);
    if (pair.onClose) pair.onClose();
  }

  /**
   * Draw the dialog over the chrome: the code with its state, or the refusal.
   * @param {PairPhoneModel} model
   */
  function set(model) {
    dialog.set({ body: pairBody({ code: model.code, refusal: model.refusal, copy: pair.copy }) });
    show();
  }

  /** Give the focus to Close, the safe action, as the dialog block does when it opens; `show` calls it each time the dialog appears. */
  function focus() {
    dialog.safe.focus({ preventScroll: true });
  }

  return { el: root, set, frame, dialog, focus, measure, isShown: () => shown };
}
