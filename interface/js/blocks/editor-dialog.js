// @ts-check
// The editor's one dialog (UB-14): leaving with unsaved changes (Cancel, Escape, "Back to the city" or a link) asks "Discard the changes to the
// layout?". The safe answer, "Keep editing", is first, solid and holds the focus; then "Discard". Close and Escape keep editing. The focus stays inside
// the dialog while it is open (Tab and Shift+Tab go round its three controls); once it closes, the focus goes back to the control that had it before it
// opened. The screen draws the backdrop and calls `open` and `close`.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";

let counter = 0;

/**
 * @param {{ onKeep: () => void, onDiscard: () => void }} handlers
 */
export function createDiscardDialog({ onKeep, onDiscard }) {
  counter += 1;
  const titleId = `wb-blk-ed-dd-${counter}`;
  const close = h("button", { type: "button", class: "pui-btn pui-link pui-surface wb-blk-icon-sm", "aria-label": "Close", title: "Close" }, icon("x", 16));
  const keep = h("button", { type: "button", class: "pui-btn pui-solid pui-theme wb-blk-ed-btn", text: "Keep editing" });
  const discard = h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-blk-ed-btn", text: "Discard" });
  close.addEventListener("click", () => onKeep());
  keep.addEventListener("click", () => onKeep());
  discard.addEventListener("click", () => onDiscard());
  const el = h("section", { class: "wb-blk pui-card wb-blk-ed-dialog", role: "dialog", "aria-modal": "true", "aria-labelledby": titleId, hidden: true },
    h("div", { class: "pui-card-header wb-blk-card-head" },
      h("h2", { class: "wb-blk-t-title", id: titleId, text: "Discard the changes to the layout?" }), h("span", { class: "wb-blk-head-gap" }), close),
    h("div", { class: "pui-card-content" }, h("div", { class: "wb-blk-actions" }, keep, discard)));

  /** The dialog's controls, in Tab order: Close (in the header), Keep editing, Discard. */
  const order = [close, keep, discard];
  el.addEventListener("keydown", (/** @type {{ key: string, shiftKey?: boolean, preventDefault: () => void, stopPropagation: () => void }} */ event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      onKeep();
      return;
    }
    if (event.key !== "Tab") return;
    const at = order.indexOf(/** @type {HTMLElement} */ (document.activeElement));
    const next = event.shiftKey ? (at <= 0 ? order.length - 1 : at - 1) : (at < 0 || at === order.length - 1 ? 0 : at + 1);
    event.preventDefault();
    order[next].focus();
  });

  /** @type {HTMLElement | null} the control that had the focus before the dialog opened */
  let opener = null;

  /** Show the dialog and put the focus on "Keep editing". */
  function open() {
    const active = /** @type {HTMLElement | null} */ (document.activeElement);
    if (el.hidden) opener = active && !el.contains(active) ? active : null;
    el.hidden = false;
    keep.focus();
  }
  /** Hide the dialog and give the focus back to the control that opened it, when it is still in the page. */
  function close_() {
    const wasOpen = !el.hidden;
    el.hidden = true;
    const back = opener;
    opener = null;
    if (wasOpen && back && back.isConnected && typeof back.focus === "function") back.focus();
  }
  return { el, open, close: close_, buttons: { close, keep, discard } };
}
