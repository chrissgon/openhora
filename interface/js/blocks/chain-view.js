// @ts-check
// The chain audit view (UB-17, SCREEN-9): every message of one chain between agents, oldest first, read only and append-only, in the right drawer on a
// computer and in the bottom sheet at full on the phone. The head ("Back to <opener>" when it was opened from another drawer content, the title, Close),
// the drawer link to the audit screen, the chain head's three low cards, the timeline of messages and the stop line; the error state with Try again.
// It draws and calls its handlers: it answers, approves, releases, rejects, edits and deletes nothing, reads nothing and holds nothing. Every word that
// came from data is set as text.

import { rowKeys } from "./children.js";
import { h } from "../dom.js";
import { READ_FAILED } from "../format.js";
import { icon } from "../frame/icons.js";
import { keepFocus, syncChildren } from "./children.js";
import { heedRetry } from "./spinner.js";
import { bust } from "./bust.js";
import { gripButton } from "./task-detail-parts.js";
import { KIND_TONES, PROVENANCE_WORDS, STOP_WORDS, avatarName, chainFigures, markClass, resolutionWords } from "./audit-model.js";

/**
 * @typedef {import("./audit-model.js").Agent} Agent
 * @typedef {import("./audit-model.js").Message} Message
 * @typedef {import("./audit-model.js").Chain} Chain
 * @typedef {(agent: string) => import("../office/art/character/appearance.js").Appearance | undefined} LookOf
 * @typedef {{ agentHref: (agent: string) => string, pathHref: (path: string) => string, agentLook?: LookOf }} Links
 */

/**
 * An agent's avatar: the bust when the screen knows its look, else the empty slot; the state mark; named "<name>, <state>". `small` is the 20 px avatar
 * that stands before a name inside a line of text.
 * @param {Agent} agent
 * @param {{ agentLook?: LookOf, small?: boolean, decorative?: boolean }} [options]
 * @returns {HTMLElement}
 */
export function avatar(agent, { agentLook, small = false, decorative = false } = {}) {
  const look = agentLook ? agentLook(agent.id) : undefined;
  const art = look ? bust(look) : h("span", { class: "wb-blk-avatar-art" });
  const name = avatarName(agent);
  const mark = decorative ? null : h("span", { class: `wb-blk-avatar-mark wb-blk-au-mark ${markClass(agent.state)}`.trim(), "aria-hidden": "true" });
  const attrs = decorative ? { "aria-hidden": "true" } : { role: "img", "aria-label": name, title: name };
  return h("span", { class: small ? "wb-blk-avatar wb-blk-au-av-s" : "wb-blk-avatar", ...attrs }, art, mark);
}

/**
 * An agent's avatar and name: the name a link to its drawer, or, for an agent no longer configured, the name as plain text with the outline badge
 * "no longer configured" and no link (EDGE-13).
 * @param {Agent} agent
 * @param {Links} links
 * @returns {HTMLElement[]}
 */
export function nameOf(agent, links, role = "agent") {
  if (agent.state === "gone") {
    return [avatar(agent, links), h("span", { class: "wb-blk-t-name wb-blk-au-gone-name", title: agent.name, text: agent.name }),
      h("span", { class: "pui-badge pui-outline pui-muted", text: "no longer configured" })];
  }
  return [avatar(agent, links), h("a", { class: "wb-blk-name-link wb-blk-t-name", href: links.agentHref(agent.id), "data-key": role, title: agent.name, text: agent.name })];
}

/** What a message is, for the keys of its links: when, from whom, to whom and of which kind. */
export const messageKey = (/** @type {Message} */ m) => `message ${m.id ?? m.time} ${m.from.id} ${m.to.id} ${m.kind}`;

/** The "→" between the sender and the receiver, named "to". */
export function arrow() {
  return h("span", { class: "wb-blk-t-name wb-blk-cv-arrow", "aria-label": "to", text: "→" });
}

/** The kind's soft badge in the kind's colour. @param {import("./audit-model.js").Kind} kind */
export function kindBadge(kind) {
  return h("span", { class: `pui-badge pui-soft ${KIND_TONES[kind] || "pui-muted"}`, text: kind });
}

/**
 * The provenance, the level and the resolution of a message, muted: external content is the soft muted badge, as text (conversations REQ-23).
 * @param {Message} message
 * @param {Links} links
 * @returns {HTMLElement[]}
 */
export function metaParts(message, links) {
  const parts = [];
  if (message.level) parts.push(h("span", { text: `Level ${message.level}` }));
  parts.push(message.provenance === "external"
    ? h("span", { class: "pui-badge pui-soft pui-muted wb-blk-cv-ext", text: PROVENANCE_WORDS.external })
    : h("span", { text: PROVENANCE_WORDS[message.provenance] || PROVENANCE_WORDS.agent }));
  if (message.resolution) {
    const words = resolutionWords(message.resolution);
    const who = message.resolution.agent;
    parts.push(h("span", { class: "wb-blk-cv-res" }, `${words.before} `, avatar(who, { agentLook: links.agentLook, small: true }),
      h("a", { class: "wb-blk-name-link wb-blk-t-name", href: links.agentHref(who.id), "data-key": "resolver", title: who.name, text: who.name }), words.after ? ` ${words.after}` : null));
  }
  return parts;
}

/**
 * "waiting for you" in the waiting ink, then the card's title as a link that opens the card; no control answers it here (conversations REQ-24).
 * @param {import("./audit-model.js").WaitingCard} card
 * @param {string} [extra]
 */
export function waitingLine(card, extra = "") {
  return h("div", { class: `wb-blk-t-small wb-blk-cv-wait ${extra}`.trim() }, h("span", { class: "wb-blk-cv-waitword", text: "waiting for you" }),
    h("a", { class: "wb-blk-au-textlink", href: card.href, "data-key": `card ${card.href}`, title: card.title, text: card.title }));
}

/**
 * The chain head: three low cards, each an icon, the figure in bold and a muted word; they fill the line and wrap whole.
 * @param {Chain} chain
 * @returns {HTMLElement}
 */
export function chainHead(chain) {
  return h("div", { class: "wb-blk-cv-figs", "aria-label": "Chain head" }, ...chainFigures(chain).map((fig) =>
    h("span", { class: "wb-blk-cv-fig" }, icon(fig.icon, 16), h("b", { text: fig.figure }), h("span", { class: "wb-blk-t-muted", text: fig.word }))));
}

/**
 * One message as a timeline entry: the message icon in the neutral marker; the sender, "→", the receiver, the kind badge and the time; the text whole;
 * each artifact path as a link to the viewer; the meta line; the waiting line.
 * @param {Message} message
 * @param {Links} links
 * @returns {HTMLElement}
 */
export function messageEntry(message, links) {
  const paths = (message.paths || []).map((path) => h("a", { class: "wb-blk-cv-path", href: links.pathHref(path), title: `Open ${path} in the viewer` },
    icon("file", 12), h("span", { text: path })));
  const entry = h("li", { class: "pui-checkpoint" },
    h("span", { class: "pui-checkpoint-icon" }, icon("message-square", 12)),
    h("div", { class: "wb-blk-cv-entry" },
      h("div", { class: "wb-blk-cv-line" },
        h("span", { class: "wb-blk-au-who" }, ...nameOf(message.from, links, "from")), arrow(), h("span", { class: "wb-blk-au-who" }, ...nameOf(message.to, links, "to")),
        kindBadge(message.kind), h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-cv-time", text: message.time })),
      h("p", { class: "wb-blk-cv-text", text: message.text }),
      ...paths,
      h("div", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-cv-meta" }, ...metaParts(message, links)),
      message.waiting ? waitingLine(message.waiting) : null));
  rowKeys(entry, messageKey(message));
  return entry;
}

/**
 * The messages, oldest first, as the library's timeline.
 * @param {Message[]} messages
 * @param {Links} links
 */
export function messageList(messages, links) {
  return h("ol", { class: "pui-timeline wb-blk-cv-tl", "aria-label": "Messages, oldest first" }, ...messages.map((m) => messageEntry(m, links)));
}

/**
 * The stop line, last under the messages: the soft muted note with the stop icon; never amber, since nothing waits for you.
 * @param {"hops" | "budget"} stop
 */
export function stopLine(stop) {
  return h("div", { class: "wb-blk-note pui-soft pui-muted wb-blk-cv-stop", role: "status" }, icon("octagon-square", 16), h("span", { class: "wb-blk-note-text", text: STOP_WORDS[stop] }));
}

/**
 * Word the error state drawn in `root` (the chain view's, or the audit view's, which draws the same state): its note says `sentence` in place of "The
 * read failed.", and its Try again is taken away unless `retry` (a read that cannot help, such as a route the service does not have, offers none). The
 * block owns its classes, so a mount words the state through this and names none of them. Nothing else of the view is touched.
 * @param {HTMLElement} root
 * @param {string} sentence
 * @param {{ retry?: boolean }} [options]
 */
export function sayFailure(root, sentence, { retry = false } = {}) {
  for (const failed of Array.from(root.querySelectorAll(".wb-blk-tfail"))) {
    for (const note of Array.from(failed.querySelectorAll(".wb-blk-note-text"))) note.textContent = sentence;
    for (const button of Array.from(failed.querySelectorAll("button"))) /** @type {HTMLElement} */ (button).hidden = !retry;
  }
}

/**
 * The chain view as a drawer. `onBack` is called by "Back to <opener>" and by Escape when the view was opened from another drawer content; else Escape
 * calls `onClose`, like Close. `size`: null for the drawer of a computer; the sheet's size on the phone ("full"), with its grip on top and the size after
 * the region's name.
 * @param {{ onClose: () => void, onBack: () => void, onRetry: () => void, agentHref: (agent: string) => string, pathHref: (path: string) => string, agentLook?: LookOf, id?: string,
 *   size?: string | null, onGrip?: () => void }} handlers
 */
export function createChainView({ onClose, onBack, onRetry, agentHref, pathHref, agentLook, id, size = null, onGrip }) {
  /** @type {Links} */
  const links = { agentHref, pathHref, agentLook };
  let hasBack = false;
  const el = h("section", { class: "wb-blk wb-blk-audit pui-card wb-blk-drawer wb-blk-cv", role: "region", "aria-label": "Messages of this chain", ...(id ? { id } : {}) });
  el.addEventListener("keydown", (/** @type {{ key: string }} */ event) => {
    if (event.key !== "Escape") return;
    if (hasBack) onBack(); else onClose();
  });

  // the way back, the head and its Close are made once: a re-render never takes a focused control out of the page
  const backLabel = h("span", { text: "" });
  const backButton = h("button", { class: "pui-btn pui-link wb-blk-link-row wb-blk-cv-backlink", type: "button", "data-key": "back" }, icon("arrow-left", 16), backLabel);
  backButton.addEventListener("click", () => onBack());
  const back = h("div", { class: "wb-blk-cv-back" }, backButton);
  const close = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Close", title: "Close", "data-key": "close" }, icon("x", 16));
  close.addEventListener("click", () => onClose());
  const head = h("div", { class: "pui-card-header wb-blk-card-head" }, h("h2", { class: "wb-blk-t-title", text: "Messages of this chain" }), h("span", { class: "wb-blk-head-gap" }), close);
  const grip = size ? gripButton(size, onGrip) : null;

  /**
   * @param {{ state: "ready" | "error", back?: string | null, auditHref: string, chain?: Chain, messages?: Message[] }} model
   * `back`: the opener's words ("#12 · Add the pricing page"), or null when the view was opened from the feed or by its route.
   */
  function set({ state, back: opener = null, auditHref, chain, messages = [] }) {
    hasBack = Boolean(opener);
    backLabel.textContent = opener ? `Back to ${opener}` : "";
    const name = state === "error" ? "Messages of this chain, the read failed" : "Messages of this chain";
    el.setAttribute("aria-label", size ? `${name}, ${size}` : name);
    const body = h("div", { class: "pui-card-content wb-blk-drawer-body wb-blk-cv-body" });
    if (state === "error") {
      const retry = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: "Try again", "data-key": "again" });
      heedRetry(retry, onRetry);
      body.append(h("div", { class: "wb-blk-tfail" },
        h("div", { class: "wb-blk-note pui-soft pui-error", role: "alert" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text: READ_FAILED })), retry));
    } else {
      body.append(h("a", { class: "pui-btn pui-link wb-blk-link-row wb-blk-cv-audit", href: auditHref, "data-key": "audit" }, icon("message-square", 16), h("span", { text: "Messages between agents" })));
      if (chain) body.append(chainHead(chain));
      body.append(messageList(messages, links));
      if (chain && chain.stop) body.append(stopLine(chain.stop));
    }
    keepFocus(el, () => syncChildren(el, [...(grip ? [grip] : []), ...(opener ? [back] : []), head, body]));
  }
  return { el, set };
}
