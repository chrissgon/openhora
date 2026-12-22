// @ts-check
// The guided tour's model (SCREEN-25, FLOW-31 steps 3 to 5): the steps of one guide part's tour and the moves through them. Pure: no document, no
// client, no storage (onboarding REQ-9: a tour keeps no record of having run, so a part's tour always starts at its first step, REQ-48).
// A tour belongs to one part of the setup guide (REQ-11) and is started by that part's "Tour this part". `TOURS` holds the page's own words of each
// part's tour (onboarding OPEN-1: the page's fixed words, in English for now); each step names a target from the guided-tour screen's closed list
// (`screens/guided_tour.js` `TARGETS`), and `NEEDS` says what a target needs opened first: the building, with the list shown, or the read-only place
// where its element lives (the Archive's panel, a channel's panel, the control room's Connections tab, an agent's drawer on a tab). Starting a tour
// resolves each step against what the page already knows (the project, the agent, the platform and the person's permissions): a step whose route
// cannot be built, or whose control the person may not use, takes its fallback or is dropped, so the count is that of the steps left.

import * as routes from "../routes.js";

/** @typedef {import("../../screens/guided_tour.js").TargetName} TargetName */
/** @typedef {import("../../screens/guided_tour.js").TourStep} TourStep */

/**
 * Where a target's element lives: `at` names the route, `tab` the drawer's tab, and `list` that the building's left list must be shown.
 * @typedef {{ at: "building" | "archive" | "channel" | "connections" | "agent", tab?: "Profile" | "Settings", list?: true }} Opens
 */

/**
 * One step of a part's tour: its words and the element it lights, with the permissions it needs (an op name `ctx.can` is asked) and, when its element
 * can be absent, the fallback to light in its place.
 * @typedef {{ text: string, target: TargetName, needs?: readonly string[], fallback?: { text: string, target: TargetName } }} StepDef
 */

/** The ids a step's route is built from: the project, the tour's agent and the project's first channel platform. @typedef {{ project: string, agent: string | null, platform: string | null, agents?: boolean | null }} TourIds */

/** A step settled at the start: its words, target and the route that shows it, and its fallback settled the same way. @typedef {{ text: string, target: TargetName, hash: string, opens: Opens }} Settled */
/** @typedef {Settled & { fallback: Settled | null }} Resolved */

/** A tour that runs: the part it tours, its resolved steps and the index of the step shown. @typedef {{ part: string, steps: readonly Resolved[], at: number }} TourState */

/** What each target needs opened first: one entry per target of the screen. */
export const NEEDS = Object.freeze(/** @type {Readonly<Record<TargetName, Opens>>} */ ({
  "top.inbox": { at: "building" },
  "top.project": { at: "building" },
  "world.reception": { at: "building" },
  "world.area": { at: "building" },
  "world.figure": { at: "building" },
  "world.archive": { at: "building" },
  "world.control": { at: "building" },
  "world.marker": { at: "building" },
  "list.card": { at: "building", list: true },
  "channel.details": { at: "channel" },
  "channel.senders": { at: "channel" },
  "archive.sources": { at: "archive" },
  "archive.new": { at: "archive" },
  "control.classes": { at: "connections" },
  "control.phones": { at: "connections" },
  "control.pair": { at: "connections" },
  "control.holders": { at: "connections" },
  "drawer.tab-profile": { at: "agent", tab: "Profile" },
  "drawer.profile": { at: "agent", tab: "Profile" },
  "drawer.tab-settings": { at: "agent", tab: "Settings" },
  "drawer.autonomy": { at: "agent", tab: "Settings" },
  "drawer.chains": { at: "agent", tab: "Settings" },
}));

/** The steps of each part's tour, by the part's guide id. Each text names only what the lit element shows. */
export const TOURS = Object.freeze(/** @type {Record<string, readonly StepDef[]>} */ ({
  "project": [
    { target: "top.project", text: "This is the project you are in. Press its name to see your other projects." },
    { target: "world.reception", text: "Each project is one building. This is its Reception, where the owl sits." },
  ],
  "areas": [
    { target: "list.card", text: "This list holds the project’s rooms and places. Under Rooms, each area is listed with the agents in it." },
    { target: "world.area", text: "Each area is a room. Its tab shows its name and how many agents work there.",
      fallback: { target: "world.marker", text: "No area has an agent yet. A dashed outline marks where an area’s room will stand." } },
  ],
  "agents": [
    { target: "world.figure", text: "An agent works at its desk, waits at its room’s board and rests in the break room. Press one to open its drawer.",
      fallback: { target: "world.marker", text: "No agent works here yet. A dashed outline marks where its area’s room will stand." } },
    { target: "list.card", text: "Under Rooms, the list shows every agent by area, with its state." },
  ],
  "channels": [
    { target: "world.reception", text: "Communication channels belong to the Reception, where the owl sits." },
    { target: "channel.details", text: "Each channel has its own panel. Details shows its platform, its state and its last activity.",
      fallback: { target: "list.card", text: "No channel is set up yet. Once one is, the list shows it under Places." } },
    { target: "channel.senders", text: "Senders lists, by profile, who speaks through this channel and what they may use." },
  ],
  "integrations": [
    { target: "world.control", text: "The control room holds what this project is connected to." },
    { target: "control.classes", text: "Requirement classes lists what the skills need and the provider found for each." },
  ],
  "sources": [
    { target: "world.archive", text: "The Archive keeps this project’s sources." },
    { target: "archive.sources", text: "Sources lists this project’s sources, or says there is none yet." },
    { target: "archive.new", needs: ["source-add", "source-import"], text: "New source adds one from here." },
  ],
  "phone-pairing": [
    { target: "control.phones", text: "Phones lists your paired phones once one is paired, each with the command that revokes it." },
    { target: "control.pair", text: "Pair a phone shows a one-time code for the phone." },
  ],
  "profiles": [
    { target: "drawer.tab-profile", text: "An agent’s profile is in its drawer, under Profile." },
    { target: "drawer.profile", text: "The profile text is here, up to 2,000 characters." },
  ],
  "delegations": [
    { target: "world.figure", text: "A delegation is given to one agent. Press an agent to open its drawer.",
      fallback: { target: "list.card", text: "A delegation is given to one agent. Under Rooms, the list shows them all." } },
    { target: "drawer.profile", text: "When a delegation is in force for this agent, its Profile lists it, with the command that adds another." },
  ],
  "autonomous-mode": [
    { target: "drawer.tab-settings", text: "Settings holds how this agent works: its mode, its model and autonomous work." },
    { target: "drawer.autonomy", text: "Autonomous work shows its warning and, with an estimate, the consent to give in the terminal. An agent on auto needs none." },
  ],
  "agent-chains": [
    { target: "drawer.chains", text: "Under Autonomous work, a sentence says who holds the group agent-chains." },
    { target: "control.holders", text: "Holders of agent-chains lists each starter, with the command that grants the group." },
    { target: "channel.senders", text: "Senders lists the groups each profile may use, agent-chains among them once it is granted." },
  ],
}));

/**
 * The steps of a part's tour, or null when the part has none.
 * @param {string} part
 * @param {Readonly<Record<string, readonly StepDef[]>>} [tours]
 * @returns {readonly StepDef[] | null}
 */
export function stepsOf(part, tours = TOURS) {
  const steps = Object.prototype.hasOwnProperty.call(tours, part) ? tours[part] : null;
  return steps && steps.length ? steps : null;
}

/**
 * The route that shows what a target needs, or null when it cannot be built (no platform, no agent, a project that is not one).
 * @param {Opens} opens
 * @param {TourIds} ids
 * @returns {string | null}
 */
export function hashOf(opens, ids) {
  const project = ids.project;
  if (!routes.PROJECT.test(project)) return null;
  if (opens.at === "building") return routes.buildingHash(project);
  if (opens.at === "archive") return routes.objectHash(project, "archive", "sources");
  if (opens.at === "connections") return routes.controlHash(project, "connections");
  if (opens.at === "channel") return ids.platform && routes.OBJECT_RULES.channel(ids.platform) ? routes.objectHash(project, "channel", ids.platform) : null;
  if (opens.at === "agent") return ids.agent && routes.NAME.test(ids.agent) ? routes.agentHash(project, ids.agent) : null;
  return null;
}

/** @param {unknown} def @returns {def is { text: string, target: TargetName }} */
const usableDef = (def) => Boolean(def) && typeof /** @type {any} */ (def).text === "string" && /** @type {any} */ (def).text !== ""
  && Object.prototype.hasOwnProperty.call(NEEDS, /** @type {any} */ (def).target);

/** The world's targets that stand on an area's agents: with no agent in any area the building draws markers instead. */
const ON_AREA_AGENTS = new Set(["world.area", "world.figure"]);

/**
 * @param {{ text: string, target: TargetName }} def
 * @param {TourIds} ids
 * @returns {Settled | null}
 */
function settle(def, ids) {
  const opens = NEEDS[def.target];
  const hash = hashOf(opens, ids);
  return hash === null ? null : { text: def.text, target: def.target, hash, opens };
}

/**
 * A tour of `part` at its first step, or null when no step is left. Each step is resolved against `ids` and `can` (the page's own permissions): a step
 * whose route cannot be built, or whose permission is missing, takes its fallback when it has one, and is dropped otherwise. `ids.agents` false (the page
 * knows no area has an agent) takes the fallback of the steps that stand on an area's agents at once.
 * @param {string} part
 * @param {readonly StepDef[] | null | undefined} steps
 * @param {TourIds} ids
 * @param {(op: string) => boolean} can
 * @returns {TourState | null}
 */
export function startTour(part, steps, ids, can) {
  /** @type {Resolved[]} */
  const kept = [];
  for (const step of steps || []) {
    if (!usableDef(step)) continue;
    const fb = step.fallback && usableDef(step.fallback) ? settle(step.fallback, ids) : null;
    const main = settle(step, ids);
    const allowed = (step.needs || []).every((op) => can(op));
    const bare = ids.agents === false && ON_AREA_AGENTS.has(step.target) && fb;
    if (main && allowed && !bare) kept.push({ ...main, fallback: fb });
    else if (fb) kept.push({ ...fb, fallback: null });
  }
  return kept.length ? { part, steps: Object.freeze(kept), at: 0 } : null;
}

/** The next step (Next), the last one staying the last. @param {TourState} tour @returns {TourState} */
export function nextStep(tour) {
  return { ...tour, at: Math.min(tour.at + 1, tour.steps.length - 1) };
}

/** The step before (Back), the first one staying the first. @param {TourState} tour @returns {TourState} */
export function backStep(tour) {
  return { ...tour, at: Math.max(tour.at - 1, 0) };
}

/** Whether the tour shows its last step (its Next reads "Finish" and ends it). @param {TourState} tour */
export function isLast(tour) {
  return tour.at === tour.steps.length - 1;
}

/**
 * The screen's step: its number from 1, the count, its words and its element; `back` is false on the first step shown (Back is disabled there). While the
 * mount shows a step's fallback (`fallback` true), its words and element stand in place of the step's.
 * @param {TourState} tour
 * @param {boolean} [back]
 * @param {boolean} [fallback]
 * @returns {TourStep}
 */
export function stepModel(tour, back = tour.at > 0, fallback = false) {
  const step = tour.steps[tour.at];
  const shown = fallback && step.fallback ? step.fallback : step;
  return { step: tour.at + 1, count: tour.steps.length, text: shown.text, target: shown.target, back };
}
