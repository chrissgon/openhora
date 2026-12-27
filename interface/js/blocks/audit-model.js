// @ts-check
// The audit block's pure part (UB-17): the closed lists and the words of the chain view (SCREEN-9) and of the audit screen (SCREEN-10), the figures of a
// chain's head, the labels of a filter, and the hash routes the two views link to. No document, no client: it runs under a test as it is.

import { dollars } from "../format.js";

/**
 * @typedef {"working" | "waiting" | "idle" | "gone"} AgentState
 * @typedef {{ id: string, name: string, state: AgentState }} Agent
 * @typedef {"question" | "request" | "delivery" | "notice"} Kind
 * @typedef {"person" | "agent" | "external"} Provenance
 * @typedef {{ by: "agent", agent: Agent } | { by: "delegation", agent: Agent, delegation: string }} Resolution
 * @typedef {{ title: string, href: string }} WaitingCard
 * @typedef {{ id?: string, from: Agent, to: Agent, kind: Kind, time: string, text: string, provenance: Provenance, level?: string, resolution?: Resolution, paths?: string[], waiting?: WaitingCard, belongs?: string }} Message
 * @typedef {{ starter: string, hops: number, hopLimit: number, spend: number, budget: number, stop?: "hops" | "budget" | null }} Chain
 * @typedef {{ value: string, label: string, group?: "request" | "chain", agent?: string }} FilterOption
 * @typedef {{ key: FilterKey, name: string }} FilterDef
 * @typedef {"agent" | "kind" | "chain" | "level" | "provenance" | "resolution" | "day"} FilterKey
 */

/** The kinds of a message between agents, in the order a menu lists them, each with the library tone of its soft badge. */
export const KINDS = Object.freeze(/** @type {Kind[]} */ (["question", "request", "delivery", "notice"]));
export const KIND_TONES = Object.freeze({ question: "pui-theme", request: "pui-inverse", delivery: "pui-success", notice: "pui-muted" });

/** The closed list of a chain's starters (conversations REQ-35). */
export const STARTERS = Object.freeze(["terminal", "page", "mcp", "messaging", "routine", "other"]);

/** The provenance of a message: the words of the chain view's meta line (draft copy of the conversations spec). */
export const PROVENANCE_WORDS = Object.freeze({ person: "from the person", agent: "from an agent", external: "from external content" });

/** The stop line's words (EDGE-16). */
export const STOP_WORDS = Object.freeze({ hops: "chain stopped: hop limit reached", budget: "chain stopped: budget reached" });

/** The seven filters of the audit screen, in the order the bar shows them (conversations REQ-26). */
export const FILTERS = Object.freeze(/** @type {FilterDef[]} */ ([
  { key: "agent", name: "Agent" },
  { key: "kind", name: "Kind" },
  { key: "chain", name: "Chain or request" },
  { key: "level", name: "Level" },
  { key: "provenance", name: "Provenance" },
  { key: "resolution", name: "Resolution" },
  { key: "day", name: "Day" },
]));

/** The closed lists a filter takes from this module, not from the data: the kinds, the provenances and the resolutions. */
export const FIXED_OPTIONS = Object.freeze({
  kind: KINDS.map((kind) => ({ value: kind, label: kind })),
  provenance: [{ value: "person", label: "the person" }, { value: "agent", label: "an agent" }, { value: "external", label: "external content" }],
  resolution: [{ value: "answered-by-agent", label: "answered by agent" }, { value: "under-delegation", label: "under delegation" }],
});

/** The group labels of the "Chain or request" menu. */
export const CHAIN_GROUPS = Object.freeze({ request: "Requests", chain: "Chains" });

/** "Any agent", "Any chain or request": the first option of a filter's menu, which clears it. @param {FilterDef} def */
export function anyWord(def) {
  return `Any ${def.name.toLowerCase()}`;
}

/** The word of an agent's state beside its avatar ("Ada, working"). @param {AgentState} state */
export function stateWord(state) {
  return { working: "working", waiting: "waiting for you", idle: "idle", gone: "no longer configured" }[state] || "idle";
}

/** The class of an avatar's state mark: working and waiting carry their colour; idle and an agent no longer configured keep the muted square. @param {AgentState} state */
export function markClass(state) {
  return state === "working" ? "is-working" : state === "waiting" ? "is-waiting" : "";
}

/** The avatar's accessible name. @param {Agent} agent */
export function avatarName(agent) {
  return `${agent.name}, ${stateWord(agent.state)}`;
}

/**
 * The chain head's three low cards: the starter with "started", the hops against the limit, the spend against the budget.
 * @param {Chain} chain
 * @returns {{ icon: string, figure: string, word: string }[]}
 */
export function chainFigures(chain) {
  return [
    { icon: "play", figure: chain.starter, word: "started" },
    { icon: "route", figure: `${chain.hops} of ${chain.hopLimit}`, word: "hops" },
    { icon: "circle-dollar-sign", figure: `${dollars(chain.spend)} of ${dollars(chain.budget)}`, word: "budget" },
  ];
}

/**
 * The resolution line's words around the agent's avatar and name: "answered by agent <name>" for a colleague's answer, "decided by <name> under
 * delegation "<words>"" for a decision under a delegation (conversations REQ-19, REQ-20).
 * @param {Resolution} resolution
 * @returns {{ before: string, after: string }}
 */
export function resolutionWords(resolution) {
  if (resolution.by === "delegation") return { before: "decided by", after: `under delegation "${resolution.delegation}"` };
  return { before: "answered by agent", after: "" };
}

/** The accessible name of a day's list: "Messages of today", "Messages of yesterday", "Messages of Sat 28 Nov". @param {string} label */
export function dayListName(label) {
  return `Messages of ${label === "Today" || label === "Yesterday" ? label.toLowerCase() : label}`;
}

/** The chain view's route (world-layout's route table). @param {string} project @param {string} chain */
export function chainHref(project, chain) {
  return `#/p/${encodeURIComponent(project)}/chain/${encodeURIComponent(chain)}`;
}

/**
 * The audit screen's route with its filters, in the bar's order; the "Chain or request" filter is held as `chain=` or `request=` (its value is written
 * "chain:<id>" or "request:<id>" in a filter's option). An unset filter is left out.
 * @param {string} project
 * @param {Partial<Record<FilterKey, string | null>>} [chosen]
 */
export function auditHref(project, chosen = {}) {
  const parts = [];
  for (const def of FILTERS) {
    const value = chosen[def.key];
    if (!value) continue;
    if (def.key === "chain") {
      const [group, ...rest] = value.split(":");
      if ((group === "chain" || group === "request") && rest.length) parts.push(`${group}=${encodeURIComponent(rest.join(":"))}`);
    } else {
      parts.push(`${def.key}=${encodeURIComponent(value)}`);
    }
  }
  return `#/p/${encodeURIComponent(project)}/audit${parts.length ? `?${parts.join("&")}` : ""}`;
}

/**
 * The filters a route's query holds (the reverse of auditHref): only the seven keys, the last of `chain=` and `request=` winning; anything else is left out.
 * @param {string} query the part after "?", or ""
 * @returns {Partial<Record<FilterKey, string>>}
 */
export function filtersOfQuery(query) {
  /** @type {Partial<Record<FilterKey, string>>} */
  const out = {};
  const keys = new Set(FILTERS.map((d) => d.key));
  for (const pair of (query || "").split("&")) {
    const at = pair.indexOf("=");
    if (at <= 0) continue;
    const key = pair.slice(0, at);
    let value;
    try { value = decodeURIComponent(pair.slice(at + 1)); } catch { continue; }
    if (!value) continue;
    if (key === "chain" || key === "request") out.chain = `${key}:${value}`;
    else if (keys.has(/** @type {FilterKey} */ (key))) out[/** @type {FilterKey} */ (key)] = value;
  }
  return out;
}
