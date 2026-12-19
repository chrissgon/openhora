// @ts-check
// The open Replay tab's body (UB-12): the tab panel of the feed panel's third tab, on the raised surface, two blocks one under the other: the controls row
// (play or pause, "previous change" and "next change" joined in a group, the day, the speeds, the Agents filter for a project of more than 5 agents, then
// "Back to live" at the right end) and the time bar. Tab follows the markup: play or pause, previous change, next change, the day, the speeds, Agents,
// "Back to live", the time bar. Every control only calls its handler; the screen runs the replay and hands the state back with `set`.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { createTimeBar, setDisabled } from "./time-bar.js";
import { createAgentsFilter } from "./agents-filter.js";
import { MAX_LANES, SPEEDS, WORDS, mostActive, playName } from "./replay-model.js";

/** @typedef {import("./replay-model.js").Lane} Lane */
/** @typedef {import("./replay-model.js").Task} Task */
/** @typedef {import("./replay-model.js").Gap} Gap */
/** @typedef {import("../office/art/character/appearance.js").Appearance} Look */
/** @typedef {"playing" | "paused" | "ended"} Playback */
/**
 * @typedef {{ status: "ready" | "loading" | "empty", playback: Playback, day: "today" | "yesterday", speed: number, span: number, minute: number,
 *   lanes: Lane[], gaps?: Gap[], shown?: string[], dragging?: boolean }} ReplayModel
 * `lanes` holds every agent of the project in the left list's order; with more than 5, `shown` names the lanes drawn (the day's 5 most active when it is
 *   absent) and the Agents filter is drawn.
 */

/**
 * The play or pause icon button: the pause icon while the replay plays, the play icon otherwise. `cls` is the button's look.
 * @param {string} cls
 */
export function playButton(cls) {
  const button = h("button", { type: "button", class: cls });
  /** @param {Playback} playback */
  const show = (playback) => {
    const name = playName(playback);
    button.setAttribute("aria-label", name);
    button.setAttribute("title", name);
    button.replaceChildren(icon(playback === "playing" ? "pause" : "play", 16));
  };
  return { button, show };
}

/**
 * "previous change" and "next change", joined in the library's group row named "Change".
 * @param {string} cls the buttons' look
 * @param {string} groupCls
 * @param {{ onPrevious: () => void, onNext: () => void }} handlers
 */
export function stepGroup(cls, groupCls, { onPrevious, onNext }) {
  const previous = h("button", { type: "button", class: cls, "aria-label": WORDS.previous, title: WORDS.previous }, icon("skip-back", 16));
  const next = h("button", { type: "button", class: cls, "aria-label": WORDS.next, title: WORDS.next }, icon("skip-forward", 16));
  previous.addEventListener("click", () => onPrevious());
  next.addEventListener("click", () => onNext());
  return { group: h("div", { class: groupCls, role: "group", "aria-label": WORDS.change }, previous, next), previous, next };
}

/**
 * @param {{ onPlay: () => void, onPause: () => void, onPrevious: () => void, onNext: () => void, onDay: (day: "today" | "yesterday") => void,
 *   onSpeed: (speed: number) => void, onBack: () => void, onSeek: (minute: number) => void, onAgents?: (shown: string[]) => void,
 *   taskHref?: (task: Task) => string, agentLook?: (agent: string) => Look | undefined, id?: string }} handlers
 */
export function createReplayBody({ onPlay, onPause, onPrevious, onNext, onDay, onSpeed, onBack, onSeek, onAgents = () => {}, taskHref, agentLook, id }) {
  const play = playButton("pui-btn pui-outline pui-surface wb-blk-icon-btn");
  /** @type {Playback} */
  let playback = "paused";
  play.button.addEventListener("click", () => { if (playback === "playing") onPause(); else onPlay(); });
  const steps = stepGroup("pui-btn pui-outline pui-surface wb-blk-icon-btn", "pui-group-row wb-blk-rp-steps", { onPrevious, onNext });
  const day = /** @type {HTMLSelectElement} */ (h("select", { class: "pui-input wb-blk-rp-day", "aria-label": WORDS.day },
    h("option", { value: "today", text: WORDS.days.today }), h("option", { value: "yesterday", text: WORDS.days.yesterday })));
  day.addEventListener("change", () => onDay(day.value === "yesterday" ? "yesterday" : "today"));
  const speeds = SPEEDS.map((speed) => {
    const button = h("button", { type: "button", class: "pui-btn wb-blk-rp-speed", "aria-pressed": "false", text: `${speed}x` });
    button.addEventListener("click", () => onSpeed(speed));
    return { speed, button };
  });
  const speedGroup = h("div", { class: "pui-group-row wb-blk-rp-speeds", role: "group", "aria-label": WORDS.speed }, ...speeds.map((s) => s.button));
  const filter = createAgentsFilter({ onChange: (shown) => onAgents(shown), agentLook });
  const flex = h("span", { class: "wb-blk-rp-flex" });
  const back = h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-blk-rp-btn" }, icon("radio", 16), WORDS.back);
  back.addEventListener("click", () => onBack());
  const row = h("div", { class: "wb-blk-rp-row" }, play.button, steps.group, day, speedGroup, flex, back);
  const bar = createTimeBar({ onSeek, taskHref, agentLook });
  const el = h("div", { class: "wb-blk pui-card-content wb-blk-rp-body", role: "tabpanel", "aria-label": WORDS.tab, id }, row, bar.el);

  /** @param {ReplayModel} model */
  function set(model) {
    playback = model.playback;
    const loading = model.status === "loading";
    const blank = loading || model.status === "empty";
    play.show(model.playback);
    setDisabled(play.button, blank);
    setDisabled(steps.previous, blank);
    setDisabled(steps.next, blank || model.playback === "ended");
    day.value = model.day;
    for (const option of Array.from(day.children)) {
      const o = /** @type {HTMLOptionElement} */ (option);
      if (o.getAttribute("value") === model.day) o.setAttribute("selected", ""); else o.removeAttribute("selected");
    }
    setDisabled(day, loading);
    for (const { speed, button } of speeds) {
      const on = speed === model.speed;
      button.setAttribute("aria-pressed", on ? "true" : "false");
      button.classList.toggle("pui-soft", on);
      button.classList.toggle("pui-theme", on);
      button.classList.toggle("pui-outline", !on);
      button.classList.toggle("pui-surface", !on);
      setDisabled(button, blank);
    }
    // the Agents filter, after the speeds and before "Back to live", only for a project of more than 5 agents
    const agents = model.lanes.map((l) => l.agent);
    const filtered = agents.length > MAX_LANES;
    const shown = filtered ? agents.filter((a) => (model.shown || mostActive(model.lanes)).includes(a)).slice(0, MAX_LANES) : agents;
    if (filtered) {
      if (!row.contains(filter.el)) row.insertBefore(filter.el, flex);
      filter.set({ agents, shown });
      setDisabled(filter.button, blank);
    } else if (row.contains(filter.el)) {
      filter.el.remove();
    }
    bar.set({ status: model.status, span: model.span, minute: model.minute, lanes: model.lanes.filter((l) => shown.includes(l.agent)), gaps: model.gaps, dragging: model.dragging });
  }

  return { el, set, bar, filter, controls: { play: play.button, previous: steps.previous, next: steps.next, day, speedGroup, speeds: speeds.map((s) => s.button), back } };
}
