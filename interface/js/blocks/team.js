// @ts-check
// The team channel's column of the bottom panel (UB-05, SCREEN-7): its head ("Team" and the control that erases the channel), the messages newest at the foot
// (the person's own as right-aligned bubbles with a hidden "You", an agent's with its avatar and name link, the muted system lines, the tombstones of erased
// lines), the error notes, and the composer (a text field and the Send icon button, disabled while the field is empty), or the line that says the page may not
// send. It draws and calls its handlers: it sends nothing and stores nothing. Every word that came from data is set as text.

import { rowKeys } from "./children.js";
import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { syncChildren, keepFocus } from "./children.js";
import { feedAvatar } from "./feed-avatar.js";

/**
 * A part of a message's text: plain text, a mention of an agent (a chip that links to it), or a text link (the plan, a request).
 * @typedef {string | { mention: string } | { link: string, href: string }} TextPart
 */

/**
 * One row of the channel. An agent's row: `agentId`, the agent's id as the service gives it, the key of the avatar's look (the name when not given).
 * @typedef {{ kind: "person", parts: TextPart[], time: string, status?: "queued" | "not-sent", key?: string }
 *   | { kind: "agent", agent: string, agentId?: string, state: import("./feed-model.js").AgentState, time: string, parts: TextPart[], key?: string }
 *   | { kind: "system", text: string, href?: string }
 *   | { kind: "tomb", text: string }} TeamItem
 */

/**
 * @typedef {"not-sent" | "too-long" | "queue-full" | "refused" | { said: string }} TeamError  a word of the block, or the service's own sentence
 * @typedef {{ items: TeamItem[], error?: TeamError | null, draft?: string, canSend?: boolean, unavailable?: string | null, project?: string }} TeamModel
 */

/** The words of the channel, the boards' copy. */
export const TEAM_WORDS = Object.freeze({
  title: "Team",
  erase: "Erase the team channel",
  empty: "No message yet. Write to the team and mention agents with @.",
  quiet: "No message yet.",
  placeholder: "Write to the team",
  send: "Send",
  you: "You: ",
  queued: "queued",
  notSent: "not sent",
  withheld: "This page may not send messages to the team.",
  kept: "Your text is kept below.",
  errors: {
    "not-sent": "Not sent: the service is unreachable. Your text is kept below.",
    "too-long": "Too long: shorten the message to send it. Your text is kept below.",
    "queue-full": "20 lines or requests already wait for the end of the run: nothing was stored",
    refused: "Not sent. Your text is kept below.",
  },
});

/** The note's sentence for a send that did not go through. @param {TeamError} error */
function errorText(error) {
  if (typeof error === "string") return TEAM_WORDS.errors[error];
  const said = error.said.trim();
  return `${said}${/[.!?\u2026]$/.test(said) ? "" : "."} ${TEAM_WORDS.kept}`;
}

/** The most lines the field grows to before it scrolls inside (design system, Chat row and composer). */
export const MAX_ROWS = 6;

/**
 * @param {TextPart[]} parts
 * @param {(agent: string) => string} agentHref
 */
function textOf(parts, agentHref) {
  return parts.map((part) => {
    if (typeof part === "string") return part;
    if ("mention" in part) return h("a", { class: "pui-chip pui-soft pui-theme", href: agentHref(part.mention), text: `@${part.mention}` });
    return h("a", { class: "wb-blk-team-link", href: part.href, text: part.link });
  });
}

/**
 * @param {TeamItem} item
 * @param {{ agentHref: (agent: string) => string, agentLook?: import("./feed-avatar.js").LookOf }} handlers
 */
function row(item, handlers) {
  const made = said(item, handlers);
  const thing = "key" in item && item.key ? item.key : `${"time" in item ? item.time : item.kind === "system" ? item.text : ""} ${"agent" in item ? item.agent : item.kind}`;
  rowKeys(made, `said ${thing}`);
  return made;
}

/**
 * @param {TeamItem} item
 * @param {{ agentHref: (agent: string) => string, agentLook?: import("./feed-avatar.js").LookOf }} handlers
 */
function said(item, { agentHref, agentLook }) {
  if (item.kind === "person") {
    const foot = h("div", { class: "wb-blk-tmsg-foot" });
    if (item.status === "queued") foot.append(h("span", { class: "wb-blk-tmsg-state" }, icon("clock", 12), h("span", { text: TEAM_WORDS.queued })));
    if (item.status === "not-sent") foot.append(h("span", { class: "wb-blk-tmsg-state is-error" }, icon("circle-alert", 12), h("span", { text: TEAM_WORDS.notSent })));
    foot.append(h("span", { text: item.time }));
    return h("li", { class: "pui-list-item" }, h("div", { class: "wb-blk-tmsg is-person", role: "group", "aria-label": "You" },
      h("span", { class: "wb-blk-team-sr", text: TEAM_WORDS.you }), h("p", { class: "wb-blk-tmsg-text" }, ...textOf(item.parts, agentHref)), foot));
  }
  if (item.kind === "agent") {
    return h("li", { class: "pui-list-item" }, h("div", { class: "wb-blk-tmsg" },
      h("div", { class: "wb-blk-tmsg-head" }, feedAvatar(item.agent, item.state, { agentLook, id: item.agentId }),
        h("a", { class: "wb-blk-t-name wb-blk-name-link", href: agentHref(item.agent), text: item.agent }), h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: item.time })),
      h("p", { class: "wb-blk-tmsg-text" }, ...textOf(item.parts, agentHref))));
  }
  if (item.kind === "system") {
    return h("li", { class: "pui-list-item" }, h("p", { class: "wb-blk-tmsg-system wb-blk-t-small wb-blk-t-muted" },
      item.href ? h("a", { class: "wb-blk-team-link", href: item.href, text: item.text }) : item.text));
  }
  return h("li", { class: "pui-list-item" }, h("p", { class: "wb-blk-tmsg-tomb wb-blk-t-small wb-blk-t-muted", text: item.text }));
}

/**
 * The team channel's column. `head: false` leaves out its head row ("Team" and the erase control): the caller puts the returned `erase` control where its
 * board draws it (the phone's sheet, at the right end of the tab row, s7-p). Left out, the head is drawn as before.
 * @param {{ onErase: () => void, onSend: (text: string) => void, onDraft?: (text: string) => void, agentHref: (agent: string) => string, agentLook?: import("./feed-avatar.js").LookOf }} handlers
 * @param {{ head?: boolean }} [layout]
 */
export function createTeam({ onErase, onSend, onDraft, agentHref, agentLook }, { head: withHead = true } = {}) {
  const el = h("div", { class: "wb-blk-feed-col wb-blk-team", role: "region", "aria-label": TEAM_WORDS.title });
  const erase = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": TEAM_WORDS.erase, title: TEAM_WORDS.erase, "data-key": "erase" }, icon("trash-2", 16));
  erase.addEventListener("click", () => onErase());
  const head = h("div", { class: "wb-blk-feed-tools wb-blk-team-head" }, h("span", { class: "wb-blk-t-name", text: TEAM_WORDS.title }), h("span", { class: "wb-blk-head-gap" }), erase);

  // the composer is made once: a re-render never takes the field the person types in out of the page
  const field = /** @type {HTMLTextAreaElement} */ (h("textarea", { class: "pui-input wb-blk-tcomp-text", rows: "1", placeholder: TEAM_WORDS.placeholder, "aria-label": TEAM_WORDS.placeholder, "data-key": "message" }));
  const send = /** @type {HTMLButtonElement} */ (h("button", { class: "pui-btn pui-solid pui-theme wb-blk-icon-btn wb-blk-tcomp-send", type: "button", "aria-label": TEAM_WORDS.send, title: TEAM_WORDS.send, "data-key": "send" }, icon("send", 16)));
  const composer = h("div", { class: "wb-blk-tcomp", role: "group", "aria-label": TEAM_WORDS.placeholder }, field, send);
  const sync = () => { send.disabled = !String(field.value || "").trim(); };
  field.addEventListener("input", () => { sync(); grow(); if (onDraft) onDraft(String(field.value || "")); });
  send.addEventListener("click", () => { if (String(field.value || "").trim()) onSend(String(field.value)); });
  const withheld = h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-team-off", text: TEAM_WORDS.withheld });
  const off = h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-team-off" });
  const foot = h("div", { class: "wb-blk-team-foot" });
  const body = h("div", { class: "pui-card-content wb-blk-feed-body wb-blk-team-body" });
  if (withHead) el.append(head);
  el.append(body, foot);
  sync();
  // the error note is made once per error and kept while the error stands: a new node with role alert would be announced again on every redraw
  /** @type {{ words: string, node: HTMLElement } | null} */
  let alert = null;

  /** One line high while empty, growing with its text up to MAX_ROWS lines, then scrolling inside. Measures only once the field is in a page. */
  function grow() {
    field.setAttribute("rows", "1");
    field.classList.remove("is-grown", "is-max");
    if (!(field.scrollHeight > 0) || !(field.clientHeight > 0)) return;
    let rows = 1;
    while (field.scrollHeight > field.clientHeight && rows < MAX_ROWS) {
      rows += 1;
      field.setAttribute("rows", String(rows));
      field.classList.add("is-grown");
    }
    if (field.scrollHeight > field.clientHeight) field.classList.add("is-max");
  }

  // what is typed is one project's: the field keeps each project's own text while the page lasts
  /** @type {Map<string, string>} */
  const typed = new Map();
  /** @type {string | null} the project the field's text belongs to */
  let of = null;

  /** @param {TeamModel} model */
  function set({ items, error = null, draft, canSend = true, unavailable = null, project }) {
    if (project !== undefined && project !== of) {
      if (of !== null) {
        typed.set(of, String(field.value || ""));
        field.value = typed.get(project) || "";
      }
      of = project;
    }
    // nobody is invited to write where writing is not offered: a channel not available says so once, at the foot
    const content = !items.length && !error
      ? typeof unavailable === "string" ? null : h("div", { class: "wb-blk-feed-empty", role: "status" }, h("p", { text: canSend ? TEAM_WORDS.empty : TEAM_WORDS.quiet }))
      : h("ul", { class: "pui-list wb-blk-team-chat", "aria-label": "Team channel" }, ...items.map((item) => row(item, { agentHref, agentLook })));
    // the body stays and only its content is rebuilt: a focused link in it keeps the focus at the same place, and the head and the composer are never moved
    keepFocus(body, () => body.replaceChildren(...(content ? [content] : [])));
    if (draft !== undefined && field.value !== draft) field.value = draft;
    sync();
    if (!error) alert = null;
    else if (!alert || alert.words !== errorText(error)) {
      alert = { words: errorText(error), node: h("div", { class: "wb-blk-note pui-soft pui-error", role: "alert" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text: errorText(error) })) };
    }
    const note = alert ? alert.node : null;
    if (typeof unavailable === "string") { off.textContent = unavailable; syncChildren(foot, [off]); }
    else syncChildren(foot, canSend ? [...(note ? [note] : []), composer] : [withheld]);
    grow();
  }
  return { el, set, grow, field, send, erase };
}
