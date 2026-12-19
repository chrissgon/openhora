// @ts-check
// The mount of SCREEN-25, the guided tour (FLOW-31 steps 3 to 5), a part with no route of its own. A tour is started by a guide part's "Tour this part"
// (`mount/guide.js` calls `startTour` with that part's steps, `models/tour.js`) and runs over the base's frame (D-2): the owl's bubble beside a spotlight
// on the element of the step, with Back, Next ("Finish" on the last step) and Close. Close, Finish and Escape end it, and the guide that started it is
// told, so that it opens again at that part with the focus on its tour button (onboarding REQ-48). The tour is the first layer Escape closes
// (world-layout REQ-19, step 1; onboarding REQ-12): the bubble takes its own Escape, and a press elsewhere reaches the shell, which asks this mount.
// Leaving the route the tour started on (the browser's Back, a link) ends it without opening the guide again; so does a change of layout, which builds
// the base again. A tour reads nothing, sends nothing and stores nothing (onboarding REQ-9, REQ-13): its steps are the page's own words.

import * as routes from "../routes.js";
import { createScreen } from "../../screens/guided_tour.js";
import { backStep, isLast, nextStep, startTour as begin, stepModel } from "../models/tour.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("./index.js").Mounted} Mounted
 * @typedef {import("../../screens/frame.js").Frame} Frame
 * @typedef {import("../models/tour.js").StepDef} StepDef
 * @typedef {import("../models/tour.js").TourState} TourState
 * @typedef {{ part: string, steps: readonly StepDef[], onEnd?: (part: string) => void }} TourAsk
 */

/** @type {{ start: (ask: TourAsk) => boolean } | null} the page's tour part, while it is mounted */
let live = null;

/**
 * Start the tour of one guide part over the page. Returns whether it started (a part with no step, or a page with no frame yet, has no tour).
 * @param {TourAsk} ask
 */
export function startTour(ask) {
  return live ? live.start(ask) : false;
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  /** @type {ReturnType<typeof createScreen> | null} */
  let screen = null;
  /** @type {Frame | null} */
  let host = null;
  /** @type {TourState | null} */
  let tour = null;
  /** @type {((part: string) => void) | null} */
  let onEnd = null;
  /** the route the tour started on: leaving it ends the tour */
  let startedOn = "";

  const draw = () => { if (screen && tour) screen.set({ tour: stepModel(tour) }); };

  /** End the tour: its spotlight and bubble leave the frame, and the guide that started it is told. */
  function end() {
    if (!tour) return false;
    const part = tour.part;
    tour = null;
    if (screen) screen.set({ tour: null });
    const told = onEnd;
    onEnd = null;
    if (told) told(part);
    return true;
  }

  const handlers = {
    tour: {
      onBack: () => { if (tour) { tour = backStep(tour); draw(); } },
      onNext: () => { if (tour) { tour = isLast(tour) ? tour : nextStep(tour); draw(); } },
      onFinish: () => { end(); },
      onClose: () => { end(); },
    },
  };

  /** @param {TourAsk} ask */
  function start(ask) {
    const frame = ctx.frame;
    const next = begin(ask.part, ask.steps);
    if (!frame || !next) return false;
    if (tour) end();
    if (frame !== host || !screen) {
      host = frame;
      screen = createScreen({ frame, handlers });
    }
    tour = next;
    onEnd = ask.onEnd || null;
    startedOn = routes.build(ctx.route);
    draw();
    return true;
  }

  const self = { start };
  live = self;

  /** @type {Mounted} */
  const mounted = {
    update(next) {
      ctx = next;
      if (!tour) return;
      // the base was built again, or the route the tour started on was left: the tour ends
      if (next.frame !== host || routes.build(next.route) !== startedOn) { end(); return; }
      draw();
    },
    dispose() {
      end();
      screen = null;
      host = null;
      if (live === self) live = null;
    },
    /** A tour needs its part's steps: it is started by `startTour`, never opened alone. */
    open() {},
    layers: () => (tour ? [{ kind: "tour" }] : []),
    escape: (step) => (step.kind === "tour" ? end() : false),
  };
  return mounted;
}
