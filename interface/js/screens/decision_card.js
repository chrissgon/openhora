// @ts-check
// SCREEN-5, the decision card: one waiting decision opened over the building and answered there by its exact content (boards s5-c and s5-p). On a computer
// the card (UB-15) stands in the frame's right drawer, under the top bar and the follow bar, left of the agent rail and above the feed's closed line; the
// list, the rail, the world controls and the feed stay as the building view draws them. On the phone the same card opens in the shell's bottom sheet at
// full, which stops under the icon bar. The screen composes the frame and the card and adds nothing of its own: the card's data comes in through `set`, and
// what the person does goes out through the handlers (Close, Back, the answer words, the agent's link); the screen sends nothing.

import { createDesktopFrame, createPhoneFrame } from "./frame.js";
import { createDecisionCard } from "../blocks/decision-card.js";
import { cardName } from "../blocks/decision-card-model.js";

/**
 * @typedef {import("./frame.js").Backdrop} Backdrop
 * @typedef {import("./frame.js").Layout} Layout
 * @typedef {import("./frame.js").LookOf} LookOf
 * @typedef {import("./frame.js").FrameHandlers} FrameHandlers
 * @typedef {import("../blocks/decision-card.js").CardModel} CardModel
 * @typedef {import("../blocks/decision-card.js").CardHandlers} CardHandlers
 */

/**
 * The screen's model: the decision shown in the card, or null when no card is open (the building view as it was).
 * @typedef {{ card: CardModel | null }} DecisionCardScreen
 */

/**
 * The handlers: the frame's blocks' (merged over handlers that do nothing) and the card's. `card.onClose` is called once whenever the card closes, by its
 * Close button, by Escape, or on the phone by the sheet's handle bringing it down.
 * @typedef {{ frame?: FrameHandlers, card?: Partial<CardHandlers> }} DecisionCardHandlers
 */

const none = () => {};

/**
 * @param {{ layout: Layout, backdrop: Backdrop, handlers?: DecisionCardHandlers, agentLook?: LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  const phone = layout === "phone";
  const frameHandlers = handlers.frame || {};
  const own = handlers.card || {};
  /** Whether the card is open in the drawer or the sheet. */
  let open = false;
  /** Set while the screen itself takes the card away (a model with no card), so that the caller is not told of its own act. */
  let quiet = false;
  /** On the phone, the name the sheet's region was last opened with. */
  let sheetName = "";
  /** On a computer, what held the focus when the card opened, given the focus back when it closes. */
  /** @type {HTMLElement | null} */
  let opener = null;

  function closed() {
    sheetName = "";   // the sheet dropped the card: the next one opens it again
    if (!open) return;
    open = false;
    if (!quiet) (own.onClose || none)();
  }

  const mobile = phone ? createPhoneFrame({ backdrop, agentLook, handlers: { ...frameHandlers, phone: { ...frameHandlers.phone, onSheetClose() {
    closed();
    if (frameHandlers.phone && frameHandlers.phone.onSheetClose) frameHandlers.phone.onSheetClose();
  } } } }) : null;
  const desk = phone ? null : createDesktopFrame({ backdrop, agentLook, handlers: frameHandlers });

  const card = createDecisionCard({
    onBack: none, onAnswer: none, onStale: none, agentHref: () => "#", ...own, agentLook: own.agentLook || agentLook,
    onClose() { hide(); },
  });

  function hide() {
    if (!open) return;
    if (mobile) mobile.shell.sheet.close();   // the sheet's onSheetClose tells the caller
    if (desk) {
      // the focus was in the card, or nowhere: it goes back to what opened the card (the toast's Answer, a row of the list), never to the page's body
      const active = /** @type {HTMLElement | null} */ (document.activeElement);
      const lost = !active || active === document.body || card.el.contains(active);
      desk.setOverlay(null);
      const back = opener && opener.isConnected && !card.el.contains(opener) ? opener : null;
      opener = null;
      if (lost && back) back.focus();
    }
    closed();
  }

  /** @param {CardModel} model */
  function show(model) {
    card.set({ ...model, phone });
    const name = cardName(model.kind, model.agent.name, model.projectName);
    if (!open) {
      open = true;
      if (desk) {
        const active = /** @type {HTMLElement | null} */ (document.activeElement);
        opener = active && active !== document.body ? active : null;
        desk.setOverlay(card.el, "drawer");
      }
    }
    // the sheet's region carries the card's name: opened again when another decision comes into the open card (after Next decision), so the name follows it
    if (mobile && name !== sheetName) {
      const sheet = mobile.shell.sheet;
      const at = sheetName ? sheet.position() : "collapsed";   // where the person left the open card, kept for the next one
      sheetName = name;
      sheet.open({ el: card.el, name, kind: "card" });
      if (at !== "collapsed" && sheet.position() !== at) sheet.setPosition(at);
    }
    // once the card stands in the page, a cut title or project takes its tooltip
    setTimeout(() => card.measure(), 0);
  }

  /** @param {DecisionCardScreen} model */
  function set(model) {
    if (model.card) { show(model.card); return; }
    quiet = true;
    try { hide(); } finally { quiet = false; }
  }

  const frame = mobile || /** @type {ReturnType<typeof createDesktopFrame>} */ (desk);
  return { el: frame.el, set, frame, card };
}
