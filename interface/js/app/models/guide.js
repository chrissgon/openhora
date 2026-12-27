// @ts-check
// The setup guide's model (SCREEN-24, FLOW-31): what the guide draws from the project's setup read, and where each part's link leads. Pure: no
// document, no client, no storage (onboarding REQ-9: the guide stores nothing; a part's state comes only from the runtime's read).
// The setup read (`GET /projects/{p}/setup`, runtime-reads REQ-9, onboarding REQ-27; gap G-7, `api.setup`, answered by its mock until the service has
// it) gives each part's state, whether it is required, its reason and its commands, and the quick conversation lane. The page adds its own words: each
// part's title, explanation and panel link (onboarding OPEN-1, recommended answer: the page's fixed words, from the approved copy of the wireframe brief).
// A part the page has no words for shows its id (guide-model.js `titleOf`). A read not answered yet draws the loading state; a read that failed, a 404 of
// an older service that lacks the route among them, draws the block's error state with Try again, never parts of its own (onboarding EDGE-6).

import * as routes from "../routes.js";
import { routeMissing } from "./gaps.js";
import { panelStateOf } from "./panel-state.js";
import { NEEDS, stepsOf } from "./tour.js";

/** @typedef {import("../../screens/setup_guide.js").GuideData} GuideData */
/** @typedef {import("../../blocks/guide-model.js").Part} Part */
/** @typedef {import("../../blocks/guide-model.js").Lane} Lane */
/** @typedef {import("../../blocks/guide-model.js").Command} Command */
/** @typedef {import("../reads.js").ReadState} ReadState */

/**
 * The part ids whose link opens a panel, and the panel (onboarding REQ-36: the agent drawer's Profile for the profiles, the Archive's panel for the
 * sources, the control room's Phones section, on its Connections tab, for the phone pairing; REQ-55 names the Connections tab as the integrations'
 * place). The channels' link names the Reception's channel panels, which a route reaches only by a platform the setup read does not give: it opens nothing,
 * so the guide draws no link for it.
 */
export const LINKS = Object.freeze(["profiles", "sources", "phone-pairing", "integrations"]);

/** The guide's id of the read's part `phone` (the tabs and the links name it `phone-pairing`). */
const IDS = Object.freeze(/** @type {Record<string, string>} */ ({ phone: "phone-pairing" }));

/**
 * The page's words of each part: its title, its explanation and its panel link (the approved copy of the guide, UB-13). Every part has an explanation, so
 * every part that is available shows its tour button.
 */
export const WORDS = Object.freeze(/** @type {Record<string, { title: string, text?: string, link?: string }>} */ ({
  "project": { title: "Project", text: "The project’s configuration exists and is accepted." },
  "areas": { title: "Areas", text: "The configuration lists at least one area." },
  "agents": { title: "Agents", text: "At least one agent works in an area." },
  "channels": { title: "Communication channels", text: "At least one channel is configured." },
  "integrations": { title: "Integrations", text: "Each requirement class has a provider.", link: "Open the control room’s Connections tab" },
  "sources": { title: "Sources", text: "The Archive lists at least one source.", link: "Open the Archive’s sources" },
  "phone-pairing": { title: "Phone pairing", text: "At least one phone is paired.", link: "Open the control room’s Phones section" },
  "profiles": { title: "Profiles", text: "Every agent has a profile.", link: "Open an agent’s Profile tab" },
  "delegations": { title: "Delegations", text: "A delegation is in force for the project." },
  "autonomous-mode": { title: "Autonomous work mode", text: "A consent for the autonomous work mode is recorded." },
  "agent-chains": { title: "agent-chains", text: "A messaging profile holds the group agent-chains." },
}));

/** The sentence of a lane's cause the page has words for (the approved copy names the one cause). */
const CAUSES = Object.freeze(/** @type {Record<string, string>} */ ({ "hash-changed": "Cause: the route’s text changed since you accepted it." }));

const STATES = new Set(["done", "to-do", "not-available-yet", "could-not-be-read"]);

/** @param {unknown} value @returns {value is Record<string, unknown>} */
const isObject = (value) => typeof value === "object" && value !== null && !Array.isArray(value);

/**
 * A command of the read as the block draws it: the label and the string, or the label and the reason when the runtime cannot write it safely.
 * @param {unknown} raw
 * @returns {Command | null}
 */
function commandOf(raw) {
  if (!isObject(raw) || typeof raw.label !== "string") return null;
  if (typeof raw.command === "string") return { label: raw.label, command: raw.command };
  return { label: raw.label, command: null, sentence: typeof raw.reason === "string" ? raw.reason : "" };
}

/**
 * One part of the read with the page's words, or null when the row is not one the block can draw.
 * @param {unknown} raw
 * @param {Readonly<Record<string, readonly unknown[]>>} [tours]
 * @returns {Part | null}
 */
export function partOf(raw, tours) {
  if (!isObject(raw) || typeof raw.id !== "string" || typeof raw.state !== "string" || !STATES.has(raw.state)) return null;
  const id = IDS[raw.id] || raw.id;
  const words = Object.prototype.hasOwnProperty.call(WORDS, id) ? WORDS[id] : null;
  /** @type {Part} */
  const part = { id, required: raw.required === true, state: /** @type {Part["state"]} */ (raw.state) };
  if (words) {
    part.title = words.title;
    if (words.text) part.text = words.text;
    if (words.link) part.link = words.link;
  }
  if (typeof raw.reason === "string" && raw.reason) part.reason = raw.reason;
  part.commands = (Array.isArray(raw.commands) ? raw.commands : []).map(commandOf).filter((c) => c !== null);
  if (Array.isArray(raw.agents)) {
    part.agents = raw.agents.filter((a) => isObject(a) && typeof a.name === "string").map((a) => ({ name: String(a.name), hasProfile: a.profile === true }));
  }
  part.tour = Boolean(tours ? (Object.prototype.hasOwnProperty.call(tours, id) && tours[id].length) : stepsOf(id));
  return part;
}

/**
 * The quick conversation block from the read's lane: answering, off by its switch, or not measured (with the cause the page has words for); the command
 * that applies (Turn it off while it answers or is on, Turn it on while it is off).
 * @param {unknown} raw
 * @returns {Lane | null}
 */
export function laneOf(raw) {
  if (!isObject(raw)) return null;
  const state = raw.answering === true ? "answering" : raw.switch === "off" ? "off" : "not-measured";
  const command = commandOf(state === "off" ? raw.on_command : raw.off_command);
  if (!command) return null;
  /** @type {Lane} */
  const lane = {
    state, route: typeof raw.route === "string" ? raw.route : "none", model: typeof raw.model === "string" ? raw.model : "none",
    leaves: typeof raw.leaves === "string" && raw.leaves ? [raw.leaves] : [], retention: typeof raw.retention === "string" ? raw.retention : "", command,
  };
  const cause = typeof raw.cause === "string" && Object.prototype.hasOwnProperty.call(CAUSES, raw.cause) ? CAUSES[raw.cause] : null;
  if (cause) lane.cause = cause;
  return lane;
}

/**
 * What the guide draws for the setup read: a service with no setup route draws how to start (`start`), from what the page already holds (`held`; while it
 * does not know whether the project has a Reception, the loading state); none registered (a client without the read) and a read that failed otherwise
 * draw the error state with Try again; a read not answered yet draws the loading state; an answer draws its parts in the read's order and its lane. `at` is the part a tour started from (the
 * guide opens on its tab).
 * @param {ReadState | null} read
 * @param {string | null} [at]
 * @param {Readonly<Record<string, readonly unknown[]>>} [tours] the tours by part (the tour model's, by default)
 * @param {{ reception: boolean | null | undefined, waiting: number, say?: boolean } | null} [held] `reception`: whether the project has one; undefined while its agents
 *   are not read, null when the service gives none (a project not accepted). `waiting`: its open decisions
 * @param {Parameters<typeof panelStateOf>[0]} [service] the state of the service for the project: why a guide that cannot be drawn cannot
 * @returns {GuideData}
 */
export function guideOf(read, at = null, tours, held = null, service = {}) {
  if (read && !read.loaded && !read.error) return { state: "loading", at };
  if (!service.problem && read && read.error && routeMissing(read.error)) {
    if (held && held.reception === undefined) return { state: "loading", at };
    return { state: "start", at, reception: held ? held.reception : null, waiting: held ? held.waiting : 0, ...(held && held.say === false ? { say: false } : {}) };
  }
  if (!read || read.error || !isObject(read.value) || !Array.isArray(read.value.parts)) {
    const said = panelStateOf(service, [read && read.error ? { error: read.error } : {}]);
    return { state: "error", at, ...(said && said.kind !== "loading" ? { said } : {}) };
  }
  const parts = read.value.parts.map((p) => partOf(p, tours)).filter((p) => p !== null);
  // with no agent to light, a part whose every step is in an agent's drawer has no tour to start (the page's tours only; a tour table given is used as it is)
  if (!tours && !agentOf((parts.find((p) => p.id === "profiles") || {}).agents)) {
    for (const part of parts) if (part.tour && drawerOnly(part.id)) part.tour = false;
  }
  return { state: "ready", parts, lane: laneOf(read.value.lane), at };
}

/** Whether every step of a part's tour (its fallbacks too) is in an agent's drawer. @param {string} part */
function drawerOnly(part) {
  const steps = stepsOf(part) || [];
  return steps.every((s) => NEEDS[s.target].at === "agent" && (!s.fallback || NEEDS[s.fallback.target].at === "agent"));
}

/**
 * The agent a tour's drawer steps light: the first agent of the profile part's list with no profile, else the first agent. The Reception's owl
 * ("planning") is left out; with no agent it is null.
 * @param {{ name: string, hasProfile: boolean }[] | null | undefined} agents
 * @returns {string | null}
 */
export function agentOf(agents) {
  const list = (agents || []).filter((a) => a.name !== "planning");
  const agent = list.find((a) => !a.hasProfile) || list[0];
  return agent ? agent.name : null;
}

/**
 * The route a part's link opens, or null when it opens none. The profiles' link opens the drawer of the first agent with no profile, else of the first
 * agent the part lists (onboarding design, the tour definition's `{agent}`); with no agent it opens nothing.
 * @param {string} project
 * @param {string} part
 * @param {{ name: string, hasProfile: boolean }[] | null} [agents] the profile part's agents, as the guide block holds them
 * @returns {string | null}
 */
export function linkHash(project, part, agents = null) {
  if (!routes.PROJECT.test(project)) return null;
  if (part === "chat") return routes.agentHash(project, "planning");
  if (part === "inbox") return routes.build({ name: "inbox", project });
  if (part === "archive") return routes.objectHash(project, "archive", "sources");
  if (part === "instructions") return routes.objectHash(project, "instructions", "project");
  if (part === "sources") return routes.objectHash(project, "archive", "sources");
  if (part === "phone-pairing" || part === "integrations") return routes.controlHash(project, "connections");
  if (part === "profiles") {
    const list = agents || [];
    const agent = list.find((a) => !a.hasProfile) || list[0];
    return agent && routes.NAME.test(agent.name) ? routes.agentHash(project, agent.name) : null;
  }
  return null;
}
