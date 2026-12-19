// @ts-check
// The replay's model (SCREEN-11, the time-lapse on the bottom panel's Replay tab): pure functions that hold the replay's state and answer its controls,
// play, pause, the previous and next change, the day, the speed, the bar and the Agents filter, and the clock's step. No DOM, no client, no timer: the
// mount runs the clock and hands each state to the screen.
// The day's record is not read in v1: the service has no state timeline yet (G-23, `GET …/timeline`), so the replay opens on its "empty" status, the
// whole span drawn as not recorded and play disabled, never an invented lane (D-4). The page switch PS-G23 gives `withRecord` the lanes it reads.
// Assumption: the span of today is the minutes since midnight on the browser's clock, and yesterday's is a whole day, until the runtime's clock read
// (G-6) gives the runtime's day.

import { DEFAULT_SPEED, MAX_LANES, SPEEDS } from "../../blocks/replay-model.js";

/**
 * @typedef {import("../../blocks/replay-body.js").ReplayModel} ReplayModel
 * @typedef {import("../../blocks/replay-model.js").Lane} Lane
 * @typedef {import("../../blocks/replay-model.js").Gap} Gap
 * @typedef {import("../../screens/timelapse.js").TimelapseModel} TimelapseModel
 * @typedef {"today" | "yesterday"} Day
 */

/** The minutes of a whole day. */
export const DAY_MINUTES = 1440;

/** The clock's step while the replay plays, in milliseconds of the page's time. */
export const TICK_MS = 250;

/**
 * The span of a day in minutes: yesterday is a whole day; today is the minutes since midnight on the browser's clock, at least one.
 * @param {Day} day
 * @param {Date} now
 */
export function spanOf(day, now) {
  if (day === "yesterday") return DAY_MINUTES;
  const minutes = now.getHours() * 60 + now.getMinutes();
  return Math.max(1, Math.min(DAY_MINUTES, minutes));
}

/**
 * The replay as it opens: the panel open on its Replay tab, today, paused at the day's start, at the default speed, and no record (G-23): the "empty"
 * status draws the span as not recorded.
 * @param {Date} now
 * @returns {TimelapseModel}
 */
export function startReplay(now) {
  return { view: "open", replay: { status: "empty", playback: "paused", day: "today", speed: DEFAULT_SPEED, span: spanOf("today", now), minute: 0, lanes: [], gaps: [] } };
}

/**
 * The replay with a day's record read (PS-G23): its lanes and the stretches not recorded, "ready" when any lane holds a stretch or a task, else "empty".
 * @param {TimelapseModel} model
 * @param {{ lanes: Lane[], gaps?: Gap[] }} record
 * @returns {TimelapseModel}
 */
export function withRecord(model, { lanes, gaps = [] }) {
  const some = lanes.some((l) => l.stretches.length > 0 || l.tasks.length > 0);
  return change(model, { status: some ? "ready" : "empty", lanes, gaps, playback: some ? model.replay.playback : "paused" });
}

/** @param {TimelapseModel} model @param {Partial<ReplayModel>} parts @returns {TimelapseModel} */
function change(model, parts) {
  return { ...model, replay: { ...model.replay, ...parts } };
}

/**
 * Every minute at which a lane changes (a stretch or a task starts or ends), in order, each once: the stops of "previous change" and "next change".
 * @param {Lane[]} lanes
 * @returns {number[]}
 */
export function changes(lanes) {
  /** @type {Set<number>} */
  const at = new Set();
  for (const lane of lanes) {
    for (const s of lane.stretches) { at.add(s.from); at.add(s.to); }
    for (const t of lane.tasks) { at.add(t.from); at.add(t.to); }
  }
  return [...at].sort((a, b) => a - b);
}

/**
 * Play: only a day with a record plays; an ended replay starts again from the day's start.
 * @param {TimelapseModel} model
 * @returns {TimelapseModel}
 */
export function play(model) {
  if (model.replay.status !== "ready") return model;
  return change(model, { playback: "playing", minute: model.replay.playback === "ended" ? 0 : model.replay.minute });
}

/** Pause. @param {TimelapseModel} model @returns {TimelapseModel} */
export function pause(model) {
  return model.replay.playback === "playing" ? change(model, { playback: "paused" }) : model;
}

/**
 * The playhead moved to `minute` (the bar, a change button), kept inside the span: at the span's end the replay has ended; an ended replay moved back
 * is paused.
 * @param {TimelapseModel} model
 * @param {number} minute
 * @returns {TimelapseModel}
 */
export function seek(model, minute) {
  const span = model.replay.span;
  const at = Math.max(0, Math.min(span, Math.round(Number(minute) || 0)));
  const playback = at >= span ? "ended" : model.replay.playback === "ended" ? "paused" : model.replay.playback;
  return change(model, { minute: at, playback });
}

/** The change before the playhead, else the day's start. @param {TimelapseModel} model @returns {TimelapseModel} */
export function previous(model) {
  const before = changes(model.replay.lanes).filter((m) => m < model.replay.minute);
  return seek(model, before.length ? before[before.length - 1] : 0);
}

/** The change after the playhead, else the span's end. @param {TimelapseModel} model @returns {TimelapseModel} */
export function next(model) {
  const after = changes(model.replay.lanes).find((m) => m > model.replay.minute);
  return seek(model, after === undefined ? model.replay.span : after);
}

/**
 * Another day: its span, paused, the playhead kept inside it, and no record until the day's record is read (the lanes of the other day are not this
 * day's).
 * @param {TimelapseModel} model
 * @param {Day} day
 * @param {Date} now
 * @returns {TimelapseModel}
 */
export function pickDay(model, day, now) {
  if (day !== "today" && day !== "yesterday") return model;
  const span = spanOf(day, now);
  return change(model, { day, span, minute: Math.min(model.replay.minute, span), playback: "paused", status: "empty", lanes: [], gaps: [], shown: undefined });
}

/** A speed of the list; any other is ignored. @param {TimelapseModel} model @param {number} speed @returns {TimelapseModel} */
export function setSpeed(model, speed) {
  return SPEEDS.includes(speed) ? change(model, { speed }) : model;
}

/** The lanes the Agents filter shows, at most five of the day's agents. @param {TimelapseModel} model @param {string[]} shown @returns {TimelapseModel} */
export function showAgents(model, shown) {
  const agents = new Set(model.replay.lanes.map((l) => l.agent));
  return change(model, { shown: shown.filter((a) => agents.has(a)).slice(0, MAX_LANES) });
}

/** The panel opened or closed to its line with the mini player. @param {TimelapseModel} model @param {"open" | "closed"} view @returns {TimelapseModel} */
export function setView(model, view) {
  return view === "open" || view === "closed" ? { ...model, view } : model;
}

/**
 * One step of the clock while the replay plays: `elapsed` milliseconds of the page's time move the playhead by that many seconds times the speed, in
 * minutes of the day; at the span's end it has ended.
 * @param {TimelapseModel} model
 * @param {number} elapsed
 * @returns {TimelapseModel}
 */
export function tick(model, elapsed) {
  if (model.replay.playback !== "playing" || model.replay.status !== "ready") return model;
  const minutes = (Math.max(0, elapsed) / 1000) * model.replay.speed / 60;
  const at = Math.min(model.replay.span, model.replay.minute + minutes);
  return change(model, { minute: at, playback: at >= model.replay.span ? "ended" : "playing" });
}
