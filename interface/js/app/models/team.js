// @ts-check
// The team channel's model (SCREEN-7, the Team column of the bottom panel): pure functions from the service's answer of the project's conversation to
// the `TeamModel` the team block draws, and from a refused or failed send to the block's error word. No DOM, no client, no storage.
// The Team tab is the conversation `team` (G-32, a route the service does not have yet, read through the client under the mock rule of api.js): the
// list is `GET /projects/{p}/conversation?conversation=team` and a message goes to `say` with `{conversation: "team"}` (`SAY_OPTIONS`), where the
// service routes it by its mentions: an `@name` that names an agent of the project reaches that agent, and the reception answers the rest. The person's
// lines are their own rows; any other row is its author's (the design's `author`; a row with no author, the answer of an older shape, is the reception's,
// as the design says of a row by code in the team). An `@name` in a text is a mention chip only when it names an agent of the project; the text is sent
// as the person typed it. Erasing the channel is `teamErase` (G-37), confirmed in the erase dialog (`eraseOf`).

import { clock } from "../../format.js";
import { agentHash } from "../routes.js";
import { PLANNING, shownName } from "./chrome.js";

/**
 * @typedef {import("../../blocks/team.js").TeamModel} TeamModel
 * @typedef {import("../../blocks/team.js").TeamItem} TeamItem
 * @typedef {import("../../blocks/team.js").TextPart} TextPart
 * @typedef {import("../../blocks/feed-model.js").AgentState} AgentState
 * @typedef {import("./chrome.js").RailModel} RailModel
 * @typedef {{ id?: number, role?: string, author?: string, text?: string, created_at?: string, queued?: boolean }} Message
 * @typedef {{ conversation?: string, messages?: Message[], live_count?: number }} ConversationAnswer
 * @typedef {import("../../blocks/team.js").TeamError} SendError
 */

/** The conversation the Team tab reads and writes (G-32): the team channel, routed by its mentions. */
export const CONVERSATION = "team";

/** The options of `say` for a line of the team channel: it goes to the conversation `team`. */
export const SAY_OPTIONS = Object.freeze({ conversation: CONVERSATION });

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

/** The agent who wrote a row that is not the person's: its `author`, else the reception (a row with no author). @param {Message} m */
export function authorOf(m) {
  return typeof m.author === "string" && m.author && m.author !== "person" ? m.author : PLANNING;
}

/**
 * The channel's rows from the conversation: the person's lines (with "queued" while one waits for the end of a run), and every other line as its
 * author's (`authorOf`). Times are the browser's clock of the stored stamp. An agent's state is the reception's `state` for the planning agent, else its
 * state in `states` (the rail's), else "loading".
 * @param {ConversationAnswer | null | undefined} answer
 * @param {{ agents?: Iterable<string>, state?: AgentState, states?: Record<string, AgentState> }} [context] the project's agent names (for the mention
 *   chips), the reception's state and the other agents'
 * @returns {TeamItem[]}
 */
export function teamItems(answer, { agents = [], state = "loading", states = {} } = {}) {
  const names = [...agents];
  return messagesOf(answer).map((m) => {
    const text = typeof m.text === "string" ? m.text : "";
    const time = clock(m.created_at);
    const key = String(m.id ?? `${m.created_at} ${m.author || m.role}`);   // what its controls are keyed by: two rows of one minute are two
    if (m.role === "user" || m.author === "person") {
      /** @type {TeamItem} */
      const mine = { kind: "person", parts: partsOf(text, names), time, key };
      if (m.queued === true) mine.status = "queued";
      return mine;
    }
    const author = authorOf(m);
    return { kind: "agent", agent: shownName(author), agentId: author, state: author === PLANNING ? state : states[author] || "loading", time, parts: partsOf(text, names), key };
  });
}

/**
 * The erase dialog of the team channel (G-37) over the conversation it erases: how many messages (the answer's `live_count`, else the messages read),
 * and how many memories were made from them (`memories`, the count the page read; 0 offers no box).
 * @param {ConversationAnswer | null | undefined} answer @param {number} [memories]
 * @returns {{ messages: number, memories: number }}
 */
export function eraseOf(answer, memories = 0) {
  const live = answer && typeof answer.live_count === "number" ? answer.live_count : messagesOf(answer).length;
  return { messages: live, memories };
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
 * What the block says of a send that did not go through. Its own words where it has them: the service gave no answer (status 0), the body was too large (413
 * "too_large"), or the queue of lines waiting for a run was full (the operation's refusal, as a 409 or as the job's failure). Any other refusal or failure
 * was answered by the service, so its sentence is repeated; "refused" when it gave none. The text is kept in the field in every case.
 * @param {unknown} error an `ApiError` of the client, or the `error` object of a failed job (`{error, message, status}`)
 * @returns {SendError | null}
 */
export function sendError(error) {
  if (!error || typeof error !== "object") return null;
  const e = /** @type {{ name?: unknown, status?: unknown, word?: unknown, error?: unknown, message?: unknown }} */ (error);
  if (e.name === "AbortError") return null;
  const word = typeof e.word === "string" ? e.word : typeof e.error === "string" ? e.error : "";
  const message = typeof e.message === "string" ? e.message : "";
  if (e.status === 0 || word === "network") return "not-sent";
  if (e.status === 413 || word === "too_large") return "too-long";
  if (message.includes(QUEUE_FULL)) return "queue-full";
  return message ? { said: message } : "refused";
}

/**
 * The Team column's model. `answer` is the last conversation answer (null before one was read: no row yet); `canSend` whether the page may send now
 * (a project, accepted, whose permissions allow `say`); `error` the last send's error word; `draft`, when given, the text the field is set to once.
 * `rail`, when given, gives the other agents' states (the rail's rows). `unavailable`, when a sentence, is the whole of the channel: nothing is read or sent.
 * @param {{ answer?: ConversationAnswer | null, agents?: Iterable<string>, state?: AgentState, canSend: boolean, error?: SendError | null,
 *   draft?: string, rail?: RailModel | null, unavailable?: string | null }} input
 * @returns {TeamModel}
 */
export function teamModel({ answer = null, agents = [], state = "loading", canSend, error = null, draft, rail = null, unavailable = null }) {
  if (typeof unavailable === "string") return { items: [], error: null, canSend: false, unavailable };
  /** @type {Record<string, AgentState>} */
  const states = {};
  if (rail && Array.isArray(rail.agents)) for (const row of rail.agents) if (row && row.state) states[String(row.id)] = /** @type {AgentState} */ (row.state);
  /** @type {TeamModel} */
  const model = { items: teamItems(answer, { agents, state, states }), error, canSend };
  if (draft !== undefined) model.draft = draft;
  return model;
}
