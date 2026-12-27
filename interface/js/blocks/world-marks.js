// @ts-check
// The world's marks (UB-11): the corner brackets (the interface's selection mark on a figure, a room or a building under the pointer, focused through the
// twin list or followed), the dashed marker where a missing agent or object would stand, the empty state's card in a room, the hint drawn over a piece,
// the caption of a piece the art lacks, and `placeAt`, which puts a piece at a point of the world. Markup only: the scene says where.

import { h } from "../dom.js";

/** The world's sentences (the boards' words; world-layout REQ-78, REQ-83, EDGE-20, EDGE-37; onboarding REQ-42). */
export const WORLD_WORDS = Object.freeze({
  emptyRoom: "No agent works in this room yet.",
  noAreaAgent: "This project has only Reception so far.",
  noChannel: "No channel is set up yet.",
  noSource: "No source yet. Add one with New source.",
  noProject: "The service has no project. Start it with --project <folder>.",
  cityFallback: "This browser cannot draw the city. Every project is listed below.",
  officeFallback: "This browser cannot draw the office. Every agent is listed below.",
  projects: "Projects",
  otherProjects: "Other projects",
});

/** The hint of a room's tab and of its board's twin entry: "Open the <room> board". @param {string} room */
export function boardHint(room) {
  return `Open the ${room} board`;
}

/** The corner brackets in the selection blue (`--wb-select`), with a white halo, one at each corner of the box they are put in (6 px outside it). @returns {HTMLElement} */
export function brackets() {
  return h("span", { class: "wb-blk-wp-ring", "aria-hidden": "true" },
    ...["tl", "tr", "bl", "br"].map((corner) => h("span", { class: `wb-blk-wp-br is-${corner}` })));
}

/** The dashed marker where an agent or an object would stand. @returns {HTMLElement} */
export function marker() {
  return h("span", { class: "wb-blk-wp-marker", "aria-hidden": "true" });
}

/**
 * The empty state's card in a room (a library card): one sentence, at most `width` px wide (the boards' widths: 160 for a room, 180, 200 and 220 for the
 * longer sentences of the Reception, the Archive and the building with no area agent).
 * @param {string} text
 * @param {{ width?: 160 | 180 | 200 | 220, link?: { label: string, href: string, onOpen?: () => void } }} [opts] `link`: the one next step; `onOpen` takes
 *   its press instead of the address
 * @returns {HTMLElement}
 */
export function emptyCard(text, { width = 160, link } = {}) {
  let next = null;
  if (link) {
    next = h("a", { class: "pui-btn pui-link pui-theme wb-blk-wp-next", href: link.href, text: link.label });
    const onOpen = link.onOpen;
    if (onOpen) next.addEventListener("click", (/** @type {Event} */ event) => { event.preventDefault(); onOpen(); });
  }
  return h("div", { class: width === 160 ? "pui-card wb-blk-wp-empty" : `pui-card wb-blk-wp-empty is-w${width}` }, h("p", { text }), next);
}

/** The card of a building's next step, announced when it comes. `late`: a loading sign, which waits before it shows. @param {{ text: string, late?: boolean, link?: { label: string, href: string, onOpen?: () => void } | null }} invite */
export function inviteCard(invite) {
  return h("div", { role: "status", ...(invite.late ? { class: "wb-blk-late" } : {}) }, emptyCard(invite.text, { width: 220, ...(invite.link ? { link: invite.link } : {}) }));
}

/** The caption that stands where a piece the art lacks would be drawn: a piece is never drawn by hand. @param {string} text @returns {HTMLElement} */
export function missingArt(text) {
  return h("p", { class: "wb-blk-wp-missing", text });
}

/** The hint over a piece under the pointer or the focus: the library's tooltip, drawn open above the point it is placed at. @param {string} text */
export function worldHint(text) {
  return h("div", { class: "pui-tooltip wb-blk-wp-tip", role: "tooltip", text });
}

/**
 * Put a piece at a point of the world, in CSS pixels from the world's top left: a label, a bubble or a hint stands centred above the point, a tab with its
 * bottom left corner on it, anything else with its top left corner on it.
 * @template {HTMLElement} T
 * @param {T} node
 * @param {number} x
 * @param {number} y
 * @returns {T}
 */
export function placeAt(node, x, y) {
  node.classList.add("wb-blk-wp-at");
  node.style.setProperty("--wb-x", `${Math.round(x)}px`);
  node.style.setProperty("--wb-y", `${Math.round(y)}px`);
  return node;
}

/** The figure's feet below the top of its picture, in art pixels (`office/art/character/render.js`: where a spot is): a walking figure is sorted by its feet. */
export const FIGURE_FOOT = 34;

/**
 * The z-index of a figure whose sort line is `d` art pixels, and of a piece whose foot line is `d`: a figure whose line is the piece's or further south is over it, one whose line is further north (by a fraction of a pixel too) is behind it.
 * @param {number} d
 * @param {boolean} figure
 * @returns {number}
 */
export function zOf(d, figure) {
  return figure ? 2 * Math.floor(d) + 1 : 2 * Math.round(d);
}
