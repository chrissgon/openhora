// @ts-check
// The replay tab's pure part (UB-12): the words, the times written HH:MM, the hours under the track, the lane chart's drawing (one column per 5 minutes),
// each lane's summary for a screen reader, the side a task's tooltip opens toward, and the Agents filter's first choice. No DOM, no client.

import { shownAgent } from "../format.js";

/** The speeds of the replay, in order; 180x is the default. */
export const SPEEDS = Object.freeze([60, 180, 600]);
export const DEFAULT_SPEED = 180;
/** The track shows at most this many lanes; a project with more agents picks them with the Agents filter. */
export const MAX_LANES = 5;
/** The lane chart draws one column for each this many minutes (the playhead's steps stay one minute). */
export const COLUMN_MINUTES = 5;
/** A task whose start is at this share of the span or later opens its tooltip toward the left of its notch (the last part of the day). */
export const END_SHARE = 0.75;

/** The boards' words, verbatim. */
export const WORDS = Object.freeze({
  tab: "Replay",
  play: "Play",
  pause: "Pause",
  playAgain: "Play again",
  previous: "previous change",
  next: "next change",
  change: "Change",
  day: "Day",
  days: Object.freeze({ today: "Today", yesterday: "Yesterday" }),
  speed: "Speed",
  back: "Back to live",
  time: "Replay time",
  loading: "Loading the replay...",
  notRecorded: "not recorded",
  working: "Working",
  waiting: "Waiting for you",
  openTask: "Open task",
  agents: "Agents",
  upTo: "Up to 5 agents",
  panel: "Bottom panel",
});

/** @typedef {"working" | "waiting"} LaneState */
/** @typedef {{ state: LaneState, from: number, to: number }} Stretch  minutes from the day's start */
/** @typedef {{ id: string, n: number, title: string, from: number, to: number }} Task  `n` is the request's number */
/** @typedef {{ agent: string, stretches: Stretch[], tasks: Task[] }} Lane */
/** @typedef {{ from: number, to: number }} Gap  a stretch that was not recorded */

/**
 * A minute of the day written HH:MM; the end of a 24-hour day is "24:00".
 * @param {number} minute
 */
export function hhmm(minute) {
  const m = Math.max(0, Math.round(minute));
  return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
}

/**
 * A share written as the boards write a place on the track: three decimals and a percent sign ("40.625%").
 * @param {number} part
 * @param {number} whole
 */
export function percent(part, whole) {
  return `${(whole > 0 ? (part / whole) * 100 : 0).toFixed(3)}%`;
}

/**
 * The play or pause button's name: "Pause" while the replay plays, "Play again" once the end of the day was reached, "Play" otherwise.
 * @param {"playing" | "paused" | "ended"} playback
 */
export function playName(playback) {
  if (playback === "playing") return WORDS.pause;
  if (playback === "ended") return WORDS.playAgain;
  return WORDS.play;
}

/**
 * The hours under the track: whole hours at a step of 1, 2, 3, 4 or 6 hours (12 when more), the first step that gives at most six, never at the
 * span's start or end (the rule of the ported player's hourTicks).
 * @param {number} span the span in minutes (the day so far today, 1440 yesterday)
 * @returns {{ minute: number, label: string, at: string }[]}
 */
export function hourTicks(span) {
  const hours = (/** @type {number} */ step) => {
    /** @type {number[]} */
    const out = [];
    for (let m = step * 60; m < span; m += step * 60) out.push(m);
    return out;
  };
  let picked = hours(12);
  for (const step of [1, 2, 3, 4, 6]) {
    const found = hours(step);
    if (found.length <= 6) { picked = found; break; }
  }
  return picked.map((minute) => ({ minute, label: hhmm(minute), at: percent(minute, span) }));
}

/**
 * A lane's drawing in columns of 5 minutes: the path of its working stretches, of its waiting stretches and of its notches (one at each task's start),
 * for an SVG whose view box is `columns` wide and 1 high.
 * @param {Lane} lane
 * @param {number} span
 */
export function lanePaths(lane, span) {
  const col = (/** @type {number} */ minute) => Math.round(minute / COLUMN_MINUTES);
  /** @param {LaneState} state */
  const bars = (state) => lane.stretches.filter((s) => s.state === state).sort((a, b) => a.from - b.from).map((s) => {
    const w = col(s.to) - col(s.from);
    return `M${col(s.from)} 0h${w}v1h-${w}z`;
  }).join("");
  const notches = [...lane.tasks].sort((a, b) => a.from - b.from).map((t) => `M${col(t.from)} 0v1`).join("");
  return { columns: Math.ceil(span / COLUMN_MINUTES), working: bars("working"), waiting: bars("waiting"), notches };
}

/**
 * The lane's summary for a screen reader: "Ada: working from 06:30 to 12:10; ...; idle the rest of the time." and, when the day has stretches
 * that were not recorded, "; not recorded from 02:00 to 05:00" before the full stop.
 * @param {Lane} lane
 * @param {Gap[]} gaps
 */
export function laneSummary(lane, gaps) {
  const parts = [...lane.stretches].sort((a, b) => a.from - b.from)
    .map((s) => `${s.state === "working" ? "working" : "waiting for you"} from ${hhmm(s.from)} to ${hhmm(s.to)}`);
  parts.push("idle the rest of the time");
  for (const g of [...gaps].sort((a, b) => a.from - b.from)) parts.push(`not recorded from ${hhmm(g.from)} to ${hhmm(g.to)}`);
  return `${shownAgent(lane.agent)}: ${parts.join("; ")}.`;
}

/**
 * A task as the person reads it: "#12 · Build the pricing page".
 * @param {Task} task
 */
export function taskName(task) {
  return `#${task.n} · ${task.title}`;
}

/**
 * A task's time span: "08:40–12:10".
 * @param {Task} task
 */
export function taskSpan(task) {
  return `${hhmm(task.from)}–${hhmm(task.to)}`;
}

/**
 * The side a task's tooltip opens toward: to the right of its notch, or to its left ("end") for a task that starts in the last part of the span.
 * @param {Task} task
 * @param {number} span
 * @returns {"start" | "end"}
 */
export function tipSide(task, span) {
  return span > 0 && task.from / span >= END_SHARE ? "end" : "start";
}

/**
 * The Agents filter's first choice: the day's `max` most active agents, by working time plus waiting time, those who waited for the person first,
 * then by that time, then by the list's order. Returned in the list's order (the lanes' order).
 * @param {Lane[]} lanes in the left list's order
 * @param {number} [max]
 * @returns {string[]}
 */
export function mostActive(lanes, max = MAX_LANES) {
  const scored = lanes.map((lane, order) => {
    const time = (/** @type {LaneState} */ state) => lane.stretches.filter((s) => s.state === state).reduce((sum, s) => sum + (s.to - s.from), 0);
    const waited = time("waiting");
    return { agent: lane.agent, order, waited: waited > 0 ? 1 : 0, active: time("working") + waited };
  });
  const chosen = new Set([...scored].sort((a, b) => b.waited - a.waited || b.active - a.active || a.order - b.order).slice(0, max).map((s) => s.agent));
  return lanes.map((l) => l.agent).filter((agent) => chosen.has(agent));
}

/**
 * The Agents filter's count: "5 of 12 shown".
 * @param {number} shown
 * @param {number} all
 */
export function shownWords(shown, all) {
  return `${shown} of ${all} shown`;
}
