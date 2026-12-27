// @ts-check
// The kinds of cell of a table (UB-10), each drawn alone so that any table puts them together: text (cut, whole in its tooltip), an agent (its avatar
// with its state mark, then its name as a link), a badge, a figure (right-aligned, tabular), a time, code, the marks "at least", "Unknown", "-" and
// "stale", and a command with Copy. Every word that came from data is set as text. Nothing here reads, sends or stores anything: Copy calls its handler.

import { h } from "../dom.js";
import { bust } from "./bust.js";
import { cutValue } from "./tip.js";

/** @typedef {"working" | "waiting" | "idle" | "queued" | "held" | "off" | "failed" | "loading"} AgentState */
/** @typedef {import("../office/art/character/appearance.js").Appearance} Look */

/** The word of each state, as an avatar's accessible name and a timeline's head line say it. */
export const STATE_WORDS = Object.freeze({
  working: "working", waiting: "waiting for you", idle: "idle", queued: "queued", held: "held", off: "off", failed: "failed", loading: "loading",
});

/**
 * An agent's avatar: its bust (or the empty slot while the screen has no look for it) and its state mark; its name is "<agent>, <state word>".
 * @param {string} name
 * @param {AgentState} state
 * @param {{ look?: Look, small?: boolean }} [opts] `small`: the 20 px avatar of a table cell or a body line
 */
export function avatar(name, state, { look, small = false } = {}) {
  const label = `${name}, ${STATE_WORDS[state]}`;
  const art = look ? bust(look) : h("span", { class: "wb-blk-avatar-art" });
  return h("span", { class: small ? "wb-blk-avatar is-s" : "wb-blk-avatar", role: "img", "aria-label": label, title: label },
    art, h("span", { class: `wb-blk-avatar-mark is-${state}`, "aria-hidden": "true" }));
}

/**
 * An agent's name as a link to its drawer.
 * @param {string} name
 * @param {string} href a hash link of the page
 */
export function nameLink(name, href) {
  return h("a", { class: "wb-blk-name-link wb-blk-t-name", href, title: name, text: name });
}

/**
 * The agent cell: the 20 px avatar outside the cut text, so its mark is never clipped, then the name as a link.
 * @param {{ name: string, state: AgentState, href: string, look?: Look }} agent
 */
export function agentCell({ name, state, href, look }) {
  return h("span", { class: "wb-blk-who" }, avatar(name, state, { look, small: true }), nameLink(name, href));
}

/**
 * A badge: soft by default, outline for a mark that qualifies.
 * @param {string} word
 * @param {"success" | "muted" | "error" | "warn" | "theme"} tone
 * @param {{ outline?: boolean, state?: boolean }} [opts] `state`: a run's status badge, at least 72 px wide
 */
export function badge(word, tone, { outline = false, state = false } = {}) {
  return h("span", { class: `pui-badge ${outline ? "pui-outline" : "pui-soft"} pui-${tone}${state ? " wb-blk-state-badge" : ""}`, text: word });
}

/** A figure, right-aligned in its cell by the cell's class (`numCell`). @param {string} text */
export function figure(text) {
  return h("span", { text });
}

/**
 * A lower bound: "≥ <n>", named "at least <n>: <reason>".
 * @param {string} shown the figure, as "8,900" or "$41.80"
 * @param {string} reason
 */
export function atLeast(shown, reason) {
  const name = `at least ${shown}: ${reason}`;
  return h("span", { class: "wb-blk-fig-atleast", role: "img", "aria-label": name, title: name, text: `≥ ${shown}` });
}

/** A figure that is not known: a muted "Unknown" (no pill, no dash), with the reason in its tooltip. @param {string} reason */
export function unknownFigure(reason) {
  return h("span", { class: "wb-blk-fig-unknown", title: reason, text: "Unknown" });
}

/** No figure to show: a muted "-", never a zero, with the reason in its tooltip. @param {string} reason */
export function noFigure(reason) {
  return h("span", { class: "wb-blk-t-muted", title: reason, text: "-" });
}

/** A figure that could not be read before a first load: "-" with "not available" beside it. */
export function notAvailable() {
  return h("p", { class: "wb-blk-t-small" }, h("span", { class: "wb-blk-t-muted", title: "not available", text: "-" }), " ", h("span", { class: "wb-blk-t-muted", text: "not available" }));
}

/** A dash in a cell that has nothing, as a starter with no command. */
export function dash() {
  return h("span", { class: "wb-blk-t-muted", text: "-" });
}

/**
 * A price, cut and whole in its tooltip, with the muted mark "stale" after it when it was read too long ago.
 * @param {string} text
 * @param {{ size?: import("./tip.js").CutSize, stale?: string }} [opts] `stale`: the mark's tooltip, as "stale: the price was read 2026-07-02, over 90 days ago"
 */
export function price(text, { size = "l", stale } = {}) {
  const cut = cutValue(text, { size });
  if (!stale) return cut;
  return h("span", { class: "wb-blk-td-price" }, cut, h("span", { class: "wb-blk-stale", title: stale, text: "stale" }));
}

/**
 * A command in code, cut and whole in its tooltip, and its Copy button (a library button at its own height, with a 44 px hit area on a touch screen).
 * @param {string} command
 * @param {{ copyLabel?: string, onCopy: (command: string) => void, size?: import("./tip.js").CutSize }} opts `copyLabel`: the button's name when a table holds more than one
 */
export function commandCell(command, { copyLabel, onCopy, size = "l" }) {
  const copy = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-copy wb-blk-hit", type: "button", "aria-label": copyLabel, "data-key": copyLabel || `copy ${command}`, text: "Copy" });
  copy.addEventListener("click", () => onCopy(command));
  return h("span", { class: "wb-blk-td-cmd" }, cutValue(command, { size, code: true }), copy);
}

/**
 * A command drawn whole (never cut) in its sunken box, with Copy: an empty state's way out.
 * @param {string} command
 * @param {{ copyLabel: string, onCopy: (command: string) => void }} opts
 */
export function commandBox(command, { copyLabel, onCopy }) {
  const copy = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-copy wb-blk-hit", type: "button", "aria-label": copyLabel, text: "Copy" });
  copy.addEventListener("click", () => onCopy(command));
  return h("div", { class: "wb-blk-command" }, h("code", { class: "wb-blk-t-code wb-blk-command-code", text: command }), copy);
}
