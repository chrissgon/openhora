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
// - Done (today): each done task of the room whose history (G-22, `task-history`) puts its change to done on the runtime's day (the clock read, G-6:
//   its date at its offset). While the clock or a task's history is not read (an older service answers 404), that task is not drawn: the board never
//   counts a done task as today's on a guess (D-4 of the interface plan).
// The held sentences are the runtime's closed list of the dispatcher's reasons (`runtime/dispatcher.py` REASONS), in today's words (the old page's
// `floor-model.js` HELD_SENTENCES, which the switch deletes): the task detail draws them in its Held block (`models/detail.js`).

import { PLANNING, RECEPTION, TURN_REASONS, areaOf, shownName } from "./chrome.js";
import { requestLineOf } from "./request-name.js";

/**
 * @typedef {import("../../blocks/place-board.js").BoardModel} BoardModel
 * @typedef {import("../../blocks/place-board.js").TaskRow} BoardRow
 * @typedef {{ name: string, pack?: string | null }} AgentRow
 * @typedef {{ agents?: AgentRow[] }} AgentsAnswer
 * @typedef {{ id: number, title?: string | null, agent?: string | null, state?: string, key?: string | null }} TaskRow
 * @typedef {{ id: number, title?: string | null, state?: string, tasks?: TaskRow[], model?: string | null, language?: string | null }} RequestRow
 * @typedef {{ id: number, kind?: string, title?: string | null, task_id?: number | null, agent?: string | null }} PendingRow
 * @typedef {{ name?: string, command?: string | null }} HeldCommandRow
 * @typedef {{ task_id?: number, agent?: string | null, reason?: string, next?: string | null, commands?: HeldCommandRow[] }} HeldRow
 * @typedef {{ requests?: RequestRow[], pending?: PendingRow[], held?: HeldRow[] }} StatusAnswer
 * @typedef {{ status: number, word: string, message: string, next: string | null }} ReadError
 * @typedef {{ task?: number, from?: string | null, to?: string, at?: string }} HistoryChange
 * @typedef {{ changes?: HistoryChange[] }} HistoryAnswer
 * @typedef {{ now?: string, offset_minutes?: number }} ClockAnswer
 */

/** What a held reason means, in today's words; a reason the list does not hold is shown as it came. */
export const HELD_SENTENCES = Object.freeze({
  stopped: "The agent is stopped, so it starts nothing.",
  "cap: runs per day": "The agent used all its runs for today.",
  "cap: usd per day": "The agent used all its spend for today.",
  credential: "The credential of the model is not set.",
  "secret store": "The service cannot read the secret store.",
  image: "The eval image is not on this machine.",
  "dispatch off": "The service is not dispatching tasks.",
  "agent at max_parallel": "Every slot of this agent is held; it starts when one ends.",
  "project at max_running": "The project runs as many tasks as it allows at once; it starts when one ends.",
  "artifact in use": "Another running task writes the same document; it starts when that one ends.",
  "a code task of the request runs": "Another code task of this request is running; code of one request runs one task at a time.",
  "could not start, tried again shortly": "It could not start just now; the next round tries again.",
  "start it by hand": "The dispatcher never starts this kind of task on its own; run it from the terminal (run-next or run-step).",
  waiting: "The task waits for another task; its reason is on its row.",
  "no enabled agent owns the task": "No enabled agent owns this task.",
  other: "The dispatcher held this task for a reason the page does not know.",
});

/**
 * The reasons whose `next` is a sentence, not a command (`runtime/ops_reads.py` `held_next`: for a missing credential it says where the credential is
 * not; the commands that store it are its `commands`). For every other reason `next` is the command that gets past it, or null.
 */
export const SENTENCE_NEXT = Object.freeze(["credential"]);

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
  return known === undefined ? reason : known;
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
  if (next && !sentenceNext) commands.push({ label: NEXT_LABELS[reason] || "Get past it from the terminal", command: next });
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

/**
 * The done tasks of a room (each task's id), whose history the board reads to tell which were done today. Empty while a read is missing.
 * @param {{ id: string, status: StatusAnswer | null, agents: AgentsAnswer | null }} input
 * @returns {number[]}
 */
export function doneTasksOf({ id, status, agents }) {
  if (!status || !agents) return [];
  const room = roomOf(id, agents);
  if (!room) return [];
  const out = [];
  for (const request of listOf(status.requests)) {
    for (const task of listOf(request.tasks)) {
      if (task.state === "done" && roomKeyOf(ownerOf(task), agents) === room.key) out.push(task.id);
    }
  }
  return out;
}

/** The local date (YYYY-MM-DD) of an instant at an offset in minutes, or null. @param {unknown} at @param {number} offset */
function localDay(at, offset) {
  const ms = typeof at === "string" ? Date.parse(at) : NaN;
  return Number.isFinite(ms) ? new Date(ms + offset * 60000).toISOString().slice(0, 10) : null;
}

/**
 * Whether a task's history puts its last change to done on the clock's day. False while the clock or the history is not read.
 * @param {HistoryAnswer | null | undefined} history @param {ClockAnswer | null | undefined} clock
 */
export function doneToday(history, clock) {
  if (!clock || typeof clock.now !== "string") return false;
  const offset = typeof clock.offset_minutes === "number" ? clock.offset_minutes : 0;
  const today = localDay(clock.now, offset);
  const changes = listOf(history && history.changes).filter((c) => c.to === "done");
  const last = changes[changes.length - 1];
  return Boolean(today && last && localDay(last.at, offset) === today);
}

/**
 * One room's board. `status` and `agents` are the answers (null while not read); `errors` are the errors of those two reads, the first that is set
 * drawn. Null while the board cannot be drawn yet (a read not answered and no error): the panel waits closed rather than draw an empty room. `clock` and
 * `histories` (each done task's history by its id, as `doneTasksOf` names them) give the Done column; with either missing a task is not drawn there.
 * @param {{ id: string, status: StatusAnswer | null, agents: AgentsAnswer | null, errors?: (ReadError | null)[], clock?: ClockAnswer | null,
 *   histories?: Map<number, HistoryAnswer | null> }} input
 * @returns {BoardModel | null}
 */
export function boardOf({ id, status, agents, errors = [], clock = null, histories = new Map() }) {
  const error = errors.find(Boolean) || null;
  const fallback = id === RECEPTION.key ? RECEPTION.name : id;
  if (error && (!status || !agents)) return { state: "error", room: fallback, error: error.message || null };
  if (!status || !agents) return null;
  const room = roomOf(id, agents);
  if (!room) return { state: "error", room: fallback, error: `This project has no room "${id}".` };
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
  for (const request of listOf(status.requests)) {
    for (const task of listOf(request.tasks)) {
      if (!inRoom(task)) continue;
      const state = String(task.state || "");
      /** @type {BoardRow} */
      const row = { id: `${ROW.task}${task.id}`, title: task.title || `Task ${task.id}`, agent: shownName(ownerOf(task)), state };
      if (state === "done") {
        if (doneToday(histories.get(task.id), clock)) done.push(row);
      } else if (DOING_STATES.includes(state) || (state === "waiting" && !waitingTasks.has(task.id))) {
        doing.push(state === "waiting" ? { ...row, state: "waiting for you" } : row);
      } else if (TODO_STATES.includes(state)) {
        const hold = held.get(task.id);
        if (hold && !onlyItsTurn(hold)) {
          const block = heldBlock(hold);
          const command = block.commands.length ? block.commands[0].command : "";
          // a held row with a command carries the pin and its Copy; with none, the reason stands on its row and nothing is offered to copy
          if (command) row.held = { reason: String(hold.reason), command };
          else row.extra = `held: ${hold.reason}`;
        }
        todo.push(row);
      }
    }
  }
  return { state: "ready", room: room.name, waiting, todo, doing, done };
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
