// @ts-check
// The control room's models (SCREEN-18 Skills, SCREEN-19 Costs, SCREEN-20 Connections; package C-8 of the new interface): pure functions from the
// service's answers to each tab's `set()` model, with no document and no network, so that they run under a test over the fixtures of the operations' answers.
//
// What each tab reads today (the plan's section 4, rows 18 to 20): Skills the `skills` read (the skills in scope with their proof on each model, the two
// checks, the model `auto` would choose for each skill and the project's recommended model); Costs the `costs` read (the runs by day, agent, model and
// adapter, and each agent's caps with the day's use) and the `agents` read (which caps an agent counts against, `caps_in_use`); Connections the
// `connections` read (the requirement classes, the secrets by name, the image, the platform, the service's start verdicts, the warnings).
// What the service does not answer yet is never made up (the plan's D-4): each part whose read is missing is named in the model's `parts`, and the mount
// draws in it the one sentence of the plan's Q-1, `UNAVAILABLE`, with no command. Those parts are: Imported (G-13) and Interpreter (G-14) on Skills;
// Live figures (G-19) and the per-run table (G-18) on Costs; the widening review and the groups (G-1, `config-read`), the holders of `agent-chains`
// (G-34), the quick conversation (G-39) and the phones (G-38) on Connections. The placeholders the screens need for those parts (an empty list, an
// interpreter with no word) are only there so that the screens can be drawn; the mount covers each of them with the sentence.
// Nothing is decided here: a band is the service's word, a score the service's number (null is "no run measured it", never 0.00), a price and a cost the
// service's, a figure that is partly or wholly unknown is drawn as "at least" or "Unknown" with its reason, never as a smaller sure number.

import { dollars } from "../../format.js";
import { shownName } from "./chrome.js";

/**
 * @typedef {import("../../screens/control_skills.js").SkillsModel} SkillsModel
 * @typedef {import("../../screens/control_skills.js").SkillRow} SkillRow
 * @typedef {import("../../screens/control_skills.js").ModelRow} ModelRow
 * @typedef {import("../../screens/control_skills.js").Band} Band
 * @typedef {import("../../screens/control_costs.js").CostsModel} CostsModel
 * @typedef {import("../../screens/control_costs.js").SummaryRow} SummaryRow
 * @typedef {import("../../screens/control_costs.js").Figure} Figure
 * @typedef {import("../../screens/control_costs.js").AgentRef} AgentRef
 * @typedef {import("../../screens/control_connections.js").ConnectionsModel} ConnectionsModel
 * @typedef {import("../../screens/control_connections.js").Status} Status
 * @typedef {import("../../blocks/spend-model.js").Credential} Credential
 * @typedef {import("../../blocks/cells.js").AgentState} AgentState
 * @typedef {import("../routes.js").ControlTab} ControlTab
 */

/**
 * The service's answers, as far as the control room reads them (`api.skills`, `api.costs`, `api.agents`, `api.connections`). Every field is optional: an
 * older or a newer service may leave one out, and a missing field reads as nothing.
 * @typedef {{ input?: number, output?: number, cache_read?: number, cache_write?: number, source?: string, accessed?: string, age_days?: number,
 *   stale?: boolean }} PriceEntry
 * @typedef {{ model?: string, adapter?: string | null, band?: string, cause?: string | null, score?: number | null, mean?: number | null,
 *   runs?: number, source?: string | null, price?: PriceEntry | null, expected_cost?: number | null }} ProofPair
 * @typedef {{ name?: string, version?: string, area?: string, proof?: ProofPair[], recommended?: string | null }} SkillEntry
 * @typedef {{ skills?: SkillEntry[], checks?: { measurement?: string, image?: string }, recommended_model?: string | null }} SkillsAnswer
 * @typedef {{ day?: string, agent?: string | null, model?: string, adapter?: string, runs?: number, tokens?: number | null,
 *   recorded_usd?: number | null, recomputed_usd?: number | null, unknown_runs?: number, lower_bound_runs?: number }} CostRow
 * @typedef {{ agent?: string | null, max_runs_per_day?: number | null, max_usd_per_day?: number | null, runs_today?: number, usd_today?: number,
 *   usd_recorded?: number, usd_reserved?: number }} CapRow
 * @typedef {{ since?: string, rows?: CostRow[], caps?: CapRow[] }} CostsAnswer
 * @typedef {{ name: string, caps_in_use?: { runs?: boolean, spend?: boolean } }} AgentRow
 * @typedef {{ agents?: AgentRow[] }} AgentsAnswer
 * @typedef {{ class?: string, provider?: string | null, found?: boolean, note?: string | null, skills?: string[] }} ClassEntry
 * @typedef {{ name?: string, found?: boolean, where?: string | null }} SecretEntry
 * @typedef {{ secret_store?: string, credential?: string, docker?: string, image?: string, dispatch?: string, problems?: string[], start?: string }} ServiceEntry
 * @typedef {{ classes?: ClassEntry[], secrets?: SecretEntry[], warnings?: string[], image?: { name?: string, present?: boolean, evidence?: boolean | null },
 *   platform?: { here?: string | null, evidence?: string | null, same?: boolean | null }, service?: ServiceEntry | null }} ConnectionsAnswer
 */

/**
 * A part of a tab the mount covers: the section of the screen titled `section`, whose content after its heading is replaced by `text`. `insert` is set
 * for a part the screen draws no section of at all with the data it has (the widening review, the quick conversation): the mount adds the section, before
 * the section titled `insert.before`, or at the end when that is null. `kind` says why: the read is not in the service yet, or there is nothing to show.
 * @typedef {{ section: string, kind: "unavailable" | "empty", text: string, insert?: { before: string | null } }} Part
 */

/**
 * A tab's state from its reads: `loading` before the first answer, `error` when the last read failed (the tab shows the failure and Try again, never
 * older data, UB-10b), `ready` otherwise.
 * @typedef {{ state: "loading" | "ready" | "error", message: string | null }} TabState
 */

/** The one sentence of a part whose read the service does not answer yet (the plan's Q-1): no command. */
export const UNAVAILABLE = "This needs a newer openhora service.";

/** The line under the kept tab bar while a tab's first read is out. */
export const LOADING = Object.freeze(/** @type {Record<ControlTab, string>} */ ({
  skills: "Loading the skills...", costs: "Loading the costs...", connections: "Loading the connections...",
}));

/** The reads each tab needs, by the read's name (`reads.use`'s key and the client function of the same name). */
export const TAB_READS = Object.freeze(/** @type {Record<ControlTab, readonly ("skills" | "costs" | "agents" | "connections")[]>} */ ({
  skills: Object.freeze(["skills"]), costs: Object.freeze(["costs", "agents"]), connections: Object.freeze(["connections"]),
}));

/** The bands, best first: a skill's band is the best of its models' (a word that is none of the three counts last). */
export const BANDS = Object.freeze(/** @type {Band[]} */ (["reliable", "watch", "needs a test"]));

/** The marks of a model row: the model `auto` would choose for the skill, and the project's recommended model. */
export const MARKS = Object.freeze({ auto: "auto", recommended: "recommended" });

const MONTHS = Object.freeze(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]);

/** @param {unknown} v @returns {v is Record<string, unknown>} */
const isObject = (v) => typeof v === "object" && v !== null && !Array.isArray(v);
/** @template T @param {T[] | null | undefined} list @returns {T[]} */
const listOf = (list) => (Array.isArray(list) ? list.filter((x) => x !== null && x !== undefined) : []);
/** @param {unknown} v @returns {v is number} */
const finite = (v) => typeof v === "number" && Number.isFinite(v);
/** @param {unknown} v */
const word = (v) => (typeof v === "string" && v ? v : "");

/**
 * A tab's state from the states of its reads (`reads.use(...).state()`): an error wins over an older answer, then loading until each read answered.
 * @param {({ value: unknown, error: { status: number, message: string } | null, loaded: boolean } | null)[]} states
 * @returns {TabState}
 */
export function tabState(states) {
  const failed = states.find((s) => s && s.error);
  if (failed && failed.error) return { state: "error", message: word(failed.error.message) || null };
  if (states.some((s) => !s || !s.loaded)) return { state: "loading", message: null };
  return { state: "ready", message: null };
}

// --- Skills (SCREEN-18) ------------------------------------------------------------------------------------------------------------------------------

/** The rank of a band word, best first; a word that is none of the three ranks last. @param {string} band */
const rankOf = (band) => { const at = BANDS.indexOf(/** @type {Band} */ (band)); return at < 0 ? BANDS.length : at; };

/** A score or a mean to two decimals; null when no run measured it. @param {unknown} v */
export function scoreText(v) {
  return finite(v) ? v.toFixed(2) : null;
}

/** One dollar amount of a price: two decimals, or up to four below ten cents. @param {number} v */
function money(v) {
  return `$${v < 0.1 ? v.toFixed(4).replace(/0+$/, "").replace(/\.$/, "") : v.toFixed(2)}`;
}

/**
 * The price of a pair as one line: "$3.00 in, $15.00 out per million tokens · read 2026-10-01", with ", stale" when the service says it is.
 * "no price known" when the price table has none.
 * @param {PriceEntry | null | undefined} price
 */
export function priceText(price) {
  if (!isObject(price)) return "no price known";
  const parts = /** @type {[string, unknown][]} */ ([["in", price.input], ["out", price.output]]).filter(([, v]) => finite(v))
    .map(([w, v]) => `${money(/** @type {number} */ (v))} ${w}`);
  if (!parts.length) return "no price known";
  const read = word(price.accessed) ? ` · read ${price.accessed}${price.stale ? ", stale" : ""}` : "";
  return `${parts.join(", ")} per million tokens${read}`;
}

/**
 * The expected cost of one run on a pair: "$0.0124", or why there is none (null: no price is known; the screen says so; a price with no usage measured
 * yet says that).
 * @param {ProofPair} pair
 * @returns {string | null}
 */
export function costText(pair) {
  if (finite(pair.expected_cost)) return `$${pair.expected_cost < 0.01 ? pair.expected_cost.toPrecision(2) : pair.expected_cost.toFixed(2)}`;
  return isObject(pair.price) ? "no usage measured yet" : null;
}

/**
 * One model row of a skill.
 * @param {ProofPair} pair @param {string | null} auto the model `auto` would choose for the skill @param {string | null} recommended the project's
 * @returns {ModelRow}
 */
function modelRow(pair, auto, recommended) {
  const model = word(pair.model);
  const marks = [];
  if (recommended && model === recommended) marks.push(MARKS.recommended);
  if (auto && model === auto) marks.push(MARKS.auto);
  const runs = finite(pair.runs) ? pair.runs : 0;
  return {
    model, marks, band: /** @type {Band} */ (word(pair.band) || "needs a test"), cause: word(pair.cause) || "-", score: scoreText(pair.score),
    mean: scoreText(pair.mean), runs: String(runs), evidence: word(pair.source) || "none", price: priceText(pair.price), cost: costText(pair),
  };
}

/**
 * One skill row: its version, its area, the best band of its models (a skill the service sent no proof for is `needs a test`), and its model rows.
 * @param {SkillEntry} skill @param {string | null} recommended
 * @returns {SkillRow}
 */
export function skillRow(skill, recommended) {
  const pairs = listOf(skill.proof).filter((p) => isObject(p) && word(p.model));
  const auto = word(skill.recommended) || null;
  const best = pairs.reduce((found, p) => (rankOf(word(p.band)) < rankOf(found) ? word(p.band) : found), "");
  return {
    name: word(skill.name), version: word(skill.version) || "-", area: word(skill.area) || "-",
    band: /** @type {Band} */ (best || "needs a test"), models: pairs.map((p) => modelRow(p, auto, recommended)),
  };
}

/** The distinct areas of the skills, sorted: the Area filter's options. @param {SkillEntry[]} skills */
export function areasOf(skills) {
  return [...new Set(skills.map((s) => word(s.area)).filter(Boolean))].sort();
}

/** The parts of the Skills tab the service does not answer yet. */
export const SKILLS_PARTS = Object.freeze(/** @type {Part[]} */ ([
  { section: "Imported", kind: "unavailable", text: UNAVAILABLE },     // G-13, imported-skills
  { section: "Interpreter", kind: "unavailable", text: UNAVAILABLE },  // G-14, interpreter-status
]));

/** The interpreter the Skills screen needs to draw its section, which the mount covers with the sentence (G-14). */
const NO_INTERPRETER = Object.freeze({
  status: { word: "-", tone: /** @type {const} */ ("muted"), language: "" }, daily: { model: "-", provider: "", retention: "-" },
  fallback: { model: "-", provider: "", retention: "-" }, bands: [], leaves: [], profiles: [], turnOn: "", command: "",
});

/**
 * The Skills tab: the skills in scope, the areas, the note on what `auto` would choose for the skill opened last (`opened`, null: no note) and the
 * project's recommended model, the proof checks; and the parts the service does not answer yet.
 * @param {{ skills: SkillsAnswer | null, opened?: string | null }} input
 * @returns {{ model: SkillsModel, parts: Part[] }}
 */
export function skillsModel({ skills, opened = null }) {
  const answer = isObject(skills) ? skills : {};
  const entries = listOf(answer.skills).filter((s) => isObject(s) && word(s.name));
  const recommended = word(answer.recommended_model) || null;
  const chosen = opened ? entries.find((s) => s.name === opened) : undefined;
  const checks = isObject(answer.checks) ? answer.checks : {};
  /** @type {SkillsModel} */
  const model = {
    skills: entries.map((s) => skillRow(s, recommended)), areas: areasOf(entries),
    choice: chosen ? { skill: word(chosen.name), auto: word(chosen.recommended) || "no reliable model", recommended: recommended || "no reliable model" } : null,
    checks: { measurement: word(checks.measurement) || "not known", image: word(checks.image) || "not known" },
    imported: [], importCommand: null, interpreter: NO_INTERPRETER,
  };
  return { model, parts: [...SKILLS_PARTS] };
}

// --- Costs (SCREEN-19) -------------------------------------------------------------------------------------------------------------------------------

/** "1 Oct 2026" (or "1 Oct" without the year) from a day as YYYY-MM-DD; any other text as it came. @param {string} day @param {boolean} [year] */
export function dayWords(day, year = true) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(day);
  if (!m || Number(m[2]) < 1 || Number(m[2]) > 12) return day;
  return `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]}${year ? ` ${m[1]}` : ""}`;
}

/** "412,300". @param {number} n */
const thousands = (n) => n.toLocaleString("en-US");

/**
 * The dollars of a group of rows, from one field: the sum when every row has it; "at least" the sum, with `partly`, when some rows do not; "Unknown",
 * with `none`, when none does. No row: $0.00.
 * @param {CostRow[]} rows @param {"recorded_usd" | "recomputed_usd"} field @param {string} partly @param {string} none
 * @returns {Figure}
 */
function dollarsOf(rows, field, partly, none) {
  const known = rows.map((r) => r[field]).filter(finite);
  const sum = known.reduce((a, b) => a + b, 0);
  if (known.length === rows.length) return dollars(sum);
  if (!known.length) return { unknown: none };
  return { atLeast: dollars(sum), reason: partly };
}

const RECORDED = { partly: "a run of this group recorded no cost", none: "no run of this group recorded its cost" };
const RECOMPUTED = { partly: "a run of this group has no known price or no known usage", none: "no run of this group has a known price and usage" };

/** A figure as the totals line shows it: the text, "≥ <n>" or "Unknown". @param {Figure} fig */
function figureWords(fig) {
  if (typeof fig === "string") return fig;
  if ("atLeast" in fig) return `≥ ${fig.atLeast}`;
  return "Unknown";
}

/** The sum of a count field over rows (a value that is not a finite number counts 0). @param {CostRow[]} rows @param {"runs" | "unknown_runs" | "lower_bound_runs"} field */
const total = (rows, field) => rows.reduce((sum, r) => sum + (finite(r[field]) ? /** @type {number} */ (r[field]) : 0), 0);

/** The tokens of a group: "≥ <n>" when a run of it was counted only in part (`lower_bound_runs`). @param {CostRow[]} rows */
function tokensOf(rows) {
  const sum = rows.reduce((a, r) => a + (finite(r.tokens) ? /** @type {number} */ (r.tokens) : 0), 0);
  return `${total(rows, "lower_bound_runs") > 0 ? "≥ " : ""}${thousands(sum)}`;
}

/**
 * An agent as a cell names it: the name the page shows it by (the planning agent is the Reception, agents REQ-85) and its state now, from the chrome's
 * states (an agent the chrome does not know is idle). A row with no agent (a project without area agents) is "no agent".
 * @param {string | null | undefined} name @param {Record<string, AgentState>} states
 * @returns {AgentRef}
 */
export function agentRef(name, states) {
  if (!word(name)) return { name: "no agent", state: "off" };
  return { name: shownName(/** @type {string} */ (name)), state: states[/** @type {string} */ (name)] || "idle" };
}

/**
 * The groups of the rows by one key, in the order of `order` over the keys.
 * @param {CostRow[]} rows @param {(row: CostRow) => string} key @param {(a: string, b: string) => number} order
 * @returns {[string, CostRow[]][]}
 */
function groupsOf(rows, key, order) {
  /** @type {Map<string, CostRow[]>} */
  const out = new Map();
  for (const row of rows) {
    const k = key(row);
    const list = out.get(k);
    if (list) list.push(row); else out.set(k, [row]);
  }
  return [...out.entries()].sort((a, b) => order(a[0], b[0]));
}

const ascending = (/** @type {string} */ a, /** @type {string} */ b) => (a < b ? -1 : a > b ? 1 : 0);
const descending = (/** @type {string} */ a, /** @type {string} */ b) => ascending(b, a);

/**
 * The summary: one row for each day (newest first), each agent, each model and each adapter, in that order, with its runs, tokens, recorded and recomputed
 * dollars and the runs of unknown usage.
 * @param {CostRow[]} rows @param {Record<string, AgentState>} states
 * @returns {SummaryRow[]}
 */
export function summaryRows(rows, states) {
  /** @param {CostRow[]} group */
  const figures = (group) => ({
    runs: String(total(group, "runs")), tokens: tokensOf(group), recorded: dollarsOf(group, "recorded_usd", RECORDED.partly, RECORDED.none),
    recomputed: dollarsOf(group, "recomputed_usd", RECOMPUTED.partly, RECOMPUTED.none), unknown: String(total(group, "unknown_runs")),
  });
  /** @type {SummaryRow[]} */
  const out = [];
  for (const [day, group] of groupsOf(rows, (r) => word(r.day), descending)) out.push({ by: "day", name: dayWords(day), ...figures(group) });
  for (const [agent, group] of groupsOf(rows, (r) => word(r.agent), ascending)) out.push({ by: "agent", name: agentRef(agent, states), ...figures(group) });
  for (const [model, group] of groupsOf(rows, (r) => word(r.model) || "-", ascending)) out.push({ by: "model", name: model, ...figures(group) });
  for (const [adapter, group] of groupsOf(rows, (r) => word(r.adapter) || "-", ascending)) out.push({ by: "adapter", name: adapter, ...figures(group) });
  return out;
}

/** The runs of each day, oldest first, as the chart draws them. @param {CostRow[]} rows */
export function daysOf(rows) {
  return groupsOf(rows, (r) => word(r.day), ascending).map(([day, group]) => ({ day: dayWords(day, false), runs: total(group, "runs") }));
}

/**
 * Each agent's caps of today as meters: a runs meter and a spend meter for each cap the agent counts against (`caps_in_use` of the `agents` read; both
 * when that read has not answered). The day's use is the `costs` read's own (its caps carry it in the words of `agents`).
 * @param {CapRow[]} caps @param {AgentRow[]} agents
 * @returns {Credential[]}
 */
export function capMeters(caps, agents) {
  const use = new Map(agents.map((a) => [a.name, isObject(a.caps_in_use) ? a.caps_in_use : {}]));
  /** @type {Credential[]} */
  const out = [];
  for (const cap of caps) {
    const name = word(cap.agent) ? shownName(/** @type {string} */ (cap.agent)) : "no agent";
    const inUse = use.get(word(cap.agent)) || {};
    if (inUse.runs !== false) {
      out.push({ name: `${name} runs`, unit: "runs", usdRecorded: 0, usdReserved: 0, runs: finite(cap.runs_today) ? cap.runs_today : 0,
        limit: finite(cap.max_runs_per_day) ? cap.max_runs_per_day : null });
    }
    if (inUse.spend !== false) {
      const recorded = finite(cap.usd_recorded) ? cap.usd_recorded : (finite(cap.usd_today) ? cap.usd_today : 0);
      out.push({ name: `${name} spend`, unit: "usd", usdRecorded: recorded, usdReserved: finite(cap.usd_reserved) ? cap.usd_reserved : 0, runs: 0,
        limit: finite(cap.max_usd_per_day) ? cap.max_usd_per_day : null });
    }
  }
  return out;
}

/**
 * The Costs tab: the summary, the runs per day and the totals from the `costs` read's rows, and the caps; the live figures and the per-run table are
 * parts the service does not answer yet (G-19, G-18). With no row since the read's first day, the summary and the chart say "No run from <since> to
 * <today>." `today` is the page's day (YYYY-MM-DD), which the runs' "Dates" field needs to be drawn.
 * @param {{ costs: CostsAnswer | null, agents?: AgentsAnswer | null, states?: Record<string, AgentState>, today: string }} input
 * @returns {{ model: CostsModel, parts: Part[] }}
 */
export function costsModel({ costs, agents = null, states = {}, today }) {
  const answer = isObject(costs) ? costs : {};
  const rows = listOf(answer.rows).filter(isObject);
  const since = word(answer.since) || today;
  const summary = summaryRows(rows, states);
  const recorded = dollarsOf(rows, "recorded_usd", RECORDED.partly, RECORDED.none);
  const recomputed = dollarsOf(rows, "recomputed_usd", RECOMPUTED.partly, RECOMPUTED.none);
  const none = "-";
  /** @type {CostsModel} */
  const model = {
    live: { rows: [], notLive: 0 },
    runs: {
      total: 0, filters: { agents: ["All agents"], models: ["All models"], billing: ["All billing"], statuses: ["All statuses"] },
      range: { from: since, to: today }, today, rows: [], page: 1, perPage: 50,
      foot: { runs: 0, attempts: none, duration: none, input: none, output: none, cacheRead: none, cacheWrite: none, recorded: none, recomputed: none },
    },
    summary, days: daysOf(rows),
    totals: { runs: String(total(rows, "runs")), duration: none, recorded: figureWords(recorded), recomputed: figureWords(recomputed) },
    caps: capMeters(listOf(answer.caps).filter(isObject), listOf(isObject(agents) ? agents.agents : null).filter((a) => isObject(a) && word(a.name))),
  };
  /** @type {Part[]} */
  const parts = [
    { section: "Live figures", kind: "unavailable", text: UNAVAILABLE },   // G-19, the live registry
    { section: "Runs", kind: "unavailable", text: UNAVAILABLE },           // G-18, the per-run rows
  ];
  if (!rows.length) {
    const empty = `No run from ${dayWords(since)} to ${dayWords(today)}.`;
    parts.push({ section: "Summary", kind: "empty", text: empty }, { section: "Runs per day", kind: "empty", text: empty });
  }
  return { model, parts };
}

// --- Connections (SCREEN-20) -------------------------------------------------------------------------------------------------------------------------

/** The parts of the Connections tab the service does not answer yet, in the board's order. */
export const CONNECTIONS_PARTS = Object.freeze(/** @type {Part[]} */ ([
  { section: "Widening review", kind: "unavailable", text: UNAVAILABLE, insert: { before: "Groups" } },        // G-1, config-read
  { section: "Groups", kind: "unavailable", text: UNAVAILABLE },                                              // G-1, config-read
  { section: "Holders of agent-chains", kind: "unavailable", text: UNAVAILABLE },                             // G-34, chain-holding
  { section: "Quick conversation", kind: "unavailable", text: UNAVAILABLE, insert: { before: "Phones" } },    // G-39, the conversation lane
  { section: "Phones", kind: "unavailable", text: UNAVAILABLE },                                              // G-38, devices
]));

/**
 * The service's start verdicts (`connections.service`) as one status: "ok" when every verdict is; else how many are not, with each one's sentence. A
 * service that made no check at its start (any process but the local service) is "not known".
 * @param {ServiceEntry | null | undefined} service
 * @returns {Status}
 */
export function verdictsOf(service) {
  if (!isObject(service)) return { word: "not known", tone: "muted", note: "the service made no check at its start" };
  /** @type {string[]} */
  const bad = [];
  for (const key of /** @type {const} */ (["secret_store", "credential", "docker", "image"])) {
    const v = service[key];
    if (typeof v === "string" && v !== "ok") bad.push(v);
  }
  if (service.dispatch === "off") bad.push("Dispatch is off: the service starts no task by itself.");
  for (const problem of listOf(service.problems)) bad.push(String(problem));
  if (!bad.length) return { word: "ok", tone: "success", note: null };
  return { word: `${bad.length} not ok`, tone: "error", note: bad.join(" ") };
}

/**
 * The Connections tab: the requirement classes, the secrets by name (never a value: the read holds none and none is read here), the system; and the parts
 * the service does not answer yet. A failed read is the tab's error state, with the service's sentence.
 * @param {{ connections: ConnectionsAnswer | null, state?: TabState }} input
 * @returns {{ model: ConnectionsModel, parts: Part[] }}
 */
export function connectionsModel({ connections, state = { state: "ready", message: null } }) {
  if (state.state === "error") return { model: { state: "error", message: state.message }, parts: [] };
  const answer = isObject(connections) ? connections : {};
  const image = isObject(answer.image) ? answer.image : {};
  const platform = isObject(answer.platform) ? answer.platform : {};
  const present = image.present === true;
  const evidenceNote = image.evidence === true ? "the image the evidence was measured in"
    : image.evidence === false ? "not the image the evidence was measured in" : null;
  const here = word(platform.here) || "not known";
  const made = word(platform.evidence);
  const warnings = listOf(answer.warnings).map(String);
  /** @type {ConnectionsModel} */
  const model = {
    state: "ready", widening: null, groups: [], holders: [], lane: null, phones: [],
    classes: listOf(answer.classes).filter((c) => isObject(c) && word(c.class)).map((c) => ({
      name: word(c.class), provider: word(c.provider) || null, found: c.found === true, note: word(c.note), skills: listOf(c.skills).map(String),
    })),
    secrets: listOf(answer.secrets).filter((s) => isObject(s) && word(s.name)).map((s) => ({ name: word(s.name), found: s.found === true, where: word(s.where) || "-" })),
    system: {
      image: { word: present ? "present" : "missing", tone: present ? "success" : "error", note: [word(image.name), present ? evidenceNote : null].filter(Boolean).join(", ") || null },
      platform: made ? `${here}; the evidence was made on ${made}${platform.same === false ? ", which differs" : ""}` : here,
      verdicts: verdictsOf(answer.service), warnings: warnings.length ? warnings.join(" ") : "none",
    },
  };
  return { model, parts: [...CONNECTIONS_PARTS] };
}
