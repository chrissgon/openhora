// @ts-check
// One feed line and the closed panel's marquee (UB-05). A line is one button, the row the one target: the time, the sender's avatar and name (a span with the
// look of an agent name link), the area, for a message the arrow and the recipient's avatar and name, then the kind's icon, the kind badge and one line of text
// cut with an ellipsis. Every word that came from data is set as text.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { feedAvatar } from "./feed-avatar.js";
import { LINE_ICONS, WORD_BADGES, lineName, marqueeName, repeatName } from "./feed-model.js";

/** @typedef {import("./feed-model.js").FeedLine} FeedLine */
/** @typedef {import("./feed-avatar.js").LookOf} LookOf */

/** An agent's name inside a row that is a button: a span with the link's look, never a second target. */
function rowName(/** @type {string} */ agent) {
  return h("span", { class: "wb-blk-t-name wb-blk-name-link wb-blk-row-title", text: agent });
}

/**
 * The line's list item.
 * @param {FeedLine} line
 * @param {{ onOpen: (id: string) => void, agentLook?: LookOf }} handlers
 * @returns {HTMLElement}
 */
export function feedLine(line, { onOpen, agentLook }) {
  const [glyph, tone] = LINE_ICONS[line.kind] || LINE_ICONS.task;
  const kindIcon = icon(glyph, 16);
  kindIcon.classList.add(tone);
  const parts = [h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-feed-time", text: line.time })];
  if (line.agent && line.kind !== "summary") {
    const state = line.state || "loading";
    parts.push(feedAvatar(line.agent, state, { agentLook, id: line.agentId }));
    const who = h("span", { class: "wb-blk-feed-who" }, rowName(line.agent), h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-row-title wb-blk-feed-area", text: line.area || "" }));
    if (line.kind === "message" && line.to) {
      who.append(h("span", { class: "wb-blk-t-name wb-blk-feed-arrow", text: "→" }), feedAvatar(line.to.agent, line.to.state, { agentLook, id: line.to.id }), rowName(line.to.agent));
    }
    parts.push(who);
  }
  const text = h("span", { class: "wb-blk-feed-text" }, kindIcon);
  if (line.kind === "message" && line.word) text.append(h("span", { class: WORD_BADGES[line.word] || WORD_BADGES.notice, text: line.word }));
  text.append(h("span", { class: "wb-blk-feed-say", text: line.text }));
  if (line.repeat && line.repeat > 1) text.append(h("span", { class: "pui-badge pui-soft pui-muted", "aria-label": repeatName(line.repeat), text: `×${line.repeat}` }));
  parts.push(text);
  // the key gives the focus back to the same line when the list is redrawn with a newer line on top
  const button = h("button", { class: "wb-blk-feed-line wb-blk-inset-focus", type: "button", "aria-label": lineName(line), "data-line": line.id, "data-key": `line:${line.id}` }, ...parts);
  button.addEventListener("click", () => onOpen(line.id));
  return h("li", { class: "pui-list-item" }, button);
}

/**
 * The newest line as the closed panel's one-line marquee: "10:42 [avatar] Ada Engineering · writing ...", the avatar 20 px just before the name, the name a
 * real link to the agent. It stands still: it is cut with an ellipsis and never moves.
 * @param {FeedLine} line
 * @param {{ agentHref: (agent: string) => string, agentLook?: LookOf }} handlers
 * @returns {HTMLElement}
 */
export function marquee(line, { agentHref, agentLook }) {
  // a group, so that its name is allowed (a span with no role is a generic, which may not be named)
  const el = h("span", { class: "wb-blk-marquee", role: "group", "aria-label": marqueeName(line) }, h("span", { class: "wb-blk-t-muted", text: line.time }), " ");
  if (line.agent && line.kind !== "summary") {
    el.append(feedAvatar(line.agent, line.state || "loading", { agentLook, id: line.agentId, small: true }), " ",
      h("a", { class: "wb-blk-name-link", href: agentHref(line.agentId || line.agent), "data-key": `agent ${line.id}` }, h("strong", { text: line.agent })), " ",
      h("span", { class: "wb-blk-t-muted", text: line.area || "" }), ` · ${line.text}`);
  } else {
    el.append(line.text);
  }
  return el;
}
