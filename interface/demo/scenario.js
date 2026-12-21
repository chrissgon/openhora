// The autopilot: the story the demo plays, as data, and the small engine that plays it. The story is onboarding REQ-38's over the new screens, eight
// steps in 57 seconds (the agent-to-agent feed line waits for its read, G-33, and is left out until then; the plan's Q-6): the office overview, a
// team message and the plan card it opens, approved by the plan's hash, Ada's drawer while she builds, Bruno's post card approved by the hash of its
// exact content, the Reception's board and the request's acceptance, the Archive, the control room and the spend meters.
// Each step names the route to show, how long it lasts, and in `at` what happens inside it at a time (in milliseconds from its start): a change of the
// world (`op`, what the runtime would have done by then), the autopilot doing what a person does on the page (`ui`), with the change that stands in
// for it if the page could not (`op`, applied a moment later; it does nothing when the page's own write already made the change), and a move to
// another route of the same step (`go`, after the change). A route may name a decision of the story's request, `{plan}`, `{effect}` or
// `{acceptance}`: the engine reads its number from the world as it stands (a visitor's own request may have taken the number the story had).
// A caption is a key only: the page that embeds the demo shows the words.
//
// The engine takes everything it touches (the world, the route, the page, the timers, the messages out) so that it runs headless.

import { STORY_PROJECT } from "../js/mocks/world-story.js";

const P = STORY_PROJECT;
const office = `#/p/${P}`;
const CONFIRM_MS = 900;   // how long the page gets to make a change itself before the autopilot makes it
const KINDS = ["plan", "effect", "acceptance"];
// the buttons of the decision card (js/blocks/decision-card.js): one per action word, `data-word` the word the answer sends
const approve = (word, label) => ({ do: "click", selector: `.wb-blk-dcd-actions button[data-word="${word}"]`, label });

export const STEPS = Object.freeze([
  { id: "office", seconds: 6, caption: "tour.office", route: office, at: [] },
  {
    id: "team", seconds: 11, caption: "tour.team", route: `${office}/team`,
    at: [
      { t: 1000, ui: [{ do: "type", selector: "textarea.wb-blk-tcomp-text", text: "Add the pricing page" }] },
      { t: 2800, ui: [{ do: "click", selector: "button.wb-blk-tcomp-send" }], op: "type-request" },
      { t: 4400, op: "open-plan", go: `${office}/card/{plan}` },
      { t: 8200, ui: [approve("approved", "Approve this plan")], op: "approve-plan" },
    ],
  },
  { id: "agent", seconds: 6, caption: "tour.agent", route: `${office}/agent/ada`, at: [] },
  {
    id: "card", seconds: 8, caption: "tour.card", route: `${office}/card/{effect}`,
    at: [
      { t: 0, op: "finish-build" },
      { t: 0, op: "release-build" },
      { t: 0, op: "open-effect" },
      { t: 5600, ui: [approve("approved", "Approve this content")], op: "approve-effect" },
    ],
  },
  {
    id: "reception", seconds: 8, caption: "tour.reception", route: `${office}/object/board/reception`,
    at: [
      { t: 2400, go: `${office}/card/{acceptance}` },
      { t: 5600, ui: [approve("accepted", "Accept")], op: "approve-acceptance" },
    ],
  },
  { id: "archive", seconds: 6, caption: "tour.archive", route: `${office}/object/archive/sources`, at: [] },
  { id: "control-room", seconds: 6, caption: "tour.control-room", route: `${office}/control/skills`, at: [] },
  { id: "spend", seconds: 6, caption: "tour.spend", route: `${office}/control/costs`, at: [] },
]);

export const TOTAL_SECONDS = STEPS.reduce((sum, s) => sum + s.seconds, 0);

/** The route a step ends on: its last `go`, else its own route. */
const lastRoute = (step) => step.at.reduce((route, entry) => entry.go || route, step.route);

/**
 * The autopilot. deps: {world (apply, reset, storyRequest, handle), setRoute(hash), perform(action) -> boolean|Promise (the page: null headless),
 * schedule(fn, ms) -> id, cancel(id), post(message), reduced (prefers-reduced-motion: the story does not advance by itself: `play` shows the next step
 * at once, `goto` the step named), steps}. Returns {play, pause, takeOver, replay, goto, status, index}. A message out is {type: "step" | "ended",
 * step, id, caption}.
 */
export function createAutopilot({ world, setRoute, perform = null, schedule, cancel, post = () => {}, reduced = false, steps = STEPS }) {
  let index = -1;
  let status = "idle";          // idle | playing | paused | ended
  let timers = [];
  let epoch = 0;                // a timer of an earlier step or a paused story finds the epoch moved and does nothing

  const clear = () => {
    for (const id of timers) cancel(id);
    timers = [];
    epoch += 1;
  };
  const later = (fn, ms, at = epoch) => {
    timers.push(schedule(() => { if (at === epoch) fn(); }, ms));
  };
  /** A read of the story's project, as the page would make it; null when the world does not answer it. */
  const read = async (path) => {
    if (typeof world.handle !== "function") return null;
    const answer = await world.handle("GET", `/api/v1/projects/${P}/${path}`, new URLSearchParams());
    return answer && answer.status === 200 ? answer.body : null;
  };
  /** The number of the story's newest decision of `kind` (open or answered), or null: the request's own for a plan or an acceptance, a task's for an effect. */
  async function decisionOf(kind) {
    const request = typeof world.storyRequest === "function" ? await world.storyRequest() : null;
    if (request === null || request === undefined) return null;
    let ids = [request];
    if (kind === "effect") {
      const status = await read("status");
      const row = status && Array.isArray(status.requests) ? status.requests.find((r) => r.id === request) : null;
      ids = row && Array.isArray(row.tasks) ? row.tasks.map((t) => t.id) : [];
    }
    let found = null;
    for (const id of ids) {
      const task = await read(`tasks/${id}`);
      for (const item of (task && Array.isArray(task.pending) ? task.pending : [])) if (item.kind === kind && (found === null || item.id > found)) found = item.id;
    }
    return found;
  }
  /** The route with its decision named by number; the inbox when the story's decision is not there (a visitor's own write may have answered it). */
  const routeOf = async (route) => {
    for (const kind of KINDS) {
      if (!route.includes(`{${kind}}`)) continue;
      const id = await decisionOf(kind);
      return id === null ? `${office}/inbox` : route.replace(`{${kind}}`, String(id));
    }
    return route;
  };
  const apply = (entry) => world.apply({ op: entry.op, project: entry.project });

  async function runEntry(entry) {
    const mine = epoch;
    const acted = entry.ui && perform ? await Promise.all(entry.ui.map((action) => perform(action))) : [];
    if (mine !== epoch) return;
    if (entry.op) {
      if (acted.length) later(() => apply(entry), CONFIRM_MS);
      else await apply(entry);
    }
    if (mine !== epoch || !entry.go) return;
    const route = await routeOf(entry.go);
    if (mine === epoch) setRoute(route);
  }

  /** Every change of the steps before `upTo`, and of `upTo` itself when `through`, at once and in order. */
  async function catchUp(upTo, through) {
    for (let i = 0; i < upTo + (through ? 1 : 0); i += 1) {
      for (const entry of steps[i].at) if (entry.op) await apply(entry);
    }
  }

  async function enter(i) {
    clear();
    index = i;
    status = "playing";
    const step = steps[i];
    const mine = epoch;
    post({ type: "step", step: i, id: step.id, caption: step.caption });
    for (const entry of step.at) {
      if (mine !== epoch) return;      // paused, taken over or moved while a change was made: nothing of this step is scheduled
      if (entry.t === 0) await runEntry(entry);
      else later(() => { runEntry(entry); }, entry.t, mine);
    }
    if (mine !== epoch) return;
    const route = await routeOf(step.route);
    if (mine !== epoch) return;
    setRoute(route);
    later(() => next(), step.seconds * 1000, mine);
  }

  async function next() {
    if (index + 1 >= steps.length) {
      clear();
      status = "ended";
      post({ type: "ended", step: index, id: steps[index].id, caption: steps[index].caption });
      return;
    }
    await enter(index + 1);
  }

  /** The step shown at once, with nothing timed, on the route it ends on: reduced motion, and `goto` under it. */
  async function show(i) {
    clear();
    index = i;
    status = i + 1 >= steps.length ? "ended" : "paused";
    await catchUp(i, true);
    setRoute(await routeOf(lastRoute(steps[i])));
    post({ type: "step", step: i, id: steps[i].id, caption: steps[i].caption });
    if (i + 1 >= steps.length) post({ type: "ended", step: i, id: steps[i].id, caption: steps[i].caption });
  }

  return {
    get index() { return index; },
    get status() { return status; },
    /** Start, or go on: from the first step; from the step it paused in (its timeline again); under reduced motion, the next step at once. */
    async play() {
      if (reduced) {
        if (status === "ended") return replayNow();
        return show(Math.min(index + 1, steps.length - 1));
      }
      if (status === "ended") return replayNow();
      return enter(Math.max(index, 0));
    },
    pause() {
      if (status !== "playing") return;
      clear();
      status = "paused";
    },
    /** Take over: the autopilot stops where it is. Returns whether it was playing. */
    takeOver() {
      const was = status === "playing";
      clear();
      if (was) status = "paused";
      return was;
    },
    async replay() {
      return replayNow();
    },
    /** The world as it is after step `i`'s start, then the step plays on (under reduced motion it stops there). */
    async goto(i) {
      const target = Math.max(0, Math.min(Number(i) || 0, steps.length - 1));
      clear();
      await world.reset();
      setRoute(steps[0].route);
      if (reduced) return show(target);
      await catchUp(target, false);
      return enter(target);
    },
  };

  async function replayNow() {
    clear();
    await world.reset();
    index = -1;
    setRoute(steps[0].route);
    if (reduced) {
      status = "idle";
      return show(0);
    }
    return enter(0);
  }
}
