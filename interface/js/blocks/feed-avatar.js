// @ts-check
// The avatar of the feed and the team channel (UB-05): the agent's bust in its 32 px box (20 px in the closed line's marquee), with the state mark over its
// top-right corner, named "<agent>, <state>" with the same words as its tooltip. Without the agent's look it draws the empty art slot (OPEN-3's placeholder);
// the reception's owl has no look of its own yet and draws the slot.

import { h } from "../dom.js";
import { bust } from "./bust.js";
import { avatarName } from "./feed-model.js";

/** @typedef {(agent: string) => import("../office/art/character/appearance.js").Appearance | undefined} LookOf  called with the agent's id, unchanged (the inbox's and the toasts' key) */

/**
 * @param {string} agent the agent's name as shown
 * @param {import("./feed-model.js").AgentState} state
 * @param {{ agentLook?: LookOf, id?: string, small?: boolean, sunken?: boolean }} [options] `id`: the agent's id, the key of `agentLook` (the name when not
 *   given); `small`: the 20 px avatar; `sunken`: the ring takes the sunken fill
 * @returns {HTMLElement}
 */
export function feedAvatar(agent, state, { agentLook, id, small = false, sunken = false } = {}) {
  const look = agentLook ? agentLook(id || agent) : undefined;
  const name = avatarName(agent, state);
  const cls = ["wb-blk-avatar", "wb-blk-fav", small ? "is-20" : "", sunken ? "is-sunken" : ""].filter(Boolean).join(" ");
  return h("span", { class: cls, role: "img", "aria-label": name, title: name },
    look ? bust(look) : h("span", { class: "wb-blk-avatar-art" }),
    h("span", { class: `wb-blk-avatar-mark is-${state}`, "aria-hidden": "true" }));
}

/** The words of the state as a label beside a name (the avatar's own name says "state loading"; the word says "state not read yet"). */
export const STATE_WORDS = Object.freeze({
  working: "working", waiting: "waiting for you", held: "held", queued: "queued", idle: "idle", off: "off", "not-accepted": "not accepted", loading: "state not read yet",
});

/**
 * The state word beside a name, in its state's colour with no square before it: working in the success ink, waiting, held and not accepted in the warn ink,
 * the others muted.
 * @param {import("./feed-model.js").AgentState} state
 * @returns {HTMLElement}
 */
export function stateWord(state) {
  return h("span", { class: `wb-blk-t-small wb-blk-t-muted wb-blk-feed-sw is-${state}`, text: STATE_WORDS[state] || STATE_WORDS.loading });
}
