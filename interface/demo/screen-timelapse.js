// @ts-check
// The screens page's demo of SCREEN-11, the timelapse: the four frames of its boards (s11-c, s11-p, s11-c-mini, s11-p-mini), the Northwind site's day
// replayed at 09:30, today, at 180x, over the default chrome of the building. The frames answer their controls: play and pause, the two change buttons,
// the day, the speeds, the bar, and the panel opened or closed; the replay does not run by itself here (no clock). Every name is made up.

import { createScreen } from "../js/screens/timelapse.js";
import { agentLook, dressDesk, dressPhone } from "./screens-data.js";

/** @typedef {import("../js/blocks/replay-model.js").Lane} Lane */
/** @typedef {import("../js/blocks/replay-body.js").ReplayModel} ReplayModel */
/** @typedef {import("../js/screens/timelapse.js").TimelapseModel} TimelapseModel */
/** @typedef {import("../js/screens/frame.js").Backdrop} Backdrop */

const TODAY = 960;        // today, 16:00 now: minutes from the day's start
const YESTERDAY = 1440;   // a whole day

/** @param {string} id @param {number} n @param {string} title @param {number} from @param {number} to */
const task = (id, n, title, from, to) => ({ id, n, title, from, to });
/** @param {number} from @param {number} to */
const working = (from, to) => ({ state: /** @type {const} */ ("working"), from, to });
/** @param {number} from @param {number} to */
const waiting = (from, to) => ({ state: /** @type {const} */ ("waiting"), from, to });

/**
 * The Northwind site's three agents, today (to 16:00) or yesterday (later into the evening).
 * @param {number} end
 * @returns {Lane[]}
 */
export function northwind(end) {
  const late = end !== TODAY;
  const ada = late ? 1050 : 960, bruno = late ? 1020 : 960, clara = late ? 1050 : 960;
  return [
    { agent: "Ada", stretches: [working(390, 730), working(800, ada)],
      tasks: [task("t-0411", 11, "Set up the page layout", 390, 520), task("t-0412", 12, "Build the pricing page", 520, 730), task("t-0415", 15, "Update the guides", 800, ada)] },
    { agent: "Bruno", stretches: [working(510, 560), waiting(560, 730), working(820, bruno)],
      tasks: [task("t-0413", 13, "Write the launch post", 510, 730), task("t-0416", 16, "Plan the newsletter", 820, bruno)] },
    { agent: "Clara", stretches: [working(570, 640), waiting(640, 710), working(820, clara)],
      tasks: [task("t-0417", 17, "Design the pricing cards", 570, 710), task("t-0418", 18, "Review the icon set", 820, 900), task("t-0419", 19, "Export the logo files", 900, clara)] },
  ];
}

/** The boards' replay: today, playing at 09:30, 180x. */
/** @type {ReplayModel} */
export const REPLAY = Object.freeze({ status: "ready", playback: "playing", day: "today", speed: 180, span: TODAY, minute: 570, lanes: northwind(TODAY), gaps: [] });

/** The boards' words for each frame. */
export const CAPTIONS = Object.freeze({
  "s11-c": "1440 px, the bottom panel open on its Replay tab",
  "s11-p": "390 px, the sheet on its Replay tab at half",
  "s11-c-mini": "1440 px, closed, the mini player",
  "s11-p-mini": "390 px, the mini player in place of the marquee",
});

/**
 * The minutes the change buttons step between: every task's start, in order.
 * @param {Lane[]} lanes
 */
function changes(lanes) {
  return [...new Set(lanes.flatMap((lane) => lane.tasks.map((t) => t.from)))].sort((a, b) => a - b);
}

/**
 * One frame of the screen, answering its controls: the demo keeps the model and hands it back after each.
 * @param {"desk" | "phone"} layout
 * @param {Backdrop} backdrop
 * @param {"open" | "closed"} view
 */
function drawn(layout, backdrop, view) {
  /** @type {TimelapseModel} */
  let model = { view, replay: { ...REPLAY } };
  /** @type {ReturnType<typeof createScreen> | null} */
  let screen = null;
  /** @param {Partial<ReplayModel>} change */
  const move = (change) => {
    model = { ...model, replay: { ...model.replay, ...change } };
    if (screen) screen.set(model);
  };
  /** @param {number} minute */
  const seek = (minute) => {
    const span = model.replay.span;
    move({ minute: Math.max(0, Math.min(span, minute)), playback: minute >= span ? "ended" : model.replay.playback === "ended" ? "paused" : model.replay.playback });
  };
  screen = createScreen({
    layout, backdrop, agentLook,
    handlers: {
      onPlay: () => move({ playback: "playing", minute: model.replay.playback === "ended" ? 0 : model.replay.minute }),
      onPause: () => move({ playback: "paused" }),
      onPrevious: () => { const before = changes(model.replay.lanes).filter((m) => m < model.replay.minute); seek(before.length ? before[before.length - 1] : 0); },
      onNext: () => { const after = changes(model.replay.lanes).find((m) => m > model.replay.minute); seek(after === undefined ? model.replay.span : after); },
      onDay: (day) => {
        const span = day === "yesterday" ? YESTERDAY : TODAY;
        move({ day, span, lanes: northwind(span), minute: Math.min(model.replay.minute, span), playback: "paused" });
      },
      onSpeed: (speed) => move({ speed }),
      onSeek: seek,
      onView: (next) => { model = { ...model, view: next }; },
      taskHref: (t) => `#/p/northwind-site/task/${t.id}`,
    },
  });
  if (layout === "phone") dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (screen.frame));
  else dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (screen.frame));
  screen.set(model);
  return screen.el;
}

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  return {
    "s11-c": { el: drawn("desk", backdrop, "open"), caption: CAPTIONS["s11-c"] },
    "s11-p": { el: drawn("phone", backdrop, "open"), caption: CAPTIONS["s11-p"] },
    "s11-c-mini": { el: drawn("desk", backdrop, "closed"), caption: CAPTIONS["s11-c-mini"] },
    "s11-p-mini": { el: drawn("phone", backdrop, "closed"), caption: CAPTIONS["s11-p-mini"] },
  };
}
