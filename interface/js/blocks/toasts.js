// @ts-check
// The decision toasts (UB-06): a stack at the bottom right of the world's free area, 16 px left of the fixed column (the agent rail and the floating world
// group), its bottom level with the group's, or 16 px left of an open right drawer (`shifted`). Each toast names the agent (its avatar with the waiting mark,
// its name a link to its drawer), the project and the kind, and carries Close and Answer; it has no timer. With more than three open, "+N more waiting"
// stands at the top of the stack and its Answer opens the oldest of the N. The stack is a polite live region. It draws and calls its handlers: it opens no
// route, reads nothing and keeps nothing (the screen keeps the closed ids). Every word that came from data is set as text.

import { h } from "../dom.js";
import { bust } from "./bust.js";
import { syncChildren } from "./children.js";
import { toastStack, toastSentence, toastRest, moreWords, waitingName } from "./toasts-model.js";
import * as format from "../format.js";

/**
 * @typedef {import("./toasts-model.js").ToastItem} ToastItem
 * @typedef {(agent: string) => import("../office/art/character/appearance.js").Appearance | undefined} LookOf  called with the agent's id, unchanged
 * @typedef {{ onAnswer: (item: ToastItem) => void, onClose: (item: ToastItem) => void, agentHref: (agent: string, project: string) => string, agentLook?: LookOf }} ToastHandlers
 */

/**
 * A button of a toast: Close is the library's outline button, Answer the solid theme one, at the right end.
 * @param {"Close" | "Answer"} word
 * @param {() => void} press
 */
function button(word, press) {
  const cls = word === "Answer" ? "pui-btn pui-solid pui-theme" : "pui-btn pui-outline pui-surface";
  const node = h("button", { class: cls, type: "button", text: word });
  node.addEventListener("click", () => press());
  return node;
}

/**
 * One decision toast, alone: "<agent> needs you in <project>: <kind>" after the agent's avatar, the name a link to the agent's drawer, then Close and Answer.
 * @param {ToastItem} item
 * @param {ToastHandlers} handlers
 * @returns {HTMLElement}
 */
export function decisionToast(item, { onAnswer, onClose, agentHref, agentLook }) {
  const who = format.agentWord(item.agent);
  const waiting = waitingName(item.agent);
  const look = agentLook ? agentLook(item.agent) : undefined;
  const art = look ? bust(look) : h("span", { class: "wb-blk-avatar-art" });
  const avatar = h("span", { class: "wb-blk-avatar", role: "img", "aria-label": waiting, title: waiting }, art, h("span", { class: "wb-blk-avatar-mark is-waiting", "aria-hidden": "true" }));
  const text = h("p", { class: "wb-blk-toast-text" }, h("a", { class: "wb-blk-name-link", href: agentHref(item.agent, item.project), text: who }), toastRest(item));
  return h("article", { class: "pui-card wb-blk-toast", "aria-label": toastSentence(item) },
    h("div", { class: "pui-card-content wb-blk-toast-body" },
      h("div", { class: "wb-blk-toast-who" }, avatar, text),
      h("div", { class: "wb-blk-toast-actions" }, button("Close", () => onClose(item)), button("Answer", () => onAnswer(item)))));
}

/**
 * The "+N more waiting" toast, alone: its words and Answer, which opens the decision `oldest()` names when pressed.
 * @param {number} count
 * @param {() => ToastItem} oldest
 * @param {{ onAnswer: (item: ToastItem) => void }} handlers
 * @returns {{ el: HTMLElement, setCount: (count: number) => void }}
 */
export function moreToast(count, oldest, { onAnswer }) {
  const words = h("p", { class: "wb-blk-toast-text", text: moreWords(count) });
  const el = h("article", { class: "pui-card wb-blk-toast", "aria-label": moreWords(count) },
    h("div", { class: "pui-card-content wb-blk-toast-body wb-blk-toast-row" }, words, button("Answer", () => onAnswer(oldest()))));
  /** @param {number} next */
  const setCount = (next) => { words.textContent = moreWords(next); el.setAttribute("aria-label", moreWords(next)); };
  return { el, setCount };
}

/** The nodes of `root` that take the focus, in page order (the toasts hold buttons and links only). @param {HTMLElement} root @returns {HTMLElement[]} */
function focusables(root) {
  /** @type {HTMLElement[]} */
  const found = [];
  const walk = (/** @type {HTMLElement} */ node) => {
    for (const child of Array.from(node.children)) {
      const el = /** @type {HTMLElement} */ (child);
      if (typeof el.getAttribute !== "function") continue;   // a text node of a test document has no attributes
      if (el.tagName === "BUTTON" || el.tagName === "A") found.push(el);
      walk(el);
    }
  };
  walk(root);
  return found;
}

/** The end of each node's arrival still waiting for its animation: a node that joins again (the "+N" toast) ends the earlier one first. */
/** @type {WeakMap<HTMLElement, () => void>} */
const arrivals = new WeakMap();

/**
 * A toast that joins the stack rises 8 px and fades in once (none under reduced motion, by the stylesheet); a toast that stays never plays it again. The end
 * removes both of its listeners, so a node never gathers them, even where no animation runs to end them.
 * @param {HTMLElement} node
 */
function arriving(node) {
  const earlier = arrivals.get(node);
  if (earlier) earlier();
  node.classList.add("is-arriving");
  const done = () => {
    node.classList.remove("is-arriving");
    node.removeEventListener("animationend", done);
    node.removeEventListener("animationcancel", done);
    arrivals.delete(node);
  };
  arrivals.set(node, done);
  node.addEventListener("animationend", done);
  node.addEventListener("animationcancel", done);
  return node;
}

/**
 * The stack. `set` draws the decisions given, minus the closed ids: a toast already drawn keeps its node, so the live region announces only the toasts
 * that join, and a focused control stays focused; when the toast that held the focus leaves, the focus goes to the same control (the name, Close or
 * Answer) of the toast that now stands at its place, or of the last toast when none follows; with no toast left it is not moved.
 * @param {ToastHandlers} handlers
 */
export function createToasts(handlers) {
  const el = h("div", { class: "wb-blk wb-blk-toasts", role: "region", "aria-label": "Decisions waiting", "aria-live": "polite" });
  /** @type {Map<number, HTMLElement>} */
  const nodes = new Map();
  /** @type {ToastItem | null} */
  let oldest = null;
  const more = moreToast(1, () => /** @type {ToastItem} */ (oldest), { onAnswer: handlers.onAnswer });

  /**
   * @param {{ items: ToastItem[], closed?: Iterable<number>, shifted?: boolean }} model
   * `shifted`: a right drawer is open, and the stack stands 16 px left of it.
   */
  function set({ items, closed = [], shifted = false }) {
    const stack = toastStack(items, closed);
    el.classList.toggle("is-beside-panel", shifted);
    const keep = new Set(stack.shown.map((item) => item.id));
    for (const id of [...nodes.keys()]) if (!keep.has(id)) nodes.delete(id);
    /** @type {HTMLElement[]} */
    const wanted = [];
    if (stack.more) {
      oldest = stack.more.oldest;
      more.setCount(stack.more.count);
      if (!el.contains(more.el)) arriving(more.el);
      wanted.push(more.el);
    } else {
      oldest = null;
    }
    for (const item of stack.shown) {
      if (!nodes.has(item.id)) nodes.set(item.id, arriving(decisionToast(item, handlers)));
      wanted.push(/** @type {HTMLElement} */ (nodes.get(item.id)));
    }
    // where the focus is: the decision toast that holds it (the "+N" toast counts as the first place) and which control (the name link, Close or Answer)
    const active = /** @type {HTMLElement | null} */ (document.activeElement);
    let place = -1;
    let word = "";
    if (active && el.contains(active)) {
      const card = Array.from(el.children).find((child) => child.contains(active));
      place = card === more.el ? 0 : Array.from(el.children).filter((child) => child !== more.el).indexOf(/** @type {Element} */ (card));
      word = active.tagName === "A" ? "A" : active.textContent || "";
    }
    syncChildren(el, wanted);
    if (place >= 0 && active && !el.contains(active)) {
      const left = wanted.filter((node) => node !== more.el);
      const target = left[Math.min(place, left.length - 1)];
      if (target) {
        const controls = focusables(target);
        const next = controls.find((c) => (word === "A" ? c.tagName === "A" : c.textContent === word)) || controls.find((c) => c.textContent === "Answer");
        if (next) next.focus({ preventScroll: true });
      }
    }
  }
  return { el, set };
}
