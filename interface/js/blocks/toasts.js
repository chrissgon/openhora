// @ts-check
// The decision toasts (UB-06): a stack at the bottom right of the world's free area, 16 px left of the fixed column (the agent rail and the floating world
// group), its bottom level with the group's, or 16 px left of an open right drawer (`shifted`). Each toast names the agent (its avatar with the waiting mark,
// its name a link to its drawer), the project and the kind, and carries Close and Answer; it has no timer. With more than three open, "+N more waiting"
// stands at the top of the stack and its Answer opens the oldest of the N. The stack is a polite live region. It draws and calls its handlers: it opens no
// route, reads nothing and keeps nothing (the screen keeps the closed ids). Every word that came from data is set as text.
// The terminal toast (TERM-TOAST) is the stack's last child, the one in the corner: a notice about the state of the whole service or project that tells the
// person to act outside the page (the configuration not accepted with its command and Copy, or the service unreachable with Try again), with a close. It takes one
// of the three places, has no timer, and keeps its node while its key is the same, so that it is announced once and Copy's state and the focus stay.

import { h } from "../dom.js";
import { bust } from "./bust.js";
import { syncChildren } from "./children.js";
import { toastStack, toastSentence, toastRest, moreWords, waitingName, noticeSentence, noticeTitle, NOTICE_WORDS, MAX_TOASTS } from "./toasts-model.js";
import { icon } from "../frame/icons.js";
import { createCopyButton } from "./copy.js";
import * as format from "../format.js";

/**
 * @typedef {import("./toasts-model.js").ToastItem} ToastItem
 * @typedef {import("./toasts-model.js").TerminalNotice} TerminalNotice
 * @typedef {(agent: string) => import("../office/art/character/appearance.js").Appearance | undefined} LookOf  called with the agent's id, unchanged
 * @typedef {{ onAnswer: (item: ToastItem) => void, onClose: (item: ToastItem) => void, agentHref: (agent: string, project: string) => string, agentLook?: LookOf,
 *   onCloseNotice?: (notice: TerminalNotice) => void, onOpenNotice?: (notice: TerminalNotice) => void, onRetry?: () => void, copy?: import("./copy.js").Copier, later?: import("./copy.js").Later,
 *   focusAfter?: () => HTMLElement | null }} ToastHandlers  the last six are the terminal toast's: closing it, Open (a late refusal), Try again, the clipboard and timer of Copy, and where the focus goes when it leaves with no decision toast left
 */

/** The control of a late refusal's notice that leads to its place. */
export const OPEN_WORD = "Open";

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
 * The terminal toast, alone: one card in the decisions' neutral look whose head (the error icon and the title) alone is in the error ink, the sentence under it, and a row of
 * buttons: Dismiss (the outline button, which closes the notice), then, at the right corner, the solid theme button: Copy (not accepted; its title and
 * description carry the command) or Try again (unreachable, where the page can retry).
 * @param {TerminalNotice} notice
 * @param {ToastHandlers} handlers
 * @returns {HTMLElement}
 */
export function terminalToast(notice, { onCloseNotice, onOpenNotice, onRetry, copy, later }) {
  const title = noticeTitle(notice);
  const sentence = noticeSentence(notice);
  const dismiss = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: NOTICE_WORDS.dismiss });
  dismiss.addEventListener("click", () => { if (onCloseNotice) onCloseNotice(notice); });
  /** @type {HTMLElement[]} */
  const buttons = [dismiss];
  /** @type {HTMLElement | null} */
  let status = null;
  if (notice.kind === "late") {
    const open = h("button", { class: "pui-btn pui-solid pui-theme", type: "button", text: OPEN_WORD });
    open.addEventListener("click", () => { if (onOpenNotice) onOpenNotice(notice); });
    buttons.push(open);
  } else if (notice.kind === "not-accepted") {
    const field = createCopyButton({ command: notice.command, label: NOTICE_WORDS.copy, ...(copy ? { copy } : {}), ...(later ? { later } : {}) });
    buttons.push(field.button);
    status = field.status;
  } else if (notice.retry) {
    const retry = h("button", { class: "pui-btn pui-solid pui-theme", type: "button", text: NOTICE_WORDS.tryAgain });
    retry.addEventListener("click", () => { if (onRetry) onRetry(); });
    buttons.push(retry);
  }
  const body = h("div", { class: "pui-card-content wb-blk-toast-body" },
    h("div", { class: "wb-blk-toast-head" }, icon("circle-alert", 16), h("p", { class: "wb-blk-toast-title", text: title })),
    h("p", { class: "wb-blk-toast-text", text: sentence }),
    h("div", { class: "wb-blk-toast-actions" }, ...buttons), status);
  return h("article", { class: "pui-card wb-blk-toast wb-blk-toast-term", role: "alert", "aria-label": title }, body);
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
  /** the terminal toast drawn, with the key it was made for @type {{ key: string, node: HTMLElement } | null} */
  let terminal = null;

  /**
   * @param {{ items: ToastItem[], closed?: Iterable<number>, shifted?: boolean, notice?: TerminalNotice | null }} model
   * `shifted`: a right drawer is open, and the stack stands 16 px left of it. `notice`: the terminal toast, which takes one of the three places.
   */
  function set({ items, closed = [], shifted = false, notice = null }) {
    const stack = toastStack(items, closed, notice ? MAX_TOASTS - 1 : MAX_TOASTS);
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
    // the terminal toast keeps its node while its key is the same; a new key makes a new one
    const before = terminal;
    if (!notice) terminal = null;
    else if (!terminal || terminal.key !== notice.key) terminal = { key: notice.key, node: arriving(terminalToast(notice, handlers)) };
    if (terminal) wanted.push(terminal.node);
    // where the focus is: the decision toast that holds it (the "+N" toast counts as the first place) and which control (the name link, Close or Answer)
    const active = /** @type {HTMLElement | null} */ (document.activeElement);
    let place = -1;
    let word = "";
    let inNotice = false;
    if (active && el.contains(active)) {
      const card = Array.from(el.children).find((child) => child.contains(active));
      if (before && card === before.node) inNotice = true;
      else {
        place = card === more.el ? 0 : Array.from(el.children).filter((child) => child !== more.el && !(before && child === before.node)).indexOf(/** @type {Element} */ (card));
        word = active.tagName === "A" ? "A" : active.textContent || "";
      }
    }
    syncChildren(el, wanted);
    if (inNotice && active && !el.contains(active)) {
      // the notice left with the focus. A new notice (its key changed): the same control in it. None: the nearest decision toast's first control, else where the frame says
      const same = terminal && before && terminal.node !== before.node
        ? focusables(terminal.node).find((c) => c.getAttribute("aria-label") === active.getAttribute("aria-label") && c.textContent === active.textContent) || focusables(terminal.node)[0]
        : null;
      const left = wanted.filter((node) => node !== more.el && !(terminal && node === terminal.node));
      const last = left[left.length - 1];
      const first = last ? focusables(last)[0] : null;
      const target = same || first || (handlers.focusAfter ? handlers.focusAfter() : null);
      if (target) target.focus({ preventScroll: true });
      return;
    }
    if (place >= 0 && active && !el.contains(active)) {
      const left = wanted.filter((node) => node !== more.el && !(terminal && node === terminal.node));
      const target = left[Math.min(place, left.length - 1)];
      if (!target) {
        // only the notice is left: its first control, else where the frame says
        const own = terminal ? focusables(terminal.node)[0] : null;
        const spot = own || (handlers.focusAfter ? handlers.focusAfter() : null);
        if (spot) spot.focus({ preventScroll: true });
      } else {
        const controls = focusables(target);
        const next = controls.find((c) => (word === "A" ? c.tagName === "A" : c.textContent === word)) || controls.find((c) => c.textContent === "Answer");
        if (next) next.focus({ preventScroll: true });
      }
    }
  }
  return { el, set };
}
