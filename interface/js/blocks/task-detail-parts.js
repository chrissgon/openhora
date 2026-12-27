// @ts-check
// The parts the three drawer contents of UB-16 share (the task detail, the request detail, the day's decisions and its card's head): the panel (the
// 380 px drawer on a computer, the bottom sheet with its grip on the phone), the head ("Back to <opener>", the title whole, Close, the state line), a
// drawer section with its count, the command block with Copy, the small avatar and the soft error note. They draw and call handlers; nothing more.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { bust } from "./bust.js";
import { syncChildren } from "./children.js";
import { WORDS, backWord, gripName, avatarName, markOf, stateTone } from "./task-detail-model.js";
import { WAITS_ACCEPTANCE } from "./left-list-model.js";

/** @typedef {(agent: string) => import("../office/art/character/appearance.js").Appearance | undefined} LookOf */

/**
 * The panel: a drawer (`size` null) or the phone's bottom sheet with its grip on top ("Panel size, half"). Escape anywhere inside it calls `onEscape`.
 * @param {{ size?: string | null, onGrip?: () => void, onEscape: () => void, extra?: string }} options
 * @returns {{ el: HTMLElement, grip: HTMLElement | null }}
 */
export function panel({ size = null, onGrip, onEscape, extra = "" }) {
  const cls = size ? "wb-blk wb-blk-tk pui-card wb-blk-tk-sheet" : "wb-blk wb-blk-tk pui-card wb-blk-drawer";
  const el = h("section", { class: extra ? `${cls} ${extra}` : cls, role: "region" });
  el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    onEscape();
  });
  const grip = size ? gripButton(size, onGrip) : null;
  if (grip) el.append(grip);
  return { el, grip };
}

/**
 * The grip on top of a bottom sheet ("Panel size, half"): the library's link-style button holding the bar; a click calls `onGrip`.
 * @param {string} size @param {() => void} [onGrip]
 */
export function gripButton(size, onGrip) {
  const grip = h("button", { class: "pui-btn pui-link pui-surface wb-blk-tk-grip", type: "button", "aria-label": gripName(size), title: gripName(size) }, h("span", { class: "wb-blk-tk-bar" }));
  grip.addEventListener("click", () => { if (onGrip) onGrip(); });
  return grip;
}

/** The Close button of a head (the library's link-style icon button). @param {() => void} onClose */
export function closeButton(onClose) {
  const close = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": WORDS.close, title: WORDS.close }, icon("x", 16));
  close.addEventListener("click", () => onClose());
  return close;
}

/** The link-style button "Back to <opener>", one control high, its text whole. @param {string} opener @param {() => void} onBack */
export function backButton(opener, onBack) {
  const back = h("button", { class: "pui-btn pui-link pui-surface wb-blk-tk-back", type: "button" }, icon("arrow-left", 16), h("span", { text: backWord(opener) }));
  back.addEventListener("click", () => onBack());
  return back;
}

/**
 * A title: plain text, or the words with a number set in the text face ("Task " + "t-0415", "Decisions agents took on " + "2026-11-29").
 * @param {string} text @param {string} [num]
 */
export function title(text, num) {
  return h("h2", { class: "wb-blk-t-title wb-blk-tk-title" }, text, num ? h("span", { class: "wb-blk-tk-num", text: num }) : null);
}

/**
 * A head that a screen re-renders: its rows and its Close and Back buttons are made once and only moved when "Back to <opener>" comes or goes, so a
 * re-render never takes the focused Close or Back out of the page.
 * @param {() => void} onClose @param {() => void} onBack
 */
export function createHead(onClose, onBack) {
  const close = closeButton(onClose);
  const back = backButton("", onBack);
  const backText = /** @type {HTMLElement} */ (back.children[1]);
  const gap = h("span", { class: "wb-blk-head-gap" });
  const top = h("div", { class: "wb-blk-tk-top" });
  const titleRow = h("div", { class: "wb-blk-tk-titlerow" });
  const el = h("div", { class: "pui-card-header wb-blk-tk-head" });
  /**
   * @param {{ heading: HTMLElement, opener?: string | null, state?: HTMLElement | null }} parts
   */
  function set({ heading, opener = null, state = null }) {
    if (opener) {
      backText.textContent = backWord(opener);
      syncChildren(top, [back, gap, close]);
      syncChildren(titleRow, [heading]);
    } else {
      syncChildren(titleRow, [heading, close]);
    }
    syncChildren(el, [...(opener ? [top] : []), titleRow, ...(state ? [state] : [])]);
  }
  return { el, set, close, back };
}

/** A state word as the soft badge in its state's colour. @param {string} word */
export function stateBadge(word) {
  return h("span", { class: `pui-badge pui-soft pui-${stateTone(word)} wb-blk-tk-badge`, text: word });
}

/** A drawer section: its heading (in the section style) with its count right after it, then the content. */
export function section(/** @type {string} */ name, /** @type {number | null} */ count, /** @type {(HTMLElement | null)[]} */ ...content) {
  const head = h("h3", { class: "wb-blk-tk-sect-h" }, h("span", { class: "wb-blk-t-section", text: name }),
    count === null ? null : h("span", { class: "pui-badge pui-soft pui-theme pui-rounded-full", text: String(count) }));
  return h("section", { class: "wb-blk-tk-sect", "aria-label": name }, head, ...content);
}

/**
 * A command in its sunken block with Copy; `label` is the muted line above it (a held command's name), when there is one.
 * @param {{ command: string, copyLabel: string, onCopy: (command: string) => void, label?: string | null }} options
 */
export function commandBox({ command, copyLabel, onCopy, label = null }) {
  const copy = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-tk-copy", type: "button", "aria-label": copyLabel, text: WORDS.copy });
  copy.addEventListener("click", () => onCopy(command));
  return h("div", { class: "wb-blk-tk-cmd" }, label ? h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: label }) : null,
    h("div", { class: "wb-blk-tk-command" }, h("code", { class: "wb-blk-t-code wb-blk-tk-command-code", text: command }), copy));
}

/** The soft error note, announced: "The read failed.", or the service's sentence of a refusal. @param {string} text */
export function errorNote(text) {
  return h("div", { class: "wb-blk-note pui-soft pui-error", role: "alert" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text }));
}

/** What stands in the place of a task or a request the project does not have: a plain line, not an alert. @param {string} text */
export function absentNote(text) {
  return h("p", { class: "wb-blk-t-muted wb-blk-tk-absent", text });
}

/** The muted line that stands where a withheld control would be. @param {string} text */
export function withheldLine(text) {
  return h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tk-withheld", role: "note", text });
}

/**
 * An agent's avatar with its state mark: the 20 px one beside a name in a row (`small`), or the 32 px one of a card's head. The art is the agent's bust
 * when the screen knows its look, else the empty slot.
 * @param {{ agent: string, state: string, lookOf?: LookOf, small?: boolean }} options
 */
export function avatar({ agent, state, lookOf, small = true }) {
  const look = lookOf ? lookOf(agent.toLowerCase()) : undefined;
  const art = look ? bust(look) : h("span", { class: "wb-blk-avatar-art" });
  const mark = markOf(state);
  const name = avatarName(agent, state);
  return h("span", { class: small ? "wb-blk-avatar wb-blk-tk-avs" : "wb-blk-avatar", role: "img", "aria-label": name, title: name },
    art, h("span", { class: mark ? `wb-blk-avatar-mark ${mark}` : "wb-blk-avatar-mark", "aria-hidden": "true" }));
}

/** The note of a project whose settings wait to be accepted: the list's and the agent drawer's sentence, in place of a read that was refused; `said` is the service's own
 * of a project it cannot read. @param {string | null} [said] */
export function waitsNote(said) {
  return h("div", { class: "wb-blk-note pui-soft pui-warn", role: "status" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text: said || WAITS_ACCEPTANCE }));
}
