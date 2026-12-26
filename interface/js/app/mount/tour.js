// @ts-check
// The mount of SCREEN-25, the guided tour (FLOW-31 steps 3 to 5), a part with no route of its own. A tour is started by a guide part's "Tour this part"
// (`mount/guide.js` calls `startTour` with that part's steps, `models/tour.js`) and runs over the base's frame (D-2): the owl's bubble beside a spotlight
// on the element of the step, with Back, Next ("Finish" on the last step) and Close. A step may need the read-only place where its element lives (the
// building with its list shown, the Archive's panel, a channel's panel, the control room's Connections tab, an agent's drawer on a tab): the mount opens
// that route in place of the current one (`replace`, so the browser's history gains no entry and Back never walks the steps), waits for the page to draw
// it, and only then lights the element. A step whose element is of the world moves the camera to its room or its agent first, and a hidden list is shown
// for its step and closed by the next step that does not need it. Close, Finish and Escape end the tour and put the route back on the guide, which is told
// so that it opens at that part with the focus on its tour button (onboarding REQ-48). The tour is the first layer Escape closes (world-layout REQ-19,
// step 1; onboarding REQ-12): the bubble and the frame take their own Escape, and a press elsewhere reaches the shell, which asks this mount.
// Leaving the route a step opened (the browser's Back, a link) ends the tour without opening the guide again; so does a change of layout, which builds
// the base again. A tour reads nothing, sends nothing and stores nothing (onboarding REQ-9, REQ-13): its steps are the page's own words, it presses no
// control, and the hooks it calls (the camera, the list, the drawer's tab) only show something that is already there.

import * as routes from "../routes.js";
import { bust, OWL_LOOK } from "../../blocks/bust.js";
import { createScreen } from "../../screens/guided_tour.js";
import { backStep, isLast, nextStep, startTour as begin, stepModel } from "../models/tour.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("./index.js").Mounted} Mounted
 * @typedef {import("../../screens/frame.js").Frame} Frame
 * @typedef {import("../models/tour.js").StepDef} StepDef
 * @typedef {import("../models/tour.js").TourState} TourState
 * @typedef {import("../models/tour.js").TourIds} TourIds
 * @typedef {{ part: string, steps: readonly StepDef[], agent?: string | null, onEnd?: (part: string) => void }} TourAsk
 */

/** @type {{ start: (ask: TourAsk) => boolean } | null} the page's tour part, while it is mounted */
let live = null;

/**
 * Start the tour of one guide part over the page. Returns whether it started (a part with no step left, or a page with no frame yet, has no tour).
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
  /** @type {TourIds} */
  let ids = { project: "", agent: null, platform: null };
  /** the index of the first step shown: Back never goes before it */
  let firstAt = -1;
  /** the canonical route the tour last opened: leaving it ends the tour */
  let expected = "";
  /** the step that waits for its route to be drawn: what the list and the drawer's tab need @type {{ list: boolean, tab: "Profile" | "Settings" | null } | null} */
  let pending = null;
  /** from a move until the new step shows, Back and Next do nothing */
  let waiting = false;
  /** whether the tour opened the left list (and so closes it) */
  let listOpened = false;
  /** whether the step shown is its fallback */
  let fallback = false;
  /** the direction of the last move, and how many steps were passed over since one showed (a bound on passing back and forth) */
  let dir = 1;
  let passed = 0;

  /** The ids a step's route is built from, from what the page already holds: the route's project, the tour's agent, the project's first channel of the platforms read. @param {string | null | undefined} agent @returns {TourIds} */
  function idsOf(agent) {
    const project = ctx.route.project || "";
    const entry = (ctx.chrome && ctx.chrome.list && ctx.chrome.list.projects || []).find((p) => p.id === project);
    const places = (entry && entry.places) || [];
    const channel = places.find((p) => typeof p.key === "string" && p.key.startsWith("channel-") && !p.unread);      // the panel's Details stands on the platforms read alone
    // the list's areas say whether any area holds an agent; until the list is read the page knows nothing, and a step is tried as written
    const agents = entry && ctx.chrome.list.state === "ready" ? (entry.areas || []).some((a) => a.agents.some((x) => !x.reception && x.name !== "planning" && x.id !== "planning")) : null;
    return { project, agent: agent || null, platform: channel ? channel.key.slice("channel-".length) : null, agents };
  }

  /** The step drawn now: Back is on from the first step shown on. */
  function stepNow() {
    if (!tour) return null;
    return stepModel(tour, tour.at > firstAt && firstAt >= 0, fallback);
  }

  /** Put a settled step on the frame: its list, its drawer tab, then its words and element. Waits (and is tried again at the next draw) for a tab the drawer has not drawn. */
  function apply() {
    if (!tour || !screen || !pending) return;
    const want = pending;
    if (want.list) {
      if (ctx.setListOpen && ctx.setListOpen(true)) listOpened = true;
    } else if (listOpened) {
      if (ctx.setListOpen) ctx.setListOpen(false);
      listOpened = false;
    }
    if (want.tab && ctx.showTab && !ctx.showTab(ids.agent || "", want.tab)) return;
    pending = null;
    const model = stepNow();
    if (model) screen.set({ tour: model });
  }

  /**
   * Show step `i` (moving in direction `d`): its route is opened in place of the current one when the page is on another, and the step is applied once the
   * route is drawn (at once when no route needed opening).
   * @param {number} i @param {number} d
   */
  function show(i, d) {
    if (!tour) return;
    tour = { ...tour, at: i };
    dir = d;
    const step = tour.steps[i];
    const def = fallback && step.fallback ? step.fallback : step;
    waiting = true;
    expected = routes.canonical(def.hash);
    pending = { list: Boolean(def.opens.list), tab: def.opens.tab || null };
    if (routes.build(ctx.route) !== expected) { ctx.replace(def.hash); return; }
    apply();
  }

  /** End the tour. `reopen` (Close, Finish, Escape): the guide that started it is told and the route goes back to it; else (the route left, the layout changed) nothing is opened. @param {boolean} reopen */
  function end(reopen) {
    if (!tour) return false;
    const part = tour.part;
    tour = null;
    pending = null;
    waiting = false;
    fallback = false;
    if (screen) screen.set({ tour: null });
    if (listOpened) { listOpened = false; if (ctx.setListOpen) ctx.setListOpen(false); }
    const told = onEnd;
    onEnd = null;
    if (reopen) {
      if (told) told(part);
      if (ctx.route.project) ctx.replace(routes.guideHash(ctx.route.project));
    }
    return true;
  }

  /** The step shown has no element to light in time: its fallback is tried, else the move goes on in its direction, or back to where it came from. */
  function missing() {
    if (!tour) return;
    const i = tour.at;
    const step = tour.steps[i];
    if (step.fallback && !fallback) { fallback = true; show(i, dir); return; }
    fallback = false;
    passed += 1;
    if (passed > 2 * tour.steps.length) { end(true); return; }
    const next = i + dir;
    if (next >= tour.steps.length) { end(true); return; }
    if (next < 0 || (firstAt >= 0 && next < firstAt)) {
      // nothing before: back to the step the move came from, which showed
      if (firstAt < 0) { end(true); return; }
      show(i - dir, -dir);
      return;
    }
    show(next, dir);
  }

  const handlers = {
    tour: {
      art: () => bust(OWL_LOOK),      // the owl as every avatar of the page draws it
      onBack: () => { if (tour && !waiting && tour.at > firstAt && firstAt >= 0) { fallback = false; show(backStep(tour).at, -1); } },
      onNext: () => { if (tour && !waiting) { if (isLast(tour)) end(true); else { fallback = false; show(nextStep(tour).at, 1); } } },
      onFinish: () => { end(true); },
      onClose: () => { end(true); },
      onFound: (/** @type {{ room?: string, agent?: string }} */ found) => {
        if (found.room && ctx.showRoom) ctx.showRoom(found.room);
        if (found.agent && ctx.showAgent) ctx.showAgent(found.agent);
      },
      onShown: (/** @type {{ step: number }} */ step) => {
        if (!tour || step.step !== tour.at + 1) return;
        waiting = false;
        passed = 0;
        if (firstAt < 0) firstAt = tour.at;
      },
      onMissing: (/** @type {{ step: number }} */ step) => {
        if (tour && step.step === tour.at + 1) missing();
      },
    },
  };

  /** @param {TourAsk} ask */
  function start(ask) {
    const frame = ctx.frame;
    if (!frame) return false;
    const names = idsOf(ask.agent);
    const next = begin(ask.part, ask.steps, names, (op) => ctx.can(op));
    if (!next) return false;
    if (tour) end(false);
    if (frame !== host || !screen) {
      host = frame;
      screen = createScreen({ frame, handlers, project: () => ctx.route.project || null });
    }
    ids = names;
    tour = next;
    onEnd = ask.onEnd || null;
    firstAt = -1;
    fallback = false;
    passed = 0;
    listOpened = false;
    show(0, 1);
    return true;
  }

  const self = { start };
  live = self;

  /** @type {Mounted} */
  const mounted = {
    update(next) {
      ctx = next;
      if (!tour) return;
      // the base was built again, or the person left the route the tour opened (the browser's Back, a link): the tour ends, and the guide stays closed
      if (next.frame !== host || routes.build(next.route) !== expected) { end(false); return; }
      if (pending) apply();
      if (screen) screen.relayout();
    },
    dispose() {
      end(false);
      screen = null;
      host = null;
      if (live === self) live = null;
    },
    /** A tour needs its part's steps: it is started by `startTour`, never opened alone. */
    open() {},
    layers: () => (tour ? [{ kind: "tour" }] : []),
    escape: (step) => (step.kind === "tour" ? end(true) : false),
  };
  return mounted;
}
