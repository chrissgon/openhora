// @ts-check
// The small parts the agent drawer (UB-08) repeats: the avatar with its state mark, the agent name link, a titled section, a drawer row, the command
// block with Copy, a note, a key and value list. Each draws and calls its handlers; every word that came from data is set as text.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { bust } from "./bust.js";
import { avatarName } from "./agent-model.js";

/** @typedef {import("../office/art/character/appearance.js").Appearance} Look */
/** @typedef {(agent: string) => Look | undefined} LookOf */
/** @typedef {(kind: string, id: string) => string} HrefOf  a hash link for "agent", "task", "team", "guide", "audit" or "holders" */

/**
 * An agent's avatar: the bust when its look is known, else the empty art slot, with the state mark at its corner. 32 px, or 20 px with `small`.
 * `hidden` draws it for the eye only (the name beside it says who): no name and no mark.
 * @param {{ name: string, state?: string, look?: Look, small?: boolean, hidden?: boolean }} spec
 * @returns {HTMLElement}
 */
export function avatar({ name, state, look, small = false, hidden = false }) {
  const art = look ? bust(look) : h("span", { class: "wb-blk-avatar-art" });
  const cls = small ? "wb-blk-agd-av is-s" : "wb-blk-agd-av";
  if (hidden) return h("span", { class: cls, "aria-hidden": "true" }, art);
  const label = avatarName(name, state);
  const mark = state ? h("span", { class: `wb-blk-agd-mark is-${state}`, "aria-hidden": "true" }) : null;
  return h("span", { class: cls, role: "img", "aria-label": label, title: label }, art, mark);
}

/**
 * An agent's name as a link to its drawer (design system, Agent name link).
 * @param {string} name @param {string} href @param {{ strong?: boolean, title?: boolean }} [opts]
 */
export function nameLink(name, href, { strong = true, title = true } = {}) {
  return h("a", { class: strong ? "wb-blk-t-name wb-blk-name-link" : "wb-blk-name-link", href, title: title ? name : null, text: name });
}

/**
 * A plain titled section of a tab (design system, Drawer section): the title, its count right after it when given, then the content.
 * @param {string} title @param {HTMLElement[]} content @param {{ count?: number, heading?: boolean }} [opts] `heading: false` draws no title (the Chat tab's one section)
 */
export function section(title, content, { count, heading = true } = {}) {
  const head = heading ? h("h3", { class: "wb-blk-agd-sect-h" }, h("span", { class: "wb-blk-t-section", text: title }),
    count === undefined ? null : h("span", { class: `pui-badge pui-soft ${count > 0 ? "pui-theme" : "pui-muted"} pui-rounded-full`, text: String(count) })) : null;
  return h("section", { class: "wb-blk-agd-sect", "aria-label": title }, head, content.length ? h("div", { class: "wb-blk-agd-sec" }, ...content) : null);
}

/** A soft badge. @param {string} tone @param {string} text @param {string} [extra] */
export function badge(tone, text, extra = "") {
  return h("span", { class: `pui-badge pui-soft pui-${tone}${extra ? ` ${extra}` : ""}`, text });
}

/**
 * A drawer row (design system, Drawer row): a button one control high with a badge, the title cut with an ellipsis, the "held" mark, the age and a chevron.
 * @param {{ label: string, badge: HTMLElement, title: string, age: string, held?: boolean, onOpen: () => void }} spec
 */
export function drawerRow({ label, badge: lead, title, age, held = false, onOpen }) {
  const row = h("button", { class: "wb-blk-agd-row wb-blk-inset-focus", type: "button", "aria-label": label },
    lead, h("span", { class: "wb-blk-row-title", title, text: title }), held ? badge("muted", "held") : null,
    h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-age", text: age }), icon("chevron-right", 16));
  row.addEventListener("click", () => onOpen());
  return row;
}

/** A list of drawer rows. @param {HTMLElement[]} rows */
export function rowList(rows) {
  return h("ul", { class: "pui-list pui-hoverable wb-blk-agd-rows" }, ...rows.map((row) => h("li", { class: "pui-list-item wb-blk-agd-li" }, row)));
}

/**
 * The command block (design system, Command block): the command, wrapping and never scrolling sideways, and Copy. A copy that worked shows "Copied" with a
 * check for 2 seconds; one that failed shows the approved line under the block. `copied` draws the Copied state at once (the gallery's still picture).
 * @param {string} command @param {(text: string) => boolean | Promise<boolean>} onCopy @param {{ copied?: boolean }} [opts]
 * @returns {HTMLElement}
 */
export function commandBlock(command, onCopy, { copied = false } = {}) {
  const button = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-agd-copy", type: "button" });
  const status = h("p", { class: "wb-blk-agd-copy-status", role: "status", hidden: true, text: "Could not copy. Select the command and copy it." });
  /** @type {ReturnType<typeof setTimeout> | null} */
  let timer = null;
  const idle = () => { button.removeAttribute("aria-label"); button.replaceChildren("Copy"); };
  const done = () => {
    button.setAttribute("aria-label", "Copied");
    button.replaceChildren(icon("check", 12), "Copied");
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => { timer = null; idle(); }, 2000);
  };
  if (copied) { button.setAttribute("aria-label", "Copied"); button.replaceChildren(icon("check", 12), "Copied"); } else idle();
  button.addEventListener("click", async () => {
    let ok = false;
    try { ok = Boolean(await onCopy(command)); } catch { ok = false; }
    status.hidden = ok;
    if (ok) done();
  });
  const block = h("div", { class: "wb-blk-agd-command" }, h("code", { class: "wb-blk-t-code wb-blk-agd-command-code", text: command }), button);
  return h("div", { class: "wb-blk-agd-cmdbox" }, block, status);
}

/** A label over a command: "Run the next task from the terminal" and its block. @param {string} label @param {HTMLElement} block @param {boolean} [name] the label as a name (a mode word) */
export function labelledCommand(label, block, name = false) {
  return h("div", { class: "wb-blk-agd-cmd" }, h("span", { class: name ? "wb-blk-t-small wb-blk-t-name" : "wb-blk-t-small wb-blk-t-muted", text: label }), block);
}

/**
 * A note: the soft warn block with the triangle (role note), or the soft error block with the alert circle (role alert).
 * @param {"warn" | "error"} tone @param {string} text
 */
export function note(tone, text) {
  return h("div", { class: `wb-blk-agd-note pui-soft pui-${tone}`, role: tone === "error" ? "alert" : "note" },
    icon(tone === "error" ? "circle-alert" : "triangle-alert", 16), h("span", { class: "wb-blk-agd-note-text", text }));
}

/** A key and value list; a value marked `code` is set in the monospace face. @param {[string, string, boolean?][]} pairs */
export function kv(pairs) {
  return h("dl", { class: "wb-blk-agd-kv" }, ...pairs.flatMap(([key, value, code]) => [h("dt", { text: key }), h("dd", { class: code ? "wb-blk-t-code" : null, text: value })]));
}

/** A small muted line. @param {string} text */
export function muted(text) {
  return h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-p", text });
}

/** A reading line, 13 px. @param {string} text */
export function reading(text) {
  return h("p", { class: "wb-blk-t-reading wb-blk-agd-p", text });
}

/** The link-style button with an arrow, "Open the holders table". @param {string} text @param {string} href */
export function linkRow(text, href) {
  return h("a", { class: "pui-btn pui-link pui-theme wb-blk-agd-linkrow", href }, h("span", { text }), icon("arrow-right", 16));
}
