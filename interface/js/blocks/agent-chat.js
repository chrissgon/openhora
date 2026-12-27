// @ts-check
// The Chat tab of the agent drawer (UB-08): the conversation with the agent and nothing else, and at the tab's foot the lane's one line and the composer.
// It draws and calls its handlers; a message's text is set as text.

import { rowKeys } from "./children.js";
import { h } from "../dom.js";
import { READ_FAILED } from "../format.js";
import { icon } from "../frame/icons.js";
import { avatar, nameLink, section, rowList, commandBlock } from "./agent-parts.js";
import { decisionRow } from "./agent-now.js";
import { loadingLine } from "./spinner.js";

/** @typedef {import("./agent-parts.js").LookOf} LookOf */
/** @typedef {import("./agent-parts.js").HrefOf} HrefOf */
/**
 * @typedef {{ id: number, from: "person", text: string, time: string, status?: "queued" | "not sent" | "not answered" }
 *   | { id: number, from: "agent", text: string, time: string, clamped?: boolean, decisions?: import("./agent-now.js").Decision[] }
 *   | { id: number, from: "system", text: string }} Message
 */
/** @typedef {{ text: string, command?: string }} Lane */
/**
 * `onDiscardLine`, when given, draws "Discard" on a line that was not sent.
 * @typedef {{ onShowReply: (id: number) => void, onOpenDecision: (id: number) => void, onDiscardLine?: (id: number) => void, href: HrefOf, lookOf?: LookOf }} ChatHandlers
 */

/** The lines a composer grows to before it scrolls inside. */
export const COMPOSER_MAX_ROWS = 6;

/**
 * One message: the person's own line as a right-aligned bubble with a hidden "You", an agent's line with its avatar and name link, or a muted centred system line.
 * @param {Message} message @param {{ name: string, state?: string }} agent @param {ChatHandlers} handlers
 */
export function messageLine(message, agent, handlers) {
  if (message.from === "system") return h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-msg-system", text: message.text });
  if (message.from === "person") {
    const failed = message.status === "not sent" || message.status === "not answered";
    const status = message.status ? h("span", { class: failed ? "wb-blk-agd-msg-state is-error" : "wb-blk-agd-msg-state" },
      icon(failed ? "circle-alert" : "clock", 12), h("span", { text: message.status })) : null;
    const drop = message.status === "not sent" ? handlers.onDiscardLine : undefined;
    const discard = drop ? h("button", { class: "pui-btn pui-link pui-theme wb-blk-agd-linkbtn", type: "button", "aria-label": "Discard this message", text: "Discard", "data-key": `discard ${message.id}` }) : null;
    if (discard && drop) discard.addEventListener("click", () => drop(message.id));
    const own = h("div", { class: "wb-blk-agd-msg is-person", role: "group", "aria-label": "You" }, h("span", { class: "wb-blk-agd-sr", text: "You:" }),
      h("p", { class: "wb-blk-agd-msg-text", text: message.text }), h("div", { class: "wb-blk-agd-msg-foot" }, status, discard, h("span", { text: message.time })));
    return own;
  }
  const look = handlers.lookOf ? handlers.lookOf(agent.name) : undefined;
  /** @type {(HTMLElement | null)[]} */
  const parts = [
    h("div", { class: "wb-blk-agd-msg-head" }, avatar({ name: agent.name, state: agent.state, look }), nameLink(agent.name, handlers.href("agent", agent.name), { title: false }),
      h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: message.time })),
    h("p", { class: message.clamped ? "wb-blk-agd-msg-text is-clamped" : "wb-blk-agd-msg-text", text: message.text }),
  ];
  if (message.clamped) {
    const whole = h("button", { class: "pui-btn pui-link pui-theme wb-blk-agd-linkbtn", type: "button", text: "Show the whole reply", "data-key": "whole" });
    whole.addEventListener("click", () => handlers.onShowReply(message.id));
    parts.push(whole);
  }
  if (message.decisions && message.decisions.length) parts.push(rowList(message.decisions.map((d) => decisionRow(d, handlers.onOpenDecision))));
  const said = h("div", { class: "wb-blk-agd-msg" }, ...parts);
  for (const part of [parts[0], parts[2]]) if (part) rowKeys(part, `message ${message.id}`);
  return said;
}

/**
 * The Chat tab's one section: the messages newest last, or, with none, what is known of the conversation: that it is being read, that the read failed, or that
 * it is empty.
 * @param {Message[]} messages @param {{ name: string, state?: string, reception?: boolean }} agent @param {ChatHandlers} handlers
 * @param {boolean} [unread] the conversation is not read @param {boolean} [sending] a line is on its way @param {boolean} [failed] its read failed
 */
export function chatSection(messages, agent, handlers, unread = false, sending = false, failed = false) {
  const content = messages.length
    ? h("ul", { class: "pui-list wb-blk-agd-chat" }, ...messages.map((m) => h("li", { class: m.from === "person" ? "pui-list-item wb-blk-agd-li is-person" : "pui-list-item wb-blk-agd-li" }, messageLine(m, agent, handlers))))
    : sending ? null : unread && !failed ? loadingLine("Loading the conversation...")
    : h("div", { class: "wb-blk-agd-empty" }, h("p", { class: "wb-blk-agd-p", text: failed ? READ_FAILED : agent.reception ? "Nothing was asked here yet. Write to Reception what you need." : `No message with ${agent.name} yet.` }));
  return section("Chat", content ? [content] : [], { heading: false });
}

/**
 * Set the field's rows to its text: one line high while short, growing with no scrollbar, at most COMPOSER_MAX_ROWS, then scrolling inside.
 * Reads the field's own height; where there is no layout (a test document) it leaves the field as it is.
 * @param {HTMLTextAreaElement} field
 */
export function growField(field) {
  if (typeof field.scrollHeight !== "number" || typeof getComputedStyle !== "function") return;
  field.setAttribute("rows", "1");
  field.classList.remove("is-grown", "is-max");
  const style = getComputedStyle(field);
  const line = parseFloat(style.lineHeight) || 19.5;
  const pad = (parseFloat(style.paddingTop) || 0) + (parseFloat(style.paddingBottom) || 0);
  const lines = Math.max(1, Math.round((field.scrollHeight - pad) / line));
  setRows(field, lines);
}

/** @param {HTMLTextAreaElement} field @param {number} lines */
function setRows(field, lines) {
  const rows = Math.min(COMPOSER_MAX_ROWS, Math.max(1, lines));
  field.setAttribute("rows", String(rows));
  field.classList.toggle("is-grown", lines > 1 && lines <= COMPOSER_MAX_ROWS);
  field.classList.toggle("is-max", lines > COMPOSER_MAX_ROWS);
}

/**
 * The composer: one rounded sunken field holding the text input "Message to <agent>" and, at its bottom right, the icon-only Send, disabled while the field is empty.
 * Enter sends and Shift+Enter starts a new line (assumed until agents OPEN-22 is answered). `rows` draws the field at a height at once (the gallery's still pictures).
 * `onInput` hears the text as it is typed; `fill` puts a text in the field.
 * @param {{ name: string, onSend: (text: string) => void, onInput?: (text: string) => void, text?: string, rows?: number }} spec
 * @returns {{ el: HTMLElement, field: HTMLTextAreaElement, send: HTMLButtonElement, fill: (text: string) => void, clear: () => void }}
 */
export function createComposer({ name, onSend, onInput, text = "", rows }) {
  const field = /** @type {HTMLTextAreaElement} */ (h("textarea", { class: "pui-input wb-blk-agd-composer-text", "aria-label": `Message to ${name}`, "data-key": "message", placeholder: `Message ${name}`, rows: "1", text }));
  if (text) field.value = text;
  const send = /** @type {HTMLButtonElement} */ (h("button", { class: "pui-btn pui-solid pui-theme wb-blk-agd-send", type: "button", "aria-label": "Send", title: "Send", "data-key": "send" }, icon("send", 16)));
  const sync = () => { send.disabled = !field.value.trim(); };
  const submit = () => {
    const value = field.value;
    if (!value.trim()) return;
    onSend(value);
  };
  field.addEventListener("input", () => { sync(); growField(field); if (onInput) onInput(field.value); });
  field.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    submit();
  });
  send.addEventListener("click", submit);
  if (rows) setRows(field, rows);
  sync();
  const el = h("div", { class: "wb-blk-agd-composer", role: "group", "aria-label": `Write to ${name}` }, field, send);
  const clear = () => { field.value = ""; sync(); setRows(field, 1); };
  const fill = (/** @type {string} */ next) => {
    if (!next) { clear(); return; }
    field.value = next;
    sync();
    // the field's height is read once it is on the page
    if (field.isConnected) growField(field);
    else queueMicrotask(() => growField(field));
  };
  return { el, field, send, fill, clear };
}

/** The lane's one line above the composer, with its ready command when it has one. @param {Lane} lane @param {(text: string) => boolean | Promise<boolean>} onCopy */
export function laneLines(lane, onCopy) {
  return [h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-lane" }, icon("info", 12), h("span", { text: lane.text })), lane.command ? commandBlock(lane.command, onCopy) : null]
    .filter((x) => x !== null).map((x) => /** @type {HTMLElement} */ (x));
}

/** The Chat tab's foot: the lane's line while the lane does not answer, then the composer. @param {Lane | null | undefined} lane @param {HTMLElement} composer @param {(text: string) => boolean | Promise<boolean>} onCopy */
export function chatFoot(lane, composer, onCopy) {
  return h("div", { class: "wb-blk-agd-foot" }, ...(lane ? laneLines(lane, onCopy) : []), composer);
}
