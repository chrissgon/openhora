// @ts-check
// The team channel's model (SCREEN-7, the Team column of the bottom panel): pure functions from the service's answer of the project's conversation to
// the `TeamModel` the team block draws, and from a refused or failed send to the block's error word. No DOM, no client, no storage.
// In v1 the Team tab is the project's conversation (D-10): the list is `GET /projects/{p}/conversation` with the conversation `project`
// (`runtime/ops_say.py` `CONVERSATION`, one per project) and a message goes to `say`, which the reception, the planning agent, answers. The person's
// lines are their own rows; the conversation's other rows are the planning agent's, drawn as the reception (agents REQ-6). An `@name` in a text is a
// mention chip only when it names an agent of the project; the text is sent as the person typed it, mentions included as plain text, until the
// conversation `team` and its mention routing land (G-32). Erasing the channel waits for G-37.

import { clock } from "../../format.js";
import { agentHash } from "../routes.js";
import { PLANNING, shownName } from "./chrome.js";

/**
 * @typedef {import("../../blocks/team.js").TeamModel} TeamModel
 * @typedef {import("../../blocks/team.js").TeamItem} TeamItem
 * @typedef {import("../../blocks/team.js").TextPart} TextPart
 * @typedef {import("../../blocks/feed-model.js").AgentState} AgentState
 * @typedef {import("./chrome.js").RailModel} RailModel
 * @typedef {{ id?: number, role?: string, text?: string, created_at?: string, queued?: boolean }} Message
 * @typedef {{ conversation?: string, messages?: Message[] }} ConversationAnswer
 * @typedef {"not-sent" | "too-long" | "queue-full"} SendError
 */

/** The conversation the Team tab reads and writes in v1 (D-10): the project's one conversation. */
export const CONVERSATION = "project";

/**
 * The words of the service's refusal when the queue of lines waiting for the end of a run is full (`runtime/ops_say.py`, the queue: "<n> lines or
 * requests already wait for the end of the run: nothing was stored"), which the team block names "queue-full".
 */
export const QUEUE_FULL = "already wait for the end of the run";

/** A mention in a text: "@" and an agent's name (the routes' name rule), not inside a word. */
const MENTION = /(^|[^A-Za-z0-9._-])@([A-Za-z0-9][A-Za-z0-9._-]{0,63})/g;

/** @param {unknown} list @returns {any[]} */
const listOf = (list) => (Array.isArray(list) ? list : []);

/**
 * The messages of a conversation answer, oldest first as the service gives them (at most its page, the newest when there are more).
 * @param {ConversationAnswer | null | undefined} answer
 * @returns {Message[]}
 */
export function messagesOf(answer) {
  return listOf(answer && answer.messages).filter((m) => m && typeof m === "object");
}

/**
 * A text cut into its parts: plain text, and a mention chip for each "@name" that names an agent of the project (`agents`, the service's names). A
 * name that is no agent of the project stays text.
 * @param {string} text
 * @param {Iterable<string>} agents
 * @returns {TextPart[]}
 */
export function partsOf(text, agents) {
  const known = new Set(agents);
  /** @type {TextPart[]} */
  const out = [];
  let at = 0;
  for (const found of text.matchAll(MENTION)) {
    let name = found[2];
    // a mark that ends the sentence is not part of the name ("ask @design.")
    while (name && !known.has(name) && /[._-]$/.test(name)) name = name.slice(0, -1);
    if (!known.has(name)) continue;
    const start = (found.index || 0) + found[1].length;
    if (start > at) out.push(text.slice(at, start));
    out.push({ mention: name });
    at = start + 1 + name.length;
  }
  if (at < text.length) out.push(text.slice(at));
  return out.length ? out : [""];
}

/**
 * The planning agent's state as the agent rail drew it: "not-accepted" when the project is not accepted, "loading" while the rail has no agents read or
 * no row for it.
 * @param {RailModel | null | undefined} rail
 * @returns {AgentState}
 */
export function receptionState(rail) {
  if (rail && rail.accepted === false) return "not-accepted";
  const row = rail && Array.isArray(rail.agents) ? rail.agents.find((a) => a.id === PLANNING) : undefined;
  return row && row.state ? row.state : "loading";
}

/**
 * The channel's rows from the conversation: the person's lines (with "queued" while one waits for the end of a run), and every other line as the
 * reception's, the planning agent's. Times are the browser's clock of the stored stamp.
 * @param {ConversationAnswer | null | undefined} answer
 * @param {{ agents?: Iterable<string>, state?: AgentState }} [context] the project's agent names (for the mention chips) and the reception's state
 * @returns {TeamItem[]}
 */
export function teamItems(answer, { agents = [], state = "loading" } = {}) {
  const names = [...agents];
  return messagesOf(answer).map((m) => {
    const text = typeof m.text === "string" ? m.text : "";
    const time = clock(m.created_at);
    if (m.role === "user") {
      /** @type {TeamItem} */
      const mine = { kind: "person", parts: partsOf(text, names), time };
      if (m.queued === true) mine.status = "queued";
      return mine;
    }
    return { kind: "agent", agent: shownName(PLANNING), agentId: PLANNING, state, time, parts: partsOf(text, names) };
  });
}

/**
 * The agent a name of the channel links to: the reception's shown name is the planning agent; any other name is the agent's own.
 * @param {string} project
 * @param {string} name
 */
export function agentHref(project, name) {
  return agentHash(project, name === shownName(PLANNING) ? PLANNING : name);
}

/**
 * The block's error word for a send that did not go through: the service could not be reached (no answer, status 0), the body was too large (413
 * "too_large"), or the queue of lines waiting for a run was full (the operation's refusal, as a 409 or as the job's failure). Any other refusal or
 * failure is drawn as "not-sent" too: the text is kept in the field either way.
 * @param {unknown} error an `ApiError` of the client, or the `error` object of a failed job (`{error, message, status}`)
 * @returns {SendError | null}
 */
export function sendError(error) {
  if (!error || typeof error !== "object") return null;
  const e = /** @type {{ name?: unknown, status?: unknown, word?: unknown, error?: unknown, message?: unknown }} */ (error);
  if (e.name === "AbortError") return null;
  const word = typeof e.word === "string" ? e.word : typeof e.error === "string" ? e.error : "";
  const message = typeof e.message === "string" ? e.message : "";
  if (e.status === 413 || word === "too_large") return "too-long";
  if (message.includes(QUEUE_FULL)) return "queue-full";
  return "not-sent";
}

/**
 * The Team column's model. `answer` is the last conversation answer (null before one was read: no row yet); `canSend` whether the page may send now
 * (a project, accepted, whose permissions allow `say`); `error` the last send's error word; `draft`, when given, the text the field is set to once.
 * @param {{ answer?: ConversationAnswer | null, agents?: Iterable<string>, state?: AgentState, canSend: boolean, error?: SendError | null,
 *   draft?: string }} input
 * @returns {TeamModel}
 */
export function teamModel({ answer = null, agents = [], state = "loading", canSend, error = null, draft }) {
  /** @type {TeamModel} */
  const model = { items: teamItems(answer, { agents, state }), error, canSend };
  if (draft !== undefined) model.draft = draft;
  return model;
}
