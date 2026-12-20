// @ts-check
// The mount of SCREEN-11, the time-lapse (`#/p/<id>/timelapse`): the building replayed, the bottom panel on its Replay tab. It holds the replay's state
// (`models/replay.js`), answers its controls and runs its clock while it plays, and draws it in the base's frame: on a computer the replay's panel in the
// place of the frame's bottom panel, on a phone the sheet's line and tab. Feed or Team ends the replay through the panel's own tab handler (the feed part
// keeps the panel's memory); "Back to live", the mini player's close and Escape close the route to the building, once.
// It holds, through the read cache, the timeline of the day picked (`timeline`, G-23; today or yesterday) and the runtime's clock (`clock`, G-6), and
// turns them into the replay's lanes and span (`models/replay.js`); a day with no stretch, or a service without the read, draws the "empty" status,
// the span not recorded and play disabled (D-4).

import { taskHash } from "../routes.js";
import { createScreen } from "../../screens/timelapse.js";
import * as replays from "../models/replay.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../models/replay.js").TimelapseModel} TimelapseModel
 * @typedef {import("../../screens/timelapse.js").TimelapseHandlers} TimelapseHandlers
 */

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  /** @type {TimelapseModel} */
  let model = replays.startReplay(new Date());
  /** @type {ReturnType<typeof createScreen> | null} */
  let screen = null;
  /** @type {MountContext["frame"]} */
  let frame = null;
  /** @type {ReturnType<typeof setInterval> | null} */
  let timer = null;
  let last = 0;
  /** set once the replay asked its route to close: a second ask (Escape after "Back to live" in one press) closes nothing more */
  let left = false;
  /** @type {{ key: string, timeline: import("../reads.js").ReadHandle, clock: import("../reads.js").ReadHandle | null } | null} the day's reads */
  let held = null;
  /** the timeline answer last turned into lanes, and the span it was cut at */
  let applied = /** @type {{ value: unknown, span: number }} */ ({ value: undefined, span: -1 });

  function release() {
    if (!held) return;
    held.timeline.release();
    if (held.clock) held.clock.release();
    held = null;
  }

  /** Hold the reads of the day picked, and bring the model to what they hold. */
  function sync() {
    const project = ctx.route.project;
    const fn = ctx.api.timeline;
    const key = project && typeof fn === "function" ? `${project}\n${model.replay.day}` : "";
    if (held && held.key !== key) release();
    if (key && project && !held) {
      held = { key, timeline: ctx.reads.use({ project, read: "timeline" }, fn, project, { day: model.replay.day }),
        clock: typeof ctx.api.clock === "function" ? ctx.reads.use({ project: null, read: "clock" }, ctx.api.clock) : null };
      applied = { value: undefined, span: -1 };
    }
    const clock = held && held.clock ? held.clock.state().value : null;
    model = replays.atSpan(model, replays.spanAt(model.replay.day, clock));
    if (!held) return;
    const state = held.timeline.state();
    if (!state.loaded && !state.error) { model = replays.loading(model); return; }
    const value = state.error ? null : state.value;
    if (value === applied.value && model.replay.span === applied.span && model.replay.status !== "loading") return;
    applied = { value, span: model.replay.span };
    model = replays.withRecord(model, { lanes: replays.lanesOf(value, replays.clockOf(clock).offset, model.replay.span) });
  }

  function draw() {
    if (!screen) return;
    screen.set(model);
    // the base draws the frame's own panel on every draw and sets how it stands: the replay's panel stands in its place, so its view is the frame's
    if (frame && !("shell" in frame)) frame.setPanel(model.view);
    clock();
  }

  /** @param {TimelapseModel} next */
  function become(next) {
    model = next;
    draw();
  }

  /** Run the clock while the replay plays, and stop it otherwise. */
  function clock() {
    const playing = model.replay.playback === "playing" && model.replay.status === "ready";
    if (playing && timer === null) {
      last = Date.now();
      timer = setInterval(() => {
        const now = Date.now();
        const step = now - last;
        last = now;
        become(replays.tick(model, step));
      }, replays.TICK_MS);
    } else if (!playing && timer !== null) {
      clearInterval(timer);
      timer = null;
    }
  }

  /** Close the route to the building, once. */
  function leave() {
    if (left) return;
    left = true;
    ctx.close();
  }

  /** @type {TimelapseHandlers} */
  const handlers = {
    onPlay: () => become(replays.play(model)),
    onPause: () => become(replays.pause(model)),
    onPrevious: () => become(replays.previous(model)),
    onNext: () => become(replays.next(model)),
    onDay: (day) => { model = replays.pickDay(model, day, new Date()); sync(); draw(); },
    onSpeed: (speed) => become(replays.setSpeed(model, speed)),
    onSeek: (minute) => become(replays.seek(model, minute)),
    onAgents: (shown) => become(replays.showAgents(model, shown)),
    onBack: () => leave(),
    onTab: (tab) => { const fn = ctx.handlers.panel && ctx.handlers.panel.onTab; if (fn) fn(tab); },
    onView: (view) => { model = replays.setView(model, view); if (frame && !("shell" in frame)) frame.setPanel(model.view); },
    taskHref: (task) => (ctx.route.project && /^[0-9]{1,9}$/.test(String(task.id)) ? taskHash(ctx.route.project, Number(task.id)) : "#"),
  };

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    if (!next.frame) return;
    if (next.frame !== frame) {
      if (screen) screen.set(null);
      frame = next.frame;
      screen = createScreen({ frame, handlers, agentLook: next.agentLook });
    }
    if (!next.route.project) { release(); if (screen) screen.set(null); return; }
    sync();
    draw();
  }

  return {
    update,
    escape(step) {
      if (step.step !== "replay") return false;
      leave();
      return true;
    },
    dispose() {
      release();
      if (timer !== null) clearInterval(timer);
      timer = null;
      if (screen) screen.set(null);
      screen = null;
    },
  };
}
