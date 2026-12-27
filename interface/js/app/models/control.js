// @ts-check
// The control room's models (SCREEN-18 Skills, SCREEN-19 Costs, SCREEN-20 Connections; package C-8 of the new interface): pure functions from the
// service's answers to each tab's `set()` model, with no document and no network, so that they run under a test over the fixtures of the operations' answers.
//
// What each tab reads today (the plan's section 4, rows 18 to 20): Skills the `skills` read (the skills in scope with their proof on each model, the two
// checks, the model `auto` would choose for each skill and the project's recommended model); Costs the `costs` read (the runs by day, agent, model and
// adapter, and each agent's caps with the day's use) and the `agents` read (which caps an agent counts against, `caps_in_use`); Connections the
// `connections` read (the requirement classes, the secrets by name, the image, the platform, the service's start verdicts, the warnings).
// Each tab also reads its parts' own reads (`PART_READS`): Imported (`imported-skills`, G-13) and Interpreter (`interpreter-status`, G-14) on Skills; Live
// figures (`live`, G-19) and the per-run table (`runs`, G-18) on Costs; the widening review, the groups and the quick conversation (`config-read`, G-1 and
// G-39), the holders of `agent-chains` (`chain-holding`, G-34) and the phones (`devices`, G-38) on Connections. A part whose read answered draws its data;
// a part whose read has not answered yet draws a loading line, and one whose read failed draws the failure with Try again, never older data. What the
// service does not answer is never made up (the plan's D-4): a part whose route the service does not have (a 404 with no sentence of its own, or no read
// registered) is named in the model's `parts`, and the mount draws in it the one sentence of the plan's Q-1, `UNAVAILABLE`, with no command.
// Nothing is decided here: a band is the service's word, a score the service's number (null is "no run measured it", never 0.00), a price and a cost the
// service's, a figure that is partly or wholly unknown is drawn as "at least" or "Unknown" with its reason, never as a smaller sure number.

import { dollars } from "../../format.js";
import { shownName } from "./chrome.js";
import { NEWER, failureOf, panelStateOf } from "./panel-state.js";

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
 * the section titled `insert.before`, or at the end when that is null. `kind` says why: the read is not in the service yet, there is nothing to show, the
 * read has not answered yet, or it failed (`text` is then what a panel says of it; `retry` false when asking again cannot help).
 * @typedef {{ section: string, kind: "unavailable" | "empty" | "loading" | "error", text: string, retry?: boolean, insert?: { before: string | null } }} Part
 */

/**
 * The state of one read, as `reads.use(...).state()` gives it (`reads.js` ReadState).
 * @typedef {{ value: unknown, error: { status: number, word?: string, message: string } | null, loaded: boolean }} ReadState
 */

/**
 * A read a part draws: its name in the read cache (`READ_FAMILIES` of `reads.js`), the client function, and whether it reads the whole service (no
 * project argument).
 * @typedef {{ read: string, fn: string, service?: boolean }} PartRead
 */

/** Why a tab cannot be drawn, or null. @typedef {import("./panel-state.js").PanelState | null} TabState */

/** The one sentence of a part whose read the service does not answer yet (the plan's Q-1): no command. */
export const UNAVAILABLE = NEWER;

/** The line under the kept tab bar while a tab's first read is out. */
export const LOADING = Object.freeze(/** @type {Record<ControlTab, string>} */ ({
  skills: "Loading the skills...", costs: "Loading the costs...", connections: "Loading the connections...",
}));

/** The reads each tab needs, by the read's name (`reads.use`'s key and the client function of the same name). */
export const TAB_READS = Object.freeze(/** @type {Record<ControlTab, readonly ("skills" | "costs" | "agents" | "connections")[]>} */ ({
  skills: Object.freeze(["skills"]), costs: Object.freeze(["costs", "agents"]), connections: Object.freeze(["connections"]),
}));

/** The reads of each tab's parts, beside `TAB_READS`: their failure covers only their part, never the whole tab. */
export const PART_READS = Object.freeze(/** @type {Record<ControlTab, readonly PartRead[]>} */ ({
  skills: Object.freeze([{ read: "imported-skills", fn: "importedSkills" }, { read: "interpreter-status", fn: "interpreterStatus" }]),
  costs: Object.freeze([{ read: "live", fn: "live" }, { read: "runs", fn: "runs" }]),
  connections: Object.freeze([{ read: "config-read", fn: "configRead" }, { read: "chain-holding", fn: "chainHolding" }, { read: "devices", fn: "devices", service: true }]),
}));

/** The loading line of a part whose read has not answered yet. */
export const PART_LOADING = "Loading...";

/** The sentence the service gives an unknown route (runtime/service.py WORDS["not_found"]). */
const NO_ROUTE = "no such route, project or file";

/**
 * Whether a read's error is a route the service does not have: a 404 "not_found" with no sentence of its own. A 404 with its own sentence (a project
 * it does not hold) is a failure like any other.
 * @param {{ status: number, word?: string, message: string } | null | undefined} error
 */
export function missingRoute(error) {
  if (!error || error.status !== 404) return false;
  const message = error.message || "";
  return !message || message === error.word || message === NO_ROUTE;
}

/**
 * The part a read covers when it cannot draw its data, or null when it can: no read registered and a route the service does not have draw
 * `UNAVAILABLE`, a failure its sentence (with Try again), a read not answered yet the loading line.
 * @param {ReadState | null | undefined} state @param {string} section @param {{ before: string | null }} [insert]
 * @returns {Part | null}
 */
export function partOf(state, section, insert) {
  const where = insert ? { insert } : {};
  if (!state || missingRoute(state.error)) return { section, kind: "unavailable", text: UNAVAILABLE, ...where };
  if (state.error) {
    // a part is drawn for an accepted project only; what asking again cannot change offers no Try again
    const said = failureOf(state.error, "", true);
    return { section, kind: "error", text: said.text, ...(said.retry ? {} : { retry: false }), ...where };
  }
  if (!state.loaded) return { section, kind: "loading", text: PART_LOADING, ...where };
  return null;
}

/** The answer of a read that can draw it, else null. @param {ReadState | null | undefined} state */
const answerOf = (state) => (state && state.loaded && !state.error && isObject(state.value) ? /** @type {Record<string, any>} */ (state.value) : null);

/** A ready command's line, or null when the runtime gives none (`shared/command.json`: then its `reason`). @param {unknown} c */
const lineOf = (c) => (isObject(c) && typeof c.command === "string" && c.command ? c.command : null);

/** "13 Dec 2026, 04:13" on the page's clock, from an ISO time; any other text as it came. @param {unknown} iso */
export function whenWords(iso) {
  const text = word(iso);
  const t = Date.parse(text);
  if (!text || Number.isNaN(t)) return text || "-";
  const d = new Date(t);
  const two = (/** @type {number} */ n) => String(n).padStart(2, "0");
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}, ${two(d.getHours())}:${two(d.getMinutes())}`;
}

/** The bands, best first: a skill's band is the best of its models' (a word that is none of the three counts last). */
export const BANDS = Object.freeze(/** @type {Band[]} */ (["reliable", "watch", "needs a test"]));

/** The marks of a model row: the model `auto` would choose for the skill, and the project's recommended model. */
export const MARKS = Object.freeze({ auto: "auto", recommended: "recommended" });

const MONTHS = Object.freeze(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]);

/** @param {unknown} v @returns {v is Record<string, unknown>} */
const isObject = (v) => typeof v === "object" && v !== null && !Array.isArray(v);
/** @template T @param {T[] | null | undefined} list @returns {T[]} */
const listOf = (list) => (Array.isArray(list) ? list.filter((x) => x !== null && x !== undefined) : []);
/** The same test, for the answers of the parts' reads, whose fields are read loosely. @param {unknown} v @returns {v is Record<string, any>} */
const isRec = (v) => isObject(v);
/** A list of a part read's answer, or none. @param {unknown} v @returns {any[]} */
const items = (v) => (Array.isArray(v) ? v.filter((x) => x !== null && x !== undefined) : []);
/** @param {unknown} v @returns {v is number} */
const finite = (v) => typeof v === "number" && Number.isFinite(v);
/** @param {unknown} v */
const word = (v) => (typeof v === "string" && v ? v : "");

/**
 * A tab's state (`panel-state.js`) from the state of the service and of its reads (`reads.use(...).state()`): an error wins over an older answer, which a
 * tab never draws (UB-10b).
 * @param {Parameters<typeof panelStateOf>[0]} service @param {(ReadState | null)[]} states
 * @returns {TabState}
 */
export function tabState(service, states) {
  return panelStateOf(service, states.map((s) => (s && s.error ? { error: s.error } : s || {})));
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

/** The parts of the Skills tab, with no read registered for them (a test's model alone). */
export const SKILLS_PARTS = Object.freeze(/** @type {Part[]} */ ([
  { section: "Imported", kind: "unavailable", text: UNAVAILABLE },     // G-13, imported-skills
  { section: "Interpreter", kind: "unavailable", text: UNAVAILABLE },  // G-14, interpreter-status
]));

/** The interpreter the Skills screen needs to draw its section while the mount covers it (no answer of the interpreter read). */
const NO_INTERPRETER = Object.freeze({
  status: { word: "-", tone: /** @type {const} */ ("muted"), language: "" }, daily: { model: "-", provider: "", retention: "-" },
  fallback: { model: "-", provider: "", retention: "-" }, bands: [], leaves: [], profiles: [], turnOn: "", command: "",
});

/** The tone of an import verdict (`skill_import`'s words); no verdict yet is muted. */
const VERDICT_TONES = Object.freeze(/** @type {Record<string, "success" | "warn" | "error">} */ ({ install: "success", "install after changes": "warn", "do not install": "error" }));

/**
 * The imported skills from the `imported-skills` read (G-13): each with its origin, commit, step, the audit's verdict, the keys assumed, its area and
 * owner, its band on the person's machine with its marks, what holds it (each model's refusals) and its next step's command.
 * @param {Record<string, any>} answer @param {Record<string, AgentState>} states
 * @returns {import("../../screens/control_skills.js").ImportedSkill[]}
 */
export function importedOf(answer, states) {
  return items(answer.skills).filter((s) => isRec(s) && word(s.name)).map((s) => {
    const verdict = word(s.verdict);
    const bands = items(s.bands).filter(isRec);
    const first = bands[0] || {};
    const next = isObject(s.next) ? s.next : {};
    const step = isObject(next.step) ? next.step : {};
    const ready = lineOf(step) || word(step.reason) || "-";
    const owner = agentRef(s.agent, states);
    return {
      name: word(s.name), origin: word(s.origin) || "-", commit: word(s.commit) || "-", step: word(s.step) || "-",
      audit: { word: verdict || "not audited", tone: VERDICT_TONES[verdict] || "muted" },
      keys: items(s.assumed_keys).map(String).join(", ") || "none assumed", area: word(s.area) || "-", owner: { name: owner.name, state: owner.state },
      band: { model: word(first.model) || "-", band: /** @type {Band} */ (word(first.band) || "needs a test"), marks: items(first.marks).map(String) },
      held: items(s.refusals).filter(isRec).flatMap((r) => items(r.sentences).filter(isRec).map((x) => `${word(r.model)}: ${word(x.text)}`)),
      command: ready, next: ready,
    };
  });
}

/** The tone of an interpreter band (`evals/interpreter_status.py`'s words). */
const INTERPRETER_TONES = Object.freeze(/** @type {Record<string, "success" | "error" | "muted">} */ ({ reliable: "success", "below the gate": "error", "needs a run": "muted" }));

/**
 * The interpreter from the `interpreter-status` read (G-14): whether it is in force, the daily route and the first fallback with what each provider
 * keeps, the bands per model, route and language, the profiles that hold `interpret` and `interpret-fallback`, the status line and the first step's
 * command. What leaves this machine is the what-leaves read's, which this tab does not read: the list stays empty.
 * @param {Record<string, any>} answer
 * @returns {import("../../screens/control_skills.js").Interpreter}
 */
export function interpreterOf(answer) {
  const daily = isObject(answer.daily) ? answer.daily : {};
  const fallback = items(answer.fallbacks).filter(isRec)[0] || {};
  const profiles = isObject(answer.profiles) ? answer.profiles : {};
  const steps = items(answer.steps).filter(isRec);
  return {
    status: { word: answer.in_force === true ? "in force" : "not in force", tone: answer.in_force === true ? "success" : "muted", language: "" },
    daily: { model: word(daily.model) || "-", provider: word(daily.provider), retention: word(daily.retention) || "-" },
    fallback: { model: word(fallback.model) || "-", provider: word(fallback.provider), retention: word(fallback.retention) || "-" },
    bands: items(answer.bands).filter(isRec).map((b) => ({ model: word(b.model) || "-", route: word(b.route) || "-", language: word(b.language) || "-",
      band: word(b.band) || "needs a run", tone: INTERPRETER_TONES[word(b.band)] || "muted" })),
    leaves: [],
    profiles: /** @type {[string, string][]} */ (["interpret", "interpret-fallback"].map((g) => [g, items(profiles[g]).map(String).join(", ") || "none"])),
    turnOn: word(answer.status_line), command: steps.length ? (lineOf(steps[0]) || word(steps[0].reason) || "") : "",
  };
}

/**
 * The Skills tab: the skills in scope, the areas, the note on what `auto` would choose for the skill opened last (`opened`, null: no note) and the
 * project's recommended model, the proof checks; the imported skills and the interpreter from their reads (`reads`, by read name; a read not given is
 * a route the service does not have); and the parts the mount covers.
 * @param {{ skills: SkillsAnswer | null, opened?: string | null, reads?: Record<string, ReadState | null>, states?: Record<string, AgentState> }} input
 * @returns {{ model: SkillsModel, parts: Part[] }}
 */
export function skillsModel({ skills, opened = null, reads = {}, states = {} }) {
  const answer = isObject(skills) ? skills : {};
  const entries = listOf(answer.skills).filter((s) => isObject(s) && word(s.name));
  const recommended = word(answer.recommended_model) || null;
  const chosen = opened ? entries.find((s) => s.name === opened) : undefined;
  const checks = isObject(answer.checks) ? answer.checks : {};
  const imported = answerOf(reads["imported-skills"]);
  const interpreter = answerOf(reads["interpreter-status"]);
  /** @type {SkillsModel} */
  const model = {
    skills: entries.map((s) => skillRow(s, recommended)), areas: areasOf(entries),
    choice: chosen ? { skill: word(chosen.name), auto: word(chosen.recommended) || "no reliable model", recommended: recommended || "no reliable model" } : null,
    checks: { measurement: word(checks.measurement) || "not known", image: word(checks.image) || "not known" },
    imported: imported ? importedOf(imported, states) : [], importCommand: null, interpreter: interpreter ? interpreterOf(interpreter) : NO_INTERPRETER,
  };
  const parts = /** @type {Part[]} */ ([partOf(reads["imported-skills"], "Imported"), partOf(reads["interpreter-status"], "Interpreter")].filter(Boolean));
  return { model, parts };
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

/** "7 min 0 s", "42 s", from milliseconds; "-" when not known. @param {unknown} ms */
export function durationWords(ms) {
  if (!finite(ms)) return "-";
  const seconds = Math.round(ms / 1000);
  return seconds < 60 ? `${seconds} s` : `${Math.floor(seconds / 60)} min ${seconds % 60} s`;
}

/**
 * A sum of figures: the sum when every value is known, "at least" the sum with `reason` when some are not, "Unknown" when none is. No value: `zero`.
 * @param {(number | null)[]} values @param {(n: number) => string} shown @param {string} reason
 * @returns {Figure}
 */
function sumOf(values, shown, reason) {
  const known = values.filter(finite);
  const sum = known.reduce((a, b) => a + b, 0);
  if (known.length === values.length) return shown(sum);
  if (!known.length) return { unknown: reason };
  return { atLeast: shown(sum), reason };
}

const NO_COUNT = "no count was recorded for this run";
/** The live figures' line when the live read holds no running run. */
export const NO_RUNNING = "No run is running now.";
const NO_COST = "this run recorded no cost";
const NO_PRICE = "no known price or usage for this run";

/** The words of a run's status: a finished run is "done", the others the service's own word. @param {unknown} status */
const runStatus = (status) => (word(status) === "ok" ? "done" : word(status) || "-");

/** The tokens of one kind of a run, as a figure: an at-least mark makes it a lower bound. @param {Record<string, any>} row @param {string} kind */
function tokensFigure(row, kind) {
  const by = isObject(row.tokens_by_kind) ? row.tokens_by_kind : null;
  const n = by ? by[kind] : null;
  if (!finite(n)) return /** @type {Figure} */ ({ unknown: NO_COUNT });
  return items(row.marks).includes("at-least") ? { atLeast: thousands(n), reason: "the key proxy could not count every response" } : thousands(n);
}

/**
 * The per-run table from the `runs` read (G-18), with the chosen filters applied to its page of rows: each run's start, kind, agent, skill, model,
 * adapter, credential, provider, billing, status, attempts, duration, tokens by kind, price and the recorded and recomputed costs; the options of each
 * filter are the values the page holds.
 * @param {Record<string, any>} answer @param {Record<string, AgentState>} states @param {Partial<Record<"agent" | "model" | "billing" | "status", string>>} chosen
 * @param {string} today
 * @returns {CostsModel["runs"]}
 */
export function runsOf(answer, states, chosen, today) {
  const all = items(answer.rows).filter(isRec);
  const pick = (/** @type {Record<string, any>} */ r) => ({
    agent: agentRef(r.agent, states).name, model: word(r.model) || "-", billing: word(r.billing) || "unknown", status: runStatus(r.status),
  });
  const first = { agent: "All agents", model: "All models", billing: "All billing", status: "All statuses" };
  const options = (/** @type {"agent" | "model" | "billing" | "status"} */ key) => [first[key], ...new Set(all.map((r) => pick(r)[key]))];
  const rows = all.filter((r) => {
    const p = pick(r);
    return /** @type {const} */ (["agent", "model", "billing", "status"]).every((k) => !chosen[k] || chosen[k] === first[k] || chosen[k] === p[k]);
  });
  const runs = rows.map((r) => {
    const price = isRec(r.price) ? r.price : null;
    const stale = items(r.marks).includes("stale");
    return {
      id: r.id, start: whenWords(r.started_at), kind: word(r.lane_kind) || word(r.row_kind) || "-", agent: agentRef(r.agent, states),
      skill: word(r.skill) ? { name: word(r.skill), version: word(r.skill_version) } : null, model: word(r.model) || "-", adapter: word(r.adapter) || "-",
      credential: word(r.credential) || "-", provider: word(r.provider) || "-", billing: word(r.billing) || "unknown",
      status: /** @type {"done" | "failed"} */ (runStatus(r.status)), attempts: finite(r.attempts) ? String(r.attempts) : "-", duration: durationWords(r.duration_ms),
      input: tokensFigure(r, "input"), output: tokensFigure(r, "output"), cacheRead: tokensFigure(r, "cache_read"), cacheWrite: tokensFigure(r, "cache_write"),
      price: price ? { text: priceText({ input: price.input, output: price.output }), ...(stale ? { stale: "the price is stale" } : {}) } : null,
      recorded: finite(r.cost_usd) ? dollars(r.cost_usd) : /** @type {Figure} */ ({ unknown: NO_COST }),
      recomputed: finite(r.recomputed_usd) ? dollars(r.recomputed_usd) : /** @type {Figure} */ ({ unknown: NO_PRICE }),
    };
  });
  const tokens = (/** @type {string} */ kind) => sumOf(rows.map((r) => (isObject(r.tokens_by_kind) && finite(r.tokens_by_kind[kind]) ? r.tokens_by_kind[kind] : null)), thousands, NO_COUNT);
  const attempts = rows.map((r) => (finite(r.attempts) ? r.attempts : null));
  const durations = rows.map((r) => (finite(r.duration_ms) ? r.duration_ms : null));
  return {
    total: rows.length,
    filters: { agents: options("agent"), models: options("model"), billing: options("billing"), statuses: options("status") }, chosen: { ...chosen },
    range: { from: word(answer.since) || today, to: today }, today, rows: runs, page: 1, perPage: 50,
    foot: {
      runs: rows.length, attempts: attempts.every(finite) ? String(attempts.reduce((a, b) => /** @type {number} */ (a) + /** @type {number} */ (b), 0)) : "-",
      duration: durations.every(finite) ? durationWords(durations.reduce((a, b) => /** @type {number} */ (a) + /** @type {number} */ (b), 0)) : "-",
      input: tokens("input"), output: tokens("output"), cacheRead: tokens("cache_read"), cacheWrite: tokens("cache_write"),
      recorded: sumOf(rows.map((r) => (finite(r.cost_usd) ? r.cost_usd : null)), dollars, NO_COST),
      recomputed: sumOf(rows.map((r) => (finite(r.recomputed_usd) ? r.recomputed_usd : null)), dollars, NO_PRICE),
    },
  };
}

/**
 * The live figures from the `live` read (G-19): each running agent's rate, with no figure when the read is older than 5 seconds, and the running runs
 * not counted live. `live: null` is no running run.
 * @param {Record<string, any>} answer @param {Record<string, AgentState>} states
 * @returns {CostsModel["live"]}
 */
export function liveOf(answer, states) {
  if (!Array.isArray(answer.agents)) return { rows: [], notLive: 0 };
  const fresh = finite(answer.age_seconds) && answer.age_seconds <= 5;
  return {
    rows: items(answer.agents).filter((a) => isRec(a) && word(a.agent)).map((a) => ({
      agent: agentRef(a.agent, states), usdPerMin: fresh && finite(a.usd_per_minute) ? a.usd_per_minute : null,
      tokPerMin: fresh && finite(a.tokens_per_minute) ? a.tokens_per_minute : null,
    })),
    notLive: finite(answer.not_counted) ? answer.not_counted : 0,
  };
}

/**
 * The Costs tab: the summary, the runs per day and the totals from the `costs` read's rows, and the caps; the live figures and the per-run table from
 * their reads (`reads`: `live`, G-19, and `runs`, G-18; a read not given is a route the service does not have), with the chosen filters of the runs.
 * With no row since the read's first day, the summary and the chart say "No run from <since> to <today>." `today` is the page's day (YYYY-MM-DD),
 * which the runs' "Dates" field needs to be drawn.
 * @param {{ costs: CostsAnswer | null, agents?: AgentsAnswer | null, states?: Record<string, AgentState>, today: string,
 *   reads?: Record<string, ReadState | null>, chosen?: Partial<Record<"agent" | "model" | "billing" | "status", string>> }} input
 * @returns {{ model: CostsModel, parts: Part[] }}
 */
export function costsModel({ costs, agents = null, states = {}, today, reads = {}, chosen = {} }) {
  const answer = isObject(costs) ? costs : {};
  const rows = listOf(answer.rows).filter(isObject);
  const since = word(answer.since) || today;
  const summary = summaryRows(rows, states);
  const recorded = dollarsOf(rows, "recorded_usd", RECORDED.partly, RECORDED.none);
  const recomputed = dollarsOf(rows, "recomputed_usd", RECOMPUTED.partly, RECOMPUTED.none);
  const none = "-";
  const live = answerOf(reads.live);
  const perRun = answerOf(reads.runs);
  /** @type {CostsModel} */
  const model = {
    live: live ? liveOf(live, states) : { rows: [], notLive: 0 },
    runs: perRun ? runsOf(perRun, states, chosen, today) : {
      total: 0, filters: { agents: ["All agents"], models: ["All models"], billing: ["All billing"], statuses: ["All statuses"] },
      range: { from: since, to: today }, today, rows: [], page: 1, perPage: 50,
      foot: { runs: 0, attempts: none, duration: none, input: none, output: none, cacheRead: none, cacheWrite: none, recorded: none, recomputed: none },
    },
    summary, days: daysOf(rows),
    totals: { runs: String(total(rows, "runs")), duration: none, recorded: figureWords(recorded), recomputed: figureWords(recomputed) },
    caps: capMeters(listOf(answer.caps).filter(isObject), listOf(isObject(agents) ? agents.agents : null).filter((a) => isObject(a) && word(a.name))),
  };
  /** @type {Part[]} */
  const parts = /** @type {Part[]} */ ([partOf(reads.live, "Live figures"), partOf(reads.runs, "Runs")].filter(Boolean));
  if (live && !model.live.rows.length && !model.live.notLive) parts.unshift({ section: "Live figures", kind: "empty", text: NO_RUNNING });
  if (!rows.length) {
    const empty = `No run from ${dayWords(since)} to ${dayWords(today)}.`;
    parts.push({ section: "Summary", kind: "empty", text: empty }, { section: "Runs per day", kind: "empty", text: empty });
  }
  return { model, parts };
}

// --- Connections (SCREEN-20) -------------------------------------------------------------------------------------------------------------------------

/** The parts of the Connections tab, with no read registered for them (a test's model alone), in the board's order. */
export const CONNECTIONS_PARTS = Object.freeze(/** @type {Part[]} */ ([
  { section: "Widening review", kind: "unavailable", text: UNAVAILABLE, insert: { before: "Groups" } },        // G-1, config-read
  { section: "Groups", kind: "unavailable", text: UNAVAILABLE },                                              // G-1, config-read
  { section: "Holders of agent-chains", kind: "unavailable", text: UNAVAILABLE },                             // G-34, chain-holding
  { section: "Quick conversation", kind: "unavailable", text: UNAVAILABLE, insert: { before: "Phones" } },    // G-39, the conversation lane
  { section: "Phones", kind: "unavailable", text: UNAVAILABLE },                                              // G-38, devices
]));

/** The page's words for why the quick conversation is not measured (lane-block `cause`). */
const LANE_CAUSES = Object.freeze(/** @type {Record<string, string>} */ ({
  "no-entry": "No measurement of its route is recorded.", "hash-changed": "Its route changed since it was measured.",
  "band-not-passing": "Its route's band does not pass the gate.",
}));

/** A ready command as the guide's blocks draw it: its line, or its reason alone. @param {unknown} c @returns {import("../../blocks/guide-model.js").Command} */
function commandOf(c) {
  if (!isObject(c)) return { command: null, sentence: "" };
  const line = lineOf(c);
  return line ? { label: word(c.label), command: line } : { label: word(c.label), command: null, sentence: word(c.reason) };
}

/**
 * The widening review, the groups and the quick conversation from the `config-read` read (G-1, G-39). A widening waits for review only while the file is
 * not the accepted one (`accept` is its command, null once it is accepted). A group's channels are the page and MCP channels that hold it and the
 * messaging profiles that do, with their senders.
 * @param {Record<string, any>} answer
 * @returns {{ widening: ConnectionsModel["widening"], groups: import("../../screens/control_connections.js").GroupRow[], lane: import("../../blocks/guide-model.js").Lane | null }}
 */
export function configOf(answer) {
  const channels = isObject(answer.channels) ? answer.channels : {};
  const profiles = items(answer.profiles).filter((p) => isRec(p) && word(p.name));
  const senders = items(answer.senders).filter(isRec);
  const widening = items(answer.widening).filter((w) => isRec(w) && word(w.group));
  const accept = lineOf(answer.accept);
  const means = isObject(answer.groups) ? answer.groups : {};
  /** @param {string} group */
  const holders = (group) => {
    const out = [];
    for (const key of ["page", "mcp"]) if (isObject(channels[key]) && items(channels[key].groups).includes(group)) out.push(key);
    for (const p of profiles) {
      if (!items(p.groups).includes(group)) continue;
      const by = senders.filter((x) => (word(x.profile) || word(isObject(channels.messaging) ? channels.messaging.profile : null)) === word(p.name));
      out.push(`messaging, ${word(p.name)}${by.length ? ` (${by.map((x) => `${x.count} on ${word(x.platform)}`).join(", ")})` : ""}`);
    }
    return out.join("; ") || "none";
  };
  const lane = isObject(answer.lane) ? answer.lane : null;
  return {
    widening: widening.length && accept ? {
      items: widening.map((w) => ({ place: isObject(w.sender) ? `${word(w.sender.platform)}${word(w.sender.profile) ? `, ${word(w.sender.profile)}` : ""}` : word(w.channel),
        channel: word(w.channel), group: word(w.group), meaning: word(w.means) })),
      command: accept,
    } : null,
    groups: Object.keys(means).map((group) => ({ group, channels: holders(group), meaning: word(means[group]),
      notice: !accept || !widening.some((w) => w.group === group) ? null : "widening not accepted" })),
    lane: lane ? {
      state: lane.answering === true ? "answering" : (lane.switch === "off" || lane.reason === "lane-off") ? "off" : "not-measured",
      ...(LANE_CAUSES[word(lane.cause)] ? { cause: LANE_CAUSES[word(lane.cause)] } : {}),
      route: word(lane.route) || "-", model: word(lane.model) || "-", leaves: word(lane.leaves) ? [word(lane.leaves)] : [], retention: word(lane.retention) || "-",
      command: commandOf(lane.answering === true ? lane.off_command : lane.on_command),
    } : null,
  };
}

/** The words of a starter of agent-chains (chain-holding `starter`). */
const STARTERS = Object.freeze(/** @type {Record<string, string>} */ ({ page: "this page", terminal: "the terminal", mcp: "MCP", messaging: "messaging", routine: "routines", other: "other" }));

/**
 * The holders of agent-chains from the `chain-holding` read (G-34): each starter, a messaging profile by its name, whether it holds the group and the
 * command that grants it.
 * @param {Record<string, any>} answer
 * @returns {import("../../screens/control_connections.js").HolderRow[]}
 */
export function holdersOf(answer) {
  return items(answer.starters).filter((x) => isRec(x) && word(x.starter)).map((x) => ({
    starter: word(x.name) || STARTERS[word(x.starter)] || word(x.starter), kind: word(x.name) ? "profile" : word(x.starter) === "routine" ? "routine" : "starter",
    holds: x.holds === true, command: x.holds === true ? null : lineOf(x.command),
  }));
}

/**
 * The paired phones from the `devices` read (G-38): each one's label, when it was paired, its last request and when its token ends, its state and the
 * command that revokes it. A revoked phone is no longer paired and is not listed.
 * @param {Record<string, any>} answer
 * @returns {import("../../screens/control_connections.js").PhoneRow[]}
 */
export function phonesOf(answer) {
  return items(answer.devices).filter((d) => isRec(d) && word(d.label) && d.state !== "revoked").map((d) => ({
    label: word(d.label), paired: whenWords(d.paired_at), last: d.last_activity_at ? whenWords(d.last_activity_at) : "never",
    expires: whenWords(d.expires_at), state: d.state === "expired" ? "expired" : "active", command: lineOf(d.revoke_command) || word(isObject(d.revoke_command) ? d.revoke_command.reason : "") || "-",
  }));
}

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

/** What a class that was not found says, in place of a note that names a setting of the service. */
export const NOT_SET_UP = "Nothing is set up for this yet.";

/** A class's note; one that names a setting (WORDS_LIKE_THIS) is for who sets the service up, and the page says the outcome. @param {{ found?: unknown, note?: unknown }} c */
const classNote = (c) => (c.found !== true && /\b[A-Z]+_[A-Z_]+\b/.test(word(c.note)) ? NOT_SET_UP : word(c.note));

/**
 * The Connections tab: the requirement classes, the secrets by name (never a value: the read holds none and none is read here), the system; the widening
 * review, the groups and the quick conversation, the holders of agent-chains and the phones from their reads (`reads`: `config-read`, `chain-holding`,
 * `devices`; a read not given is a route the service does not have); and the parts the mount covers.
 * @param {{ connections: ConnectionsAnswer | null, reads?: Record<string, ReadState | null> }} input
 * @returns {{ model: ConnectionsModel, parts: Part[] }}
 */
export function connectionsModel({ connections, reads = {} }) {
  const answer = isObject(connections) ? connections : {};
  const image = isObject(answer.image) ? answer.image : {};
  const platform = isObject(answer.platform) ? answer.platform : {};
  const present = image.present === true;
  const evidenceNote = image.evidence === true ? "the image the evidence was measured in"
    : image.evidence === false ? "not the image the evidence was measured in" : null;
  const here = word(platform.here) || "not known";
  const made = word(platform.evidence);
  const warnings = listOf(answer.warnings).map(String);
  const config = answerOf(reads["config-read"]);
  const holding = answerOf(reads["chain-holding"]);
  const devices = answerOf(reads.devices);
  /** @type {ConnectionsModel} */
  const model = {
    widening: null, groups: [], holders: [], lane: null, phones: [],
    ...(config ? configOf(config) : {}), ...(holding ? { holders: holdersOf(holding) } : {}), ...(devices ? { phones: phonesOf(devices) } : {}),
    classes: listOf(answer.classes).filter((c) => isObject(c) && word(c.class)).map((c) => ({
      name: word(c.class), provider: word(c.provider) || null, found: c.found === true, note: classNote(c), skills: listOf(c.skills).map(String),
    })),
    secrets: listOf(answer.secrets).filter((s) => isObject(s) && word(s.name)).map((s) => ({ name: word(s.name), found: s.found === true, where: word(s.where) || "-" })),
    system: {
      image: { word: present ? "present" : "missing", tone: present ? "success" : "error", note: [word(image.name), present ? evidenceNote : null].filter(Boolean).join(", ") || null },
      platform: made ? `${here}; the evidence was made on ${made}${platform.same === false ? ", which differs" : ""}` : here,
      verdicts: verdictsOf(answer.service), warnings: warnings.length ? warnings.join(" ") : "none",
    },
  };
  const parts = [
    partOf(reads["config-read"], "Widening review", { before: "Groups" }), partOf(reads["config-read"], "Groups"),
    partOf(reads["chain-holding"], "Holders of agent-chains"), partOf(reads["config-read"], "Quick conversation", { before: "Phones" }),
    partOf(reads.devices, "Phones"),
  ];
  return { model, parts: /** @type {Part[]} */ (parts.filter(Boolean)) };
}
