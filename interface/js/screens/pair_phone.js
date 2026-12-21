// @ts-check
// SCREEN-22, the "Pair a phone" dialog (boards s22-c and s22-p): the building's chrome as the frame draws it, dimmed, and over it the dialog of the forms
// and dialogs block (UB-09b's pairing body: the one-time code with its state and line, the check code, the two statements, the QR and the address under it,
// or the service's refusal when no code is made; Close at the foot). The dim leaves two things live, as the boards draw them: the decision toasts stand
// over it, and a hole is cut where the inbox button stands, so that a decision that arrives while a phone is paired can still be reached.
// The screen stores nothing and reaches no service: the code comes in through `set`, and Close, the cross and Escape call the screen's handler.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: the dialog stands in that frame's overlay, the
// frame's handlers stay the host's, and the toasts are lifted over the dim in place (a class on the frame) instead of being moved. `set(null)` takes the
// dialog away, and every class the screen put on the frame, without telling the handler; the overlay is emptied only while it still holds the dialog.

import { h } from "../dom.js";
import { createDialog } from "../blocks/dialog.js";
import { pairBody, PAIR_TITLE } from "../blocks/pairing.js";
import { createDesktopFrame, createPhoneFrame, backdropOf } from "./frame.js";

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
 * `frame`, when given, is the host's frame the dialog opens in (its layout is the frame's; `backdrop` and the frame's handlers are then not used); without
 * it the screen builds its own over `backdrop`. In a host's frame the model may be null, which takes the dialog away.
 * @param {{ layout?: import("./frame.js").Layout, backdrop?: import("./frame.js").Backdrop, handlers?: PairPhoneHandlers,
 *   agentLook?: import("./frame.js").LookOf, frame?: import("./frame.js").Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  const pair = handlers.pair || {};
  const built = host || (layout === "desk" ? createDesktopFrame({ backdrop: backdropOf(backdrop), handlers, agentLook })
    : createPhoneFrame({ backdrop: backdropOf(backdrop), handlers, agentLook }));
  const desk = "shell" in built ? null : built;
  const phone = "shell" in built ? built : null;
  const frame = built;
  const root = frame.el;
  /** The classes the screen puts on the frame: for good on its own frame, only while the dialog is shown on a host's. */
  const marks = ["wb-scr-22-root", `wb-scr-22-${phone ? "phone" : "desk"}`, ...(host && desk ? ["wb-scr-22-lift"] : [])];
  if (!host) root.classList.add(...marks);

  // the toasts stand over the dim (the boards' "is-above-dim"): their stack is moved into a layer of this screen above the overlay. A host's toasts stay
  // where the host put them, lifted by the class `wb-scr-22-lift` while the dialog is shown
  if (!host && desk && desk.toasts) root.append(h("div", { class: "wb-scr-22-above" }, desk.toasts.el));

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
    if (frame.signal) frame.signal.addEventListener("abort", () => watch.disconnect());   // let go with the frame
  }

  let shown = false;

  // The dialog is opened with the native show(), not the block's open() (showModal): a modal dialog makes everything else inert, and the boards keep the
  // toasts and the inbox live above the dim. It is still named modal, as the board marks it, and the focus goes to Close, the safe action, as open() does.
  // A dialog block that opens modal for its own content but leaves chosen parts of the page live is an open question of the dialog block (UB-09).
  dialog.el.setAttribute("aria-modal", "true");

  function show() {
    // put in the overlay when it opens, and again if another screen of the host was given the overlay meanwhile
    if (shown && frame.overlay.children[0] === stage) return;
    shown = true;
    if (host) root.classList.add(...marks);
    frame.setOverlay(stage, "dialog");
    if (!dialog.el.open) { if (typeof dialog.el.show === "function") dialog.el.show(); else dialog.el.setAttribute("open", ""); }
    measure();
    focus();
  }

  /** The dialog leaves the screen: the overlay emptied while it still holds it, and the classes put on a host's frame taken away. */
  function hide() {
    shown = false;
    if (frame.overlay.children[0] === stage) frame.setOverlay(null);
    if (host) root.classList.remove(...marks);
  }

  /** Close, the cross and Escape: the dialog leaves the screen and the handler is told (the boards go back to the building). */
  function close() {
    hide();
    if (pair.onClose) pair.onClose();
  }

  /**
   * Draw the dialog over the chrome: the code with its state, or the refusal. Null (in a host's frame) takes the dialog away and tells no handler.
   * @param {PairPhoneModel | null} model
   */
  function set(model) {
    if (!model) {
      if (shown) hide();
      return;
    }
    dialog.set({ body: pairBody({ code: model.code, refusal: model.refusal, copy: pair.copy }) });
    show();
  }

  /** Give the focus to Close, the safe action, as the dialog block does when it opens; `show` calls it each time the dialog appears. */
  function focus() {
    dialog.safe.focus({ preventScroll: true });
  }

  return { el: root, set, frame, dialog, focus, measure, isShown: () => shown };
}
