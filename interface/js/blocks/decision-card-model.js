// @ts-check
// The decision card's pure model (UB-15): the buttons a decision draws, their "-ing" words, the card's fixed sentences, the words of its resolved line
// and its names. No document. The words are today's (`interface/js/floor/cards.js`) and the copy the decisions spec approved (REQ-55 to REQ-57).

import * as format from "../format.js";

/**
 * @typedef {"waiting" | "working" | "idle"} AgentState
 * @typedef {{ key: string, name: string, state: AgentState }} CardAgent
 * @typedef {[string, string, string]} Button  the word of `actions` it sends, its label, its "-ing" word
 */

/** The buttons of each kind in today's order, by the word of `actions` each sends, with its "-ing" word. The first is the solid one, drawn at the right end. */
export const BUTTONS = Object.freeze({
  question: /** @type {Button[]} */ ([["answered", "Send answer", "Sending..."]]),
  acceptance: /** @type {Button[]} */ ([["accepted", "Accept", "Accepting..."], ["rejected", "Reject", "Rejecting..."]]),
  review: /** @type {Button[]} */ ([["released", "Release (stays a draft)", "Releasing..."], ["answered", "Send back with a comment", "Sending..."]]),
  plan: /** @type {Button[]} */ ([["approved", "Approve this plan", "Approving..."], ["rejected", "Reject", "Rejecting..."]]),
  effect: /** @type {Button[]} */ ([["approved", "Approve this content", "Approving..."], ["rejected", "Reject", "Rejecting..."]]),
});

/** The buttons of the unrecognised route (a question whose reply named no flow): they are not words of `actions`, and the page draws them itself. */
export const ROUTE_BUTTONS = Object.freeze({
  choose: /** @type {Button} */ (["choose-flow", "Choose a flow", "Reading the flows..."]),
  cancel: /** @type {Button} */ (["cancel-request", "Cancel the request", "Cancelling..."]),
  route: /** @type {Button} */ (["route", "Route with this flow", "Routing..."]),
});

/** The operation each word asks of the page's policy, as the line under the controls names it (`js/permissions.js`). */
export const OPS = Object.freeze({ approved: "approve", accepted: "approve", rejected: "reject", answered: "answer", released: "release", reopen: "answer", route: "route" });

/** The words whose request is a job: while it runs, "Working..." stands beside the buttons (today's `isJob`). */
const JOBS = Object.freeze({ question: ["route"], effect: ["approved"], plan: ["approved"], acceptance: ["accepted"], review: ["released"] });

/** The kinds whose title carries "Plain text" (a question, also of an unrecognised route, an acceptance and a review). */
export const PLAIN_KINDS = Object.freeze(["question", "acceptance", "review"]);

/** The card's own sentences (decisions REQ-56; copy approved by the maintainer 2026-12-01) and today's fixed lines. */
export const COPY = Object.freeze({
  publishLabel: "Exact content of the publish (what will be sent):",
  publishName: "Exact content of the publish",
  publishLine: "Nothing is sent before you approve this content.",
  deliverLabel: "The delivery: what your approval covers",
  deliverName: "The delivery document",
  deliverLine: "Nothing is marked downloadable before you approve this content.",
  creditsLabel: "Credit to put in the caption (text from the library, not checked by the platform)",
  creditsName: "The credits of the pictures",
  soundsLabel: "The sounds in the video and their licences, as you stated them",
  soundsName: "The sounds and their licences",
  scanLabel: "Read by the computer in the finished video, not checked",
  scanName: "What the computer read in the finished video",
  lanLine: "A video is approved only on the page opened where the platform runs, never from another device.",
  note: "Note (optional, used when you reject)",
  answer: "Your answer",
  answerHint: "Ctrl or Cmd plus Enter sends.",
  plain: "Plain text",
  documentLine: "Delivering a document is not available on this page yet.",
  working: "Working...",
  loading: "Loading the decision...",
  internal: "Something went wrong and the result is not known. Load the page again to see whether it was taken.",
  outOfDate: "This card is out of date. Nothing was sent; it was loaded again.",
  notAccepted: "Not sent: this project's settings wait to be accepted. Until then its agents do not work.",
  copyAccept: "Copy: Accept the configuration",
  copy: "Copy",
  close: "Close",
  waitsTitle: "Before it starts",
  waitsNote: "Tick Go ahead to start a task without waiting for what is listed; a task you leave unticked waits.",
  planTasks: "Plan tasks",
  planText: "Plan as text",
  stops: "If you approve this plan as it is, it stops before the end. A file it needs does not exist yet:",
  cycles: "Some tasks wait for each other, so their order was left open.",
  reply: "Show the agent's reply",
  replyName: "The planning agent's reply",
  flow: "Flow",
  flowHint: "The request is planned from this flow.",
  returned: "Returned",
  kept: "Kept",
  open: "Open",
  comment: "Comment",
  handOver: "Hand a file over",
  dropIdle: "Drop a file here or click to choose",
  dropOver: "Drop to add",
  verdict: "Record a verdict",
  reopen: "Reopen",
  peers: "reviewed by peers",
});

/** The columns of a plan's table, in today's order. */
export const PLAN_COLUMNS = Object.freeze([["n", "#"], ["title", "Task"], ["skill", "Skill"], ["agent", "Agent"], ["after", "After"], ["milestone", "Milestone"], ["web", "Web"]]);

/** Today's verdict words of a run (the "Record a verdict" disclosure of a review). */
export const VERDICTS = Object.freeze(["worked", "corrected", "failed"]);

/** The state words of an agent, as its avatar's name says them. */
export const STATE_WORDS = Object.freeze({ waiting: "waiting for you", working: "working", idle: "idle" });

/** @param {CardAgent} agent @returns {string} */
export function avatarName(agent) {
  return `${agent.name}, ${STATE_WORDS[agent.state] || STATE_WORDS.idle}`;
}

/**
 * The buttons a card draws, in the drawn order (every other word as an outline button, then the first word, solid, at the right end): for each word of the
 * kind's list that is in `actions`, minus the words the page's policy withholds and, on a LAN page, the approval of a delivery. An unknown word is not drawn.
 * @param {string} kind
 * @param {string[]} actions
 * @param {{ withheld?: string[], lanDelivery?: boolean }} [options]
 * @returns {{ word: string, label: string, busy: string, solid: boolean }[]}
 */
export function buttonsFor(kind, actions, { withheld = [], lanDelivery = false } = {}) {
  const list = /** @type {Record<string, Button[]>} */ (BUTTONS)[kind] || [];
  const words = Array.isArray(actions) ? actions : [];
  const known = list.filter(([word]) => words.includes(word));
  const drawn = known.map(([word, label, busy], i) => ({ word, label, busy, solid: i === 0 }))
    .filter((b) => !withheld.includes(b.word) && !(lanDelivery && b.word === "approved"));
  return drawn.filter((b) => !b.solid).concat(drawn.filter((b) => b.solid));
}

/**
 * The line under the remaining controls for the words the page's policy withholds (decisions REQ-23), or "" when none is.
 * @param {string[]} words
 * @returns {string}
 */
export function withheldLine(words) {
  /** @type {string[]} */
  const ops = [];
  for (const word of words) {
    const op = /** @type {Record<string, string>} */ (OPS)[word] || word;
    if (!ops.includes(op)) ops.push(op);
  }
  return ops.length ? `The project's settings do not allow this on the page: ${ops.join(", ")}.` : "";
}

/** @param {string} kind @param {string} word @returns {boolean} */
export function isJob(kind, word) {
  const jobs = /** @type {Record<string, string[]>} */ (JOBS)[kind] || [];
  return jobs.includes(word);
}

/**
 * The result chip of a resolved card: the kind's word and its outcome ("Effect approved"), or the unrecognised route's own words.
 * @param {string} kind
 * @param {string} outcome
 * @returns {string}
 */
export function resultText(kind, outcome) {
  if (outcome === "routed") return "Request routed";
  if (outcome === "cancelled") return "Request cancelled";
  return `${format.kindWord(kind)} ${outcome}`;
}

/** @param {number} left @returns {string} */
export function nextLabel(left) {
  return `Next decision (${left} left)`;
}

/** The line the kept resolved line adds after "Reopen" (REQ-56). @param {string} kind @returns {string} */
export function reopenedLine(kind) {
  const word = format.kindWord(kind).toLowerCase();
  return `Reopened by you. A new ${word} waits for you.`;
}

/** The card's accessible name: "Effect from Bruno, Northwind site". @param {string} kind @param {string} agentName @param {string} projectName */
export function cardName(kind, agentName, projectName) {
  return `${format.kindWord(kind)} from ${agentName}, ${projectName}`;
}

/** The hint under the drop zone (copy approved 2026-12-02). @param {number | string} taskId @param {string} limit */
export function dropHint(taskId, limit) {
  return `To task #${taskId}. At most ${limit}.`;
}

/** The refusal of a file over the limit (copy approved 2026-12-02). @param {string} limit */
export function dropRefusal(limit) {
  return `This file is larger than ${limit}.`;
}

/** The codes that change the order of what is seen: a sentence names them first. */
const DIRECTION = /^U\+(061C|070F|200E|200F|202[A-E]|206[6-9])$/;

/**
 * The sentence over content that holds characters nobody can see (B6c): how many, which codes (at most six, those of direction first), and where they are
 * seen: marked below, under "Plain text", or nothing said.
 * @param {string} subject @param {boolean} many whether the subject is plural @param {number} count @param {string[]} codes
 * @param {"marked" | "plain" | ""} where
 * @returns {string}
 */
export function hiddenLine(subject, many, count, codes, where) {
  const one = count === 1;
  const ordered = [...codes.filter((c) => DIRECTION.test(c)), ...codes.filter((c) => !DIRECTION.test(c))];
  const named = ordered.slice(0, 6).join(", ") + (ordered.length > 6 ? ` and ${ordered.length - 6} more codes` : "");
  const tail = where === "marked" ? ` ${one ? "It is" : "They are"} marked below.` : where === "plain" ? ` Plain text shows where ${one ? "it is" : "they are"}.` : "";
  return `${subject} ${many ? "hold" : "holds"} ${count} ${one ? "character" : "characters"} that cannot be seen: ${named}.${tail}`;
}

/** "Go ahead on <task>": the label of a waiting task's check box. @param {string} task */
export function goAheadLabel(task) {
  return `Go ahead on ${task}`;
}

/** @param {string} what @returns {string} */
export function waitsFor(what) {
  return `waits for ${what}`;
}
