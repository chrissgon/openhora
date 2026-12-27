// @ts-check
// The chain audit view's model (SCREEN-9, `screens/chain_audit.js`, FLOW-15): every message of one chain between agents, oldest first (the plan's
// section 4, row 9). Pure: no document, no client, no storage; the mount (`mount/chain.js`) calls it on each draw.
//
// The chain is the read of runtime-chains-autonomy (`GET …/chains/{id}`, G-34, F-42), which holds the chain's head (its starter, hops, budget and stop)
// and its messages between agents, oldest first (the message rows of runtime-conversations, G-33, F-35). The view draws only what that read gives: the
// head's three figures, each message with its sender, receiver, kind, time, text, artifacts, level and provenance, the resolution and the waiting line
// of a message whose pending decision says so (from the project's `pending` read the chrome keeps), and the stop line of a stopped chain.
// A chain that cannot be drawn has no view: the mount says why (`panel-state.js`).

import { auditHash, cardHash } from "../routes.js";
import { clock } from "../../format.js";
import { shownName } from "./chrome.js";

/**
 * @typedef {import("../../screens/chain_audit.js").ChainAuditModel} ChainAuditModel
 * @typedef {import("../../blocks/audit-model.js").Agent} Agent
 * @typedef {import("../../blocks/audit-model.js").AgentState} AgentState
 * @typedef {import("../../blocks/audit-model.js").Message} Message
 * @typedef {import("../../blocks/audit-model.js").Chain} Chain
 * @typedef {import("../reads.js").ReadState} ReadState
 * @typedef {{ id: number, kind: string, sender: string, receiver: string, chain: number, level: string | null, provenance: string, artifacts?: string[],
 *   pending: number | null, answers: number | null, text: string, created_at: string }} MessageRow the message row of runtime-conversations
 * @typedef {{ id: number, starter: string, hop_count: number, hop_limit: number, budget_usd: number, spent_usd: number, state: string,
 *   stop_reason: string | null, messages: MessageRow[] }} ChainAnswer the chain read's answer (the keys this view draws)
 * @typedef {{ id: number, status?: string, title?: string, resolving_agent?: string | null, delegation?: string | null }} PendingRow
 * @typedef {{ id: string, words: string }} DelegationRow
 */

/** The reads the chain view draws, by the gap ids of the plan's section 5 (their client functions are `api.chain` and `api.agentMessages`). */
export const WAITS_FOR = Object.freeze(["G-33", "G-34"]);

/** @template T @param {T[] | null | undefined} list @returns {T[]} */
const listOf = (list) => (Array.isArray(list) ? list : []);

/**
 * An agent as the views name it: its key, its shown name ("Reception" for the planning agent) and its state word. `states` holds the project's agents
 * (the rail's states); an agent not in it is one no longer configured. With no states known (null), an agent is drawn idle.
 * @param {string} key
 * @param {Map<string, string> | null} states
 * @returns {Agent}
 */
export function agentOf(key, states) {
  if (states && !states.has(key)) return { id: key, name: key, state: "gone" };
  const word = states ? states.get(key) : null;
  /** @type {AgentState} */
  const state = word === "working" ? "working" : word === "waiting" ? "waiting" : "idle";
  return { id: key, name: shownName(key), state };
}

/** The kinds a message row may hold (any other is drawn as a notice). */
const KINDS = new Set(["question", "request", "delivery", "notice"]);
/** The provenances a message row may hold (any other is drawn as an agent's). */
const PROVENANCES = new Set(["person", "agent", "external"]);

/**
 * One message row as the views draw it. A message whose pending decision is in `pending`: open, the waiting line with the card's link; resolved by an
 * agent under a delegation (the decision's `resolving_agent` and `delegation`), the resolution words with that agent and the delegation's words (its id
 * when the delegations are not read).
 * @param {MessageRow} row
 * @param {{ project: string, states: Map<string, string> | null, pending?: PendingRow[], delegations?: DelegationRow[], belongs?: boolean }} context
 * @returns {Message}
 */
export function messageOf(row, { project, states, pending = [], delegations = [], belongs = false }) {
  /** @type {Message} */
  const message = {
    id: String(row.id ?? `${row.created_at} ${row.sender}`),
    from: agentOf(row.sender, states), to: agentOf(row.receiver, states),
    kind: /** @type {Message["kind"]} */ (KINDS.has(row.kind) ? row.kind : "notice"),
    time: clock(row.created_at), text: String(row.text || ""),
    provenance: /** @type {Message["provenance"]} */ (PROVENANCES.has(row.provenance) ? row.provenance : "agent"),
    paths: listOf(row.artifacts).map(String),
  };
  if (row.level) message.level = row.level;
  if (belongs) message.belongs = `Chain ${row.chain}`;
  const item = row.pending === null || row.pending === undefined ? null : pending.find((p) => p.id === row.pending) || null;
  if (item && item.status === "open") message.waiting = { title: item.title || `#${item.id}`, href: cardHash(project, item.id) };
  if (item && item.resolving_agent) {
    const agent = agentOf(item.resolving_agent, states);
    if (item.delegation) {
      const found = delegations.find((d) => d.id === item.delegation);
      message.resolution = { by: "delegation", agent, delegation: found ? found.words : String(item.delegation) };
    } else {
      message.resolution = { by: "agent", agent };
    }
  }
  return message;
}

/**
 * The chain head's figures from the chain read: the starter, the hops against the limit, the spend against the budget, and the stop of a stopped chain.
 * @param {ChainAnswer} answer
 * @returns {Chain}
 */
export function chainOf(answer) {
  const stop = answer.stop_reason === "hop-limit" ? "hops" : answer.stop_reason === "budget" ? "budget" : null;
  return { starter: String(answer.starter), hops: Number(answer.hop_count) || 0, hopLimit: Number(answer.hop_limit) || 0, spend: Number(answer.spent_usd) || 0,
    budget: Number(answer.budget_usd) || 0, stop };
}

/**
 * The view of chain `chain` of `project` from its read (`read`, the read cache's state of `api.chain`; absent while nothing is registered). `states` are
 * the project's agents' state words (null while the agents are not read), `pending` the project's pending decisions (the chrome's read).
 * @param {{ project: string, chain: number, read?: ReadState | null, states?: Map<string, string> | null, pending?: PendingRow[] }} input
 * @returns {ChainAuditModel | null} null while there is no answer to draw: `mount/chain.js` says why
 */
export function chainView({ project, chain, read = null, states = null, pending = [] }) {
  const auditHref = auditHash(project, { chain: `chain:${chain}` });
  // the last answer stays drawn over a later failure, but for a 404 (the route or the chain is gone)
  const answer = /** @type {ChainAnswer | null} */ (read && read.value && !(read.error && read.error.status === 404) ? read.value : null);
  if (!answer) return null;
  const messages = listOf(answer.messages).slice().sort((a, b) => a.id - b.id).map((row) => messageOf(row, { project, states, pending }));
  return { open: true, state: "ready", back: null, auditHref, chain: chainOf(answer), messages };
}
