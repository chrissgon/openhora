// @ts-check
// The follow bar's pure model (UB-07): the words and the accessible names of the bar and of its steps menu, from the tracked request the screen hands it.
// It builds no element. The screen picks the tracked request (decisions REQ-10) and the rooms of its running steps (REQ-12); this module only words them.

/**
 * @typedef {"done" | "running" | "waiting" | "ready" | "failed" | "nothing"} StepState
 * @typedef {"working" | "waiting" | "idle"} AgentState
 * @typedef {{ id?: number, title: string, agent: string, room: string, state: StepState, agentState: AgentState }} Step
 * @typedef {{ id: number, title: string }} TrackedRequest
 * @typedef {{ request: TrackedRequest | null, open: number, steps: Step[], now: string[] }} FollowModel
 *   `open`: how many requests are open (previous and next show from 2); `steps`: every step of the request, oldest first; `now`: the rooms of its
 *   running steps, in the order the screen gives them.
 */

/** The most room chips the bar draws; the rest are "+N more" (decisions REQ-12, `MAX_NOW = 3`). */
export const MAX_ROOMS = 3;

/** Each step state: the checkpoint's library classes, its icon and the word of its accessible name (canvas UB-07, steps menu). */
export const STEP_STATES = Object.freeze({
  done: Object.freeze({ cls: "pui-success pui-soft", icon: "check", word: "done" }),
  running: Object.freeze({ cls: "pui-theme pui-outline", icon: "activity", word: "running" }),
  waiting: Object.freeze({ cls: "pui-warn pui-soft", icon: "circle-alert", word: "waiting for you" }),
  ready: Object.freeze({ cls: "pui-muted pui-outline", icon: "clock", word: "ready" }),
  failed: Object.freeze({ cls: "pui-error pui-soft", icon: "circle-x", word: "failed" }),
  nothing: Object.freeze({ cls: "pui-muted pui-soft", icon: "minus", word: "nothing to do" }),      // the word of `app/models/panel-state.js`: this model imports nothing (a test compares them)
});

/** Each agent state the avatar's mark shows (the agent now, design-system.md: a row that shows the agent now): its mark class and its word. */
export const AGENT_STATES = Object.freeze({
  working: Object.freeze({ mark: "is-working", word: "working" }),
  waiting: Object.freeze({ mark: "is-waiting", word: "waiting for you" }),
  idle: Object.freeze({ mark: "is-idle", word: "idle" }),
});

/** @param {string} state */
export function stepState(state) {
  return /** @type {Record<string, { cls: string, icon: string, word: string }>} */ (STEP_STATES)[state] || STEP_STATES.ready;
}

/** @param {string} state */
export function agentState(state) {
  return /** @type {Record<string, { mark: string, word: string }>} */ (AGENT_STATES)[state] || AGENT_STATES.idle;
}

/** @param {Step[]} steps @returns {number} */
export function doneCount(steps) {
  return steps.filter((s) => s.state === "done").length;
}

/** What stands for the count when a request has no step. */
export const NO_STEPS = "No steps yet";

/** "2 of 5 steps done" (decisions REQ-9), "1 of 1 step done" for one step. @param {Step[]} steps */
export function countWords(steps) {
  if (!steps.length) return NO_STEPS;
  return `${doneCount(steps)} of ${steps.length} ${steps.length === 1 ? "step" : "steps"} done`;
}

/**
 * The request chip's accessible name: "Request 12, 5 steps. Show the steps", "Request 12, 2 open, 7 steps. Show the steps" with two or more open,
 * "Request 12, no steps yet. Show the steps" with none.
 * @param {TrackedRequest} request @param {number} open @param {number} total
 */
export function chipName(request, open, total) {
  const many = open >= 2 ? `${open} open, ` : "";
  const steps = total === 0 ? "no steps yet" : `${total} ${total === 1 ? "step" : "steps"}`;
  return `Request ${request.id}, ${many}${steps}. Show the steps`;
}

/** The rooms drawn as chips and the number past them: up to 3, then "+N more". @param {string[]} now */
export function roomsShown(now) {
  return { rooms: now.slice(0, MAX_ROOMS), more: Math.max(0, now.length - MAX_ROOMS) };
}

/** A room chip's words. @param {string} room */
export function roomWords(room) {
  return { text: `now in ${room}`, name: `now in ${room}, move the camera there` };
}

/** "+2 more". @param {number} more */
export function moreWords(more) {
  return `+${more} more`;
}

/** The steps menu's name, "Steps of request 12", and its line with no step, "Request 12 has no steps yet." (decisions REQ-53). @param {TrackedRequest} request */
export function menuWords(request) {
  return { name: `Steps of request ${request.id}`, empty: `Request ${request.id} has no steps yet.` };
}

/** A step's accessible name, "Write the pricing copy, Bruno, Marketing, done". @param {Step} step */
export function stepName(step) {
  return `${step.title}, ${step.agent}, ${step.room}, ${stepState(step.state).word}`;
}

/** The words after the agent's name in a step's line: " · Marketing", then " · waits for you", " · failed" or " · nothing to do" for those states. @param {Step} step */
export function stepWhere(step) {
  const tail = step.state === "waiting" ? " · waits for you" : step.state === "failed" || step.state === "nothing" ? ` · ${stepState(step.state).word}` : "";
  return ` · ${step.room}${tail}`;
}

/** The avatar's name, "Bruno, waiting for you" (the agent's state now). @param {Step} step */
export function avatarName(step) {
  return `${step.agent}, ${agentState(step.agentState).word}`;
}

/**
 * The step that takes the focus when the menu opens from the chip: the first running step, else the first step, else none (-1).
 * @param {Step[]} steps
 */
export function firstFocus(steps) {
  const running = steps.findIndex((s) => s.state === "running");
  return running >= 0 ? running : steps.length ? 0 : -1;
}
