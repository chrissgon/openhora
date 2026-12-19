// @ts-check
// The agent drawer's model (SCREEN-4, `#/p/<id>/agent/<name>`): what the drawer block is given, built from the service's answers. Pure: no document, no
// client, no storage; every input is an answer as the service gave it (or null while it is not read) and the mount's own memory (the open tab, the model
// picked and not sent yet, the last refusal), and the output is the drawer's `DrawerModel` with the two things the mount binds its writes to: the consent
// it drew (the warning, the model, the mode and the configuration's hash of the one `agents` answer that drew the Model section) and the profile it drew
// (the profile's and the proposal's sha256 of the one `profile` answer that drew the Profile section). A write sends those, never a value read at the click
// (the plan's section 7.3, paths 5 and 6).
//
// Grounding (D-4 of the interface plan): a part whose read the service lacks draws its block's error or "not available" form with one sentence (Q-1),
// never invented data. In v1: the timeline (G-23), memory (G-37), the standing approvals (G-2), autonomous work's estimate (G-35), the delegations line
// (G-36) and the chat of any agent but the planning agent (G-32, D-15). The state word is derived from `status` and `agents` by the chrome's precedence
// (`agentStates`) until the live state read (G-21) lands.

import { age, clock, dollars, metersInUse, share } from "../../format.js";
import { PLANNING, agentStates, areaOf } from "./chrome.js";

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
 * @typedef {{ model: string, consent?: boolean, command?: string, band?: string | null, expected_cost?: number | null }} ModelCommand
 * @typedef {{ name: string, pack?: string | null, enabled?: boolean, mode?: string, acting_mode?: string | null, max_runs_per_day?: number,
 *   max_usd_per_day?: number, runs_today?: number, usd_today?: number, usd_recorded?: number, usd_reserved?: number, caps_in_use?: { runs?: boolean, spend?: boolean },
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
 * @typedef {{ id: number, role?: string, text?: string, created_at?: string, queued?: boolean }} ConversationMessage
 * @typedef {{ messages?: ConversationMessage[] }} ConversationAnswer
 */

/**
 * A read as the drawer sees it: its last answer (kept when a later read failed) and the error of the last read, if any.
 * @template T
 * @typedef {{ value: T | null, error: { status: number, message: string } | null, loaded: boolean }} Read
 */

/**
 * The mount's own memory for the open drawer (never stored): the open tab; the model row the person picked and that is not sent (a model whose fixing
 * needs the consent, drawn with the warning until the person consents); the last refusal of a Settings write and of a Profile write, in the service's
 * words; the messages to the planning agent that could not be sent.
 * @typedef {{ tab?: string, chosen?: string | null, settingsError?: string | null, profileError?: string | null, unsent?: string[] }} DrawerMemory
 */

/**
 * What the Model section drew for the consent, bound to the one `agents` answer that drew it: the model it names, the agent's mode, the warning text
 * drawn verbatim and the configuration's hash. The mount hashes `warning` and sends the four, never a value read at the click.
 * @typedef {{ model: string, mode: string, warning: string, config: string }} DrawnConsent
 */

/**
 * What the Profile section drew, bound to the one `profile` answer that drew it: the base hash a save sends (`"none"` for a file that is not there) and
 * the open proposal's sha256 an accept or a reject sends (null when no proposal was drawn).
 * @typedef {{ base: string, proposal: string | null }} DrawnProfile
 */

/**
 * @typedef {{
 *   project: string, projectName?: string, agent: string, accepted?: boolean, now: Date, canConsent: boolean, canSetMode?: boolean,
 *   agents: Read<AgentsAnswer>, status: Read<StatusAnswer>, pending: Read<PendingAnswer>, profile: Read<ProfileAnswer>, conversation: Read<ConversationAnswer>,
 *   memory?: DrawerMemory,
 * }} DrawerInput
 * @typedef {{ drawer: DrawerModel, consent: DrawnConsent | null, profile: DrawnProfile | null }} DrawerOutput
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

/** The words of a state the service does not give yet (G-21: how long the agent has been in its state). */
export const SINCE_UNKNOWN = "a time the service does not give yet";

/** The holders of agent-chains, until the chain-holding read (G-34) lands: the table the link opens names them. */
export const HOLDERS = "Those listed in the holders table";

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
    meters.push({ label: "Runs today", used: String(runs), cap: String(runsCap), value: `${runs} / ${runsCap}`, pct: `${pct(runs, runsCap)}%`,
      parts: [{ share: pct(runs, runsCap), text: `${runs} on a subscription or free credential` }] });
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

/**
 * The Mode section: the mode and its line, the narrower modes as controls, the wider ones as the service's commands. The standing approvals are not read
 * yet (G-2). `error` is the last refusal of a Settings write, said under the mode's line.
 * @param {AgentRow} agent @param {string | null | undefined} error
 * @returns {ModeData}
 */
export function modeOf(agent, error) {
  const mode = String(agent.mode || "");
  const line = MODE_LINES[mode] || "";
  return {
    mode, description: error ? [line, error].filter(Boolean).join(" ") : line, narrower: narrowerModes(mode),
    wider: listOf(agent.wider).filter((w) => w && typeof w.mode === "string" && typeof w.command === "string").map((w) => ({ mode: w.mode, command: w.command })),
    approvals: [], ended: [],
  };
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
  if (!entry || entry.consent !== true || inForce) return { model, consent: null };
  const warning = typeof agent.consent_warning === "string" && agent.consent_warning ? agent.consent_warning
    : typeof answer.consent_warning === "string" ? answer.consent_warning : "";
  const config = typeof agent.config_sha256 === "string" && agent.config_sha256 ? agent.config_sha256
    : typeof answer.config_sha256 === "string" ? answer.config_sha256 : "";
  const mode = String(agent.mode || "");
  const button = canConsent && Boolean(warning) && Boolean(config) && CONSENT_MODES.includes(mode);
  model.consent = { model: entry.model, command: typeof entry.command === "string" ? entry.command : "", warning, button };
  return { model, consent: button ? { model: entry.model, mode, warning, config } : null };
}

/**
 * Autonomous work: the warning and, until the autonomous-work read (G-35) lands, no estimate; the holders of agent-chains are the table the link opens
 * (G-34). An agent on auto gets the sentence that consent does not apply.
 * @param {AgentRow} agent @param {string} project the project's name
 * @returns {AutonomyData}
 */
export function autonomyOf(agent, project) {
  return { onAuto: agent.model === "auto", holders: HOLDERS, project };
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
    const missing = read.error && read.error.status === 404 ? NOT_AVAILABLE : read.error ? read.error.message : "";
    const shown = error || missing;
    return { profile: shown ? { text: "", error: shown } : { text: "" }, drawn: null };
  }
  const present = answer.present !== false;
  const text = present ? String(answer.text || "") : String(answer.template || "");
  const proposal = answer.proposal && typeof answer.proposal === "object" ? answer.proposal : null;
  const open = proposal && typeof proposal.sha256 === "string" && proposal.sha256 && typeof proposal.text === "string" ? proposal : null;
  const problems = [error, answer.problem, proposal && !open ? proposal.problem : null].filter((p) => typeof p === "string" && p);
  /** @type {ProfileData} */
  const profile = { text };
  if (problems.length) profile.error = problems.join(" ");
  if (open) {
    const by = proposerOf(open.by);
    const state = states.get(by);
    profile.proposal = state ? { by, state, text: String(open.text) } : { by, text: String(open.text) };
  }
  return { profile, drawn: { base: profileBase(answer), proposal: open ? String(open.sha256) : null } };
}

/**
 * The Chat tab. The planning agent's is the project conversation (D-10, D-15): the person's lines and the agent's, oldest first, then the lines the
 * page could not send. Any other agent's draws the one sentence and sends nothing until per-agent conversations (G-32) land.
 * @param {string} agent @param {Read<ConversationAnswer>} read @param {string[]} unsent
 * @returns {{ messages: Message[], lane: { text: string } | null }}
 */
export function chatOf(agent, read, unsent) {
  if (agent !== PLANNING) return { messages: [{ id: 0, from: "system", text: NOT_AVAILABLE }], lane: null };
  if (!read.value && read.error && read.error.status === 404) return { messages: [{ id: 0, from: "system", text: NOT_AVAILABLE }], lane: null };
  /** @type {Message[]} */
  const messages = listOf(read.value && read.value.messages).map((m) => {
    const id = num(m.id);
    const text = String(m.text || "");
    const time = clock(m.created_at);
    if (m.role === "user") return /** @type {Message} */ (m.queued ? { id, from: "person", text, time, status: "queued" } : { id, from: "person", text, time });
    if (m.role === "assistant") return /** @type {Message} */ ({ id, from: "agent", text, time });
    return /** @type {Message} */ ({ id, from: "system", text });
  });
  unsent.forEach((text, i) => messages.push({ id: -(i + 1), from: "person", text, time: "", status: "not sent" }));
  return { messages, lane: null };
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
  /** @type {Decision[]} */
  const needs = decisions.filter((d) => ownerOf(d) === name)
    .map((d) => ({ id: num(d.id), kind: String(d.kind || "decision"), title: String(d.title || ""), age: age(d.created_at, now) }));
  if (!answer) return { drawer: { state: "loading", agent: { name, role: "" }, tab }, consent: null, profile: null };

  const agents = listOf(answer.agents);
  const agent = agents.find((a) => a && a.name === name);
  const area = areaOf({ name, pack: agent ? agent.pack : null });
  if (!agent) {
    /** @type {DrawerModel} */
    const outside = { state: "ready", agent: { name, role: area.name, inConfig: false, reception: area.reception }, tab,
      now: { needs, now: { state: "", since: "" }, tasks: [], timeline: { days: [] } } };
    return { drawer: outside, consent: null, profile: null };
  }

  const status = input.status.value;
  const states = agentStates({ agents: answer, status, pending: input.pending.value }, input.accepted !== false);
  const state = states.get(name) || "idle";
  const stopped = agent.mode === "stopped";
  /** @type {AgentHead} */
  const head = { name, role: area.name, state, stopped, reception: area.reception };

  // Now: Needs you, the state line with the slots, the acting mode, the running tasks and the held reason; the agent's tasks; the timeline (G-23)
  const requests = listOf(status && status.requests);
  const tasks = requests.flatMap((r) => listOf(r.tasks)).filter((t) => ownerOf(t) === name);
  const held = listOf(status && status.held).filter((h) => ownerOf(h) === name);
  const heldIds = new Set(held.map((h) => h.task_id));
  const oldest = needs.length ? decisions.filter((d) => ownerOf(d) === name).map((d) => d.created_at).filter(Boolean).sort()[0] : undefined;
  const since = state === "waiting" && oldest ? age(oldest, now) || SINCE_UNKNOWN : SINCE_UNKNOWN;
  /** @type {Running[]} */
  const running = tasks.filter((t) => t.state === "running").map((t) => ({ id: num(t.id), title: String(t.title || ""), age: "", mark: "running" }));
  /** @type {NowData} */
  const nowData = { state, since, slots: { used: num(agent.slots_held), total: num(agent.max_parallel) } };
  if (agent.acting_mode && agent.mode && agent.acting_mode !== agent.mode) nowData.acting = { mode: agent.acting_mode, configured: agent.mode };
  if (running.length) nowData.running = running;
  const reason = held.find((h) => typeof h.next === "string" && h.next);
  if (reason) nowData.held = { reason: String(reason.reason || ""), label: "Run in the terminal", command: String(reason.next) };
  /** @type {Task[]} */
  const taskRows = tasks.map((t) => {
    /** @type {Task} */
    const row = { id: num(t.id), state: String(t.state || ""), title: String(t.title || ""), age: "" };
    if (t.state === "ready" && heldIds.has(t.id)) row.held = true;
    return row;
  });
  const timeline = { days: [{ label: NOT_AVAILABLE, entries: [] }] };

  // Profile: the profile read; the stats from the agents read; memory (G-37)
  const profiled = profileOf(input.profile, states, memory.profileError);
  /** @type {MemoryData} */
  const memoryData = { items: [{ tomb: NOT_AVAILABLE }] };

  // Settings: Mode, Model (with the consent), Autonomous work
  const modelled = modelOf(agent, answer, memory.chosen, input.canConsent);

  /** @type {DrawerModel} */
  const drawer = {
    state: "ready", agent: head, tab,
    now: { needs, now: nowData, tasks: taskRows, timeline },
    chat: chatOf(name, input.conversation, listOf(memory.unsent)),
    profile: { profile: profiled.profile, stats: statsOf(agent), memory: memoryData },
    settings: { mode: modeOf(agent, memory.settingsError), model: modelled.model, autonomy: autonomyOf(agent, input.projectName || project) },
  };
  return { drawer, consent: modelled.consent, profile: profiled.drawn };
}
