// @ts-check
// The dialog of the forms and dialogs block (UB-09): the library's card as the surface of the native dialog (pui-modal), in this order: the title with Close
// at the right, the body, the actions at the right (the safe action first, the one that acts last: the solid error button for an erase, the solid theme
// button for a confirmation). When it opens the focus is on the safe action; Tab and Shift+Tab stay inside it; Escape closes it, never while its request is
// in flight; closing returns the focus to the control that opened it. While the request is in flight the acting button shows the scale's spinner and one
// line ("Erasing...") and both buttons are disabled. The erase dialogs' body: the lead sentence, the check box, the failure line in a soft error block,
// then what the erasure does not reach as a bulleted list. The dialog calls its handlers; it sends nothing and reads nothing.

import { h, fill } from "../dom.js";
import { icon } from "../frame/icons.js";
import { spinner } from "./spinner.js";
import { createCheck } from "./forms.js";

let counter = 0;

/** What an erasure does not reach, one sentence per closed word of the erase answer (agents REQ-42), in the boards' words; an unknown word is shown as itself. */
export const NOT_REACHED = Object.freeze({
  agent_records: "Copies of the text inside messages between agents stay.",
  review_findings: "Copies inside review records stay.",
  earlier_exports: "An export made before the erasure is not reached.",
  model_provider: "Copies already sent to the model provider in earlier turns are not erased.",
  thread_replies: "Replies that agents wrote after receiving the text stay.",
});
/** The words the boards draw, in their order. */
export const NOT_REACHED_ALL = Object.freeze(["agent_records", "review_findings", "earlier_exports", "model_provider", "thread_replies"]);
export const NOT_REACHED_LEAD = "The erasure does not reach:";
export const ERASE_MEMORIES_TOO = "Erase these memories too";

const FOCUSABLE = "button,input,select,textarea,a,[tabindex]";   // no spaces: one selector list

/**
 * @typedef {{ word: string, tone: "error" | "theme", busy?: string }} Act
 * @typedef {{ body?: Node[], busy?: boolean }} DialogModel
 */

/**
 * A bulleted list of separate statements: a small muted disc, a hanging indent.
 * @param {string[]} lines
 * @returns {HTMLElement}
 */
export function bulletList(lines) {
  return h("ul", { class: "wb-blk-list wb-blk-t-small" }, ...lines.map((line) => h("li", { text: line })));
}

/**
 * A soft note: the warning (triangle-alert, role note) or the failure line (circle-alert, role alert).
 * @param {"warn" | "error"} tone
 * @param {string} text
 * @returns {HTMLElement}
 */
export function note(tone, text) {
  return h("div", { class: `wb-blk-note pui-soft pui-${tone}`, role: tone === "error" ? "alert" : "note" },
    icon(tone === "error" ? "circle-alert" : "triangle-alert", 16), h("span", { class: "wb-blk-note-text", text }));
}

/**
 * The lead paragraph of a dialog body: the sentence that says what the dialog is about.
 * @param {string} text
 * @returns {HTMLElement}
 */
export function leadLine(text) {
  return h("p", { class: "wb-blk-lead", text });
}

/**
 * The body of an erase dialog: `lead` (the sentence that names what is erased), the check box `memoriesToo` when the erase can take the memories made from
 * it (its state is `checked`), the failure line `failure` when the last try failed, and what the erasure does not reach (`notReached`, closed words).
 * @param {{ lead: string, memoriesToo?: boolean, checked?: boolean, failure?: string | null, notReached?: string[], onCheck?: (checked: boolean) => void }} spec
 * @returns {{ nodes: Node[], check: HTMLInputElement | null }}
 */
export function eraseBody({ lead, memoriesToo, checked, failure, notReached = [...NOT_REACHED_ALL], onCheck }) {
  const box = memoriesToo ? createCheck({ label: ERASE_MEMORIES_TOO, checked, onChange: onCheck }) : null;
  const known = /** @type {Record<string, string>} */ (NOT_REACHED);
  const nodes = [
    leadLine(lead),
    box ? box.el : null,
    failure ? note("error", failure) : null,
    h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-plain", text: NOT_REACHED_LEAD }),
    bulletList(notReached.map((word) => known[word] || word)),
  ].filter((n) => n !== null);
  return { nodes: /** @type {Node[]} */ (nodes), check: box ? box.input : null };
}

/**
 * A dialog: `title`, the safe action's word `safe` (Cancel, Keep editing, Close) and, when it can act, `act` (its word, its tone, its in-flight line).
 * `onSafe` is called by the safe action, `onClose` by Close and Escape, `onAct` by the acting button: the screen then sets `busy`, and on the answer either
 * closes the dialog or sets the failure line in the body.
 * @param {{ title: string, safe: string, act?: Act, onSafe?: () => void, onAct?: () => void, onClose?: () => void }} spec
 */
export function createDialog({ title, safe, act, onSafe, onAct, onClose }) {
  counter += 1;
  const titleId = `wb-blk-dialog-${counter}`;
  const close = /** @type {HTMLButtonElement} */ (h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Close", title: "Close" }, icon("x", 16)));
  const head = h("div", { class: "pui-card-header wb-blk-card-head" }, h("h2", { class: "wb-blk-t-title", id: titleId, text: title }), h("span", { class: "wb-blk-head-gap" }), close);
  const safeButton = /** @type {HTMLButtonElement} */ (h("button", { class: "pui-btn pui-outline pui-surface wb-blk-btn", type: "button", text: safe }));
  const actButton = act ? /** @type {HTMLButtonElement} */ (h("button", { class: `pui-btn pui-solid pui-${act.tone} wb-blk-btn`, type: "button", text: act.word })) : null;
  const actions = h("div", { class: "wb-blk-actions" }, safeButton, actButton);
  const content = h("div", { class: "pui-card-content" }, actions);
  const card = h("section", { class: "pui-card wb-blk-dialog" }, head, content);
  const el = /** @type {HTMLDialogElement} */ (h("dialog", { class: "wb-blk pui-modal", "aria-labelledby": titleId }, card));

  let busy = false;
  let shown = false;   // opened by `open` and not yet closed by `shut` or by the browser
  /** @type {HTMLElement | null} */
  let opener = null;

  /** Close the dialog and give the focus back to what opened it; refused while the request is in flight. */
  function shut() {
    if (busy) return false;
    shown = false;
    if (el.open) el.close();
    const back = opener;
    opener = null;
    if (back && typeof back.focus === "function") back.focus({ preventScroll: true });
    return true;
  }

  close.addEventListener("click", () => { if (shut() && onClose) onClose(); });
  safeButton.addEventListener("click", () => { if (shut()) (onSafe || onClose || (() => {}))(); });
  if (actButton && onAct) actButton.addEventListener("click", () => { if (!busy) onAct(); });
  // Escape: the native dialog's cancel; it is refused while in flight, and otherwise closes through `shut` so that the focus goes back to the opener
  el.addEventListener("cancel", (/** @type {Event} */ event) => {
    event.preventDefault();
    if (shut() && onClose) onClose();
  });
  // a close this block did not make: the browser closes a dialog on a repeated Escape whose cancel it no longer lets be refused. In flight the dialog opens
  // again; otherwise the focus goes back to the opener and `onClose` is told, as `shut` would
  el.addEventListener("close", () => {
    if (!shown) return;
    if (busy) { if (!el.open) el.showModal(); return; }
    shown = false;
    const back = opener;
    opener = null;
    if (back && typeof back.focus === "function") back.focus({ preventScroll: true });
    if (onClose) onClose();
  });
  // Tab and Shift+Tab stay inside the dialog (the native dialog would let the focus out to the browser's own controls)
  el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "Tab") return;
    const stops = /** @type {HTMLElement[]} */ ([...card.querySelectorAll(FOCUSABLE)]).filter((n) => !(/** @type {HTMLButtonElement} */ (n)).disabled && !n.hidden);
    if (!stops.length) { event.preventDefault(); return; }
    const first = stops[0], last = stops[stops.length - 1];
    const at = document.activeElement;
    if (event.shiftKey && (at === first || !card.contains(at))) { event.preventDefault(); last.focus(); }
    else if (!event.shiftKey && (at === last || !card.contains(at))) { event.preventDefault(); first.focus(); }
  });

  /**
   * Draw the body (the nodes before the actions) and the in-flight state. When a request ends (busy goes back to false) the safe action holds the focus
   * again: the buttons were disabled, so the focus had nowhere to stay.
   * @param {DialogModel} model
   */
  function set({ body, busy: inFlight = false }) {
    const was = busy;
    busy = inFlight;
    if (body) fill(content, ...body, actions);
    safeButton.disabled = busy;
    if (actButton && act) {
      actButton.disabled = busy;
      if (busy) { actButton.setAttribute("aria-busy", "true"); fill(actButton, spinner(12), act.busy || act.word); }
      else { actButton.removeAttribute("aria-busy"); fill(actButton, act.word); }
    }
    if (was && !busy && el.open) safeButton.focus();
  }

  /**
   * Open the dialog over the page (the native modal: the page behind is inert and dimmed by the library's backdrop) with the focus on the safe action.
   * @param {HTMLElement | null} [from] the control that opened it, which gets the focus back
   */
  function open(from = null) {
    opener = from || /** @type {HTMLElement | null} */ (document.activeElement);
    shown = true;
    if (!el.open) el.showModal();
    safeButton.focus();
  }

  return { el, card, head, close, safe: safeButton, act: actButton, set, open, shut, isBusy: () => busy };
}
