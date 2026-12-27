// @ts-check
// The left list's pure part (UB-04): the state words, the counters' and the rows' accessible names, the search and the filters, what the open tab
// shows and the empty state's words. No DOM: the block (left-list.js) draws what this returns.

/**
 * @typedef {"working" | "waiting" | "queued" | "held" | "idle" | "off" | "not-accepted" | "loading"} AgentState
 * @typedef {{ name: string, id?: string, state: AgentState, activity?: string | null, decisions?: number, runs?: number | null, cap?: number | null, reception?: boolean, inConfig?: boolean, role?: string }} Agent
 *   `id`: the agent's id as the service gives it, the key `agentLook` is called with (the inbox's and the toasts' key); the name when not given.
 *   `activity`: the newest step's words ("writing site/pricing.html"); none shows the state word. `inConfig: false`: an agent the configuration no longer
 *   lists (agents EDGE-5). `runs` and `cap`: the agent's meter ("runs 2 of 4"); none draws no meter.
 *   `role`: the word of the agent's area beside its name; the area's name when not given (agents REQ-2).
 * @typedef {{ name: string, agents: Agent[] }} Area
 * @typedef {{ key: string, name: string, icon?: string, logo?: string, warn?: boolean, unread?: boolean }} Place
 *   `unread`: a channel row without the platforms read; `icon`: a name of frame/icons.js; `logo`: a channel whose own logo the row shows (OPEN: drawn as an empty slot until the logos have a home).
 * @typedef {{ id: string, name: string, areas?: Area[], places?: Place[], note?: string }} Project `note`: the service's sentence of a project it cannot read
 * @typedef {"rooms" | "places"} Tab
 * @typedef {{ rooms: number | null, agents: number | null, working: number | null }} Counters
 * @typedef {{ project: Project, expanded: boolean, areas: Area[], places: Place[] }} Group
 */

/** The words of the live states (activity's code words, agents REQ-4). */
export const STATE_WORDS = Object.freeze({
  working: "working", waiting: "waiting for you", queued: "queued", held: "held", idle: "idle", off: "off", "not-accepted": "not accepted", loading: "loading",
});

/** The state filters, in the boards' order: the state's code word and the toggle's words. Rooms only. */
export const STATE_FILTERS = Object.freeze([
  Object.freeze(["waiting", "Waiting for you"]), Object.freeze(["working", "Working"]), Object.freeze(["held", "Held"]), Object.freeze(["off", "Off"]),
]);

/** The counters of the header, in order: the key, the icon and the word of one and of many (decisions REQ-1 to REQ-3). */
export const COUNTERS = Object.freeze([
  Object.freeze({ key: "rooms", icon: "building-2", one: "room", many: "rooms" }),
  Object.freeze({ key: "agents", icon: "users", one: "agent", many: "agents" }),
  Object.freeze({ key: "working", icon: "activity", one: "working", many: "working" }),
]);

/** The tabs, in order, and their words. */
export const TABS = Object.freeze([Object.freeze(["rooms", "Rooms"]), Object.freeze(["places", "Places"])]);

/**
 * A state's word; an unknown code word is shown as it came.
 * @param {string} state
 * @returns {string}
 */
export function stateWord(state) {
  return /** @type {Record<string, string>} */ (STATE_WORDS)[state] || state;
}

/**
 * A counter's accessible name and tooltip: "7 rooms", "1 working", "rooms, loading" while its count is not read, or "rooms, no project chosen" while no
 * project is chosen yet (`chosen` false: the city before any building was opened, decisions REQ-45).
 * @param {"rooms" | "agents" | "working"} key
 * @param {number | null | undefined} count
 * @param {boolean} [chosen]
 * @returns {string}
 */
export function counterName(key, count, chosen = true) {
  const counter = COUNTERS.find((c) => c.key === key);
  if (!counter) throw new Error(`no counter ${key}`);
  if (!chosen) return `${counter.many}, no project chosen`;
  if (count === null || count === undefined) return `${counter.many}, loading`;
  return `${count} ${count === 1 ? counter.one : counter.many}`;
}

/** @param {number} n */
const decisionsWord = (n) => `${n} ${n === 1 ? "decision" : "decisions"}`;

/**
 * What the row's second line says: the newest step, or the state word when there is none; "not in the configuration" for an agent the
 * configuration no longer lists.
 * @param {Agent} agent
 * @returns {string}
 */
export function activityOf(agent) {
  if (agent.inConfig === false) return "not in the configuration";
  return agent.activity ? agent.activity : stateWord(agent.state);
}

/**
 * The row's accessible name and tooltip: name, area (none for the Reception), state, decisions when above 0, activity. An agent the configuration no
 * longer lists: name, area, "not in the configuration", decisions.
 * @param {Agent} agent
 * @param {string} area
 * @returns {string}
 */
export function rowName(agent, area) {
  const parts = [agent.name];
  if (!agent.reception) parts.push(agent.role || area);
  const n = agent.decisions || 0;
  if (agent.inConfig === false) return [...parts, "not in the configuration", ...(n > 0 ? [decisionsWord(n)] : [])].join(", ");
  parts.push(stateWord(agent.state));
  if (n > 0) parts.push(decisionsWord(n));
  parts.push(activityOf(agent));
  return parts.join(", ");
}

/**
 * The avatar's accessible name: "<agent>, <state>", the name alone for an agent the configuration no longer lists.
 * @param {Agent} agent
 * @returns {string}
 */
export function avatarName(agent) {
  return agent.inConfig === false ? agent.name : `${agent.name}, ${stateWord(agent.state)}`;
}

/** @param {string} text @param {string} query */
const has = (text, query) => text.toLowerCase().includes(query);

/**
 * The groups of the open tab, an accordion (agents REQ-58): the projects the project filters leave (all with none on), the chosen one first; the
 * group named by `group` is expanded with its rows (`group` undefined: the chosen project's, null: none), the others are headers. While the search,
 * a state filter (Rooms only) or a project filter is on, every group with a row they leave is expanded instead, so no match is hidden; the
 * accordion returns when they are cleared. On Rooms the areas keep the agents the search and the state filters leave (an area left empty is dropped),
 * on Places the places whose name holds the search. `count` is the rows the tab shows, those of the expanded groups (of every project the filters
 * leave when none is expanded); `other` is what the other tab would show for the same search, counted the same way.
 * @param {{ tab: Tab, query?: string, stateFilters?: string[], projectFilters?: string[], projects: Project[], chosen?: string | null, group?: string | null }} model
 * `narrowed` says the search or a filter is on: the groups then follow the matches and a header press changes nothing.
 * @returns {{ groups: Group[], count: number, other: number, narrowed: boolean }}
 */
export function listView({ tab, query = "", stateFilters = [], projectFilters = [], projects, chosen = null, group }) {
  const q = query.trim().toLowerCase();
  const open = group === undefined ? chosen : group;
  const kept = projects.filter((p) => !projectFilters.length || projectFilters.includes(p.id));
  const ordered = [...kept.filter((p) => p.id === chosen), ...kept.filter((p) => p.id !== chosen)];
  /** @param {Project} project */
  const roomsOf = (project) => (project.areas || []).map((area) => ({
    name: area.name,
    agents: area.agents.filter((agent) => (!stateFilters.length || stateFilters.includes(agent.state))
      && (!q || has(agent.name, q) || has(agent.role || area.name, q) || has(area.name, q) || has(project.name, q))),
  })).filter((area) => area.agents.length > 0);
  /** @param {Project} project */
  const placesOf = (project) => (project.places || []).filter((place) => !q || has(place.name, q));
  /** @param {Project} p @param {Tab} t */
  const rows = (p, t) => (t === "rooms" ? roomsOf(p).reduce((m, a) => m + a.agents.length, 0) : placesOf(p).length);
  /** @param {Tab} t a state filter narrows Rooms only */
  const narrowed = (t) => !!q || (t === "rooms" && stateFilters.length > 0) || projectFilters.length > 0;
  /** @param {Project} p @param {Tab} t */
  const isOpen = (p, t) => (narrowed(t) ? rows(p, t) > 0 : p.id === open);
  /** @param {Tab} t */
  const count = (t) => {
    const expanded = ordered.filter((p) => isOpen(p, t));
    return (expanded.length ? expanded : ordered).reduce((n, p) => n + rows(p, t), 0);
  };
  const groups = ordered.map((project) => {
    const expanded = isOpen(project, tab);
    return { project, expanded, areas: expanded && tab === "rooms" ? roomsOf(project) : [], places: expanded && tab === "places" ? placesOf(project) : [] };
  });
  return { groups, count: count(tab), other: count(tab === "rooms" ? "places" : "rooms"), narrowed: narrowed(tab) };
}

/**
 * The link of the empty state when only the other tab has matches: "4 matches in Places", "1 match in Rooms".
 * @param {Tab} tab the open tab
 * @param {number} n
 * @returns {string}
 */
export function otherTabWords(tab, n) {
  return `${n} ${n === 1 ? "match" : "matches"} in ${tab === "rooms" ? "Places" : "Rooms"}`;
}

/**
 * The sentence of the empty state when neither tab matches.
 * @param {Tab} tab
 * @returns {string}
 */
export function emptySentence(tab) {
  return tab === "rooms" ? "no agent matches" : "No place matches.";
}

/**
 * The list's key a key press asks for: "/" focuses the search and "[" hides or shows the list, only outside a text field and with no Control, Meta or Alt.
 * The screen listens for the keys and calls the block (`focusSearch`) or its own toggle; this block listens for neither.
 * @param {{ key: string, ctrlKey?: boolean, metaKey?: boolean, altKey?: boolean, target?: unknown }} event
 * @returns {"search" | "toggle" | null}
 */
export function listKeyOf(event) {
  if (event.ctrlKey || event.metaKey || event.altKey) return null;
  const target = /** @type {{ tagName?: string, isContentEditable?: boolean } | null | undefined} */ (event.target);
  const tag = target && typeof target.tagName === "string" ? target.tagName.toUpperCase() : "";
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (target && target.isContentEditable)) return null;
  if (event.key === "/") return "search";
  if (event.key === "[") return "toggle";
  return null;
}

/** What the list and an agent's drawer say of a project whose settings wait to be accepted: its agents are not given, so there is nothing to load. */
export const WAITS_ACCEPTANCE = "This project's settings wait to be accepted. Until then its agents do not work.";
