// @ts-check
// The world's labels (UB-11): the name label over a figure, the short bubble and the held "!" bubble, the room's label tab and the building's label in the
// city. All are the interface's markup over the art, drawn for the eye only (aria-hidden): the world's twin list (world-twin.js) names every figure, room
// and building. Which labels and bubbles a figure shows follows the one bubble setting (all, important, none: agents REQ-16, REQ-65), `showsLabel` and
// `bubbleOf` below. Nothing here reads or sends anything.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { sayIcon } from "../office/overlay.js";
import { bust } from "./bust.js";

/**
 * @typedef {import("../office/art/character/appearance.js").Appearance} Appearance
 * @typedef {"working" | "waiting" | "queued" | "idle" | "off" | "held" | "not-accepted"} WorldState
 * @typedef {"all" | "important" | "none"} BubbleSetting
 * @typedef {{ name: string, state: WorldState, look?: Appearance | null, failed?: boolean, reception?: boolean, step?: { kind: string, target?: string | null } | null,
 *   handing?: "envelope" | "box" | null, say?: string | null, emote?: string | null, scale?: number }} WorldFigure
 */

/** The state words of the world (the boards' words, agents REQ-4). */
export const STATE_WORDS = Object.freeze({
  working: "working", waiting: "waiting for you", queued: "queued", idle: "idle", off: "off", held: "held", "not-accepted": "not accepted",
});

/** The step kinds of the bubble: the closed list of agents REQ-51, and "handing over", the hand-over's word (WP-4), which no service step carries; with the icon of each (REQ-100); a kind outside the list reads as the generic "working". */
export const STEP_KINDS = Object.freeze({
  "looking up": "search", reading: "file-text", writing: "pencil", "running a check": "circle-check", "asking a colleague": "message-circle",
  "waiting for a reply": "clock", reviewing: "eye", working: "activity", "handing over": "send",
});

/** The bubble of a figure handing an item over (WP-4); neither has a target (EDGE-32). */
export const ASKING_STEP = Object.freeze({ kind: "asking a colleague" });
export const HANDING_OVER_STEP = Object.freeze({ kind: "handing over" });

/** @param {string} state @returns {string} */
export function stateWord(state) {
  return /** @type {Record<string, string>} */ (STATE_WORDS)[state] || state;
}

/**
 * The avatar with its state mark: the agent's bust (UB-01's) or, with no look (the owl's head is new art, not drawn yet), the empty art slot.
 * @param {{ name: string, state: string, look?: Appearance | null }} who
 * @returns {HTMLElement}
 */
export function worldAvatar({ name, state, look = null }) {
  const named = `${name}, ${stateWord(state)}`;
  return h("span", { class: "wb-blk-avatar wb-blk-wp-av", role: "img", "aria-label": named, title: named },
    look ? bust(look) : h("span", { class: "wb-blk-avatar-art" }),
    h("span", { class: `wb-blk-avatar-mark is-${state}`, "aria-hidden": "true" }));
}

/**
 * The name label over a figure: the avatar with its mark, the name in the link's look (the figure is the one target, so the name is no link of its own)
 * and the state word under it; at most 160 px, the name cut and the avatar never.
 * @param {{ name: string, state: WorldState, look?: Appearance | null }} who
 * @returns {HTMLElement}
 */
export function nameLabel({ name, state, look = null }) {
  return h("div", { class: "wb-blk-wp-label", "aria-hidden": "true" },
    worldAvatar({ name, state, look }),
    h("span", { class: "wb-blk-wp-label-text" },
      h("span", { class: "wb-blk-name-link", title: name, text: name }),
      h("span", { class: `wb-blk-wp-label-sub wb-blk-wp-sw is-${state}`, text: stateWord(state) })));
}

/**
 * The short bubble of a step: the kind's icon, the kind's word and the target in mono, cut at the bubble's 240 px (the runtime already cut a command at
 * 80 characters and passed it through its credential scan); the kind alone when there is no target.
 * @param {{ kind: string, target?: string | null }} step
 * @returns {HTMLElement}
 */
export function stepBubble({ kind, target = null }) {
  const known = Object.prototype.hasOwnProperty.call(STEP_KINDS, kind) ? kind : "working";
  return h("div", { class: "wb-blk-wp-bubble", "aria-hidden": "true" },
    icon(/** @type {Record<string, string>} */ (STEP_KINDS)[known], 12),
    h("span", { class: "wb-blk-wp-bubble-kind", text: known }),
    target ? h("span", { class: "wb-blk-wp-bubble-target", title: target, text: target }) : null);
}

/** The held figure's bubble: "!" in the warn ink and the held word. @returns {HTMLElement} */
export function heldBubble() {
  return h("div", { class: "wb-blk-wp-bubble", "aria-hidden": "true" }, h("span", { class: "wb-blk-wp-bang", text: "!" }), h("span", { class: "wb-blk-wp-bubble-kind", text: stateWord("held") }));
}

/**
 * The bubble of a line an idle figure says (the idle life's talk and match lines): the line over at most two lines of at most 220 px; the layout shrinks it
 * to its emoji (the chip) when it has no room.
 * @param {string} text
 * @returns {HTMLElement}
 */
export function sayBubble(text) {
  return h("div", { class: "wb-blk-wp-bubble wb-blk-wp-say", "aria-hidden": "true" },
    h("span", { class: "wb-blk-wp-say-text", title: text, text }),
    h("span", { class: "wb-blk-wp-say-chip", text: sayIcon(text) }));
}

/**
 * The emote of a figure: one emoji in a round mini-bubble beside its head, or null (at the setting none, at the phone's half zoom, and for a figure that is held or hands an item over).
 * @param {BubbleSetting} setting
 * @param {WorldFigure} figure
 * @returns {HTMLElement | null}
 */
export function emoteOf(setting, figure) {
  if (setting === "none" || !figure.emote || (figure.scale ?? 1) < 1 || figure.handing || figure.state === "held") return null;
  return h("span", { class: "wb-blk-wp-emote", "aria-hidden": "true", text: figure.emote });
}

/**
 * Whether a figure is in an important state (agents REQ-16): it waits for the person, is held, had a failed run, is the reception on a step, or is handing a colleague an item.
 * @param {WorldFigure} figure
 */
export function isImportant(figure) {
  return figure.state === "waiting" || figure.state === "held" || Boolean(figure.failed) || Boolean(figure.reception && figure.step) || Boolean(figure.handing);
}

/**
 * Whether the setting draws the figure's name label (agents REQ-65: the labels follow the bubble setting).
 * @param {BubbleSetting} setting
 * @param {WorldFigure} figure
 */
export function showsLabel(setting, figure) {
  if (setting === "none") return false;
  return setting === "all" || isImportant(figure);
}

/**
 * The bubble the setting draws over a figure, or null: an idle figure's line, else a held figure's "!" bubble, else its step's bubble. A figure that waits for the person has no bubble
 * until OPEN-23 is answered; the waiting stage, the raised hand and the owl's wing are the art's own and show in every setting. A figure handing an item over shows the hand-over's bubble, even while it waits for the person.
 * @param {BubbleSetting} setting
 * @param {WorldFigure} figure
 * @returns {HTMLElement | null}
 */
export function bubbleOf(setting, figure) {
  const kind = bubbleKind(setting, figure);
  if (kind === "say") return sayBubble(/** @type {string} */ (figure.say));
  if (kind === "handing") return stepBubble(figure.handing === "box" ? HANDING_OVER_STEP : ASKING_STEP);
  if (kind === "held") return heldBubble();
  return kind === "step" && figure.step ? stepBubble(figure.step) : null;
}

/**
 * Which bubble the setting draws over a figure (`bubbleOf` draws it): its idle line, a figure handing an item over, a held figure's "!", a step; null for none.
 * An idle figure's line shows at all and important (never at none, and not at the phone's half zoom, where a figure is too small for a bubble).
 * @param {BubbleSetting} setting
 * @param {WorldFigure} figure
 * @returns {"say" | "handing" | "held" | "step" | null}
 */
export function bubbleKind(setting, figure) {
  if (setting !== "none" && figure.say && (figure.scale ?? 1) >= 1 && !figure.handing && figure.state !== "held") return "say";
  if (!showsLabel(setting, figure)) return null;
  if (figure.handing) return "handing";
  if (figure.state === "waiting") return null;
  if (figure.state === "held") return "held";
  return figure.step ? "step" : null;
}

/**
 * The room's label tab, on the room's top edge: the name (cut at 200 px), the agent count in a soft theme badge, the amber dot while a decision of the room
 * waits. `hover`: under the pointer (the sunken fill; only a tab that opens something); `selected`: its board or panel is open (the theme edge).
 * @param {{ name: string, agents: number, waiting?: boolean, opens?: boolean, hover?: boolean, selected?: boolean }} room
 * @returns {HTMLElement}
 */
export function roomTab({ name, agents, waiting = false, opens = true, hover = false, selected = false }) {
  const cls = ["wb-blk-wp-tab", opens ? "is-opens" : "", opens && hover ? "is-hover" : "", selected ? "is-selected" : ""].filter(Boolean).join(" ");
  return h("div", { class: cls, "aria-hidden": "true" },
    h("span", { class: "wb-blk-wp-tab-name", title: name, text: name }),
    h("span", { class: "pui-badge pui-soft pui-theme pui-rounded-full", text: String(agents) }),
    waiting ? h("span", { class: "wb-blk-wp-dot" }) : null);
}

/**
 * A building's label in the city: the name, cut at 200 px; `selected` while its building is pointed at or its twin entry holds the focus (the theme edge).
 * @param {{ name: string, selected?: boolean }} building
 * @returns {HTMLElement}
 */
export function buildingLabel({ name, selected = false }) {
  return h("div", { class: selected ? "wb-blk-wp-blabel is-selected" : "wb-blk-wp-blabel", "aria-hidden": "true" }, h("span", { title: name, text: name }));
}
