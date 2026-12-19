// @ts-check
// The mount of SCREEN-11, the time-lapse (`#/p/<id>/timelapse`): the building replayed, the bottom panel on its Replay tab. It holds the replay's state
// (`models/replay.js`), answers its controls and runs its clock while it plays, and draws it in the base's frame: on a computer the replay's panel in the
// place of the frame's bottom panel, on a phone the sheet's line and tab. Feed or Team ends the replay through the panel's own tab handler (the feed part
// keeps the panel's memory); "Back to live", the mini player's close and Escape close the route to the building, once.
// The day's record is not read (G-23): the replay draws its "empty" status, the span not recorded and play disabled (D-4).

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
    onDay: (day) => become(replays.pickDay(model, day, new Date())),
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
    if (!next.route.project) { if (screen) screen.set(null); return; }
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
      if (timer !== null) clearInterval(timer);
      timer = null;
      if (screen) screen.set(null);
      screen = null;
    },
  };
}
