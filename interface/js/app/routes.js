// @ts-check
// The page's routes (world-layout REQ-18, the one list of the page's hash routes): a pure parser and the builders of every hash the new page links to. No
// document, no client, no storage: it runs under a test as it is. The forms:
//   #/, #/city                                   the city (built as #/city)
//   #/inbox                                      the inbox over the city
//   #/p/<id>                                     a project's building
//   #/p/<id>/agent/<name>                        an agent's drawer
//   #/p/<id>/card/<decision>                     a decision's card in the drawer
//   #/p/<id>/object/<kind>/<object id>           a place panel opened from a world object; the id is checked by its kind's rule (OBJECT_RULES)
//   #/p/<id>/control[/skills|costs|connections]  the control room on one of its tabs (built with the tab; no tab is Skills)
//   #/p/<id>/edit                                the editor (the page draws the building under 900 px: a rule of the width, not of the hash)
//   #/p/<id>/guide                               the setup guide in the drawer
//   #/p/<id>/audit[?<key>=<value>&...]           the audit screen, its filters from closed lists only (AUDIT_RULES); a value that fails its rule is left out
//   #/p/<id>/team, #/p/<id>/timelapse            the bottom panel open on Team, on Replay
//   #/p/<id>/request/<n>, /task/<n>, /chain/<n>  a request's or a task's detail, one chain's audit view, in the drawer
//   #/p/<id>/agent-decisions/<YYYY-MM-DD>        the decisions agents took on one runtime day, in the drawer
//   #/p/<id>/inbox                               the inbox over the building
// <id> is the 12-character id the service gives a project (service.py PARTS["p"]); <name> an agent name (PARTS["name"]); a number has at most 9 digits
// (PARTS["id"]). A hash that names no project is the city; a hash of a valid project whose rest matches no form, or whose id fails its rule, is that
// project's building, so that it opens no panel (connections-control's route table: "an id that fails its rule opens no panel"). A query is read on
// the audit route only and left out of every other.

import { FIXED_OPTIONS, KINDS, auditHref, filtersOfQuery } from "../blocks/audit-model.js";

/**
 * @typedef {"city" | "inbox" | "building" | "agent" | "card" | "object" | "control" | "edit" | "guide" | "audit" | "team" | "timelapse" | "request" | "task" | "chain" | "agent-decisions"} RouteName
 * @typedef {"channel" | "source" | "archive" | "board" | "instructions" | "held-files" | "routines" | "videos" | "reminders"} ObjectKind
 * @typedef {"skills" | "costs" | "connections"} ControlTab
 * @typedef {"city" | "building" | "editor" | "audit"} Base the screen under the route: the page keeps one frame per base and puts the rest over it
 * @typedef {"drawer" | "wide" | "bottom" | null} Overlay what the route opens over its base: a drawer content, the control room's wide drawer, the bottom panel
 * @typedef {import("../blocks/audit-model.js").FilterKey} FilterKey
 * @typedef {Partial<Record<FilterKey, string>>} Filters the audit screen's filters as the audit block holds them (`chain` is "chain:<n>" or "request:<n>")
 * @typedef {{ name: RouteName, base: Base, overlay: Overlay, project: string | null, agent: string | null, decision: number | null, kind: ObjectKind | null,
 *   objectId: string | null, tab: ControlTab | null, request: number | null, task: number | null, chain: number | null, day: string | null,
 *   filters: Filters | null }} Route every key is present, null when the route has no such part
 * @typedef {{ name: RouteName, project?: string | null, agent?: string | null, decision?: number | null, kind?: ObjectKind | null, objectId?: string | null,
 *   tab?: ControlTab | null, request?: number | null, task?: number | null, chain?: number | null, day?: string | null, filters?: Filters | null }} RouteAsk
 *   what a builder takes: the name and the parts its form needs
 */

export const PROJECT = /^[0-9a-f]{12}$/;
export const NAME = /^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/;
export const NUMBER = /^[0-9]{1,9}$/;
const DAY = /^([0-9]{4})-([0-9]{2})-([0-9]{2})$/;
const LEVEL = /^N[0-4]$/;

/** The closed list of the object route's kinds (world-layout REQ-71 but `control`, whose panel has a route of its own) and each kind's id rule. */
export const OBJECT_RULES = Object.freeze(/** @type {Record<ObjectKind, (id: string) => boolean>} */ ({
  channel: (id) => id.length <= 32 && /^[a-z0-9][a-z0-9-]*$/.test(id),            // runtime/project_config.py, a platform word
  source: (id) => /^[a-z0-9][a-z0-9-]{0,39}$/.test(id),                             // runtime/sources.py
  archive: (id) => id === "sources",
  board: (id) => id === "reception" || (id.length <= 64 && /^[a-z0-9]+(-[a-z0-9]+)*$/.test(id)),   // a bare area key (runtime/autonomy.py), or the reception
  instructions: (id) => id === "project",
  "held-files": (id) => id === "project",
  routines: (id) => id === "project",
  videos: (id) => id === "project",
  reminders: (id) => id === "project",
}));
export const OBJECT_KINDS = Object.freeze(/** @type {ObjectKind[]} */ (Object.keys(OBJECT_RULES)));

/** The control room's tabs, in the order it shows them; the first is the room's own route. */
export const CONTROL_TABS = Object.freeze(/** @type {ControlTab[]} */ (["skills", "costs", "connections"]));

/** The audit screen's filters and the closed list each takes (conversations REQ-26: never free text): a value that fails its rule is left out. */
export const AUDIT_RULES = Object.freeze(/** @type {Record<FilterKey, (value: string) => boolean>} */ ({
  agent: (value) => NAME.test(value),
  kind: (value) => /** @type {string[]} */ (KINDS).includes(value),
  chain: (value) => /^(chain|request):[0-9]{1,9}$/.test(value),
  level: (value) => LEVEL.test(value),
  provenance: (value) => FIXED_OPTIONS.provenance.some((option) => option.value === value),
  resolution: (value) => FIXED_OPTIONS.resolution.some((option) => option.value === value),
  day: (value) => isDay(value),
}));

/** The base and the overlay of each route (the plan's route table, columns Base and Overlay). */
const PLACES = Object.freeze(/** @type {Record<RouteName, [Base, Overlay]>} */ ({
  city: ["city", null],
  inbox: ["building", "drawer"],
  building: ["building", null],
  agent: ["building", "drawer"],
  card: ["building", "drawer"],
  object: ["building", "drawer"],
  control: ["building", "wide"],
  edit: ["editor", null],
  guide: ["building", "drawer"],
  audit: ["audit", null],
  team: ["building", "bottom"],
  timelapse: ["building", "bottom"],
  request: ["building", "drawer"],
  task: ["building", "drawer"],
  chain: ["building", "drawer"],
  "agent-decisions": ["building", "drawer"],
}));

/** The routes of a project that are one word after the id, with nothing else. */
const BARE = Object.freeze(["edit", "guide", "team", "timelapse", "inbox"]);

/** The routes of a project that take one number after their word, and the key of the route that holds it. */
const NUMBERED = Object.freeze(/** @type {Record<string, "decision" | "request" | "task" | "chain">} */ ({ card: "decision", request: "request", task: "task", chain: "chain" }));

/** True when `text` is a calendar day written YYYY-MM-DD. @param {string} text */
export function isDay(text) {
  const found = DAY.exec(text);
  if (!found) return false;
  const [year, month, day] = [Number(found[1]), Number(found[2]), Number(found[3])];
  if (year < 1000) return false;
  const date = new Date(Date.UTC(year, month - 1, day));
  return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day;
}

/**
 * A whole route: the given parts, every other key null, the base and the overlay of its name.
 * @param {RouteName} name
 * @param {Partial<Route>} [parts]
 * @returns {Route}
 */
function routeOf(name, parts = {}) {
  const [base, overlay] = PLACES[name];
  return {
    name, base, overlay, project: null, agent: null, decision: null, kind: null, objectId: null, tab: null, request: null, task: null, chain: null, day: null,
    filters: null, ...parts,
  };
}

/** The city. */
export const CITY = Object.freeze(routeOf("city"));

/**
 * The filters of an audit query that pass their rules (the last of `chain=` and `request=` wins, as the audit block reads them).
 * @param {string} query the part after "?", or ""
 * @returns {Filters}
 */
export function auditFilters(query) {
  return clean(filtersOfQuery(query));
}

/** @param {Filters | null | undefined} filters @returns {Filters} */
function clean(filters) {
  /** @type {Filters} */
  const out = {};
  if (!filters || typeof filters !== "object") return out;
  const keys = /** @type {FilterKey[]} */ (Object.keys(AUDIT_RULES));
  for (const key of keys) {
    const value = filters[key];
    if (typeof value === "string" && AUDIT_RULES[key](value)) out[key] = value;
  }
  return out;
}

/**
 * The route a hash names. `#/`, `#/city`, an empty hash and any hash that names no project are the city; a project's hash whose rest matches no form, or
 * whose part fails its rule, is that project's building.
 * @param {unknown} hash `location.hash`, with or without its "#"
 * @returns {Route}
 */
export function parse(hash) {
  const text = typeof hash === "string" ? hash : "";
  const at = text.indexOf("?");
  const path = at < 0 ? text : text.slice(0, at);
  const query = at < 0 ? "" : text.slice(at + 1);
  const parts = path.replace(/^#?\/?/, "").split("/");
  while (parts.length && parts[parts.length - 1] === "") parts.pop();
  if (parts.length === 1 && parts[0] === "inbox") return routeOf("inbox", { base: "city" });
  if (parts.length < 2 || parts[0] !== "p" || !PROJECT.test(parts[1])) return CITY;
  const project = parts[1];
  const building = routeOf("building", { project });
  const [head, ...tail] = parts.slice(2);
  if (head === undefined) return building;
  if (BARE.includes(head)) return tail.length === 0 ? routeOf(/** @type {RouteName} */ (head), { project }) : building;
  if (head === "audit") return tail.length === 0 ? routeOf("audit", { project, filters: auditFilters(query) }) : building;
  if (Object.hasOwn(NUMBERED, head)) {
    if (tail.length !== 1 || !NUMBER.test(tail[0])) return building;
    const key = NUMBERED[head];
    return routeOf(/** @type {RouteName} */ (head), { project, [key]: Number(tail[0]) });
  }
  if (head === "agent") return tail.length === 1 && NAME.test(tail[0]) ? routeOf("agent", { project, agent: tail[0] }) : building;
  if (head === "agent-decisions") return tail.length === 1 && isDay(tail[0]) ? routeOf("agent-decisions", { project, day: tail[0] }) : building;
  if (head === "control") {
    if (tail.length === 0) return routeOf("control", { project, tab: CONTROL_TABS[0] });
    const tab = /** @type {ControlTab} */ (tail[0]);
    return tail.length === 1 && CONTROL_TABS.includes(tab) ? routeOf("control", { project, tab }) : building;
  }
  if (head === "object") {
    if (tail.length !== 2 || !Object.hasOwn(OBJECT_RULES, tail[0])) return building;
    const kind = /** @type {ObjectKind} */ (tail[0]);
    return OBJECT_RULES[kind](tail[1]) ? routeOf("object", { project, kind, objectId: tail[1] }) : building;
  }
  return building;
}

/**
 * The hash of a route. A part that fails its rule gives the nearest route that holds: the project's building, else the city; so every hash a builder
 * gives is one `parse` reads back to the same route.
 * @param {RouteAsk} ask
 * @returns {string}
 */
export function build(ask) {
  const name = ask && ask.name;
  if (name === "inbox" && !ask.project) return "#/inbox";
  if (!ask || !ask.project || !PROJECT.test(ask.project)) return "#/city";
  const root = `#/p/${ask.project}`;
  if (BARE.includes(/** @type {string} */ (name))) return `${root}/${name}`;
  if (name === "audit") return auditHref(ask.project, clean(ask.filters));
  if (typeof name === "string" && Object.hasOwn(NUMBERED, name)) {
    const value = ask[NUMBERED[name]];
    return isNumber(value) ? `${root}/${name}/${value}` : root;
  }
  if (name === "agent") return typeof ask.agent === "string" && NAME.test(ask.agent) ? `${root}/agent/${ask.agent}` : root;
  if (name === "agent-decisions") return typeof ask.day === "string" && isDay(ask.day) ? `${root}/agent-decisions/${ask.day}` : root;
  if (name === "control") {
    const tab = ask.tab || CONTROL_TABS[0];
    return CONTROL_TABS.includes(tab) ? `${root}/control/${tab}` : root;
  }
  if (name === "object") {
    const { kind, objectId } = ask;
    return kind && Object.hasOwn(OBJECT_RULES, kind) && typeof objectId === "string" && OBJECT_RULES[kind](objectId) ? `${root}/object/${kind}/${objectId}` : root;
  }
  return root;
}

/** A whole number a hash can hold (at most 9 digits). @param {unknown} value @returns {value is number} */
function isNumber(value) {
  return typeof value === "number" && Number.isInteger(value) && value >= 0 && NUMBER.test(String(value));
}

/** The one written form of a hash: the hash of the route it names. @param {unknown} hash */
export function canonical(hash) {
  return build(parse(hash));
}

/** True when `hash` is written exactly as the page writes the route it names: a link the page draws must pass. @param {unknown} hash */
export function isCanonical(hash) {
  return typeof hash === "string" && canonical(hash) === hash;
}

/** The city. */
export function cityHash() {
  return build({ name: "city" });
}

/** The inbox: over a project's building, or over the city when no project is given. @param {string | null} [project] */
export function inboxHash(project) {
  return build({ name: "inbox", project: project || null });
}

/** A project's building. @param {string} project */
export function buildingHash(project) {
  return build({ name: "building", project });
}

/** An agent's drawer. @param {string} project @param {string} agent */
export function agentHash(project, agent) {
  return build({ name: "agent", project, agent });
}

/** A decision's card. @param {string} project @param {number} decision */
export function cardHash(project, decision) {
  return build({ name: "card", project, decision });
}

/** A place panel. @param {string} project @param {ObjectKind} kind @param {string} objectId */
export function objectHash(project, kind, objectId) {
  return build({ name: "object", project, kind, objectId });
}

/** The control room on a tab (Skills when none is given). @param {string} project @param {ControlTab} [tab] */
export function controlHash(project, tab) {
  return build({ name: "control", project, tab: tab || null });
}

/** The editor. @param {string} project */
export function editHash(project) {
  return build({ name: "edit", project });
}

/** The setup guide. @param {string} project */
export function guideHash(project) {
  return build({ name: "guide", project });
}

/** The audit screen with its filters. @param {string} project @param {Filters} [filters] */
export function auditHash(project, filters) {
  return build({ name: "audit", project, filters: filters || null });
}

/** The bottom panel on Team. @param {string} project */
export function teamHash(project) {
  return build({ name: "team", project });
}

/** The bottom panel on Replay. @param {string} project */
export function timelapseHash(project) {
  return build({ name: "timelapse", project });
}

/** A request's detail. @param {string} project @param {number} request */
export function requestHash(project, request) {
  return build({ name: "request", project, request });
}

/** A task's detail. @param {string} project @param {number} task */
export function taskHash(project, task) {
  return build({ name: "task", project, task });
}

/** One chain's audit view. @param {string} project @param {number} chain */
export function chainHash(project, chain) {
  return build({ name: "chain", project, chain });
}

/** The decisions agents took on one runtime day. @param {string} project @param {string} day YYYY-MM-DD */
export function dayHash(project, day) {
  return build({ name: "agent-decisions", project, day });
}

/**
 * The route under a route, structurally: a building's layer, the editor and the audit screen go to the building; the inbox over the city and a building go
 * to the city; the city has none. Which of Back or a replace reaches it is the layers' rule (`layers.js`), not this one.
 * @param {Route} route
 * @returns {string | null}
 */
export function parentHash(route) {
  if (!route || route.name === "city") return null;
  if (route.name === "building" || !route.project) return cityHash();
  return buildingHash(route.project);
}

/**
 * The hash that opens the same place in another project (the switcher, FLOW-2): an agent's drawer stays open when the chosen project has that agent
 * (`hasAgent`), else the chosen project's building; every other route opens the chosen project's building, since its card, task, object or filters belong
 * to the project that was left.
 * @param {Route} route
 * @param {string} project
 * @param {boolean} [hasAgent]
 */
export function switchHash(route, project, hasAgent) {
  if (route && route.name === "agent" && route.agent && hasAgent) return agentHash(project, route.agent);
  return buildingHash(project);
}

/**
 * The hash a camera focus on `project` writes (the world's sync, CITY-WORLD 6.3): the inbox over that project when the route is the inbox, else what the
 * switcher would open (`switchHash`), so that an agent's drawer stays open when the new project has that agent.
 * @param {Route} route
 * @param {string} project
 * @param {boolean} [hasAgent]
 */
export function focusHash(route, project, hasAgent) {
  if (route && route.name === "inbox") return inboxHash(project);
  return switchHash(route, project, hasAgent);
}

/**
 * The route a zoom out to the city goes to (CITY-WORLD 6.3, R2-m4): the inbox over the city when the route is an inbox, else the city, so that a zoom in from
 * the inbox and back keeps the inbox.
 * @param {Route} route
 */
export function cityFormOf(route) {
  return route && route.name === "inbox" ? inboxHash(null) : cityHash();
}
