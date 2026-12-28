// @ts-check
// The agent drawer's model (SCREEN-4, `#/p/<id>/agent/<name>`): what the drawer block is given, built from the service's answers. Pure: no document, no
// client, no storage; every input is an answer as the service gave it (or null while it is not read) and the mount's own memory (the open tab, the model
// picked and not sent yet, the last refusal), and the output is the drawer's `DrawerModel` with the two things the mount binds its writes to: the consent
// it drew (the warning, the model, the mode and the configuration's hash of the one `agents` answer that drew the Model section) and the profile it drew
// (the profile's and the proposal's sha256 of the one `profile` answer that drew the Profile section). A write sends those, never a value read at the click
// (the plan's section 7.3, paths 5 and 6).
//
// Grounding (D-4 of the interface plan): a part whose read the service lacks draws its block's error or "not available" form with one sentence (Q-1),
// never invented data. The parts of the routes the service does not have yet read their client functions (the mock rule of api.js): the timeline (G-23,
// `timeline` with the agent), memory (G-37, `memories`), the standing approvals (G-2, `standingList`), autonomous work's estimate (G-35), the delegations
// line (G-36), the holders of agent-chains (G-34, `chainHolding`), how long the agent has been in its state (G-21, `agentStates`) and the chat of every
// agent (G-32: the planning agent's is the project conversation, any other's `agent:<name>`). A read the service answers 404 (an older service) draws the
// one sentence `NOT_AVAILABLE` in its part; a read not given at all reads as such a 404. The state word itself is still derived from `status` and
// `agents` by the chrome's precedence (`agentStates`), so that the drawer and the rail say one word.

import { age, agoPhrase, clock, dollars, metersInUse, share } from "../../format.js";
import { PLANNING, agentStates, areaOf, shownName } from "./chrome.js";
import { SENTENCE_NEXT, heldBlock } from "./board.js";
import { decisionIdsOf } from "./chat-decisions.js";
import { failureOf, rowState } from "./panel-state.js";

/**
 * @typedef {import("../../blocks/agent-drawer.js").DrawerModel} DrawerModel
 * @typedef {import("../../blocks/agent-drawer.js").AgentHead} AgentHead
 * @typedef {import("../../blocks/agent-now.js").Decision} Decision
 * @typedef {import("../../blocks/agent-now.js").Task} Task
 * @typedef {import("../../blocks/agent-now.js").Running} Running
 * @typedef {import("../../blocks/agent-now.js").NowData} NowData
 * @typedef {import("../../blocks/agent-chat.js").Message} Message
 * @typedef {import("../../blocks/agent-profile.js").ProfileData} ProfileData
 * @typedef {import("../../blocks/agent-profile.js").StatsData} StatsData
 * @typedef {import("../../blocks/agent-profile.js").Meter} Meter
 * @typedef {import("../../blocks/agent-profile.js").MemoryData} MemoryData
 * @typedef {import("../../blocks/agent-settings.js").ModeData} ModeData
 * @typedef {import("../../blocks/agent-settings.js").ModelData} ModelData
 * @typedef {import("../../blocks/agent-settings.js").ModelRow} ModelRow
 * @typedef {import("../../blocks/agent-settings.js").AutonomyData} AutonomyData
 */

/**
 * The service's answers as far as the drawer reads them (`api.agents`, `api.status`, `api.pending`, `api.profile`, `api.conversation`). Every field is
 * optional: an older or a newer service may leave one out, and a missing field reads as nothing.
 * @typedef {{ model: string, consent?: boolean, command?: string, band?: string | null, expected_cost?: number | null, no_limit?: string }} ModelCommand
 * @typedef {{ name: string, pack?: string | null, enabled?: boolean, mode?: string, acting_mode?: string | null, max_runs_per_day?: number,
 *   max_usd_per_day?: number, runs_today?: number, runs_total_today?: number, usd_today?: number, usd_recorded?: number, usd_reserved?: number, caps_in_use?: { runs?: boolean, spend?: boolean },
 *   max_parallel?: number, slots_held?: number, queued?: number, held?: number, wider?: { mode: string, command: string }[], model?: string | null,
 *   consent?: { model: string, mode: string } | null, config_sha256?: string, consent_in_force?: boolean, consent_warning?: string,
 *   model_commands?: ModelCommand[], recommended_model?: string | null }} AgentRow
 * @typedef {{ agents?: AgentRow[], consent_warning?: string, config_sha256?: string }} AgentsAnswer
 * @typedef {{ id: number, title?: string, agent?: string | null, state?: string, waiting_for?: unknown[] }} TaskRow
 * @typedef {{ id: number, title?: string, state?: string, routing?: unknown, tasks?: TaskRow[] }} RequestRow
 * @typedef {{ task_id?: number, agent?: string | null, reason?: string, next?: string | null }} HeldRow
 * @typedef {{ id: number, kind?: string, title?: string, agent?: string | null, created_at?: string }} PendingRow
 * @typedef {{ requests?: RequestRow[], pending?: PendingRow[], held?: HeldRow[] }} StatusAnswer
 * @typedef {{ pending?: PendingRow[] }} PendingAnswer
 * @typedef {{ sha256?: string | null, by?: string, text?: string, problem?: string | null }} ProposalAnswer
 * @typedef {{ present?: boolean, sha256?: string | null, problem?: string | null, text?: string, template?: string | null, display_name?: string | null,
 *   proposal?: ProposalAnswer | null }} ProfileAnswer
 * @typedef {{ id: number, role?: string, author?: string, text?: string, created_at?: string, queued?: boolean }} ConversationMessage
 * @typedef {{ messages?: ConversationMessage[] }} ConversationAnswer
 *
 * The answers of the routes the service does not have yet, as far as the drawer reads them (their designs' shapes).
 * @typedef {{ id?: number, agent?: string, state?: string, at?: string, step_kind?: string | null, step_target?: string | null, room?: string }} TimelineRow
 * @typedef {{ agent?: string, state?: string, room?: string, since?: string }} OpeningRow
 * @typedef {{ day?: string, opening?: OpeningRow[], entries?: TimelineRow[], next_after?: unknown }} TimelineAnswer
 * @typedef {{ kind?: string, ref?: string | null }} MemorySource
 * @typedef {{ id: number, state?: string, text?: string, sha256?: string, source?: MemorySource | null, derived_from?: { conversation?: string } | null,
 *   written_by?: string, written_at?: string, from_external_content?: boolean, erased_at?: string | null }} MemoryRow
 * @typedef {{ items?: MemoryRow[] }} MemoriesAnswer
 * @typedef {{ id?: number, policy?: string, bounds_file?: string, expires_at?: string, covers_now?: boolean, why?: string | null, actions_today?: number,
 *   end?: { command?: string } | null }} ActiveApproval
 * @typedef {{ policy?: string, status?: string, ended_at?: string, cause?: string | null }} EndedApproval
 * @typedef {{ agents?: { agent?: string, active?: ActiveApproval[], ended?: EndedApproval[] }[] }} StandingAnswer
 * @typedef {{ usd?: number, reviewer_model?: string | null, tiebreaker_model?: string | null }} KindEstimate
 * @typedef {{ on_auto?: boolean, estimate?: { price_table_date?: string, by_kind?: KindEstimate[] } | null, review_rounds?: number,
 *   review_skill_by_kind?: Record<string, string>, fixed_models?: { reviewer?: string | null, tiebreaker?: string | null },
 *   opt_in?: { on?: boolean, command?: { command?: string } } | null, consent_command?: { command?: string } | null }} AutonomyAnswer
 * @typedef {{ agent?: string, words?: string, in_force?: boolean }} DelegationRow
 * @typedef {{ delegations?: DelegationRow[], add_commands?: Record<string, { command?: string }> }} DelegationsAnswer
 * @typedef {{ starter?: string, name?: string | null, holds?: boolean }} StarterRow
 * @typedef {{ starters?: StarterRow[] }} HoldingAnswer
 * @typedef {{ agent?: string, state?: string, since?: string }} StateRow
 * @typedef {{ agents?: StateRow[] }} StatesAnswer
 */

/**
 * A read as the drawer sees it: its last answer (kept when a later read failed) and the error of the last read, if any.
 * @template T
 * @typedef {{ value: T | null, error: { status: number, message: string } | null, loaded: boolean }} Read
 */

/**
 * The mount's own memory for the open drawer (never stored): the open tab; the model row the person picked and that is not sent (a model whose fixing
 * needs the consent, drawn with the warning until the person consents); the last refusal of a Settings write and of a Profile write, in the service's
 * words; the messages to the agent that could not be sent and the sentence said under them (why the last line was not sent), which the mount takes
 * from the page's store (`unsent.js`).
 * The memory item in edit (its id, and the service's refusal of the last save), the external-content filter of Memory, and the erase dialog open now
 * (the screen's own spec of it, so that a redraw keeps it standing).
 * @typedef {{ text: string, after: number, until?: number, sent?: number | true, ended?: number | true, lost?: number | true,
 *   job?: string }} Unsent a line the service did not take, the newest line of the conversation when it was pressed, and, once the same words were pressed again, the newest line then: a later one is the new press's
  *   A line the service took (`sent`) has the read cache's mark of that answer, `true` while there is none to take; `job`, the job that handles it, and
  *   `ended`, the mark of that job's end
 * @typedef {{ tab?: string, chosen?: string | null, settingsError?: string | null, profileError?: string | null, unsent?: Unsent[], sayNote?: string | null,
 *   editing?: { id: number, error?: string | null } | null, filter?: boolean, dialog?: import("../../screens/agent_drawer.js").EraseDialog | null,
 *   memoryError?: string | null, onWay?: boolean }} DrawerMemory
 */

/**
 * The memory items Memory drew, bound to the one `memories` answer that drew them: an edit sends the drawn item's sha256 as its base, an erase the drawn
 * item's sha256 (a changed item is refused), never a hash read at the click.
 * @typedef {{ id: number, sha256: string, text: string }} DrawnMemory
 */

/**
 * What the Model section drew for the consent, bound to the one `agents` answer that drew it: the model it names, the agent's mode, the warning text
 * drawn verbatim and the configuration's hash. The mount hashes `warning` and sends the four, never a value read at the click.
 * @typedef {{ model: string, mode: string, warning: string, config: string }} DrawnConsent
 */

/**
 * What the Profile section drew, bound to the one `profile` answer that drew it: its base hash (`"none"` for a file that is not there), which the section's
 * data carries too, and the open proposal's sha256 an accept or a reject sends (null when no proposal was drawn). A save sends the base the Profile field
 * gives back, the hash of the text it was filled from, never this one, which moves with every newer answer while a draft stays in the field.
 * @typedef {{ base: string, proposal: string | null }} DrawnProfile
 */

/**
 * @typedef {{
 *   project: string, projectName?: string, agent: string, now: Date, canConsent: boolean, canSetMode?: boolean,
 *   agents: Read<AgentsAnswer>, status: Read<StatusAnswer>, pending: Read<PendingAnswer>, profile: Read<ProfileAnswer>, conversation: Read<ConversationAnswer>,
 *   timeline?: Read<TimelineAnswer>, memories?: Read<MemoriesAnswer>, standing?: Read<StandingAnswer>, autonomy?: Read<AutonomyAnswer>,
 *   delegations?: Read<DelegationsAnswer>, holding?: Read<HoldingAnswer>, states?: Read<StatesAnswer>,
 *   memory?: DrawerMemory,
 *   threadClosed?: boolean,
 *   said?: import("./panel-state.js").PanelState | null, sayWithheld?: string | null,
 * }} DrawerInput
 * @typedef {{ drawer: DrawerModel, consent: DrawnConsent | null, profile: DrawnProfile | null, memories: DrawnMemory[], chatMemories: number }} DrawerOutput
 */

/** The one sentence of a part whose read the service lacks (Q-1 of the interface plan). No command. */
export const NOT_AVAILABLE = "This needs a newer openhora service.";

/** The closed list of an agent's modes, narrowest first (runtime/autonomy.py MODES). */
export const MODES = Object.freeze(["stopped", "supervised", "milestones", "autonomous", "autonomous-with-policy"]);

/** The modes in which a model fixed on the agent needs the person's consent (runtime/autonomy.py CONSENT_MODES). */
export const CONSENT_MODES = Object.freeze(["autonomous", "autonomous-with-policy"]);

/** Each mode's one line, as the Mode section says it. */
export const MODE_LINES = Object.freeze(/** @type {Record<string, string>} */ ({
  stopped: "Off, starts nothing",
  supervised: "Every review reaches you",
  milestones: "Reviews reach you at milestones, the rest are released when the skill is proven",
  autonomous: "Reviews are released when the skill is proven, effects still ask you",
  "autonomous-with-policy": "Like autonomous, and an effect inside an approved policy runs without asking",
}));

/** The Model section's row of the agent's default (the block's own row id), which the service calls `default`. */
export const DEFAULT_ROW = "default, auto";

/** The holders of agent-chains while the chain-holding read (G-34) is not read: the table the link opens names them. */
export const HOLDERS = "Those listed in the holders table";

/** The words of a part whose read is under way. */
export const LOADING = "Loading";

/** A read not given: drawn as a route the service does not have (404). @type {Read<any>} */
const GONE = Object.freeze({ value: null, error: { status: 404, message: "" }, loaded: true });

/** The conversation key of an agent's chat (G-32): the planning agent's is the project conversation, any other's its own thread. @param {string} agent */
export function chatKey(agent) {
  return agent === PLANNING ? "project" : `agent:${agent}`;
}

/** The one sentence of a read that failed: the "not available" sentence for a route the service lacks (404), else what a panel says (`panel-state.js`). @param {{ status: number, message: string }} error */
export function failedWords(error) {
  // the drawer draws its parts for an accepted project only
  return error.status === 404 ? NOT_AVAILABLE : failureOf(error, "", true).text;
}

/** The day of a Date in the browser's time zone, "YYYY-MM-DD". @param {Date} now */
function localDay(now) {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

/** The ISO day of a stamp ("2026-12-25"), or "" for none. @param {unknown} stamp */
const dayOf = (stamp) => (typeof stamp === "string" ? stamp.slice(0, 10) : "");

/** A room as the timeline's chip says it: the reception, or an area's words ("area:engineering" → "Engineering"); anything else as it came. @param {unknown} room */
export function roomWords(room) {
  const text = typeof room === "string" ? room : "";
  if (text === "reception") return areaOf({ name: PLANNING }).name;
  if (text.startsWith("area:")) return areaOf({ name: "", pack: text.slice("area:".length) }).name;
  return text;
}
/** @param {unknown} n @returns {number} */
const num = (n) => (typeof n === "number" && Number.isFinite(n) ? n : 0);
/** @template T @param {T[] | null | undefined} list @returns {T[]} */
const listOf = (list) => (Array.isArray(list) ? list : []);
/** @param {{ agent?: string | null } | null | undefined} row */
const ownerOf = (row) => (row && typeof row.agent === "string" && row.agent ? row.agent : PLANNING);

/**
 * The modes narrower than `mode`, the nearest first: the only ones the page offers as controls (agents REQ-80; a wider mode is a terminal command).
 * An unknown mode offers none.
 * @param {string | null | undefined} mode
 * @returns {string[]}
 */
export function narrowerModes(mode) {
  const at = MODES.indexOf(String(mode || ""));
  return at <= 0 ? [] : MODES.slice(0, at).reverse();
}

/** Whether `word` is a mode narrower than `mode`. @param {string | null | undefined} mode @param {string} word */
export function isNarrower(mode, word) {
  return narrowerModes(mode).includes(word);
}

/** The model a Model row names to the service: the default row is `default`, every other row its own id. @param {string} row */
export function modelWord(row) {
  return row === DEFAULT_ROW ? "default" : row;
}

/** The Model row of what the agent is fixed to: its model, else the default row. @param {AgentRow} agent */
export function fixedRow(agent) {
  return typeof agent.model === "string" && agent.model ? agent.model : DEFAULT_ROW;
}

/**
 * The explicit press that fixes a picked Model row (API-B5 decision D6): picking a row, by a click or an arrow key, sends nothing; this button does,
 * with what follows said beside it. `auto` and the default widen nothing; a model id leaves the configuration waiting for accept-config.
 * @param {string} row @returns {{ label: string, note: string }}
 */
export function fixOf(row) {
  const word = modelWord(row);
  const note = word === "auto" || word === "default" ? "auto and the default widen nothing: the change is in force at once."
    : "Naming a model changes the project's configuration: the project then waits until you accept it in the terminal with accept-config.";
  return { label: `Fix ${word}`, note };
}

/** The hash a profile save sends as its base: the drawn profile's sha256, or the word `none` for a file that is not there. @param {ProfileAnswer} answer */
export function profileBase(answer) {
  return answer.present !== false && typeof answer.sha256 === "string" && answer.sha256 ? answer.sha256 : "none";
}

/** A cost per run in words: "$0.04", "under $0.01", or "an unknown cost". @param {number | null | undefined} usd */
export function costWords(usd) {
  if (typeof usd !== "number" || !Number.isFinite(usd)) return "an unknown cost";
  if (usd > 0 && usd < 0.01) return "under $0.01";
  return dollars(usd);
}

/** The agent's name in a proposal's `by` ("agent:planning" → "planning", "person" as it came). @param {string | undefined} by */
export function proposerOf(by) {
  const text = typeof by === "string" ? by : "";
  return text.startsWith("agent:") ? text.slice("agent:".length) : text || "unknown";
}

/** A meter's share in whole percent. @param {number} used @param {number} cap */
const pct = (used, cap) => Math.round(share(used, cap) * 100);

/**
 * The Stats section: the two meters of the day the agent counts against (each only when its cap is in use and set), and the small cards of its slots,
 * queued and held tasks.
 * @param {AgentRow} agent
 * @returns {StatsData}
 */
export function statsOf(agent) {
  const use = metersInUse(agent);
  /** @type {Meter[]} */
  const meters = [];
  const runsCap = num(agent.max_runs_per_day);
  if (use.runs && runsCap > 0) {
    const runs = num(agent.runs_today);
    const all = num(agent.runs_total_today);
    meters.push({ label: "Runs today", used: String(runs), cap: String(runsCap), value: `${runs} / ${runsCap}`, pct: `${pct(runs, runsCap)}%`,
      // the runs the limit does not count are said too: an agent that worked all day must not read as one that did nothing
      parts: [{ share: pct(runs, runsCap), text: all > runs ? `${runs} of ${all} runs count toward this limit` : `${runs} on a subscription or free credential` }] });
  }
  const usdCap = num(agent.max_usd_per_day);
  if (use.spend && usdCap > 0) {
    const spent = num(agent.usd_today);
    const recorded = typeof agent.usd_recorded === "number" ? num(agent.usd_recorded) : spent;
    const reserved = num(agent.usd_reserved);
    const parts = [{ share: pct(recorded, usdCap), text: `${dollars(recorded)} recorded` }];
    if (reserved > 0) parts.push({ share: pct(reserved, usdCap), text: `up to ${dollars(reserved)} reserved` });
    meters.push({ label: "Spend today", used: dollars(spent), cap: dollars(usdCap), value: `${dollars(spent)} / ${dollars(usdCap)}`, pct: `${pct(spent, usdCap)}%`, parts });
  }
  return {
    meters,
    cards: [{ icon: "layers", n: num(agent.max_parallel), word: "slots" }, { icon: "clock", n: num(agent.queued), word: "queued" },
      { icon: "circle-pause", n: num(agent.held), word: "held" }],
  };
}

/** How an ended standing approval ended, in words: its cause, else its status. @param {EndedApproval} row */
function endedHow(row) {
  const cause = typeof row.cause === "string" ? row.cause : "";
  if (cause === "ended-by-person") return "ended by you";
  if (cause) return cause.replace(/-/g, " ");
  return String(row.status || "ended");
}

/**
 * The Mode section: the mode and its line, the narrower modes as controls, the wider ones as the service's commands, and the agent's standing approvals
 * from the standing read (G-2): the active ones with their bounds, expiry, actions today and the terminal command that ends each, and the ended ones. A
 * standing read that failed says so in place of the list. `error` is the last refusal of a Settings write, said under the mode's line.
 * @param {AgentRow} agent @param {string | null | undefined} error @param {Read<StandingAnswer>} [standing]
 * @returns {ModeData}
 */
export function modeOf(agent, error, standing = GONE) {
  const mode = String(agent.mode || "");
  const line = MODE_LINES[mode] || "";
  /** @type {ModeData} */
  const out = {
    mode, description: error ? [line, error].filter(Boolean).join(" ") : line, narrower: narrowerModes(mode),
    wider: listOf(agent.wider).filter((w) => w && typeof w.mode === "string" && typeof w.command === "string").map((w) => ({ mode: w.mode, command: w.command })),
    approvals: [], ended: [],
  };
  const answer = standing.value;
  if (!answer) {
    out.approvalsNote = standing.error ? failedWords(standing.error) : LOADING;
    return out;
  }
  const row = listOf(answer.agents).find((a) => a && a.agent === agent.name);
  out.approvals = listOf(row && row.active).map((a) => {
    /** @type {import("../../blocks/agent-settings.js").Approval} */
    const approval = { name: String(a.policy || ""), covers: a.covers_now === true, bounds: String(a.bounds_file || ""), expires: dayOf(a.expires_at),
      actions: num(a.actions_today), command: String((a.end && a.end.command) || "") };
    if (a.id !== undefined && a.id !== null) approval.id = String(a.id);
    if (a.covers_now !== true && typeof a.why === "string" && a.why) approval.why = a.why;
    return approval;
  });
  out.ended = listOf(row && row.ended).map((e) => ({ name: String(e.policy || ""), how: endedHow(e), date: dayOf(e.ended_at) }));
  return out;
}

/**
 * The Model section and the consent it draws. The rows are the gate file's models from the service's `model_commands` (auto and default are the block's
 * own rows), each with its band and expected cost. A picked row whose fixing needs the consent (the service marks it `consent`: a model fixed on an agent
 * in an autonomous mode) draws the service's warning verbatim and its terminal command; the "I consent" button only when the page may give the consent
 * (`canConsent`: the browser can hash the warning and the policy lists `give-consent`) and the answer holds the warning and the configuration's hash.
 * @param {AgentRow} agent @param {AgentsAnswer} answer @param {string | null | undefined} chosen @param {boolean} canConsent
 * @returns {{ model: ModelData, consent: DrawnConsent | null }}
 */
export function modelOf(agent, answer, chosen, canConsent) {
  const commands = listOf(agent.model_commands).filter((c) => c && typeof c.model === "string");
  const row = typeof chosen === "string" && chosen ? chosen : fixedRow(agent);
  /** @type {ModelRow[]} */
  const models = commands.filter((c) => c.model !== "auto" && c.model !== "default").map((c) => {
    /** @type {ModelRow} */
    const out = { id: c.model, band: typeof c.band === "string" && c.band ? c.band : "needs a test", cost: costWords(c.expected_cost) };
    if (agent.recommended_model === c.model) out.recommended = true;
    return out;
  });
  /** @type {ModelData} */
  const model = { fixed: typeof agent.model === "string" && agent.model ? agent.model : "none of its own: the request's, else the project's default", chosen: row, models };
  const entry = commands.find((c) => c.model === modelWord(row));
  const inForce = row === agent.model && agent.consent_in_force === true;
  if (!entry || entry.consent !== true || inForce) {
    if (entry && row !== fixedRow(agent)) model.fix = fixOf(row);   // a picked row other than the fixed one waits for its Fix press
    return { model, consent: null };
  }
  const warning = typeof agent.consent_warning === "string" && agent.consent_warning ? agent.consent_warning
    : typeof answer.consent_warning === "string" ? answer.consent_warning : "";
  const config = typeof agent.config_sha256 === "string" && agent.config_sha256 ? agent.config_sha256
    : typeof answer.config_sha256 === "string" ? answer.config_sha256 : "";
  const mode = String(agent.mode || "");
  const button = canConsent && Boolean(warning) && Boolean(config) && CONSENT_MODES.includes(mode);
  model.consent = { model: entry.model, command: typeof entry.command === "string" ? entry.command : "", warning, button };
  if (typeof entry.no_limit === "string" && entry.no_limit) model.consent.noLimit = entry.no_limit;   // read with the warning, never part of what is hashed
  return { model, consent: button ? { model: entry.model, mode, warning, config } : null };
}

/** The distinct texts of a list, in order, joined with ", "; `none` when there is none. @param {unknown[]} values @param {string} none */
function joined(values, none) {
  const seen = [...new Set(values.filter((v) => typeof v === "string" && v))];
  return seen.length ? seen.join(", ") : none;
}

/**
 * Who holds agent-chains, in words, from the chain-holding read (G-34): "The page and the terminal", "The page, the terminal and the messaging profile
 * staff". None holding is "No starter".
 * @param {StarterRow[]} starters
 */
export function holdersWords(starters) {
  const words = starters.filter((s) => s && s.holds === true).map((s) => {
    const name = typeof s.name === "string" && s.name ? s.name : "";
    if (s.starter === "page" || s.starter === "terminal") return `the ${s.starter}`;
    if (s.starter === "messaging") return name ? `the messaging profile ${name}` : "messaging";
    if (s.starter === "routine") return name ? `the routine ${name}` : "routines";
    return String(s.starter || "");
  }).filter(Boolean);
  if (!words.length) return "No starter";
  const text = words.length === 1 ? words[0] : `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}`;
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/**
 * Autonomous work: the warning, the estimate of the autonomous-work read (G-35: the review cost per run, from the cheapest kind of work to the dearest,
 * the price table's day, the reviewer and the tiebreaker, the rounds, the review skills and the terminal command of the consent), the opt-in to peer
 * review, and the holders of agent-chains from the chain-holding read (G-34). An agent on auto gets the sentence that consent does not apply. A read
 * that failed says so in place of its part.
 * @param {AgentRow} agent @param {string} project the project's name @param {Read<AutonomyAnswer>} [work] @param {Read<HoldingAnswer>} [holding]
 * @returns {AutonomyData}
 */
export function autonomyOf(agent, project, work = GONE, holding = GONE) {
  const answer = work.value;
  /** @type {AutonomyData} */
  const out = { onAuto: answer && typeof answer.on_auto === "boolean" ? answer.on_auto : agent.model === "auto", holders: HOLDERS, project };
  if (holding.value) out.holders = holdersWords(listOf(holding.value.starters));
  if (!answer) {
    out.estimateNote = work.error ? failedWords(work.error) : LOADING;
    return out;
  }
  const kinds = listOf(answer.estimate && answer.estimate.by_kind).filter((k) => k && typeof k.usd === "number");
  if (answer.estimate && kinds.length) {
    const costs = kinds.map((k) => num(k.usd));
    const low = Math.min(...costs);
    const high = Math.max(...costs);
    const fixed = answer.fixed_models || {};
    out.estimate = {
      cost: low === high ? dollars(low) : `${dollars(low)} to ${dollars(high)}`, prices: String(answer.estimate.price_table_date || ""),
      reviewer: typeof fixed.reviewer === "string" && fixed.reviewer ? fixed.reviewer : joined(kinds.map((k) => k.reviewer_model), "none"),
      tiebreaker: typeof fixed.tiebreaker === "string" && fixed.tiebreaker ? fixed.tiebreaker : joined(kinds.map((k) => k.tiebreaker_model), "none"),
      rounds: num(answer.review_rounds), skills: joined(Object.values(answer.review_skill_by_kind || {}), "none"),
      command: String((answer.consent_command && answer.consent_command.command) || ""),
    };
  }
  if (answer.opt_in && answer.opt_in.command && typeof answer.opt_in.command.command === "string") {
    out.peer = { on: answer.opt_in.on === true, command: answer.opt_in.command.command };
  }
  return out;
}

/**
 * The delegations line of the Profile section, from the delegations read (G-36): the words of each delegation in force for the agent, and the terminal
 * command that adds one. None in force: no line.
 * @param {string} agent @param {Read<DelegationsAnswer>} read
 * @returns {{ names: string, command: string } | undefined}
 */
export function delegationsOf(agent, read) {
  const answer = read.value;
  if (!answer) return undefined;
  const words = listOf(answer.delegations).filter((d) => d && d.agent === agent && d.in_force !== false).map((d) => String(d.words || "")).filter(Boolean);
  if (!words.length) return undefined;
  const add = answer.add_commands && answer.add_commands[agent];
  return { names: words.join("; "), command: String((add && add.command) || "") };
}

/**
 * The Timeline section from the timeline read of the agent (G-23): today's entries, newest first, ending with the state the agent opened the day in;
 * each its state, its room, its time and the step it took. A read that failed draws its one sentence as the day's heading; a read under way, no day.
 * @param {string} agent @param {Read<TimelineAnswer>} read @param {Date} now
 * @returns {{ days: { label: string, entries: import("../../blocks/agent-now.js").Entry[] }[] }}
 */
export function timelineOf(agent, read, now) {
  const answer = read.value;
  if (!answer) return read.error ? { days: [{ label: failedWords(read.error), entries: [] }] } : { days: [] };
  /** @type {import("../../blocks/agent-now.js").Entry[]} */
  const entries = listOf(answer.entries).filter((e) => e && e.agent === agent).reverse().map((e) => {
    /** @type {import("../../blocks/agent-now.js").Entry} */
    const entry = { agent, id: String(e.id ?? e.at), state: String(e.state || ""), room: roomWords(e.room), time: clock(e.at) };
    if (typeof e.step_kind === "string" && e.step_kind) entry.step = { kind: e.step_kind, target: String(e.step_target || "") };
    return entry;
  });
  for (const o of listOf(answer.opening).filter((row) => row && row.agent === agent)) {
    entries.push({ agent, id: String(o.since), state: String(o.state || ""), room: roomWords(o.room), time: clock(o.since) });
  }
  const day = String(answer.day || "");
  return { days: [{ label: day && day === localDay(now) ? "Today" : day, entries }] };
}

/** Where a memory came from, in words: "task #2", "a chat", "a review", "a chat summary", else its kind. @param {MemorySource | null | undefined} source */
export function sourceWords(source) {
  const kind = source && typeof source.kind === "string" ? source.kind : "";
  const ref = source && typeof source.ref === "string" ? source.ref : "";
  if (kind === "task") return ref.startsWith("task:") ? `task #${ref.slice("task:".length)}` : "a task";
  if (kind === "turn") return "a chat";
  if (kind === "review") return "a review";
  if (kind === "thread-summary") return "a chat summary";
  return kind || "unknown";
}

/** Who wrote a memory: an agent ("agent:ada" → {agent: "ada"}), else the writer's word ("the page" and "person" are "you"). @param {unknown} by */
function writerOf(by) {
  const text = typeof by === "string" ? by : "";
  if (text.startsWith("agent:")) return { agent: text.slice("agent:".length) };
  if (text === "person" || text === "page") return { word: "you" };
  return { word: text ? text.replace(/-/g, " ") : "unknown" };
}

/**
 * The Memory section from the memories read (G-37): the items newest first as the read gives them, an erased one as its tombstone; the filter and the
 * item in edit from the mount's memory. Also what it drew, for the edit and the erase (each sends the drawn item's sha256), and how many memories were
 * made from the agent's chat (the chat's erase dialog offers to erase them too).
 * @param {string} agent @param {Read<MemoriesAnswer>} read @param {DrawerMemory} memory @param {Date} now
 * @returns {{ shown: MemoryData, drawn: DrawnMemory[], fromChat: number }}
 */
export function memoryOf(agent, read, memory, now) {
  const answer = read.value;
  if (!answer) return { shown: { items: [{ tomb: read.error ? failedWords(read.error) : LOADING }] }, drawn: [], fromChat: 0 };
  const rows = listOf(answer.items).filter((m) => m && typeof m.id === "number");
  /** @type {DrawnMemory[]} */
  const drawn = [];
  /** @type {MemoryData["items"]} */
  const items = rows.map((m) => {
    if (m.state === "erased" || m.erased_at) return { tomb: `A memory erased ${agoPhrase(age(m.erased_at, now)) || "earlier"}` };
    drawn.push({ id: m.id, sha256: String(m.sha256 || ""), text: String(m.text || "") });
    /** @type {import("../../blocks/agent-profile.js").MemoryItem} */
    const item = { id: m.id, text: String(m.text || ""), date: agoPhrase(age(m.written_at, now)) || dayOf(m.written_at), source: sourceWords(m.source), writer: writerOf(m.written_by) };
    if (m.from_external_content === true) item.external = true;
    return item;
  });
  /** @type {MemoryData} */
  const data = { items };
  if (memory.filter) data.filter = true;
  const editing = memory.editing ? drawn.find((d) => memory.editing && d.id === memory.editing.id) : undefined;
  if (memory.editing && editing) {
    data.editing = { id: editing.id, text: editing.text, base: editing.sha256 };
    if (memory.editing.error) data.editing.error = memory.editing.error;
  }
  const key = chatKey(agent);
  const fromChat = rows.filter((m) => m.state !== "erased" && !m.erased_at && m.derived_from && m.derived_from.conversation === key).length;
  return { shown: data, drawn, fromChat };
}

/**
 * The Profile section from the `profile` answer: the text (the starting template while the file is not there), the open proposal, and the refusal or the
 * problem the service names. A profile read the service lacks draws the one sentence and binds nothing.
 * @param {Read<ProfileAnswer>} read @param {Map<string, string>} states @param {string | null | undefined} error
 * @returns {{ profile: ProfileData, drawn: DrawnProfile | null }}
 */
export function profileOf(read, states, error) {
  const answer = read.value;
  if (!answer) {
    const missing = read.error ? failedWords(read.error) : "";
    const shown = error || missing;
    return { profile: shown ? { text: "", error: shown } : { text: "" }, drawn: null };
  }
  const present = answer.present !== false;
  const text = present ? String(answer.text || "") : String(answer.template || "");
  const proposal = answer.proposal && typeof answer.proposal === "object" ? answer.proposal : null;
  const open = proposal && typeof proposal.sha256 === "string" && proposal.sha256 && typeof proposal.text === "string" ? proposal : null;
  const problems = [error, answer.problem, proposal && !open ? proposal.problem : null].filter((p) => typeof p === "string" && p);
  const base = profileBase(answer);
  // the text and the hash that guards it go to the block together: its field keeps the hash of the text it was filled from, and Save gives that back
  /** @type {ProfileData} */
  const profile = { text, base };
  if (problems.length) profile.error = problems.join(" ");
  if (open) {
    const by = proposerOf(open.by);
    const state = states.get(by);
    const id = String(open.sha256);
    profile.proposal = state ? { id, by, state, text: String(open.text) } : { id, by, text: String(open.text) };
  }
  return { profile, drawn: { base, proposal: open ? String(open.sha256) : null } };
}

/**
 * The text the service stores for a typed line (runtime/ops_core.py `_text`): line ends as \n, no other control character, nothing at its ends.
 * @param {unknown} text
 */
const storedText = (text) => String(text || "").replace(/\r\n?/g, "\n").replace(/[\x00-\x08\x0b-\x1f\x7f]/g, " ").trim();

/** `storedText`, each text cleaned once: a draw compares every kept line with every stored one. @returns {(text: string) => string} */
function cleaner() {
  /** @type {Map<string, string>} */
  const seen = new Map();
  return (text) => {
    let clean = seen.get(text);
    if (clean === undefined) seen.set(text, (clean = storedText(text)));
    return clean;
  };
}

/**
 * The person's lines of a conversation that are the lines the service took, each stored line answering for one: the id of each, by its line. `taken`
 * gets those ids.
 * A line given back (`lost`, no longer `sent`) answers too, but not with what was stored for a later send of the same words.
 * @param {Unsent[]} lines @param {{ id: number, text: string }[]} stored the person's lines of the conversation @param {Set<number>} taken
 * @param {(text: string) => string} clean
 */
function storedOf(lines, stored, taken, clean) {
  /** @type {Map<Unsent, number>} */
  const found = new Map();
  for (const line of lines) {
    if (!line.sent && line.lost === undefined) continue;
    const last = line.sent || line.until === undefined ? Infinity : line.until;
    const at = stored.find((m) => !taken.has(m.id) && m.id > line.after && m.id <= last && clean(m.text) === clean(line.text));
    if (!at) continue;
    taken.add(at.id);
    found.set(line, at.id);
  }
  return found;
}

/**
 * The lines the page keeps once the conversation read answered for some the service took, or null when it answered for none. A line goes when a read asked
 * after the answer of its send holds it, or when a read asked after its job ended came, whatever that read holds (the service may keep other words for
 * it). A read asked before takes nothing away. A later line with the same words is then stored after the one that answered.
 * @param {Unsent[]} lines @param {ConversationAnswer | null | undefined} answer @param {(mark: number) => boolean} since
 * @returns {Unsent[] | null}
 */
export function sentLeft(lines, answer, since) {
  const rows = listOf(answer && answer.messages).filter((m) => m.role === "user" || m.author === "person")
    .map((m) => ({ id: num(m.id), text: String(m.text || "") }));
  const clean = cleaner();
  const found = storedOf(lines, rows, new Set(), clean);
  const after = (/** @type {unknown} */ mark) => typeof mark === "number" && since(mark);
  const gone = new Set(lines.filter((line) => (line.sent ? (found.has(line) && after(line.sent)) || after(line.ended) : found.has(line) && after(line.lost))));
  if (!gone.size) return null;
  return lines.filter((line) => !gone.has(line)).map((line) => {
    if (!line.sent) return line;
    let newest = line.after;
    for (const other of gone) if (clean(other.text) === clean(line.text)) newest = Math.max(newest, found.get(other) || 0);
    return newest === line.after ? line : { ...line, after: newest };
  });
}

/**
 * The Chat tab: the agent's conversation (G-32; the planning agent's is the project conversation, D-10): the person's lines and the agent's, oldest
 * first, then the lines the page sent and the read does not hold yet, and those it could not send. A conversation read the service lacks (404) draws the one sentence.
 * An agent's answer that names open decisions carries their rows (chat-decisions.js).
 * @param {string} agent @param {Read<ConversationAnswer>} read @param {Unsent[]} unsent @param {boolean} [closed] the thread is not open to the page (G-32): nothing is read
 * @param {Decision[]} [open] every open decision of the project
 * @returns {{ messages: Message[], lane: { text: string } | null, closed?: boolean }}
 */
export function chatOf(agent, read, unsent, closed = false, open = []) {
  if (closed) return { messages: [{ id: 0, from: "system", text: NOT_AVAILABLE }], lane: null, closed: true };
  if (!read.value && read.error && read.error.status === 404) return { messages: [{ id: 0, from: "system", text: NOT_AVAILABLE }], lane: null };
  /** @type {Message[]} */
  const messages = listOf(read.value && read.value.messages).map((m) => {
    const id = num(m.id);
    const text = String(m.text || "");
    const time = clock(m.created_at);
    const person = m.role === "user" || m.author === "person";
    if (person) return /** @type {Message} */ (m.queued ? { id, from: "person", text, time, status: "queued" } : { id, from: "person", text, time });
    if (m.role === "assistant" || (typeof m.author === "string" && m.author)) {
      const named = decisionIdsOf(text).flatMap((n) => open.filter((d) => d.id === n));
      return /** @type {Message} */ (named.length ? { id, from: "agent", text, time, decisions: named } : { id, from: "agent", text, time });
    }
    return /** @type {Message} */ ({ id, from: "system", text });
  });
  // the service stores a line before it fails to answer it: a stored line with the same words, written after the press and with no answer under it, is that
  // line and is drawn once; each stored line answers for one. An answer under the second of two person lines in a row may be the first one's.
  const taken = new Set();
  // a line the service took and the conversation does not hold yet is the person's, without a word; the stored one takes its place
  const clean = cleaner();
  const held = storedOf(unsent.filter((line) => line.sent), messages.filter((m) => m.from === "person"), taken, clean);
  const left = unsent.filter((line) => {
    if (line.sent) return !held.has(line);
    const answered = (/** @type {number} */ i) => Boolean(messages[i + 1] && messages[i + 1].from === "agent" && !(messages[i - 1] && messages[i - 1].from === "person"));
    const at = messages.findIndex((m, i) => m.from === "person" && !taken.has(m.id) && m.id > line.after && (line.until === undefined || m.id <= line.until)
      && clean(m.text) === clean(line.text) && !answered(i));
    if (at < 0) return true;
    taken.add(messages[at].id);
    messages[at] = /** @type {Message} */ ({ ...messages[at], status: "not answered" });
    return false;
  });
  // a line's id names its place in `unsent`, which its Discard gives back
  left.forEach((line) => messages.push({ id: -(unsent.indexOf(line) + 1), from: "person", text: line.text, time: "", ...(line.sent ? {} : { status: "not sent" }) }));
  // `unread`: an empty list that is not yet the conversation's; `failed`: nor will it be until it is read again
  return { messages, lane: null, ...(read.value ? {} : read.error ? { unread: true, failed: true } : { unread: true }) };
}

/** What the chat says when a line typed to the planning agent is a decision command: decisions are taken on their card (decisions REQ-24), never by a typed line. */
export const DECIDE_ON_CARD = "Decisions are taken on their card, in the inbox.";
const DECISION_COMMAND = /^\s*\/(approve|reject|answer|release)(?=\s|$)/i;

/**
 * The decision command a typed line starts with ("approve", "reject", "answer" or "release"), or null: such a line is not sent.
 * @param {string} text @returns {string | null}
 */
export function typedDecision(text) {
  // What the service's parser sees (runtime/ops_core.py `_text`, line 198-202, with CONTROL at line 68: every C0 control but tab and newline, and DEL,
  // becomes a space; then `.strip()`, which also takes U+0085) before `parse_chat` (runtime/operations.py, line 1946) splits on the first ASCII space.
  // The page's `\s` lacks U+0085, so it is taken here. A full-width slash or a zero-width character before the slash is no command to the service.
  const seen = String(text).replace(/[\x00-\x08\x0b-\x1f\x7f]/g, " ").replace(/^[\s\u0085]+/, "");
  const found = DECISION_COMMAND.exec(seen);
  return found ? found[1].toLowerCase() : null;
}

/**
 * The Chat tab with the drawer's own lines under it: the sentence of the last line that was not sent, and the withheld line when the page's policy
 * withholds `say` (the composer is then not drawn: `closed`). A closed thread (G-32) is returned as it is. `nothing`: what Reception's conversation says
 * when nothing was ever said in it and nobody may write there.
 * @param {{ messages: Message[], lane: { text: string } | null, closed?: boolean }} chat @param {string | null} note @param {string | null} withheld @param {string | null} [nothing]
 * @returns {{ messages: Message[], lane: { text: string } | null, closed?: boolean }}
 */
export function chatWith(chat, note, withheld, nothing = null) {
  if (chat.closed) return chat;
  const messages = [...chat.messages];
  if (note) messages.push({ id: -1000, from: "system", text: note });
  if (withheld) {
    if (nothing && !("unread" in chat) && !chat.messages.some((m) => m.from !== "system")) messages.unshift({ id: -1002, from: "system", text: nothing });
    messages.push({ id: -1001, from: "system", text: withheld });
    return { ...chat, messages, closed: true };
  }
  return { ...chat, messages };
}

/**
 * The drawer of one agent: the head, then the four tabs from the reads. Before the agents read answered: the loading head alone. An agent the read
 * does not list is "not in the configuration" (agents EDGE-5), with its open decisions still listed.
 * @param {DrawerInput} input
 * @returns {DrawerOutput}
 */
export function drawerOf(input) {
  const { project, agent: name, now } = input;
  const memory = input.memory || {};
  const tab = memory.tab || "Now";
  const answer = input.agents.value;
  const pendingRows = listOf(input.pending.value && input.pending.value.pending);
  const decisions = pendingRows.length || !input.status.value ? pendingRows : listOf(input.status.value.pending);
  /** @param {Record<string, any>} d @returns {Decision} */
  const rowOf = (d) => ({ id: num(d.id), kind: String(d.kind || "decision"), title: String(d.title || ""), age: age(d.created_at, now) });
  // in the chat the answer says the number, so the row says it too; no age there, which would redraw the chat every minute
  /** @param {Record<string, any>} d @returns {Decision} */
  const chatRowOf = (d) => {
    const { id, kind, title } = rowOf(d);
    const named = `#${id} \u00b7 ${title}`;
    return { id, kind, title: named, label: `${kind} ${named}` };
  };
  const needs = decisions.filter((d) => ownerOf(d) === name).map(rowOf);
  if (input.said) return { drawer: { state: "closed", agent: { name: shownName(name), role: "" }, tab, said: input.said }, consent: null, profile: null, memories: [], chatMemories: 0 };
  if (!answer) return { drawer: { state: "loading", agent: { name: shownName(name), role: "" }, tab }, consent: null, profile: null, memories: [], chatMemories: 0 };

  const agents = listOf(answer.agents);
  const agent = agents.find((a) => a && a.name === name);
  const area = areaOf({ name, pack: agent ? agent.pack : null });
  if (!agent) {
    /** @type {DrawerModel} */
    const outside = { state: "ready", agent: { name, role: area.name, inConfig: false, reception: area.reception }, tab,
      now: { needs, now: { state: "", since: "" }, tasks: [], timeline: { days: [] } } };
    return { drawer: outside, consent: null, profile: null, memories: [], chatMemories: 0 };
  }

  const status = input.status.value;
  const states = agentStates({ agents: answer, status, pending: input.pending.value }, true);
  const state = states.get(name) || "idle";
  const stopped = agent.mode === "stopped";
  /** @type {AgentHead} */
  const head = { name, ...(shownName(name) !== name ? { shown: shownName(name) } : {}), role: area.name, state, stopped, reception: area.reception };

  // Now: Needs you, the state line with the slots, the acting mode, the running tasks and the held reason; the agent's tasks; the timeline (G-23)
  const requests = listOf(status && status.requests);
  const tasks = requests.flatMap((r) => listOf(r.tasks)).filter((t) => ownerOf(t) === name);
  const held = listOf(status && status.held).filter((h) => ownerOf(h) === name);
  const heldIds = new Set(held.map((h) => h.task_id));
  const oldest = needs.length ? decisions.filter((d) => ownerOf(d) === name).map((d) => d.created_at).filter(Boolean).sort()[0] : undefined;
  // how long: the oldest open decision of a waiting agent; else the live state read (G-21) when it says the same state word as the drawer
  const live = input.states && input.states.value ? listOf(input.states.value.agents).find((a) => a && a.agent === name) : undefined;
  const liveSince = live && live.state === state ? age(live.since, now) : "";
  const since = state === "waiting" && oldest ? age(oldest, now) : liveSince;
  /** @type {Running[]} */
  const running = tasks.filter((t) => t.state === "running").map((t) => ({ id: num(t.id), title: String(t.title || ""), age: "", mark: "running" }));
  /** @type {NowData} */
  const nowData = { state, since, slots: { used: num(agent.slots_held), total: num(agent.max_parallel) } };
  if (agent.acting_mode && agent.mode && agent.acting_mode !== agent.mode) nowData.acting = { mode: agent.acting_mode, configured: agent.mode };
  if (running.length) nowData.running = running;
  const reason = held.find((h) => typeof h.next === "string" && h.next);
  // a `next` that is a sentence (a missing credential) is said with the reason, once; the command is then one the runtime gives, when it gives one
  if (reason) {
    const block = heldBlock(reason);
    const command = SENTENCE_NEXT.includes(String(reason.reason)) ? block.commands[0]?.command : String(reason.next);
    nowData.held = { reason: block.reason, ...(command ? { label: "Run in the terminal", command } : {}) };
  }
  /** @type {Task[]} */
  const taskRows = tasks.map((t) => {
    /** @type {Task} */
    const row = { id: num(t.id), state: rowState(t), title: String(t.title || ""), age: "" };
    if (t.state === "ready" && heldIds.has(t.id)) row.held = true;
    return row;
  });
  const timeline = timelineOf(name, input.timeline || GONE, now);

  // Profile: the profile read with the delegations line (G-36); the stats from the agents read; memory (G-37)
  const profiled = profileOf(input.profile, states, memory.profileError);
  const delegations = delegationsOf(name, input.delegations || GONE);
  if (delegations) profiled.profile.delegations = delegations;
  const remembered = memoryOf(name, input.memories || GONE, memory, now);
  const memoryData = remembered.shown;
  if (memory.memoryError && !memoryData.editing) memoryData.items = [{ tomb: memory.memoryError }, ...memoryData.items];

  // Settings: Mode, Model (with the consent), Autonomous work
  const modelled = modelOf(agent, answer, memory.chosen, input.canConsent);

  /** @type {DrawerModel} */
  const drawer = {
    state: "ready", agent: head, tab,
    now: { needs, now: nowData, tasks: taskRows, timeline },
    chat: { ...chatWith(chatOf(name, input.conversation, listOf(memory.unsent), input.threadClosed === true, decisions.map(chatRowOf)), memory.sayNote || null,
      input.sayWithheld || null, name === PLANNING ? "Nothing was asked here yet." : null), ...(memory.onWay ? { sending: true } : {}) },
    profile: { profile: profiled.profile, stats: statsOf(agent), memory: memoryData },
    settings: { mode: modeOf(agent, memory.settingsError, input.standing || GONE), model: modelled.model,
      autonomy: autonomyOf(agent, input.projectName || project, input.autonomy || GONE, input.holding || GONE) },
  };
  return { drawer, consent: modelled.consent, profile: profiled.drawn, memories: remembered.drawn, chatMemories: remembered.fromChat };
}
