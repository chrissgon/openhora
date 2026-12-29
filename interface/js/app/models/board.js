// @ts-check
// The room board's model (SCREEN-15, FLOW-25): one room's real task list as `blocks/place-board.js` draws it, built from the project's `status` and
// `agents` answers (the plan's section 4, row 15). Pure: no document, no client, no storage; the mount (`mount/board.js`) calls it on each draw.
//
// A room is an area: the Reception (`reception`, the planning agent's room and the room of every task, request or decision with no agent) or the area
// key an agent stands in (`models/chrome.js` `areaOf`: its pack; the configuration read's area, G-1, is the chrome's). A task is in the room of its agent.
// The columns:
// - Waiting for you: each open decision of `status.pending` whose agent stands in the room; the row opens its card.
// - To do: the tasks that are ready, planned, blocked or failed; a held ready task carries the pin, its reason and the command that gets past it.
// - In progress: the tasks that run, and a task that waits for the person whose decision is not among the open ones read.
// - Done (today): each done task of the room whose `done_at` is inside the runtime's day (`day_start` to `day_end` of the clock read, G-6). A task
//   whose end has no record is never counted as today's on a guess (D-4 of the interface plan): the column says that one may be missing. While the clock is
//   not read the column says that it could not be told.
// The held sentences are the runtime's closed list of the dispatcher's reasons (`runtime/dispatcher.py` REASONS), in today's words (the old page's
// `floor-model.js` HELD_SENTENCES, which the switch deletes): a held row, the task detail's Held block (`models/detail.js`) and the agent drawer draw
// them, never the runtime's own word.

import { PLANNING, RECEPTION, TURN_REASONS, areaOf, shownName } from "./chrome.js";
import { LOADING } from "./panel-state.js";
import { requestLineOf } from "./request-name.js";

/**
 * @typedef {import("../../blocks/place-board.js").BoardModel} BoardModel
 * @typedef {import("../../blocks/place-board.js").TaskRow} BoardRow
 * @typedef {{ name: string, pack?: string | null }} AgentRow
 * @typedef {{ agents?: AgentRow[] }} AgentsAnswer
 * @typedef {{ id: number, title?: string | null, agent?: string | null, state?: string, key?: string | null, done_at?: string | null }} TaskRow
 * @typedef {{ id: number, title?: string | null, state?: string, tasks?: TaskRow[], model?: string | null, language?: string | null }} RequestRow
 * @typedef {{ id: number, kind?: string, title?: string | null, task_id?: number | null, agent?: string | null }} PendingRow
 * @typedef {{ name?: string, command?: string | null }} HeldCommandRow
 * @typedef {{ task_id?: number, agent?: string | null, reason?: string, next?: string | null, commands?: HeldCommandRow[] }} HeldRow
 * @typedef {{ requests?: RequestRow[], pending?: PendingRow[], held?: HeldRow[] }} StatusAnswer
 * @typedef {{ day_start?: string, day_end?: string }} ClockAnswer
 */

/** What a held reason means, in today's words; a reason the list does not hold has the sentence of `other`. */
export const HELD_SENTENCES = Object.freeze({
  "cap: usd per day": "The agent may spend no more today. To go on today, raise the amount it may spend in a day, in the project's settings. Tomorrow it can start again, unless that amount is zero.",
  stopped: "The agent is stopped or turned off, so it starts nothing. To have it work again, turn it on or change its mode.",
  "cap: runs per day": "The agent may start no more work today. To go on today, raise how many times it may start work in a day, in the project's settings. Tomorrow it can start again, unless that number is zero.",
  credential: "The access key of the model was not found or cannot be read.",
  "secret store": "The place where the access keys are kept cannot be read now.",
  image: "The place where the tasks run is not ready. See what is missing in the connections.",
  "dispatch off": "openhora is not starting tasks by itself now.",
  "no enabled agent owns the task": "No agent that is turned on does this kind of task. Turn on an agent that does it, in the project's settings.",
  waiting: "It waits for another task or request to end.",
  other: "openhora could not start this task now, and the reason was not recorded. It tries again by itself.",
  "project at max_running": "The project already has as many tasks running as it may at once. This one starts when another ends.",
  "agent at max_parallel": "The agent already has as many tasks as it may at once. This one starts when one of them ends or gets your answer.",
  "a code task of the request runs": "Another task that changes code in this request is running. This one starts when it ends.",
  "artifact in use": "Another running task uses the same document. This one starts when it ends.",
  "could not start, tried again shortly": "It could not start just now. openhora tries again by itself in a moment.",
  "start it by hand": "openhora never starts this kind of task by itself; run it from the terminal.",
  "the chosen model cannot be used here": "The chosen model cannot be used here.",
  "the money of this request ran out": "The money of this request has run out.",
  "waits for another task of this request": "It waits for another task of this request to end, to know how much money is left.",
  "the cost of a task cannot be known": "The price of the model is not known, so the task could go over the money of this request. Choose another model, or write its price, in the project's settings.",
});

/**
 * The reasons whose `next` (`runtime/ops_reads.py` `held_next`) adds a sentence to the page's own: for a missing credential where it is not (the commands
 * that store it are its `commands`), for a model the project cannot use why. The `next` of the reasons of NEXT_LABELS is a command. Of any other it is
 * the reason again, in the project's language, and the page says its own sentence alone.
 */
const SENTENCE_NEXT = Object.freeze(["credential", "the chosen model cannot be used here"]);

/** The label of the command a held reason's `next` gives, when it is one. */
const NEXT_LABELS = Object.freeze(/** @type {Record<string, string>} */ ({
  "dispatch off": "Run the next task from the terminal",
  "secret store": "Start the service with the secret store",
}));

/** The task states each column takes (`runtime` task states; a cancelled or done task stands in none). */
export const TODO_STATES = Object.freeze(["ready", "planned", "requested", "blocked", "failed"]);
export const DOING_STATES = Object.freeze(["running"]);

/** The row ids: a waiting row names its decision, any other its task, so that a decision and a task of the same number never share a row id. */
export const ROW = Object.freeze({ decision: "decision:", task: "task:" });

/** @template T @param {T[] | null | undefined} list @returns {T[]} */
const listOf = (list) => (Array.isArray(list) ? list : []);

/** @param {{ agent?: string | null } | null | undefined} row */
const ownerOf = (row) => (row && typeof row.agent === "string" && row.agent ? row.agent : PLANNING);

/** The sentence of a held reason. @param {string} reason */
export function heldSentence(reason) {
  const known = /** @type {Record<string, string>} */ (HELD_SENTENCES)[reason];
  return known === undefined ? HELD_SENTENCES.other : known;
}

/**
 * A held task's block as the task detail draws it (`blocks/task-detail-model.js` `Held`): the reason's sentence (and the runtime's own sentence when its
 * `next` is one), then each command the runtime gives, never one the page builds (decisions REQ-35).
 * @param {HeldRow} held
 * @returns {{ reason: string, commands: { label: string, command: string }[] }}
 */
export function heldBlock(held) {
  const reason = String(held.reason || "other");
  const sentenceNext = SENTENCE_NEXT.includes(reason);
  const next = typeof held.next === "string" && held.next ? held.next : null;
  /** @type {{ label: string, command: string }[]} */
  const commands = [];
  if (next && NEXT_LABELS[reason]) commands.push({ label: NEXT_LABELS[reason], command: next });
  for (const row of listOf(held.commands)) {
    if (typeof row.command === "string" && row.command && !commands.some((c) => c.command === row.command)) {
      commands.push({ label: row.name ? `Store ${row.name}` : "Get past it from the terminal", command: row.command });
    }
  }
  const words = heldSentence(reason);
  return { reason: next && sentenceNext ? `${words} ${next}` : words, commands };
}

/** Whether a held reason only makes a ready task wait its turn (activity REQ-42 (5)): such a task is queued, not held. @param {HeldRow} held */
export function onlyItsTurn(held) {
  return TURN_REASONS.includes(String(held.reason));
}

/**
 * The room a board route's id names: the Reception, or the area of an agent the agents read lists; null when no agent stands in that area.
 * @param {string} id the board route's id
 * @param {AgentsAnswer | null | undefined} agents
 * @returns {{ key: string, name: string } | null}
 */
export function roomOf(id, agents) {
  if (id === RECEPTION.key) return { key: RECEPTION.key, name: RECEPTION.name };
  for (const agent of listOf(agents && agents.agents)) {
    const area = areaOf(agent);
    if (!area.reception && area.key === id) return { key: area.key, name: area.name };
  }
  return null;
}

/**
 * The room key of an agent's name: the area the agents read gives it, the Reception for the planning agent or none.
 * @param {string} name @param {AgentsAnswer | null | undefined} agents
 */
export function roomKeyOf(name, agents) {
  const row = listOf(agents && agents.agents).find((a) => a.name === name) || { name };
  return areaOf(row).key;
}

/** What the Done column says when it cannot be whole. */
export const DONE_WORDS = Object.freeze({
  noClock: "What was done today could not be read.",
  noTime: "A task that ended on your task board may be missing here, because the time it ended is not kept.",
});

/**
 * Whether a done task was done in the runtime's day. Null when no record says when, or the clock is not read.
 * @param {TaskRow} task @param {ClockAnswer | null | undefined} clock
 */
export function doneToday(task, clock) {
  const start = clock && typeof clock.day_start === "string" ? Date.parse(clock.day_start) : NaN;
  const end = clock && typeof clock.day_end === "string" ? Date.parse(clock.day_end) : NaN;
  const at = typeof task.done_at === "string" ? Date.parse(task.done_at) : NaN;
  return Number.isFinite(start) && Number.isFinite(end) && Number.isFinite(at) ? at >= start && at < end : null;
}

/**
 * The name of the room a board route's id gives while the agents read is not there: the words the room has once it is.
 * @param {string} id
 */
export function roomName(id) {
  return id === RECEPTION.key ? RECEPTION.name : areaOf({ name: id }).name;
}

/**
 * One room's board, or null while it cannot be drawn: `status` or `agents` not answered, or a room whose only tasks are done ones with the clock still
 * out, of which nothing says whether today's are among them. The mount says why (`models/panel-state.js`). `clock` gives the Done column its day;
 * `clockError` says that its read failed, so that the board says it and offers to read it again; a clock still out, with rows to draw beside it, is said
 * on the Done column. `finished`: a room with no row may still have finished tasks.
 * @param {{ id: string, status: StatusAnswer | null, agents: AgentsAnswer | null, clock?: ClockAnswer | null, clockError?: boolean }} input
 * @returns {BoardModel | null}
 */
export function boardOf({ id, status, agents, clock = null, clockError = false }) {
  if (!status || !agents) return null;
  const room = roomOf(id, agents);
  if (!room) return { state: "error", room: roomName(id), error: `This project has no room "${id}".` };
  const inRoom = (/** @type {{ agent?: string | null }} */ row) => roomKeyOf(ownerOf(row), agents) === room.key;

  const decisions = listOf(status.pending).filter(inRoom);
  const waitingTasks = new Set(decisions.map((d) => d.task_id).filter((n) => typeof n === "number"));
  /** @type {Map<number, HeldRow>} */
  const held = new Map(listOf(status.held).filter((h) => typeof h.task_id === "number").map((h) => [/** @type {number} */ (h.task_id), h]));

  /** @type {BoardRow[]} */
  const waiting = decisions.map((d) => ({
    id: `${ROW.decision}${d.id}`, title: d.title || `Decision ${d.id}`, agent: shownName(ownerOf(d)), state: "waiting for you",
    extra: [requestLineOf(status, d.task_id), d.kind ? `waits for you: ${d.kind}` : null].filter(Boolean).join(" · ") || null,
  }));
  /** @type {BoardRow[]} */
  const todo = [];
  /** @type {BoardRow[]} */
  const doing = [];
  /** @type {BoardRow[]} */
  const done = [];
  let untimed = false;
  /** a done task with an end, which only the clock can place in today or not */
  let ended = false;
  /** a task of the room that is over: with no row to draw, the room still has no *open* task rather than none */
  let finished = false;
  for (const request of listOf(status.requests)) {
    for (const task of listOf(request.tasks)) {
      if (!inRoom(task)) continue;
      const state = String(task.state || "");
      /** @type {BoardRow} */
      const row = { id: `${ROW.task}${task.id}`, title: task.title || `Task ${task.id}`, agent: shownName(ownerOf(task)), state };
      finished = finished || state === "done" || state === "cancelled";
      if (state === "done") {
        if (doneToday(task, clock)) done.push(row);
        untimed = untimed || task.done_at === null;
        ended = ended || typeof task.done_at === "string";
      } else if (DOING_STATES.includes(state) || (state === "waiting" && !waitingTasks.has(task.id))) {
        doing.push(state === "waiting" ? { ...row, state: "waiting for you" } : row);
      } else if (TODO_STATES.includes(state)) {
        const hold = held.get(task.id);
        if (hold && !onlyItsTurn(hold)) {
          const block = heldBlock(hold);
          const command = block.commands.length ? block.commands[0].command : "";
          // the sentence of the reason alone: what the runtime says after it may name a place on the machine
          const reason = heldSentence(String(hold.reason));
          // a held row with a command carries the pin and its Copy; with none, the reason stands on its row and nothing is offered to copy
          if (command) row.held = { reason, command };
          else { row.extra = `held: ${reason}`; row.whole = true; }
        }
        todo.push(row);
      }
    }
  }
  if (!clock && !clockError && ended && !waiting.length && !todo.length && !doing.length && !untimed) return null;
  const doneNote = !clock && clockError ? DONE_WORDS.noClock : untimed ? DONE_WORDS.noTime : null;
  return { state: "ready", room: room.name, waiting, todo, doing, done, ...(doneNote ? { doneNote } : {}), ...(finished && !waiting.length && !todo.length && !doing.length && !done.length ? { finished } : {}),
    ...(!clock && clockError ? { doneFailed: true } : {}), ...(!clock && !clockError && ended ? { doneLoading: LOADING } : {}) };
}

/**
 * What a row id opens: the card of a waiting row's decision, the detail of any other row's task; null for an id this module did not give.
 * @param {string} id
 * @returns {{ kind: "card", decision: number } | { kind: "task", task: number } | null}
 */
export function rowTarget(id) {
  const text = String(id);
  const number = (/** @type {string} */ prefix) => (text.startsWith(prefix) && /^[0-9]{1,9}$/.test(text.slice(prefix.length)) ? Number(text.slice(prefix.length)) : null);
  const decision = number(ROW.decision);
  if (decision !== null) return { kind: "card", decision };
  const task = number(ROW.task);
  if (task !== null) return { kind: "task", task };
  return null;
}
