// @ts-check
// The ribbon frame (UB-20, SCREEN-27): the one mark of the fictional copy that the website frames, and the place it stands. The ribbon is a strip 44 px
// high at the very top of the page, in the page's flow, so the page under it is that much shorter and nothing is covered: the library's soft warn badge,
// then the "next step" button only under reduced motion, then the "start over" button, each a library outline button at the control height, centred.
// It shows no step, autopilot state or timer, so playing and taken over look the same, and nothing in it moves. The frame puts the strip first, so Tab
// reaches it before the top bar. The failure note is the card's failure line as the copy's two errors draw it (a write the copy does not do, a hash that
// is not the decision's): the soft error note with the sentence it is given, never a hash.
// The real page never draws this block, so the module names nothing of the copy that uses it: its words come from the caller (the gallery's data
// today), the buttons call their handlers, and the caller says whether motion is reduced. It runs no autopilot and reads no media query.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";

/**
 * The ribbon. `words`: the strip's accessible name, the badge and the two buttons. `set({ reduced })` draws the next-step button between the badge and
 * the start-over button under reduced motion and takes it out otherwise; before any `set` the strip holds the badge and the start-over button only.
 * @param {{ words: { label: string, badge: string, next: string, startOver: string }, onNextStep: () => void, onStartOver: () => void }} options
 */
export function createRibbon({ words, onNextStep, onStartOver }) {
  const badge = h("span", { class: "pui-badge pui-soft pui-warn", text: words.badge });
  const next = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: words.next });
  const startOver = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: words.startOver });
  next.addEventListener("click", () => onNextStep());
  startOver.addEventListener("click", () => onStartOver());
  const el = h("div", { class: "wb-blk wb-blk-dm-ribbon", role: "note", "aria-label": words.label }, badge, startOver);

  /**
   * `reduced`: the page is under `prefers-reduced-motion: reduce`, so the autopilot does not advance by itself and the next-step button shows the next step.
   * @param {{ reduced: boolean }} model
   */
  function set({ reduced }) {
    if (reduced) {
      if (!el.contains(next)) el.insertBefore(next, startOver);
      return;
    }
    if (!el.contains(next)) return;
    const had = document.activeElement === next;
    next.remove();
    // a focus on the part that leaves goes to the strip's other control instead of being lost
    if (had) startOver.focus({ preventScroll: true });
  }
  return { el, set, next, startOver };
}

/**
 * The frame: the ribbon first, then the page in the height it leaves. The host gives the frame its height (the viewport on a real page); `phone` draws the
 * badge at the phone's badge size (the design system's 13.7 px).
 * @param {{ ribbon: HTMLElement, page?: HTMLElement | null, phone?: boolean }} parts
 */
export function createRibbonFrame({ ribbon, page = null, phone = false }) {
  const slot = h("div", { class: "wb-blk-dm-page" }, page);
  const el = h("div", { class: phone ? "wb-blk wb-blk-dm-frame is-phone" : "wb-blk wb-blk-dm-frame" }, ribbon, slot);
  return { el, page: slot };
}

/**
 * The card's failure line as the copy draws its two errors: the soft error note with its icon and `sentence`, announced as an alert. It stands above the
 * control that sent the write, which the card enables again for another try. The sentence is the one the write was refused with (the service's 409
 * sentence, or the card's own sentence for a hash that is not the decision's); the note adds nothing to it.
 * @param {string} sentence
 */
export function failureNote(sentence) {
  return h("div", { class: "wb-blk wb-blk-note pui-soft pui-error", role: "alert" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text: sentence }));
}
