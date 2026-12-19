// @ts-check
// The agent rail's pure model (UB-21): the state words and marks, the avatars' and the card's accessible names, the card's lines, the rules between
// rooms, the arrow keys' next avatar, the fades of a scroll and the card's place beside its avatar. No document.

import * as format from "../format.js";

/**
 * @typedef {"working" | "waiting" | "held" | "queued" | "idle" | "off"} AgentState
 * @typedef {{ id: string | number, number: number, title: string }} RailTask
 * @typedef {{ icon?: string, word: string, target?: string }} RailStep
 * @typedef {{ id: string, room: string, area?: string, state?: AgentState, task?: RailTask | null, step?: RailStep | null, moreTasks?: number, decisions?: number }} RailAgent
 * @typedef {{ accepted?: boolean, statesRead?: boolean }} RailContext
 */

/** The state words of the agent's state now (the design system's marks); "failed" is a history row's, never the rail's. */
export const STATE_WORDS = Object.freeze({ working: "working", waiting: "waiting for you", held: "held", queued: "queued", idle: "idle", off: "off" });
/** The word of every mark while the project's configuration is not accepted. */
export const NOT_ACCEPTED = "not accepted";
/** The word of every mark while the agents are read and their states are not yet. */
export const NOT_READ = "state not read yet";

/**
 * The mark's class (and the state word's colour key): the agent's state, or "not-accepted", or "loading" (the muted outline of a state not read yet).
 * The configuration not accepted comes first: its states cannot be read.
 * @param {RailAgent} agent
 * @param {RailContext} context
 * @returns {string}
 */
export function markOf(agent, { accepted = true, statesRead = true } = {}) {
  if (!accepted) return "not-accepted";
  if (!statesRead) return "loading";
  return agent.state && agent.state in STATE_WORDS ? agent.state : "idle";
}

/**
 * @param {RailAgent} agent
 * @param {RailContext} context
 * @returns {string}
 */
export function stateWordOf(agent, context = {}) {
  const mark = markOf(agent, context);
  if (mark === "not-accepted") return NOT_ACCEPTED;
  if (mark === "loading") return NOT_READ;
  return /** @type {Record<string, string>} */ (STATE_WORDS)[mark];
}

/** The agent's name as the rail shows it in its tooltip: "Ada", "Reception". @param {RailAgent} agent */
export const nameOf = (agent) => format.agentWord(agent.id);

/** "<name>, <state>": the avatar button's accessible name. @param {RailAgent} agent @param {RailContext} [context] */
export const avatarName = (agent, context = {}) => `${nameOf(agent)}, ${stateWordOf(agent, context)}`;

/** "<name>, <state>, now": the hover card's name. @param {RailAgent} agent @param {RailContext} [context] */
export const cardName = (agent, context = {}) => `${avatarName(agent, context)}, now`;

/** "Agents of <project>": the rail's name. @param {string} project */
export const railName = (project) => `Agents of ${project}`;

/** "#12 · Write the pricing page". @param {RailTask} task */
export const taskLine = (task) => `#${task.number} · ${task.title}`;

/** "1 more task running", "<n> more tasks running", or null when no other task runs. @param {number | undefined} n */
export function moreTasksLine(n) {
  if (!n || n < 1) return null;
  return n === 1 ? "1 more task running" : `${n} more tasks running`;
}

/** The words after the count badge: "decision waiting for you" or "decisions waiting for you". @param {number} n */
export const decisionsWord = (n) => (n === 1 ? "decision waiting for you" : "decisions waiting for you");

/** "No task right now": the card's line when no task runs. */
export const NO_TASK = "No task right now";
/** The card's link to the current task's detail. */
export const OPEN_TASK = "Open the task";

/** A thin rule stands before the agent at `i` when its room differs from the one before. @param {RailAgent[]} agents @param {number} i */
export const ruleBefore = (agents, i) => i > 0 && agents[i].room !== agents[i - 1].room;

/**
 * The index the focus moves to on a key press, or null when the key is not the rail's: the up and down arrows on the computer's column, the left and
 * right arrows on the phone's row, Home and End on both; no wrap at the ends.
 * @param {string} key
 * @param {number} at
 * @param {number} count
 * @param {"column" | "row"} layout
 * @returns {number | null}
 */
export function nextIndex(key, at, count, layout) {
  if (count < 1) return null;
  const [back, forth] = layout === "row" ? ["ArrowLeft", "ArrowRight"] : ["ArrowUp", "ArrowDown"];
  if (key === back) return Math.max(0, at - 1);
  if (key === forth) return Math.min(count - 1, at + 1);
  if (key === "Home") return 0;
  if (key === "End") return count - 1;
  return null;
}

/**
 * The fades of a scroll box: one at the start when it is scrolled from its start, one at the end when more lies past its end (1 px of slack).
 * @param {{ offset: number, size: number, total: number }} box
 * @returns {{ start: boolean, end: boolean }}
 */
export function fadesOf({ offset, size, total }) {
  const o = Number(offset) || 0, s = Number(size) || 0, t = Number(total) || 0;
  return { start: o > 1, end: t - (o + s) > 1 };
}

/**
 * The card's top, measured from the host's top: level with its avatar's top, unless the card's foot would leave the free area, when its foot is
 * level with the avatar's foot instead (`below`: the pointer then stands near the card's foot).
 * @param {{ avatarTop: number, avatarHeight: number, cardHeight: number, hostTop: number, areaBottom: number }} box
 * @returns {{ top: number, below: boolean }}
 */
export function cardPlacement({ avatarTop, avatarHeight, cardHeight, hostTop, areaBottom }) {
  if (hostTop + avatarTop + cardHeight > areaBottom) return { top: avatarTop + avatarHeight - cardHeight, below: true };
  return { top: avatarTop, below: false };
}
