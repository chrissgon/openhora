// @ts-check
// The detail's model (SCREEN-8, `screens/task_detail.js`): one task with its runs (`#/p/<id>/task/<n>`), or one request with its steps
// (`#/p/<id>/request/<n>`), built from the service's answers (the plan's section 4, row 8). Pure: no document, no client, no storage; the mount
// (`mount/detail.js`) calls it on each draw with the answers it holds and the state of a Retry it sent.
//
// A task (activity REQ-46, REQ-50, REQ-60 to REQ-62): the task read (`GET /projects/{p}/tasks/{id}`, op `task`) gives the row and its runs; `status`
// gives the held record of a ready task (the dispatcher's reason, its `next` and its `commands`). Each run is drawn as its block: "Run #<id>", the skill
// and its version, the state word (the run's `ok` is "done"), the start time, Failure (the runtime's closed list, today's words) or Ending, Duration
// ("2 min", "3 h 30 min", "for 4 min" while it runs), Cost ("unknown" while not recorded), and for a failed run the runtime's sentence (`error`, as
// text). The read gives no command per run, so none is drawn (the page builds none, decisions REQ-35). Retry is offered on a failed or blocked task
// (the block's rule) only while the page's permissions allow `retry`.
// A request: `status` gives the request, its tasks (the steps, oldest first) and the decisions open on it; `agents` gives each step's room and its
// agent's state word (`models/chrome.js` `agentStates`: the live state read's, G-21, when it answered, else derived as v1 did). The request's own lines
// (G-17) are drawn by the team channel under the message that started the request (conversations REQ-53), not here.

import { PLANNING, agentStates, areaOf, shownName } from "./chrome.js";
import { heldBlock, onlyItsTurn } from "./board.js";
import { NOTHING_WORD, rowState } from "./panel-state.js";
import { clock, runningFor } from "../../format.js";
import { requestLanguageWords, requestModelWords } from "../../models.js";

/**
 * @typedef {import("../../screens/task_detail.js").TaskDetailModel} TaskDetailModel
 * @typedef {import("../../screens/task_detail.js").TaskView} TaskView
 * @typedef {import("../../screens/task_detail.js").RequestView} RequestView
 * @typedef {import("../../screens/task_detail.js").RetryOffer} RetryOffer
 * @typedef {import("../../blocks/task-detail-model.js").Run} Run
 * @typedef {import("../../blocks/task-detail-model.js").Step} Step
 * @typedef {import("./board.js").StatusAnswer} StatusAnswer
 * @typedef {import("./board.js").AgentsAnswer} AgentsAnswer
 * @typedef {import("./board.js").TaskRow} TaskRow
 * @typedef {import("./board.js").RequestRow} RequestRow
 * @typedef {import("./chrome.js").AgentRow} ChromeAgentRow
 * @typedef {{ id: number, skill?: string | null, skill_version?: string | null, status?: string, failure?: string | null, ending?: string | null,
 *   started_at?: string | null, duration_ms?: number | null, cost_usd?: number | null, error?: string | null }} RunRow
 * @typedef {{ task?: { id: number, title?: string | null, state?: string, nothing_code?: string | null, note?: string | null, go_on?: { files: number } } | null, runs?: RunRow[] }} TaskAnswer
 * @typedef {{ status: "idle" | "sending" | "refused", refusal?: string }} RetryState
 */

/** The ending words of a run (today's words, `runtime` endings). An ending the list does not hold is shown as it came. */
export const ENDING = Object.freeze({
  done: "Done", question: "Asked a question", draft_with_questions: "Wrote a draft and still has questions",
  gate: "Stopped at its confirmation gate", blocked: "Blocked, an input is missing", unclassified: "Ended in a way no rule recognises, read the reply",
});

/** The failure words of a run: the runtime's closed list (`providers/store/sqlite.py` RUN_FAILURES), in today's words. */
export const FAILURE = Object.freeze({
  timeout: "Timed out", refused: "Refused", auth: "Credential refused", adapter: "Stopped by an error", early_end: "Ended early",
  settings: "A setting is wrong", stopped: "Stopped", internal: "An error in openhora",
});

/** A run's status as the run block's state word: the store's `ok` is "done". */
export const RUN_STATE = Object.freeze({ running: "running", ok: "done", failed: "failed", cancelled: "cancelled" });

/** @template T @param {T[] | null | undefined} list @returns {T[]} */
const listOf = (list) => (Array.isArray(list) ? list : []);

/** @param {Record<string, string>} table @param {string} word */
const wordOf = (table, word) => (Object.hasOwn(table, word) ? table[word] : word);

/**
 * A finished run's duration in minutes and hours (activity REQ-61): "under a minute", "2 min", "3 h", "3 h 30 min"; null when not recorded.
 * @param {unknown} ms
 */
export function durationWords(ms) {
  if (typeof ms !== "number" || !Number.isFinite(ms) || ms < 0) return null;
  const minutes = Math.floor(ms / 60000);
  if (minutes < 1) return "under a minute";
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (!hours) return `${minutes} min`;
  return rest ? `${hours} h ${rest} min` : `${hours} h`;
}

/**
 * One run row of the task read as the run block draws it.
 * @param {RunRow} row @param {Date} now
 * @returns {Run}
 */
export function runOf(row, now) {
  const status = String(row.status || "");
  const state = wordOf(RUN_STATE, status);
  const failed = status === "failed";
  const running = status === "running";
  const skill = [row.skill, row.skill_version].filter((part) => typeof part === "string" && part).join(" ");
  const duration = running ? (runningFor(row.started_at, now) || null) : durationWords(row.duration_ms);
  return {
    number: row.id, skill, state, time: clock(row.started_at),
    failure: failed ? (row.failure ? wordOf(FAILURE, String(row.failure)) : "Failed") : null,
    ending: !failed && row.ending ? wordOf(ENDING, String(row.ending)) : null,
    duration, cost: typeof row.cost_usd === "number" && Number.isFinite(row.cost_usd) ? row.cost_usd : null,
    sentence: failed && typeof row.error === "string" && row.error ? row.error : null, command: null,
  };
}

/**
 * The held record of a task in `status`, when the dispatcher holds it for a reason that is not only its turn.
 * @param {StatusAnswer | null | undefined} status @param {number} id
 */
export function heldOf(status, id) {
  const held = listOf(status && status.held).find((h) => h.task_id === id);
  return held && !onlyItsTurn(held) ? heldBlock(held) : null;
}

/**
 * A task's detail, or null while it is not read. `answer` is the task read; `permitted` whether the page may `retry`; `retry` the state of a
 * Retry the page sent for this task.
 * @param {{ answer: TaskAnswer | null, status?: StatusAnswer | null, permitted: boolean, retry?: RetryState | null,
 *   now: Date }} input
 * @returns {TaskView | null}
 */
export function taskView({ answer, status = null, permitted, retry = null, now }) {
  const row = answer && answer.task ? answer.task : null;
  if (!row) return null;
  /** @type {RetryOffer} */
  const offer = { permitted, status: retry ? retry.status : "idle", ...(retry && retry.refusal ? { refusal: retry.refusal } : {}) };
  const state = rowState(row);
  return {
    kind: "task", back: null, retry: offer,
    task: {
      id: String(row.id), title: row.title || null, state, held: heldOf(status, row.id),
      // why there was nothing to do, or what a stopped task offers beside Retry: the service's own sentence, in the reader's language
      ...((state === NOTHING_WORD || row.go_on) && row.note ? { note: row.note } : {}), ...(row.go_on ? { goOn: true } : {}),
      runs: listOf(answer && answer.runs).map((run) => runOf(run, now)),
    },
  };
}

/**
 * A request's state word in its head. The runtime gives a request the code when one of its tasks had nothing to do, even if others did their work, so the
 * words are said only when none of its tasks is done; with one done, the request is "done" (the count and the step rows say the rest).
 * @param {RequestRow} request @param {TaskRow[]} tasks
 */
const requestState = (request, tasks) => (rowState(request) === NOTHING_WORD && tasks.some((t) => t.state === "done") ? "done" : rowState(request));

/** A task's state as a step writes it: the person's wait is "waiting for you". @param {TaskRow} task */
const stepState = (task) => (task.state === "waiting" ? "waiting for you" : rowState(task));

/** An agent's state word as the avatar's mark reads it (`task-detail-model.js` MARK). @param {string | undefined} word */
const markWord = (word) => (word === "waiting" ? "waiting for you" : word || "idle");

/**
 * A request's detail from `status` (its row and tasks, the decisions open on it) and `agents` (rooms and states). Null while `status` is not
 * read, or when it does not hold the request.
 * `liveStates` is the live state read (G-21) when it answered.
 * @param {{ id: number, status: StatusAnswer | null, agents?: AgentsAnswer | null, accepted?: boolean,
 *   liveStates?: import("./chrome.js").AgentStatesAnswer | null }} input
 * @returns {RequestView | null}
 */
export function requestView({ id, status, agents = null, accepted = true, liveStates = null }) {
  const request = listOf(status && status.requests).find((r) => r.id === id) || null;
  if (!request) return null;
  const rows = /** @type {ChromeAgentRow[]} */ (listOf(agents && agents.agents));
  /** @type {import("./chrome.js").ProjectReads} */
  const reads = /** @type {import("./chrome.js").ProjectReads} */ (/** @type {unknown} */ ({ status, agents, agentStates: liveStates }));
  const states = agents ? agentStates(reads, accepted) : new Map();
  const tasks = [...listOf(request.tasks)].sort((a, b) => a.id - b.id);
  const own = new Set([request.id, ...tasks.map((t) => t.id)]);
  const owner = (/** @type {TaskRow} */ task) => (typeof task.agent === "string" && task.agent ? task.agent : PLANNING);
  /** @type {Step[]} */
  const steps = tasks.map((task, i) => ({
    n: i + 1, title: task.title || `Task ${task.id}`, agent: shownName(owner(task)), agentState: markWord(states.get(owner(task))),
    state: stepState(task), taskId: String(task.id),
  }));
  const runningTask = tasks.find((t) => t.state === "running");
  const room = runningTask ? areaOf(rows.find((a) => a.name === owner(runningTask)) || { name: owner(runningTask) }).name : undefined;
  const chosen = [requestModelWords(request.model), requestLanguageWords(request.language)].filter(Boolean).join(" \u00b7 ");
  return {
    kind: "request", back: null,
    request: {
      number: request.id, title: request.title || null, state: requestState(request, tasks), done: tasks.filter((t) => t.state === "done").length,
      total: tasks.length, ...(room ? { room } : {}), ...(chosen ? { chosen } : {}), steps,
      waiting: listOf(status && status.pending).filter((d) => typeof d.task_id === "number" && own.has(d.task_id)).length,
    },
  };
}
