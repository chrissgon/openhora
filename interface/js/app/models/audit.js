// @ts-check
// The audit screen's model (SCREEN-10, `screens/audit.js`, FLOW-16): the whole record of messages between agents with its filters and the delegations
// in force (the plan's section 4, row 10). Pure: no document, no client, no storage; the mount (`mount/audit.js`) calls it on each draw.
//
// v1 (D-4 of the interface plan, and the answer to its question Q-1): the service has no read of the messages between agents (`GET …/agent-messages`,
// G-33, F-35) nor of the delegations (G-36, F-48). Until they land the screen draws "loading" while the project list is read and then its error state,
// which the mount words with the one sentence of a part whose read the service lacks (`models/chain.js` NOT_AVAILABLE), with no command. The route's
// filters are kept and drawn on the bar (the block keeps its bar over a failed read when a filter is chosen), so that a copied link keeps them; the
// agent filter's values are the agents the `agents` read lists, the only filter whose values a read of today gives.

import { shownName } from "./chrome.js";

/**
 * @typedef {import("../../screens/audit.js").AuditScreenModel} AuditScreenModel
 * @typedef {import("../../blocks/audit-model.js").FilterOption} FilterOption
 * @typedef {import("../routes.js").Filters} Filters
 * @typedef {import("../mount/index.js").ServiceState} ServiceState
 * @typedef {import("./board.js").AgentsAnswer} AgentsAnswer
 */

/** @template T @param {T[] | null | undefined} list @returns {T[]} */
const listOf = (list) => (Array.isArray(list) ? list : []);

/**
 * The agent filter's values: one per agent the agents read lists, in its order, named as the list names it ("Reception" for the planning agent).
 * @param {AgentsAnswer | null | undefined} agents
 * @returns {FilterOption[]}
 */
export function agentOptions(agents) {
  return listOf(agents && agents.agents).map((agent) => ({ value: agent.name, label: shownName(agent.name), agent: agent.name }));
}

/**
 * The audit screen of `project` with the route's filters: "loading" while the service's state is, else the error state (no read of the record yet).
 * @param {{ project: string, filters: Filters | null, service: ServiceState, agents?: AgentsAnswer | null }} input
 * @returns {AuditScreenModel}
 */
export function auditView({ project, filters, service, agents = null }) {
  const options = agents ? { agent: agentOptions(agents) } : {};
  return { project, state: service.state === "loading" ? "loading" : "error", chosen: { ...(filters || {}) }, options, days: [], delegations: [], older: false };
}
