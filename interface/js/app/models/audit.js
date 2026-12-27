// @ts-check
// The audit screen's model (SCREEN-10, `screens/audit.js`, FLOW-16): the whole record of messages between agents with its filters and the delegations
// in force (the plan's section 4, row 10). Pure: no document, no client, no storage; the mount (`mount/audit.js`) calls it on each draw.
//
// The record is the read of runtime-conversations (`GET …/agent-messages`, G-33, F-35: the messages newest first, at most 500, and the cursor of the
// older ones), the filters of the route sent with it; the delegations are the read of runtime-delegations (`GET …/delegations`, G-36, F-48), of which
// the screen lists those in force with their ready Remove command. The screen draws "loading" while the project list or the record is read, the
// messages under each day's heading, newest first, and "empty" when the record holds none. A failed record draws the error state, worded by
// `models/panel-state.js`; a delegations read that failed
// draws no Delegations section. The route's filters are kept and drawn on the bar (the block keeps its bar over a failed or empty read when a filter is
// chosen), so that a copied link keeps them. The filters' values come from the reads: the agents of the `agents` read, the chains, levels and days of
// the messages read.

import { shownName } from "./chrome.js";
import { agentOf, messageOf } from "./chain.js";
import { panelStateOf } from "./panel-state.js";

/**
 * @typedef {import("../../screens/audit.js").AuditScreenModel} AuditScreenModel
 * @typedef {import("../../screens/audit.js").Delegation} Delegation
 * @typedef {import("../../screens/audit.js").Day} Day
 * @typedef {import("../../blocks/audit-model.js").FilterOption} FilterOption
 * @typedef {import("../routes.js").Filters} Filters
 * @typedef {import("../mount/index.js").ServiceState} ServiceState
 * @typedef {import("./board.js").AgentsAnswer} AgentsAnswer
 * @typedef {import("../reads.js").ReadState} ReadState
 * @typedef {import("./chain.js").MessageRow} MessageRow
 * @typedef {import("./chain.js").PendingRow} PendingRow
 * @typedef {{ messages?: MessageRow[], next_before?: number | null }} MessagesAnswer
 * @typedef {{ id: string, agent: string, words: string, in_force: boolean, remove_command?: { label?: string, command?: string } | null }} DelegationRow
 * @typedef {{ delegations?: DelegationRow[] }} DelegationsAnswer
 * @typedef {{ agent?: string, kind?: string, chain?: number, request?: number, level?: string, provenance?: string, resolution?: string, day?: string }} Query
 */

/** @template T @param {T[] | null | undefined} list @returns {T[]} */
const listOf = (list) => (Array.isArray(list) ? list : []);

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/**
 * The agent filter's values: one per agent the agents read lists, in its order, named as the list names it ("Reception" for the planning agent).
 * @param {AgentsAnswer | null | undefined} agents
 * @returns {FilterOption[]}
 */
export function agentOptions(agents) {
  return listOf(agents && agents.agents).map((agent) => ({ value: agent.name, label: shownName(agent.name), agent: agent.name }));
}

/** The calendar day of an ISO stamp in the browser's time zone, YYYY-MM-DD, or "". @param {string} stamp */
export function dayOf(stamp) {
  const when = new Date(stamp);
  if (!Number.isFinite(when.getTime())) return "";
  return `${when.getFullYear()}-${String(when.getMonth() + 1).padStart(2, "0")}-${String(when.getDate()).padStart(2, "0")}`;
}

/**
 * A day's heading: "Today", "Yesterday", else "Sat 28 Nov", counted from `now` in the browser's time zone.
 * @param {string} day YYYY-MM-DD @param {Date} now
 */
export function dayLabel(day, now) {
  const [y, m, d] = day.split("-").map(Number);
  const date = new Date(y, m - 1, d);
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const back = Math.round((today.getTime() - date.getTime()) / 86400000);
  if (back === 0) return "Today";
  if (back === 1) return "Yesterday";
  return `${WEEKDAYS[date.getDay()]} ${date.getDate()} ${MONTHS[date.getMonth()]}`;
}

/**
 * The query the record is read with: the route's filters, each in the read's own form (`chain` and `request` as numbers, the rest as they are). A filter
 * the read does not take is left out.
 * @param {Filters | null} filters
 * @returns {Query}
 */
export function queryOf(filters) {
  /** @type {Query} */
  const query = {};
  if (!filters) return query;
  for (const key of /** @type {("agent" | "kind" | "level" | "provenance" | "resolution" | "day")[]} */ (["agent", "kind", "level", "provenance", "resolution", "day"])) {
    const value = filters[key];
    if (value) query[key] = value;
  }
  const chosen = filters.chain || "";
  const at = chosen.indexOf(":");
  const id = Number(chosen.slice(at + 1));
  if (at > 0 && Number.isInteger(id) && id > 0) {
    if (chosen.slice(0, at) === "chain") query.chain = id;
    else if (chosen.slice(0, at) === "request") query.request = id;
  }
  return query;
}

/**
 * The delegations in force, each with its agent, its words and the ready Remove command the read gives (a delegation the read gives no command for
 * is not listed: the screen never writes a command of its own).
 * @param {DelegationsAnswer | null | undefined} answer
 * @param {Map<string, string> | null} states
 * @returns {Delegation[]}
 */
export function delegationsOf(answer, states) {
  return listOf(answer && answer.delegations).filter((d) => d.in_force && d.remove_command && d.remove_command.command)
    .map((d) => ({ agent: agentOf(d.agent, states), words: String(d.words), command: String(/** @type {{ command: string }} */ (d.remove_command).command) }));
}

/**
 * A chosen filter's value stays in its menu when the read gives no row of it (a copied link, a record that changed), so the bar still shows it.
 * @param {FilterOption[]} list @param {string | undefined} value @param {(value: string) => FilterOption} option
 */
function keepChosen(list, value, option) {
  if (value && !list.some((o) => o.value === value)) list.push(option(value));
  return list;
}

/**
 * The audit screen of `project` with the route's filters. `read` is the read cache's state of the record (absent while nothing is registered), `older`
 * those of the older pages "Show older" asked for, in order; `delegations` the delegations' state, `states` the agents' state words (null while not
 * read), `pending` the project's pending decisions. `before` is the cursor of the next older page, or null when the record holds no older message.
 * @param {{ project: string, filters: Filters | null, service: ServiceState, agents?: AgentsAnswer | null, read?: ReadState | null, older?: ReadState[],
 *   delegations?: ReadState | null, states?: Map<string, string> | null, pending?: PendingRow[], now?: Date }} input
 * @returns {AuditScreenModel & { notice: import("./panel-state.js").PanelState | null, before: number | null }}
 */
export function auditView({ project, filters, service, agents = null, read = null, older = [], delegations = null, states = null, pending = [], now = new Date() }) {
  /** @type {Record<string, FilterOption[]>} */
  const options = agents ? { agent: agentOptions(agents) } : {};
  const chosen = { ...(filters || {}) };
  const base = { project, chosen, options, days: [], delegations: [], older: false, notice: null, before: null };
  const said = service.state === "loading" ? { kind: "loading" } : panelStateOf(service, [read || {}]);
  if (said && said.kind === "loading") return { ...base, state: "loading" };
  if (said) return { ...base, state: "error", notice: /** @type {import("./panel-state.js").PanelState} */ (said) };
  const answer = /** @type {MessagesAnswer} */ (/** @type {ReadState} */ (read).value);
  // the first page, then each older page that answered, in order: the cursor is the last answered page's
  /** @type {MessagesAnswer[]} */
  const pages = [answer];
  for (const page of older) {
    if (!page.loaded || !page.value || page.error) break;
    pages.push(/** @type {MessagesAnswer} */ (page.value));
  }
  const seen = new Set();
  const rows = pages.flatMap((p) => listOf(p.messages)).filter((r) => (seen.has(r.id) ? false : (seen.add(r.id), true))).sort((a, b) => b.id - a.id);
  const last = pages[pages.length - 1];
  const dels = /** @type {DelegationsAnswer | null} */ (delegations && delegations.loaded && !delegations.error ? delegations.value : null);
  const words = listOf(dels && dels.delegations).map((d) => ({ id: d.id, words: d.words }));
  /** @type {Day[]} */
  const days = [];
  for (const row of rows) {
    const label = dayLabel(dayOf(row.created_at), now);
    let day = days[days.length - 1];
    if (!day || day.label !== label) { day = { label, messages: [] }; days.push(day); }
    day.messages.push(messageOf(row, { project, states, pending, delegations: words, belongs: true }));
  }
  const chains = [...new Set(rows.map((r) => r.chain))].sort((a, b) => a - b);
  options.chain = keepChosen(chains.map((c) => ({ value: `chain:${c}`, label: `Chain ${c}`, group: /** @type {"chain"} */ ("chain") })), chosen.chain,
    (v) => (v.startsWith("request:") ? { value: v, label: `Request ${v.slice(8)}`, group: "request" } : { value: v, label: `Chain ${v.slice(6)}`, group: "chain" }));
  options.level = keepChosen([...new Set(rows.map((r) => r.level).filter(Boolean))].sort().map((l) => ({ value: String(l), label: String(l) })), chosen.level,
    (v) => ({ value: v, label: v }));
  options.day = keepChosen([...new Set(rows.map((r) => dayOf(r.created_at)).filter(Boolean))].map((d) => ({ value: d, label: dayLabel(d, now) })), chosen.day,
    (v) => ({ value: v, label: dayLabel(v, now) }));
  const before = typeof last.next_before === "number" ? last.next_before : null;
  return { ...base, state: rows.length ? "ready" : "empty", days, delegations: delegationsOf(dels, states), older: before !== null, before };
}
