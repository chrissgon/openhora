// @ts-check
// The chrome's models: what the frame's blocks are given (the top bar, the left list with its Rooms and Places tabs and its counters, the follow bar, the
// agent rail, the decision toasts, the world controls and the phone shell), built from the service's answers. Pure: no document, no client, no storage;
// every input is an answer as the service gave it (or null while it is not read) and the page's own memory (the chosen project, the list's tab, search and
// filters, the closed toasts), and every output is the model of one block's `set`. The shell (`js/app/main.js`) and the mounts call it on each reload.
//
// Grounding (D-4 of the interface plan): a part whose read the service lacks draws its block's empty, loading or "not available" form, never invented data.
// The reads of the routes the service does not have yet (the mock rule of api.js) are drawn when they answered: the doing-now activity line (G-24), the
// channel rows in Places (G-9), the credential meters (G-20), the live figure (G-19), the agents' state words (G-21) and the areas (G-1). When such a read
// is missing or failed (an older service answers 404), each part falls back to what v1 drew: no activity line, no channel row, no meter, no live figure,
// the state words derived here from `status` and `agents` by activity REQ-42's precedence, and the agents' packs as their areas. The editor stays not
// offered (`controls.canEdit` false): the layout read answers (G-27), but the page has no editor mount yet.

import { agentHash, controlHash, objectHash, OBJECT_RULES } from "../routes.js";
import { channelName, openDelivery } from "./delivery.js";
import { CANNOT_BE_READ, NOTHING_WORD, failureOf, rowState } from "./panel-state.js";

/**
 * @typedef {import("../../blocks/left-list-model.js").Agent} ListAgent
 * @typedef {import("../../blocks/left-list-model.js").AgentState} AgentState
 * @typedef {import("../../blocks/left-list-model.js").Area} ListArea
 * @typedef {import("../../blocks/left-list-model.js").Place} Place
 * @typedef {import("../../blocks/left-list-model.js").Project} ListProject
 * @typedef {import("../../blocks/left-list-model.js").Tab} Tab
 * @typedef {import("../../blocks/left-list.js").ListModel} ListModel
 * @typedef {import("../../blocks/follow-bar-model.js").FollowModel} FollowModel
 * @typedef {import("../../blocks/follow-bar-model.js").Step} Step
 * @typedef {import("../../blocks/follow-bar-model.js").StepState} StepState
 * @typedef {import("../../blocks/agent-rail-model.js").RailAgent} RailAgent
 * @typedef {import("../../blocks/toasts-model.js").ToastItem} ToastItem
 * @typedef {import("../../blocks/spend-model.js").Credential} Credential
 * @typedef {import("../../blocks/settings.js").SettingsValues} SettingsValues
 * @typedef {Pick<SettingsValues, "mode" | "bubbles" | "daylight" | "sound" | "seasons" | "storage">} PrefValues
 * @typedef {Parameters<ReturnType<typeof import("../../blocks/topbar.js").createTopBar>["set"]>[0]} TopModel
 * @typedef {Parameters<ReturnType<typeof import("../../blocks/agent-rail.js").createAgentRail>["set"]>[0]} RailModel
 * @typedef {Parameters<ReturnType<typeof import("../../blocks/toasts.js").createToasts>["set"]>[0]} ToastsModel
 * @typedef {Parameters<ReturnType<typeof import("../../blocks/phone-shell.js").createPhoneShell>["set"]>[0]} PhoneModel
 * @typedef {{ usdRecorded: number, usdReserved: number, runs: number, read: boolean, unpriced: boolean, left?: boolean }} SpendToday
 * @typedef {SpendToday & { every: boolean }} SpendDay the day the spend button says without a credential: the chosen project's, or every project's
 * @typedef {{ top: TopModel, list: ListModel, follow: FollowModel, rail: RailModel, toasts: ToastsModel, controls: { canEdit: boolean }, phone: PhoneModel,
 *   spend: SpendToday }} ChromeModel
 */

/**
 * The service's answers, as far as the chrome reads them (`api.projects`, `api.status`, `api.agents`, `api.pending`, `api.costs`). Every field is optional:
 * an older or a newer service may leave one out, and a missing field reads as nothing.
 * @typedef {{ id: string, name?: string, config?: { accepted?: boolean } | null, open_pending?: number, running_tasks?: number[],
 *   problem?: string, message?: string }} ProjectEntry `problem`: the service cannot read the project, and `message` is its sentence of it
 * @typedef {{ projects?: ProjectEntry[] }} ProjectsAnswer
 * @typedef {{ id: number, title?: string, agent?: string | null, state?: string, nothing_code?: string | null, waiting_for?: unknown[] }} TaskRow
 * @typedef {{ id: number, title?: string, state?: string, nothing_code?: string | null, routing?: unknown, tasks?: TaskRow[] }} RequestRow
 * @typedef {{ task_id?: number, agent?: string | null, reason?: string }} HeldRow
 * @typedef {{ id: number, kind?: string, agent?: string | null, created_at?: string }} PendingRow
 * @typedef {{ requests?: RequestRow[], pending?: PendingRow[], held?: HeldRow[] }} StatusAnswer
 * @typedef {{ name: string, pack?: string | null, enabled?: boolean, acting_mode?: string | null, queued?: number, max_runs_per_day?: number,
 *   max_usd_per_day?: number, runs_today?: number, usd_today?: number, usd_recorded?: number, usd_reserved?: number, runs_total_today?: number,
 *   caps_in_use?: { runs?: boolean, spend?: boolean }, max_parallel?: number }} AgentRow
 * @typedef {{ agents?: AgentRow[] }} AgentsAnswer
 * @typedef {{ pending?: PendingRow[] }} PendingAnswer
 * @typedef {{ agent?: string | null, usd_recorded?: number, usd_reserved?: number, runs_total_today?: number, runs_today?: number, runs_without_cost?: number }} CapRow
 * @typedef {{ caps?: CapRow[], rows?: unknown[] }} CostsAnswer
 * @typedef {{ agent?: string, state?: string }} StateRow
 * @typedef {{ agents?: StateRow[] }} AgentStatesAnswer
 * @typedef {{ id?: number, at?: string, agent?: string, kind?: string, target?: string | null }} StepEvent
 * @typedef {{ events?: StepEvent[] }} DoingNowAnswer
 * @typedef {{ platform?: string }} PlatformRow
 * @typedef {{ platforms?: PlatformRow[] }} PlatformsAnswer
 * @typedef {{ reference?: string, billing?: string, limit?: { unit?: string, value?: number } | null, runs_counted?: number, usd_recorded?: number,
 *   usd_reserved?: number }} CredentialRow
 * @typedef {{ credentials?: CredentialRow[] }} CredentialsAnswer
 * @typedef {{ tokens_per_minute?: number, usd_per_minute?: number, not_counted?: number, live?: null }} LiveAnswer
 * @typedef {{ area?: string, agent?: string }} AreaRow
 * @typedef {{ areas?: AreaRow[], language?: string }} ConfigAnswer
 * @typedef {{ now?: string, offset_minutes?: number, zone?: string }} ClockAnswer
 * @typedef {{ day?: string, lines?: Record<string, unknown>[] }} FeedDayAnswer
 */

/**
 * One project's answers. A read not made yet is left out (or null); `notAccepted` is set when a read of the project answered 412. The reads of the routes
 * the service does not have yet (G-1, G-9, G-15, G-19, G-20, G-21, G-24) are left out while they are not read or failed.
 * @typedef {{ status?: StatusAnswer | null, agents?: AgentsAnswer | null, agentsError?: { status: number, message: string } | null, pending?: PendingAnswer | null, costs?: CostsAnswer | null, notAccepted?: boolean,
 *   agentStates?: AgentStatesAnswer | null, doingNow?: DoingNowAnswer | null, platforms?: PlatformsAnswer | null, credentials?: CredentialsAnswer | null,
 *   live?: LiveAnswer | null, configRead?: ConfigAnswer | null, clock?: ClockAnswer | null, feedDay?: FeedDayAnswer | null }} ProjectReads
 */

/**
 * The page's own memory the chrome needs, kept by the shell for the session (agents REQ-86, ASSUMPTION-6: in memory, never in storage).
 * `selected`: the service name of the agent whose drawer is open (the route's agent). `follow`: the request the person chose to follow in the chosen project. `baseline`: the decision keys (`decisionKey`) open when the page loaded, which
 * raise no toast (decisions NFR-4: a toast is a decision that opened after the page loaded). `closed`: the decision keys whose toast the person closed.
 * `group`: the project whose group is open in the list's accordion (agents REQ-58), null for none; not given, the chosen project's.
 * @typedef {{ tab?: Tab, query?: string, stateFilters?: string[], projectFilters?: string[], group?: string | null, open?: boolean, selected?: string | null, inboxOpen?: boolean,
 *   follow?: number | null, baseline?: Iterable<string>, closed?: Iterable<string>, shifted?: boolean }} ChromeMemory
 */

/**
 * @typedef {{ projects: ProjectsAnswer | null, reads?: Record<string, ProjectReads>, chosen?: string | null, city?: boolean, unreachable?: boolean, memory?: ChromeMemory, prefs: PrefValues }} ChromeInput
 */

/** The planning agent's service name: the reception (agents REQ-6, REQ-85). A task, a request or a decision with no agent is the reception's. */
export const PLANNING = "planning";

/** The phone bar's title away from a project. */
export const CITY_TITLE = "City";

/** What the page says in place of a project's agents when their read failed. */
export const AGENTS_FAILED = "The agents could not be read.";
/** The reception's row name (agents REQ-85) and its room's key (the board route's id, `routes.js` OBJECT_RULES.board). */
export const RECEPTION = Object.freeze({ name: "Reception", key: "reception" });

/**
 * The held reasons that only make a ready task wait its turn (activity REQ-42 (5)); any other held reason holds it (REQ-42 (4)). The dispatcher's closed
 * list (`runtime/dispatcher.py` REASONS), as today's page reads it (`js/model.js` TURN_REASONS, deleted at the switch).
 */
export const TURN_REASONS = Object.freeze(["agent at max_parallel", "project at max_running", "artifact in use", "a code task of the request runs",
  "could not start, tried again shortly"]);

/** The request states that close a request (`js/model.js` FINAL): a closed request is never followed. */
const FINAL = new Set(["done", "cancelled"]);

/**
 * The rooms every building holds besides one per area (decisions REQ-2): the Reception, the Archive, the control room and the shared break room.
 */
export const FIXED_ROOMS = 4;

/** @param {unknown} n @returns {number} */
const num = (n) => (typeof n === "number" && Number.isFinite(n) ? n : 0);
/** @template T @param {T[] | null | undefined} list @returns {T[]} */
const listOf = (list) => (Array.isArray(list) ? list : []);
/** @param {{ agent?: string | null } | null | undefined} row */
const ownerOf = (row) => (row && typeof row.agent === "string" && row.agent ? row.agent : PLANNING);

/**
 * The key of a decision across projects: decision ids are numbered per project, so a toast, a baseline and a closed set name both.
 * @param {string} project @param {number} id
 */
export function decisionKey(project, id) {
  return `${project}/${id}`;
}

/**
 * The area an agent stands in: the reception's room for the planning agent; for any other, its area in the configuration read (G-1) when that read
 * answered and names the agent, else its pack, its key as the service gives it and its name in the office's words ("social-media" → "Social media").
 * @param {{ name: string, pack?: string | null }} agent
 * @param {ConfigAnswer | null} [config] the configuration read, when it answered
 * @returns {{ key: string, name: string, reception: boolean }}
 */
export function areaOf(agent, config = null) {
  if (agent.name === PLANNING) return { key: RECEPTION.key, name: RECEPTION.name, reception: true };
  const configured = listOf(config && config.areas).find((a) => a.agent === agent.name && typeof a.area === "string" && a.area);
  const key = configured ? String(configured.area) : typeof agent.pack === "string" && agent.pack ? agent.pack : agent.name;
  const words = key.replace(/[-_]+/g, " ").trim();
  return { key, name: words ? words.charAt(0).toUpperCase() + words.slice(1) : key, reception: false };
}

/** The name an agent's row and step show: "Reception" for the planning agent, else the service's name as it came. @param {string} name */
export function shownName(name) {
  return name === PLANNING ? RECEPTION.name : name;
}

/** Every task row of a status answer, with its request's id. @param {StatusAnswer | null | undefined} status */
function tasksOf(status) {
  /** @type {(TaskRow & { requestId: number })[]} */
  const out = [];
  for (const request of listOf(status && status.requests)) {
    for (const task of listOf(request.tasks)) out.push({ ...task, requestId: request.id });
  }
  return out;
}

/** The open decisions of a project: the `pending` read when it was made, else the `status` read's. @param {ProjectReads | undefined} reads */
function openDecisions(reads) {
  if (reads && reads.pending && Array.isArray(reads.pending.pending)) return reads.pending.pending;
  return listOf(reads && reads.status && reads.status.pending);
}

/**
 * Whether an agent has reached a daily cap it counts against (spend REQ-4): its runs over `max_runs_per_day`, or its dollars over `max_usd_per_day`, each
 * only when that meter is in use for the project. A reached cap keeps its ready tasks from starting (activity REQ-42 (4)).
 * @param {AgentRow} agent
 */
function capReached(agent) {
  const use = agent.caps_in_use || {};
  const runsCap = num(agent.max_runs_per_day);
  const usdCap = num(agent.max_usd_per_day);
  return (use.runs !== false && runsCap > 0 && num(agent.runs_today) >= runsCap) || (use.spend !== false && usdCap > 0 && num(agent.usd_today) >= usdCap);
}

/** The state words the live state read (G-21) may give that the list draws. */
const STATE_WORDS = new Set(["working", "waiting", "queued", "held", "idle", "off"]);

/**
 * Each agent's state word: the live state read's (G-21) when it answered and gives the agent a word the list draws; else, by activity REQ-42's closed
 * precedence over what `status` and `agents` say (v1): (1) working, a
 * task of the agent runs (for the reception also a request that runs or is being routed); (2) off, the agent is not enabled or its acting mode is
 * `stopped`; (3) waiting, it has an open decision; (4) held, a ready task of it is held for a reason that is not a turn reason, or its daily cap is reached,
 * and none of its ready tasks is free to start; (5) queued, a task of it is ready and waits its turn, or is planned and waits on a dependency, or the agents
 * read counts a queued task; (6) idle. A project whose configuration is not accepted gives every agent "not-accepted" (agents REQ-4); agents not read give
 * nothing.
 * @param {ProjectReads | undefined} reads
 * @param {boolean} accepted
 * @returns {Map<string, AgentState>}
 */
export function agentStates(reads, accepted = true) {
  /** @type {Map<string, AgentState>} */
  const out = new Map();
  const agents = listOf(reads && reads.agents && reads.agents.agents);
  const status = reads ? reads.status : null;
  const tasks = tasksOf(status);
  const decisions = openDecisions(reads);
  const held = listOf(status && status.held);
  /** @type {Map<string, AgentState>} */
  const live = new Map();
  for (const row of listOf(reads && reads.agentStates && reads.agentStates.agents)) {
    if (typeof row.agent === "string" && STATE_WORDS.has(String(row.state))) live.set(row.agent, /** @type {AgentState} */ (row.state));
  }
  for (const agent of agents) {
    if (!accepted) { out.set(agent.name, "not-accepted"); continue; }
    const read = live.get(agent.name);
    if (read) { out.set(agent.name, read); continue; }
    const own = tasks.filter((t) => ownerOf(t) === agent.name);
    const routing = agent.name === PLANNING && listOf(status && status.requests).some((r) => r.state === "running" || Boolean(r.routing));
    if (routing || own.some((t) => t.state === "running")) { out.set(agent.name, "working"); continue; }
    if (agent.enabled === false || agent.acting_mode === "stopped") { out.set(agent.name, "off"); continue; }
    if (decisions.some((d) => ownerOf(d) === agent.name)) { out.set(agent.name, "waiting"); continue; }
    const ready = own.filter((t) => t.state === "ready");
    const heldIds = new Set(held.filter((h) => ownerOf(h) === agent.name && !TURN_REASONS.includes(String(h.reason))).map((h) => h.task_id));
    const free = capReached(agent) ? [] : ready.filter((t) => !heldIds.has(t.id));
    if ((heldIds.size > 0 || (capReached(agent) && ready.length > 0)) && free.length === 0) { out.set(agent.name, "held"); continue; }
    const planned = own.some((t) => t.state === "planned" && listOf(t.waiting_for).length > 0);
    if (free.length > 0 || planned || num(agent.queued) > 0) { out.set(agent.name, "queued"); continue; }
    out.set(agent.name, "idle");
  }
  return out;
}

/**
 * Whether a project's configuration is accepted: the projects list says so, and no read of it answered 412.
 * @param {ProjectEntry} entry @param {ProjectReads | undefined} reads
 */
export function isAccepted(entry, reads) {
  return Boolean(entry.config && entry.config.accepted) && !(reads && reads.notAccepted);
}

/**
 * The places of a project, in the boards' order (world-layout REQ-72, agents REQ-78): Instructions, Held files, Routines, Videos, Reminders, the board of
 * each room (the Reception first, then each area by its room's name), the Archive, the Control room and each channel by its platform (the platforms
 * read, G-9; while it is not read, or on a service without it, the messaging apps the service says it runs). A channel whose app is not delivering carries `warn`. No row per source (the Archive's panel lists them, REQ-72). A board whose area key, or a channel whose platform,
 * fails its route's rule gets no row, since it has no route.
 * @param {{ key: string, name: string }[]} areas the project's areas, the reception's room excluded, in their order
 * @param {PlatformsAnswer | null} [platforms] the platforms read, when it answered
 * @param {unknown} [messaging] the `messaging` of `GET /projects`
 * @returns {Place[]}
 */
export function placesOf(areas, platforms = null, messaging = null) {
  /** @type {Place[]} */
  const places = [
    { key: "instructions", name: "Instructions", icon: "file-text" }, { key: "held-files", name: "Held files", icon: "lock" },
    { key: "routines", name: "Routines", icon: "repeat" }, { key: "videos", name: "Videos", icon: "video" }, { key: "reminders", name: "Reminders", icon: "bell" },
    { key: `board-${RECEPTION.key}`, name: `${RECEPTION.name} board`, icon: "layout-dashboard" },
  ];
  for (const area of areas) {
    if (OBJECT_RULES.board(area.key)) places.push({ key: `board-${area.key}`, name: `${area.name} board`, icon: "layout-dashboard" });
  }
  places.push({ key: "archive", name: "Archive", icon: "archive" }, { key: "control", name: "Control room", icon: "sliders-horizontal" });
  const running = /** @type {Array<{ platform?: unknown } | null | undefined>} */ (Array.isArray(messaging) ? messaging : [messaging]);
  for (const row of platforms ? listOf(platforms.platforms) : running) {
    const platform = row && typeof row.platform === "string" ? row.platform : "";
    if (!OBJECT_RULES.channel(platform)) continue;
    places.push({ key: `channel-${platform}`, name: channelName(platform), icon: "message-square", ...(platforms ? {} : { unread: true }), ...(openDelivery(messaging, platform).length ? { warn: true } : {}) });
  }
  return places;
}

/**
 * The route a Places row opens (agents REQ-78: exactly the route its world object opens), or null for a key no row of `placesOf` gives.
 * @param {string} project @param {string} key
 * @returns {string | null}
 */
export function placeHash(project, key) {
  if (key === "control") return controlHash(project);
  if (key === "archive") return objectHash(project, "archive", "sources");
  if (key.startsWith("channel-")) {
    const platform = key.slice("channel-".length);
    return OBJECT_RULES.channel(platform) ? objectHash(project, "channel", platform) : null;
  }
  if (key.startsWith("board-")) {
    const area = key.slice("board-".length);
    return OBJECT_RULES.board(area) ? objectHash(project, "board", area) : null;
  }
  if (key === "instructions" || key === "held-files" || key === "routines" || key === "videos" || key === "reminders") return objectHash(project, key, "project");
  return null;
}

/**
 * The agents of a project grouped by area, in the order the service gave them (agents REQ-11: the configuration's order): the reception's room first, then
 * each area in the order its first agent comes.
 * @param {AgentRow[]} agents
 * @param {ConfigAnswer | null} [config] the configuration read, when it answered (G-1: the agents' areas)
 * @returns {{ key: string, name: string, reception: boolean, agents: AgentRow[] }[]}
 */
export function areasOf(agents, config = null) {
  /** @type {Map<string, { key: string, name: string, reception: boolean, agents: AgentRow[] }>} */
  const rooms = new Map();
  const ordered = [...agents.filter((a) => a.name === PLANNING), ...agents.filter((a) => a.name !== PLANNING)];
  for (const agent of ordered) {
    const area = areaOf(agent, config);
    const room = rooms.get(area.key) || { ...area, agents: [] };
    room.agents.push(agent);
    rooms.set(area.key, room);
  }
  return [...rooms.values()];
}

/** The words of the doing-now read's step kinds (agents REQ-51's closed list, as the world's bubble names them); a kind outside it reads as "working". */
export const STEP_WORDS = Object.freeze({ looking_up: "looking up", reading: "reading", writing: "writing", running_check: "running a check",
  asking_colleague: "asking a colleague", waiting_reply: "waiting for a reply", reviewing: "reviewing", working: "working" });

/**
 * Each agent's newest step of the day from the doing-now read (G-24): its kind in words ("running a check") and its target. Empty while the read is missing.
 * @param {ProjectReads | undefined | null} reads
 * @returns {Map<string, { word: string, target: string }>}
 */
export function newestSteps(reads) {
  /** @type {Map<string, { word: string, target: string, id: number }>} */
  const out = new Map();
  for (const event of listOf(reads && reads.doingNow && reads.doingNow.events)) {
    if (typeof event.agent !== "string" || typeof event.kind !== "string") continue;
    const id = num(event.id);
    const had = out.get(event.agent);
    if (had && had.id > id) continue;
    const word = /** @type {Record<string, string>} */ (STEP_WORDS)[event.kind] || "working";
    out.set(event.agent, { word, target: typeof event.target === "string" ? event.target : "", id });
  }
  return new Map([...out].map(([agent, step]) => [agent, { word: step.word, target: step.target }]));
}

/**
 * A project's rows of the left list: its areas with their agents (state, decisions, the runs meter when the runs cap is in use) and its places. The agent's
 * `id` is its service name (the route's and the look's key); its `name` the row's word. A working agent's row shows its newest step (the doing-now read,
 * G-24) in place of the state word; none while that read is missing.
 * @param {ProjectEntry} entry @param {ProjectReads | undefined} reads @param {unknown} [messaging] the service's bridges, the same for every project
 * @returns {ListProject}
 */
export function listProjectOf(entry, reads, messaging = null) {
  const name = entry.name || entry.id;
  const agents = listOf(reads && reads.agents && reads.agents.agents);
  if (entry.problem) return { id: entry.id, name, note: entry.message || CANNOT_BE_READ };
  if (!reads || !reads.agents) return { id: entry.id, name };
  const states = agentStates(reads, isAccepted(entry, reads));
  const decisions = openDecisions(reads);
  const rooms = areasOf(agents, reads.configRead || null);
  const steps = newestSteps(reads);
  /** @type {ListArea[]} */
  const areas = rooms.map((room) => ({
    name: room.name,
    agents: room.agents.map((agent) => {
      /** @type {ListAgent} */
      const row = { name: shownName(agent.name), id: agent.name, state: states.get(agent.name) || "idle",
        decisions: decisions.filter((d) => ownerOf(d) === agent.name).length };
      if (room.reception) row.reception = true;
      const step = steps.get(agent.name);
      if (step && row.state === "working") row.activity = step.target ? `${step.word} ${step.target}` : step.word;
      const cap = num(agent.max_runs_per_day);
      if ((agent.caps_in_use || {}).runs !== false && cap > 0) { row.runs = num(agent.runs_today); row.cap = cap; }
      return row;
    }),
  }));
  return { id: entry.id, name, areas, places: placesOf(rooms.filter((r) => !r.reception), reads.platforms || null, messaging) };
}

/**
 * The counters of the list's header for the chosen project (decisions REQ-2, REQ-3): rooms (one per area and the four fixed rooms), agents, and the agents
 * working; each null while the agents are not read (agents REQ-84: "loading").
 * @param {ProjectReads | undefined} reads @param {boolean} accepted
 * @returns {import("../../blocks/left-list-model.js").Counters}
 */
export function countersOf(reads, accepted) {
  if (!reads || !reads.agents) return { rooms: null, agents: null, working: null };
  const agents = listOf(reads.agents.agents);
  const areas = areasOf(agents, reads.configRead || null).filter((r) => !r.reception).length;
  const states = agentStates(reads, accepted);
  return { rooms: areas + FIXED_ROOMS, agents: agents.length, working: [...states.values()].filter((s) => s === "working").length };
}

/**
 * The open decisions waiting for the person over every accepted project (the inbox counter, decisions REQ-4): each project's `pending` read when made, else
 * its `open_pending` from the projects list; "loading" while the projects list is not read.
 * @param {ProjectsAnswer | null} projects @param {Record<string, ProjectReads>} reads
 * @returns {{ state: "ready" | "loading", count: number }}
 */
export function inboxOf(projects, reads) {
  if (!projects) return { state: "loading", count: 0 };
  let count = 0;
  for (const entry of listOf(projects.projects)) {
    const own = reads[entry.id];
    if (!isAccepted(entry, own)) continue;
    count += own && own.pending && Array.isArray(own.pending.pending) ? own.pending.pending.length : num(entry.open_pending);
  }
  return { state: "ready", count };
}

/**
 * The day's spend over every accepted project (`only`: that project alone), from each agent's figures of today (the `costs` read's caps when made, else
 * the `agents` read): what was recorded, what is reserved for runs whose cost is not recorded yet, and the runs. `unpriced`: some run has no cost in that
 * amount (a run that counts against a cap of runs, or one with no cost recorded). `read` is false while the figures of a project are not had: not read, a
 * row without them (the service leaves them out when it cannot compute the day), or no accepted project to read. `left`: a listed project is left out of
 * the sum over every project, because its settings are not accepted.
 * @param {ProjectsAnswer | null} projects @param {Record<string, ProjectReads>} reads @param {string | null} [only]
 * @returns {SpendToday}
 */
export function spendOf(projects, reads, only) {
  let usdRecorded = 0;
  let usdReserved = 0;
  let runs = 0;
  let unpriced = false;
  let read = Boolean(projects);
  const listed = listOf(projects && projects.projects);
  const counted = listed.filter((entry) => (only === undefined || entry.id === only) && isAccepted(entry, reads[entry.id]));
  if (!counted.length && (listed.length || only !== undefined)) read = false;
  for (const entry of counted) {
    const own = reads[entry.id];
    const costs = own && own.costs && Array.isArray(own.costs.caps) ? own.costs : null;
    /** @type {CapRow[] | null} */
    const rows = costs ? costs.caps || [] : own && own.agents ? listOf(own.agents.agents) : null;
    if (!rows || (costs && !rows.length && listOf(costs.rows).length)) { read = false; continue; }
    for (const row of rows) {
      if (typeof row.runs_total_today !== "number") read = false;
      if (num(row.runs_today) > 0 || num(row.runs_without_cost) > 0) unpriced = true;
      usdRecorded += num(row.usd_recorded);
      usdReserved += num(row.usd_reserved);
      runs += num(row.runs_total_today);
    }
  }
  // only the float noise of the sum is cut: a cost under half a cent stays above nothing (the button says "less than $0.01")
  const sum = (/** @type {number} */ usd) => Math.round(usd * 1e6) / 1e6;
  const left = only === undefined && counted.length < listed.length;
  return { usdRecorded: sum(usdRecorded), usdReserved: sum(usdReserved), runs, read, unpriced, ...(left ? { left } : {}) };
}

/**
 * The credential meters of the chosen project (the credentials read, G-20): each credential by its reference, metered in dollars or in runs by its limit's
 * unit (a credential with no limit by its billing: metered in dollars, a subscription in runs), with no limit when none is set. Empty while the read is
 * missing.
 * @param {ProjectReads | undefined | null} reads
 * @returns {Credential[]}
 */
export function credentialsOf(reads) {
  /** @type {Credential[]} */
  const out = [];
  for (const row of listOf(reads && reads.credentials && reads.credentials.credentials)) {
    if (typeof row.reference !== "string" || !row.reference) continue;
    const limit = row.limit && typeof row.limit.value === "number" ? row.limit : null;
    const unit = limit ? (limit.unit === "usd" ? "usd" : "runs") : row.billing === "metered" ? "usd" : "runs";
    out.push({ name: row.reference, unit, usdRecorded: num(row.usd_recorded), usdReserved: num(row.usd_reserved), runs: num(row.runs_counted),
      limit: limit ? num(limit.value) : null });
  }
  return out;
}

/**
 * The live figure of the chosen project (the live registry read, G-19): dollars and tokens a minute over its window, and the running runs it does not
 * count. Null, and none counted, while the read is missing or nothing runs (`live: null`).
 * @param {ProjectReads | undefined | null} reads
 * @returns {{ live: { usdPerMin: number, tokPerMin: number } | null, notLive: number }}
 */
export function liveOf(reads) {
  const live = reads && reads.live;
  if (!live || !("tokens_per_minute" in live)) return { live: null, notLive: 0 };
  return { live: { usdPerMin: num(live.usd_per_minute), tokPerMin: num(live.tokens_per_minute) }, notLive: num(live.not_counted) };
}

/**
 * The open requests of a status answer, newest first.
 * @param {StatusAnswer | null | undefined} status
 */
export function openRequests(status) {
  return listOf(status && status.requests).filter((r) => !FINAL.has(String(r.state))).sort((a, b) => b.id - a.id);
}

/**
 * The tracked request (decisions REQ-10): the person's choice while that request is open, else the newest open request that has a running task or is being
 * routed, else the newest open request, else none.
 * @param {StatusAnswer | null | undefined} status @param {number | null | undefined} choice
 * @returns {RequestRow | null}
 */
export function trackedRequest(status, choice) {
  const open = openRequests(status);
  if (!open.length) return null;
  const chosen = typeof choice === "number" ? open.find((r) => r.id === choice) : undefined;
  if (chosen) return chosen;
  return open.find((r) => listOf(r.tasks).some((t) => t.state === "running") || Boolean(r.routing)) || open[0];
}

/**
 * The request the follow bar's previous (-1) or next (1) control chooses (decisions REQ-11): the one before or after the tracked one in the newest-first
 * list, round; null when none is open.
 * @param {StatusAnswer | null | undefined} status @param {number | null | undefined} current @param {1 | -1} delta
 * @returns {number | null}
 */
export function nextRequest(status, current, delta) {
  const open = openRequests(status);
  if (!open.length) return null;
  const at = open.findIndex((r) => r.id === current);
  return open[at < 0 ? 0 : (at + delta + open.length) % open.length].id;
}

/** A task's state in the follow bar's closed list: done, running, waiting (for the person) and failed as they came, a task with nothing to do `nothing`, every other state ready. @param {TaskRow} task @returns {StepState} */
function stepState(task) {
  const state = task.state;
  if (rowState(task) === NOTHING_WORD) return "nothing";
  return state === "done" || state === "running" || state === "waiting" || state === "failed" ? state : "ready";
}

/**
 * The follow bar (decisions REQ-9 to REQ-12): the tracked request of the chosen project, how many are open, every step oldest first with its agent's room
 * and state, and the rooms of its running steps (each room once, in the steps' order). No request: the bar is hidden.
 * @param {ProjectReads | undefined} reads @param {number | null | undefined} choice @param {boolean} accepted
 * @returns {FollowModel}
 */
export function followOf(reads, choice, accepted = true) {
  const status = reads ? reads.status : null;
  const request = trackedRequest(status, choice);
  if (!request) return { request: null, open: 0, steps: [], now: [] };
  const agents = listOf(reads && reads.agents && reads.agents.agents);
  const states = agentStates(reads, accepted);
  const steps = [...listOf(request.tasks)].sort((a, b) => a.id - b.id).map((task) => {
    const owner = ownerOf(task);
    const row = agents.find((a) => a.name === owner) || { name: owner };
    const state = states.get(owner);
    /** @type {Step} */
    const step = { id: task.id, title: task.title || `#${task.id}`, agent: shownName(owner), room: areaOf(row, (reads && reads.configRead) || null).name, state: stepState(task),
      agentState: state === "working" ? "working" : state === "waiting" ? "waiting" : "idle" };
    return step;
  });
  const now = [...new Set(steps.filter((s) => s.state === "running").map((s) => s.room))];
  return { request: { id: request.id, title: request.title || `Request ${request.id}` }, open: openRequests(status).length, steps, now };
}

/**
 * The agent rail of the chosen project (UB-21): each agent in the list's order with its room, its area (none for the reception), its state, the oldest task
 * it runs and how many more it runs, its open decisions and, while it works, its newest step (the doing-now read, G-24; none while that read is missing).
 * `agents` is null while the agents are not read;
 * `accepted: false` draws every mark "not accepted"; `statesRead` is false while the status is not read.
 * @param {ProjectEntry} entry @param {ProjectReads | undefined} reads @param {string | null} selected
 * @returns {RailModel}
 */
export function railOf(entry, reads, selected = null) {
  const accepted = isAccepted(entry, reads);
  const project = entry.name || entry.id;
  if (!reads || !reads.agents) return { project, agents: null, accepted, statesRead: false, selected };
  const states = agentStates(reads, true);
  const tasks = tasksOf(reads.status);
  const decisions = openDecisions(reads);
  const steps = newestSteps(reads);
  /** @type {RailAgent[]} */
  const agents = [];
  for (const room of areasOf(listOf(reads.agents.agents), reads.configRead || null)) {
    for (const agent of room.agents) {
      const running = tasks.filter((t) => ownerOf(t) === agent.name && t.state === "running").sort((a, b) => a.id - b.id);
      const state = states.get(agent.name);
      /** @type {RailAgent} */
      const row = { id: agent.name, room: room.key, state: state === "not-accepted" || state === "loading" ? "idle" : state,
        task: running.length ? { id: running[0].id, number: running[0].id, title: running[0].title || `#${running[0].id}` } : null,
        moreTasks: Math.max(0, running.length - 1), decisions: decisions.filter((d) => ownerOf(d) === agent.name).length };
      if (!room.reception) row.area = room.name;
      const step = steps.get(agent.name);
      if (step && state === "working") row.step = step.target ? { word: step.word, target: step.target } : { word: step.word };
      agents.push(row);
    }
  }
  return { project, agents, accepted, statesRead: Boolean(reads.status), selected };
}

/**
 * The decision toasts (UB-06, decisions NFR-4): the open decisions of every accepted project that opened after the page loaded (not in `baseline`) and
 * that the person has not closed (not in `closed`), each with its project's name. The closed ones are left out here, by their key across projects, so the
 * block's own `closed` (decision ids alone) is given empty.
 * @param {ProjectsAnswer | null} projects @param {Record<string, ProjectReads>} reads
 * @param {{ baseline?: Iterable<string>, closed?: Iterable<string>, shifted?: boolean }} [memory]
 * @returns {ToastsModel}
 */
export function toastsOf(projects, reads, { baseline = [], closed = [], shifted = false } = {}) {
  const seen = new Set(baseline);
  const gone = new Set(closed);
  /** @type {ToastItem[]} */
  const items = [];
  for (const entry of listOf(projects && projects.projects)) {
    const own = reads[entry.id];
    if (!isAccepted(entry, own) || !own || !own.pending) continue;
    for (const d of listOf(own.pending.pending)) {
      const key = decisionKey(entry.id, d.id);
      if (seen.has(key) || gone.has(key)) continue;
      items.push({ id: d.id, project: entry.id, projectName: entry.name || entry.id, kind: d.kind || "", agent: ownerOf(d), createdAt: d.created_at || "" });
    }
  }
  return { items, closed: [], shifted };
}

/**
 * The decision keys open now over every project whose `pending` is read: the shell keeps the first answer's keys as the toasts' baseline.
 * @param {ProjectsAnswer | null} projects @param {Record<string, ProjectReads>} reads
 * @returns {string[]}
 */
export function decisionKeys(projects, reads) {
  /** @type {string[]} */
  const keys = [];
  for (const entry of listOf(projects && projects.projects)) {
    const own = reads[entry.id];
    for (const d of listOf(own && own.pending && own.pending.pending)) keys.push(decisionKey(entry.id, d.id));
  }
  return keys;
}

/**
 * The service name of the agent whose list row carries `shown` in a project (the list's `onAgent` and `onDecision` give the row's name): the reception's
 * row gives the planning agent. Null when the project's list has no such row.
 * @param {ListProject[]} projects the list's projects, as `chromeOf` built them @param {string} project @param {string} shown
 * @returns {string | null}
 */
export function agentIdOf(projects, project, shown) {
  const found = projects.find((p) => p.id === project);
  for (const area of (found && found.areas) || []) {
    const agent = area.agents.find((a) => a.name === shown);
    if (agent) return agent.id || agent.name;
  }
  return null;
}

/** The drawer route of a list row's agent, or null when the row is unknown. @param {ListProject[]} projects @param {string} project @param {string} shown */
export function agentRowHash(projects, project, shown) {
  const id = agentIdOf(projects, project, shown);
  return id ? agentHash(project, id) : null;
}

/**
 * Every part of the chrome from the answers and the page's memory. `unreachable`: the projects list was never read and its read failed. `top` and `phone` carry the chosen project's credential meters and live figure when
 * their reads answered (G-20, G-19), and none otherwise; `spend` holds the day's figures of every accepted project, for the shell. `controls.canEdit` is
 * false: the page has no editor mount yet, so the editor is not offered.
 * @param {ChromeInput} input
 * @returns {ChromeModel}
 */
export function chromeOf({ projects, reads = {}, chosen = null, city = false, unreachable = false, memory = {}, prefs }) {
  const entries = listOf(projects && projects.projects);
  const entry = entries.find((p) => p.id === chosen) || null;
  const own = entry ? reads[entry.id] : undefined;
  const accepted = entry ? isAccepted(entry, own) : true;
  const switcher = entries.map((p) => ({ id: p.id, name: p.name || p.id }));
  const selected = entry ? entry.id : null;
  const inbox = inboxOf(projects, reads);
  const credentials = entry && accepted ? credentialsOf(own) : [];
  const { live, notLive } = entry && accepted ? liveOf(own) : { live: null, notLive: 0 };
  /** @type {SettingsValues} */
  const settings = { ...prefs, lan: false, disabled: false };
  /** @type {SpendDay} */
  const day = { ...(city ? spendOf(projects, reads) : spendOf(projects, reads, selected)), every: city };
  /** @type {TopModel} */
  const top = { projects: switcher, selected, day, credentials, live, notLive, inbox, inboxOpen: Boolean(memory.inboxOpen), settings };
  const messaging = projects ? /** @type {{ messaging?: unknown }} */ (projects).messaging : null;
  const listProjects = entries.map((p) => listProjectOf(p, reads[p.id], messaging));
  const failed = entry && accepted && own && !own.agents && own.agentsError ? failureOf(own.agentsError, "", true) : null;
  /** @type {ListModel} */
  const list = {
    state: entry && !accepted ? "not-accepted" : failed || unreachable ? "failed" : !projects || (entry && (!own || !own.agents)) ? "loading" : "ready", open: memory.open !== false, tab: memory.tab || "rooms",
    query: memory.query || "", stateFilters: [...(memory.stateFilters || [])], projectFilters: [...(memory.projectFilters || [])],
    projects: listProjects, chosen: selected, ...(memory.group !== undefined ? { group: memory.group } : {}), counters: entry && accepted && !failed ? countersOf(own, accepted) : null,
    ...(entry && entry.problem ? { note: entry.message || CANNOT_BE_READ } : failed || unreachable ? { note: !failed || failed.kind === "failed" ? AGENTS_FAILED : failed.text } : {}),
    selected: memory.selected ? shownName(memory.selected) : null,
  };
  const follow = entry ? followOf(own, memory.follow, accepted) : followOf(undefined, null);
  const rail = entry ? railOf(entry, own, memory.selected || null)
    : { project: "", agents: [], accepted: true, statesRead: true, selected: null };
  const toasts = toastsOf(projects, reads, memory);
  /** @type {PhoneModel} */
  // away from a project (the city, the inbox) the phone's bar says "City" and names no project, whoever draws the shell last (the settings layer draws it too)
  const phone = { projects: switcher, selected: city ? null : selected, day, inbox, credentials, live, notLive, inboxOpen: Boolean(memory.inboxOpen), ...(city ? { title: CITY_TITLE } : {}) };
  return { top, list, follow, rail, toasts, controls: { canEdit: false }, phone, spend: spendOf(projects, reads) };
}

/**
 * The terminal toast's notice for the service's state (a notice about the whole service or project that tells the person to act outside the page), or null.
 * The service unreachable has the key "unreachable": on the computer it carries Try again and no address, on the phone the address and no Try again (the phone
 * polls each second). A project not accepted waits for the `next` command a 412 gave and is keyed by the project and that command, so a configuration changed
 * again is a new notice. A closed key gives null: the person closed it, and it stays closed until its state ends (`keptNotices`) or the page reloads.
 * @param {import("../mount/index.js").ServiceState} service
 * @param {{ project: string | null, layout: "desk" | "phone", address: string, closed?: Iterable<string> }} input
 * @returns {import("../../blocks/toasts-model.js").TerminalNotice | null}
 */
export function terminalNoticeOf(service, { project, layout, address, closed = [] }) {
  const gone = new Set(closed);
  /** @type {import("../../blocks/toasts-model.js").TerminalNotice | null} */
  let notice = null;
  if (service.state === "unreachable") {
    notice = { key: "unreachable", kind: "unreachable", address: layout === "phone" ? address : null, retry: layout !== "phone" };
  } else if (service.state === "not-accepted" && service.command && project) {
    notice = { key: `not-accepted\n${project}\n${service.command}`, kind: "not-accepted", command: service.command };
  }
  return notice && !gone.has(notice.key) ? notice : null;
}

/**
 * The notice of the oldest refusal that arrived where nobody was looking, or null: it names the text and the project, never the service's sentence, which
 * stays at the place. `id` is the agent's (chat, profile, memory) or the source's (description), and `name` the source's name where it is kept.
 * @param {{ key: string, place: string, project: string, id: string, order: number, name?: string | null } | null} late
 * @param {ProjectsAnswer | null} projects
 * @returns {import("../../blocks/toasts-model.js").LateNotice | null}
 */
export function lateNoticeOf(late, projects) {
  if (!late) return null;
  const { place, project, id } = late;
  const entry = listOf(projects && projects.projects).find((p) => p.id === project);
  const drawer = place === "chat" || place === "profile" || place === "memory";
  // the name as the decision toasts beside it write it
  const who = drawer ? shownName(id).replace(/^./, (first) => first.toUpperCase()) : "";
  const what = place === "profile" ? `the profile of ${who}` : place === "memory" ? `a memory of ${who}` : place === "instructions" ? "the instructions"
    : place === "description" ? `the description of ${late.name || id}` : place === "reminder" ? "the new reminder" : "the new routine";
  const hash = drawer ? agentHash(project, id) : place === "description" ? objectHash(project, "source", id)
    : objectHash(project, place === "routine" ? "routines" : place === "reminder" ? "reminders" : "instructions", "project");
  const name = (entry && entry.name) || project;
  return {
    key: `late\n${late.order}`, kind: "late", of: late.key, hash, agent: drawer ? id : null, tab: place === "chat" ? "Chat" : drawer ? "Profile" : null,
    title: place === "chat" ? "Your message did not go through" : place === "reminder" ? "Your reminder was not confirmed" : "Your text was not saved",
    sentence: place === "chat" ? `It was for ${who}, in ${name}. Open it to read why.` : `It is ${what}, in ${name}. Open it to read why.`,
  };
}

/**
 * The closed notice keys that still stand. "unreachable" is forgotten as soon as the service is no longer unreachable, so a later outage shows again; a
 * not-accepted key is forgotten as soon as its project is accepted (the list says so and no read answered 412), so a later 412 shows again. A project that
 * is not in the list (or a list not read yet) keeps its key. Switching to another project and back forgets nothing.
 * @param {Iterable<string>} closed
 * @param {{ service: import("../mount/index.js").ServiceState, projects: ProjectsAnswer | null, reads: Record<string, ProjectReads> }} input
 * @returns {Set<string>}
 */
export function keptNotices(closed, { service, projects, reads }) {
  const kept = new Set(/** @type {string[]} */ ([]));
  for (const key of closed) {
    if (key === "unreachable") {
      if (service.state === "unreachable") kept.add(key);
    } else if (key.startsWith("not-accepted\n")) {
      const id = key.split("\n")[1];
      const entry = listOf(projects && projects.projects).find((p) => p.id === id);
      if (!entry || !isAccepted(entry, reads[id])) kept.add(key);
    }
  }
  return kept;
}
