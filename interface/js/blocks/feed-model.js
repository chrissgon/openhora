// @ts-check
// The feed's pure part (UB-05): the words of an agent's state, the kind of each line and its icon and badge, and the accessible names of a line, an avatar,
// the marquee and the pill. No DOM, nothing read or sent.

/**
 * An agent's state: the seven states of the status square, and "loading" while the state is not read yet.
 * @typedef {"working" | "waiting" | "held" | "queued" | "idle" | "off" | "not-accepted" | "loading"} AgentState
 */

/**
 * One line of the feed. `kind`: a doing-now line, a decision, a message between agents, a task, a request, or the day's summary of the decisions agents took.
 * A message carries `to` (the recipient) and `word` (its kind word). `repeat` counts identical lines folded into one. `agentId` and `to.id`: the agents' ids as
 * the service gives them, the key of the avatar's look (the name when not given).
 * @typedef {{ id: string, time: string, kind: "doing" | "decision" | "message" | "task" | "request" | "summary", text: string, agent?: string, agentId?: string,
 *   area?: string, state?: AgentState, to?: { agent: string, id?: string, state: AgentState }, word?: "question" | "delivery" | "request" | "notice",
 *   repeat?: number }} FeedLine
 */

/** The word a screen reader hears after an agent's name, for each state (the canvas's labels). */
export const STATE_NAMES = Object.freeze({
  working: "working", waiting: "waiting for you", held: "held", queued: "queued", idle: "idle", off: "off", "not-accepted": "not accepted", loading: "state loading",
});

/** The icon of each kind of line, and the class that colours it: doing-now in the doing blue, a decision in the warn ink, the others muted. */
export const LINE_ICONS = Object.freeze({
  doing: ["activity", "wb-blk-ic-doing"],
  decision: ["circle-alert", "wb-blk-ic-decision"],
  message: ["message-square", "wb-blk-t-muted"],
  task: ["circle-check", "wb-blk-t-muted"],
  request: ["file-text", "wb-blk-t-muted"],
  summary: ["check", "wb-blk-t-muted"],
});

/** The soft badge of each kind word of a message between agents, in the kind's colour, no border. */
export const WORD_BADGES = Object.freeze({
  question: "pui-badge pui-soft pui-theme",
  delivery: "pui-badge pui-soft pui-success",
  request: "pui-badge pui-soft pui-inverse",
  notice: "pui-badge pui-soft pui-muted",
});

/**
 * "<agent>, <state>": the avatar's accessible name and tooltip.
 * @param {string} agent
 * @param {AgentState} state
 */
export function avatarName(agent, state) {
  return `${agent}, ${STATE_NAMES[state] || STATE_NAMES.loading}`;
}

/**
 * The line's accessible name: "10:42, Ada, Engineering: writing site/pricing.html"; a message "10:38, Ada, Engineering → Clara, question: ..."; the summary its text
 * alone; ", 3 identical lines" at the end of a folded line. A part that is not given (the area, a message's word) is left out with its comma.
 * @param {FeedLine} line
 */
export function lineName(line) {
  const repeat = line.repeat && line.repeat > 1 ? `, ${repeatName(line.repeat)}` : "";
  if (line.kind === "summary" || !line.agent) return `${line.text}${repeat}`;
  const who = [line.time, line.agent, line.area].filter(Boolean).join(", ");
  if (line.kind === "message" && line.to) return `${who} → ${[line.to.agent, line.word].filter(Boolean).join(", ")}: ${line.text}${repeat}`;
  return `${who}: ${line.text}${repeat}`;
}

/**
 * The marquee's accessible name: "Newest line: Ada, Engineering, writing site/pricing.html".
 * @param {FeedLine} line
 */
export function marqueeName(line) {
  return `Newest line: ${[line.agent, line.area, line.text].filter(Boolean).join(", ")}`;
}

/**
 * The pill's words: its text "3 new" and its name "3 new, jump to the newest".
 * @param {number} count
 */
export function pillWords(count) {
  return { text: `${count} new`, name: `${count} new, jump to the newest` };
}

/**
 * The note a state filter of the side list writes while it hides lines: "Without waiting for you (side list filter)".
 * @param {string} filter the state word of the filter
 */
export function filterNote(filter) {
  return `Without ${filter} (side list filter)`;
}

/** The repeat badge's name: "3 identical lines". */
export function repeatName(/** @type {number} */ count) {
  return `${count} identical lines`;
}
