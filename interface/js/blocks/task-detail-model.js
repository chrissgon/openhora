// @ts-check
// The task detail and the day's decisions (UB-16): the pure part. The tones of the state words, the cost word, when Retry is offered, and every
// accessible name the block's regions, runs, steps and rows carry. No document.

import { kindLower } from "./inbox-model.js";
import * as format from "../format.js";

/**
 * A run of a task, as the screen hands it over: every word already in its display form (today's ending and failure words, the duration), but the cost.
 * @typedef {{ number: number, skill: string, state: string, time: string, ending?: string | null, failure?: string | null, duration?: string | null,
 *   cost?: number | null, sentence?: string | null, command?: string | null }} Run
 * @typedef {{ label: string, command: string }} HeldCommand
 * @typedef {{ reason: string, commands: HeldCommand[] }} Held
 * @typedef {{ id: string, title?: string | null, state?: string, held?: Held | null, runs?: Run[] }} Task
 * @typedef {{ n: number, title: string, agent: string, agentState: string, state: string, taskId: string }} Step
 * @typedef {{ number: number, title?: string | null, state?: string, done?: number, total?: number, room?: string, chosen?: string, steps?: Step[], waiting?: number }} Request
 * @typedef {{ id: number, kind: string, title: string, time: string, task?: string, agent?: string, agentState?: string, delegation?: string }} DayItem
 * @typedef {{ kind: string, asker: string, askerState: string, project: string, age: string, title: string, outcome: string, agent: string, agentState: string,
 *   delegation: string }} Decided
 */

/** The soft badge's tone for each state word (block rule: the state word as the soft badge in the state's colour); an unknown word is muted. */
export const STATE_TONE = Object.freeze({ failed: "error", blocked: "error", running: "success", done: "muted", ready: "muted", cancelled: "muted", held: "muted" });

/** @param {string | undefined} word @returns {string} */
export function stateTone(word) {
  const tone = /** @type {Record<string, string>} */ (STATE_TONE)[word || ""];
  return tone || "muted";
}

/** The avatar's state mark for an agent's state word; idle and any other word keep the muted square. */
export const MARK = Object.freeze({ working: "is-working", "waiting for you": "is-waiting" });

/** @param {string | undefined} word @returns {string} */
export function markOf(word) {
  return /** @type {Record<string, string>} */ (MARK)[word || ""] || "";
}

/** The colour class of a step's state word: running in the success ink, waiting for you in the warn ink, the others muted. */
export const STEP_WORD = Object.freeze({ running: "wb-blk-tk-sw-working", "waiting for you": "wb-blk-tk-sw-waiting" });

/** @param {string} word @returns {string} */
export function stepWordClass(word) {
  return /** @type {Record<string, string>} */ (STEP_WORD)[word] || "wb-blk-t-muted";
}

/** "$1.2600": a recorded cost with four decimals; a cost the runtime has not recorded yet is "unknown", never a number. */
export function costWord(/** @type {number | null | undefined} */ cost) {
  return typeof cost === "number" && Number.isFinite(cost) ? `$${cost.toFixed(4)}` : "unknown";
}

/** Retry is offered on a failed or blocked task only (activity REQ-50). */
export function retryOffered(/** @type {string | undefined} */ state) {
  return state === "failed" || state === "blocked";
}

/** The words of the block that are not data. */
export const WORDS = Object.freeze({
  close: "Close",
  runs: "Runs",
  held: "Held",
  heldBadge: "held",
  retry: "Retry",
  retrying: "Retrying...",
  retryWithheld: "The project's settings do not allow this on the page: retry.",
  reopen: "Reopen",
  reopenWithheld: "The project's settings do not allow this on the page: reopen.",
  readFailed: "The read failed.",
  failure: "Failure",
  ending: "Ending",
  duration: "Duration",
  cost: "Cost",
  copy: "Copy",
  copyCommand: "Copy the command",
  steps: "Steps",
  decisionsLink: "Decisions of this request",
  messagesLink: "Messages between agents",
  dayLead: "Reviews approved between agents, and the decisions taken under a delegation beyond the first 10 shown in the feed.",
  reviews: "Reviews approved between agents",
  delegated: "Decided under a delegation",
  dayLoading: "Loading the decisions...",
  dayEmpty: "Agents took no decision on this day.",
  backToDay: "Back to the day's decisions",
  panelSize: "Panel size",
});

/** The number of lines of delegated decisions the feed shows (activity EDGE-39). */
export const FEED_SHOWN = 10;

/** "Back to Ada". @param {string} opener */
export const backWord = (opener) => `Back to ${opener}`;

/** "Retry task t-0415". @param {string} id */
export const retryName = (id) => `Retry task ${id}`;

/** "Copy: Run the next task from the terminal". @param {string} label */
export const copyName = (label) => `Copy: ${label}`;

/** "Panel size, half". @param {string} size */
export const gripName = (size) => `${WORDS.panelSize}, ${size}`;

/**
 * The task drawer's name: "Task t-0415, failed", "Task t-0416, ready, held", "Task t-0415, the read failed"; on the phone's sheet ", half" follows.
 * @param {"ready" | "error" | "absent" | "not-accepted"} state @param {Task} task @param {string | null} [size]
 */
export function taskRegionName(state, task, size) {
  const base = state === "error" ? `Task ${task.id}, the read failed` : state === "absent" || state === "not-accepted" ? `Task ${task.id}` : `Task ${task.id}, ${task.state || ""}${task.held ? ", held" : ""}`;
  return size ? `${base}, ${size}` : base;
}

/** "Run #88, failed". @param {Run} run */
export const runName = (run) => `Run #${run.number}, ${run.state}`;

/** The request drawer's name: "Request #12, running"; when the read failed, "Request #12". @param {"ready" | "error" | "absent" | "not-accepted"} state @param {Request} request */
export function requestRegionName(state, request) {
  return state !== "ready" ? `Request #${request.number}` : `Request #${request.number}, ${request.state || ""}`;
}

/** The request's title as its head writes it: "#12 · Add the pricing page"; with no title, "Request #12". @param {Request} request */
export function requestTitle(request) {
  return request.title ? `#${request.number} · ${request.title}` : `Request #${request.number}`;
}

/** "2 of 5 steps done · now in Engineering"; with no room, the first part alone. @param {Request} request */
export function progressLine(request) {
  const first = request.total ? `${request.done || 0} of ${request.total} steps done` : "No steps yet";
  return request.room ? `${first} · now in ${request.room}` : first;
}

/** "Steps, 2 of 5 done". @param {Request} request */
export const stepsName = (request) => `Steps, ${request.done || 0} of ${request.total || 0} done`;

/** "Step 3, Build the pricing page, Ada, running". @param {Step} step */
export const stepName = (step) => `Step ${step.n}, ${step.title}, ${step.agent}, ${step.state}`;

/** "1 waiting for you": the decision link's count. @param {number} n */
export const waitingName = (n) => `${n} waiting for you`;

/** "Ada, working": an avatar's name. @param {string} agent @param {string} state */
export const avatarName = (agent, state) => `${agent}, ${state}`;

/** `under delegation "pricing-reviews"`. @param {string} delegation */
export const underDelegation = (delegation) => `under delegation "${delegation}"`;

/**
 * A day's row, read as one line: "review, Review the pricing page copy, approved between agents, task #12 · Build the pricing page, 11:40", or
 * `question, Which plan ...?, decided by Ada under delegation "pricing-reviews", 16:20`.
 * @param {DayItem} item
 */
export function dayItemName(item) {
  const kind = kindLower(item.kind);
  if (item.delegation) return `${kind}, ${item.title}, decided by ${item.agent} ${underDelegation(item.delegation)}, ${item.time}`;
  return `${kind}, ${item.title}, approved between agents, task ${item.task || ""}, ${item.time}`;
}

/** The day list's name: "Decisions agents took on 2026-11-29", then ", loading", ", empty", ", the read failed" or ", half" as the state asks. */
export function dayRegionName(/** @type {string} */ day, /** @type {"loading" | "ready" | "error"} */ state, /** @type {boolean} */ empty, /** @type {string | null | undefined} */ size) {
  let name = `Decisions agents took on ${day}`;
  if (state === "loading") name += ", loading";
  else if (state === "error") name += ", the read failed";
  else if (empty) name += ", empty";
  return size ? `${name}, ${size}` : name;
}

/** "12 decided under a delegation this day; the first 10 are also in the feed.", or "" when the feed shows them all. @param {number} total */
export function pastTenNote(total) {
  return total > FEED_SHOWN ? `${total} decided under a delegation this day; the first ${FEED_SHOWN} are also in the feed.` : "";
}

/** The decided card's name: `Question from Bruno, Northwind site, decided by Ada under delegation "pricing-reviews"`. @param {Decided} card */
export function decidedName(card) {
  return `${format.kindWord(card.kind)} from ${card.asker}, ${card.project}, decided by ${card.agent} ${underDelegation(card.delegation)}`;
}

/** The result chip: "<Kind> <outcome>", "Question answered". @param {Decided} card */
export const resultChip = (card) => `${format.kindWord(card.kind)} ${card.outcome}`;

/** The reversal record's line (decisions REQ-56): "Reopened by you. A new question waits for you." @param {string} kind */
export const reversalLine = (kind) => `Reopened by you. A new ${kindLower(kind)} waits for you.`;
