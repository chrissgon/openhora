// @ts-check
// The tour (UB-13): the Watcher owl speaking each step in a bubble beside, under or above a spotlight on the real element. The spotlight is a 2 px theme ring round the
// element whose own spread shadow dims everything else by half black, so the element needs no copy. The bubble holds the owl's avatar, the step's text,
// Close, the count ("2 of 5"), Back (disabled on the first step) and Next ("Finish" on the last). The tour writes nothing and activates no control: each
// button calls its handler, and the screen moves the camera, shows a hidden panel and opens the guide again when the tour ends.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { stepName } from "./guide-model.js";

/** The owl that speaks the tour, as its avatar names it. */
export const OWL = "Reception";

/** The spotlight's ring, for a screen that places it itself. */
export function spotRing() {
  return h("span", { class: "wb-blk-tour-ring", "aria-hidden": "true" });
}

/**
 * The spotlight on an element: the element itself (a control, or the screen's box over a place of the world), wrapped with the ring round it at an even
 * 4 px gap; the bubble may be added to the wrapper. The screen places the wrapper; the block writes no position.
 * @param {HTMLElement} target
 */
export function spotlight(target) {
  return h("span", { class: "wb-blk wb-blk-tour-target" }, target, spotRing());
}

/**
 * The owl's bubble. `art` draws the owl's art in its avatar (the empty slot when not given).
 * @param {{ onBack: () => void, onNext: () => void, onFinish: () => void, onClose: () => void, art?: () => HTMLElement }} handlers
 */
export function createTour({ onBack, onNext, onFinish, onClose, art }) {
  const text = h("p", { class: "wb-blk-tour-text", tabindex: "-1" });
  const close = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Close", title: "Close" }, icon("x", 16));
  const count = h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tour-count" });
  const back = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-tour-btn", type: "button", text: "Back" });
  const next = h("button", { class: "pui-btn pui-solid pui-theme wb-blk-tour-btn", type: "button", text: "Next" });
  const owl = `${OWL}, idle`;
  const el = h("section", { class: "wb-blk pui-card wb-blk-tour-bubble", role: "dialog" },
    h("div", { class: "wb-blk-tour-top" },
      h("span", { class: "wb-blk-av-stack" },
        h("span", { class: "wb-blk-avatar", role: "img", "aria-label": owl, title: owl }, art ? art() : h("span", { class: "wb-blk-avatar-art" }), h("span", { class: "wb-blk-avatar-mark", "aria-hidden": "true" })),
        h("span", { class: "wb-blk-av-cap", title: OWL, text: OWL })),
      text, close),
    h("div", { class: "wb-blk-tour-foot" }, count, back, next));

  let last = false;
  close.addEventListener("click", () => onClose());
  back.addEventListener("click", () => onBack());
  next.addEventListener("click", () => (last ? onFinish() : onNext()));
  // Escape ends the tour, and only the tour: a drawer under it stays open until a second Escape
  el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    onClose();
  });

  /**
   * Draw a step. `side` places the bubble beside the element ("right", "left"), under it ("below", "below-end" when it hangs from its right end) or above it
   * ("above"), or alone (null, the bubble drawn by itself); `phone` takes the phone's width. `back` false disables Back whatever the step's number (the first
   * step shown of a tour whose earlier steps were passed over); when it is not given, Back is disabled on step 1. A screen that must move the bubble along
   * the element's side adds its own class.
   * @param {{ step: number, count: number, text: string, side?: "right" | "left" | "below" | "above" | "below-end" | null, phone?: boolean, back?: boolean }} model
   */
  function set({ step, count: total, text: words, side = null, phone = false, back: allowed }) {
    last = step === total;
    el.setAttribute("aria-label", stepName(step, total));
    text.textContent = words;
    count.textContent = `${step} of ${total}`;
    next.textContent = last ? "Finish" : "Next";
    if (allowed === false || (allowed === undefined && step <= 1)) back.setAttribute("disabled", ""); else back.removeAttribute("disabled");
    const place = side === "right" ? ["is-right"] : side === "left" ? ["is-left"] : side === "below" ? ["is-below"] : side === "above" ? ["is-above"]
      : side === "below-end" ? ["is-below", "is-end"] : ["is-alone"];
    for (const cls of ["is-right", "is-left", "is-below", "is-above", "is-end", "is-alone", "is-phone"]) el.classList.remove(cls);
    el.classList.add(...place, ...(phone ? ["is-phone"] : []));
  }

  /** Move the focus into the bubble, on its text, as a step that opens does. */
  function focusText() {
    text.focus();
  }

  return { el, set, focusText, parts: { text, close, back, next, count } };
}
