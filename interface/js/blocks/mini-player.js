// @ts-check
// The mini player (UB-12, UB-12c): the closed feed panel's header line content while a replay is on, after the tabs and in place of the marquee (alone
// on the phone, under the sheet's handle). Not a second container: its root takes no box (`display: contents`), so its parts stand in the line itself:
// play or pause, "previous change" and "next change" joined in a group, "Replay HH:MM", the flexible gap, "Back to live" in the line's link style, and the
// 2 px progress line on the line's bottom edge (decorative: the time is its text). The day, the speeds and the track are the open tab's.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { playButton, stepGroup } from "./replay-body.js";
import { setDisabled } from "./time-bar.js";
import { WORDS, hhmm } from "./replay-model.js";

/** @typedef {"playing" | "paused" | "ended"} Playback */

/**
 * The progress line: the theme colour over the border colour, as far into the day as the playhead is. `alone` draws it outside a line.
 * @param {number} share 0 to 100
 * @param {{ alone?: boolean }} [options]
 */
export function progressLine(share, { alone = false } = {}) {
  const fill = h("span");
  fill.style.setProperty("--wb-share", `${Math.min(100, Math.max(0, share)).toFixed(1)}%`);
  return h("span", { class: alone ? "wb-blk wb-blk-rp-progress is-alone" : "wb-blk-rp-progress", "aria-hidden": "true" }, fill);
}

/**
 * The share of the span the playhead has passed, 0 to 100, as the progress line draws it.
 * @param {number} minute
 * @param {number} span
 */
export function progressShare(minute, span) {
  return span > 0 ? Math.min(100, Math.max(0, (minute / span) * 100)) : 0;
}

/**
 * `phone`: the parts keep the computer's visible size and get invisible hit areas that neighbours split at the midpoint.
 * @param {{ onPlay: () => void, onPause: () => void, onPrevious: () => void, onNext: () => void, onBack: () => void, phone?: boolean }} handlers
 */
export function createMiniPlayer({ onPlay, onPause, onPrevious, onNext, onBack, phone = false }) {
  const play = playButton("pui-btn pui-link pui-surface wb-blk-icon-sm");
  /** @type {Playback} */
  let playback = "paused";
  play.button.addEventListener("click", () => { if (playback === "playing") onPause(); else onPlay(); });
  const steps = stepGroup("pui-btn pui-link pui-surface wb-blk-icon-sm", "pui-group-row wb-blk-rp-steps", { onPrevious, onNext });
  const time = h("span", { class: "wb-blk-rp-time" });
  const back = h("button", { type: "button", class: "pui-btn pui-link pui-surface wb-blk-rp-back-sm" }, icon("radio", 16), WORDS.back);
  back.addEventListener("click", () => onBack());
  const progress = progressLine(0);
  const el = h("div", { class: phone ? "wb-blk wb-blk-rp-mini is-phone" : "wb-blk wb-blk-rp-mini" }, play.button, steps.group, time, h("span", { class: "wb-blk-head-gap" }), back, progress);

  /**
   * Loading, and a day or a stretch with no record (`blank`): the same parts with play disabled.
   * @param {{ playback: Playback, minute: number, span: number, blank?: boolean }} model
   */
  function set(model) {
    playback = model.playback;
    play.show(model.playback);
    setDisabled(play.button, Boolean(model.blank));
    setDisabled(steps.next, model.playback === "ended");
    time.textContent = `${WORDS.tab} ${hhmm(model.minute)}`;
    const fill = /** @type {HTMLElement} */ (progress.children[0]);
    fill.style.setProperty("--wb-share", `${progressShare(model.minute, model.span).toFixed(1)}%`);
  }

  return { el, set, controls: { play: play.button, previous: steps.previous, next: steps.next, back } };
}
