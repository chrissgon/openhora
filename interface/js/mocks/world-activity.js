// The activity driver of the mock world: a fixed cycle of beats that, as the world's clock passes, makes agents work on tasks the driver
// creates itself: a task starts, takes steps, asks another agent and gets an answer, waits for a review that is released, and on every
// second cycle a run fails. It plays only when the world answers `GET /versions` (never on a timer of its own), and it touches only the rows
// it made: their ids are in the reserved range from ACTIVITY_ID, and each row is marked in the project's `gap.driven` list, so the world's
// own rows and the person's changes are never moved. A beat that finds its row changed by the person does what still makes sense and
// never overwrites that change.

import { taskRow, runRow, itemRow, runPayload, runDir, iso } from "./world-state.js";
import { resolve } from "./world-writes.js";

/** The length of one beat, in ms of the world's clock. */
export const BEAT_MS = 6000;
/** The first id of every row the driver makes (tasks, runs, decisions, messages, chains): far above the world's own, so no id of the world moves. */
export const ACTIVITY_ID = 9000;
/** At most this many beats are played on one answer; a page away for longer skips the older beats. */
export const CATCH_UP = 8;
/** The driver keeps the rows of this many of its latest cycles per project and drops the older ones (lists stay short). */
export const KEPT_CYCLES = 3;
/** The words of the driver's requests, one per cycle in turn (invented, like the rest of the world). */
export const TITLES = Object.freeze(["Tidy the footer links", "Check the sign-up form copy", "Draw the empty state of the search", "Update the changelog page"]);

const BEATS = 8;
const STEP_TARGET = "docs/workbench/state.md";

/** The cycle a driven row belongs to (its ids are ACTIVITY_ID + 10 per cycle). */
export const cycleOf = (id) => Math.floor((id - ACTIVITY_ID) / 10);

/** Whether a row of the project was made by the driver (`kind` is task, run, pending, message or chain). */
export function isDriven(P, kind, id) {
  return (P.gap.driven || []).includes(`${kind}:${id}`);
}

function mark(P, kind, id) {
  if (!P.gap.driven) P.gap.driven = [];
  P.gap.driven.push(`${kind}:${id}`);
}

const find = (list, id) => list.find((x) => x.id === id) || null;

/** The skill of an existing task of this agent, or the fallback skill of the marketing flow. */
function skillOf(P, agent) {
  const known = P.tasks.find((t) => t.agent === agent && t.skill);
  return known ? known.skill : "mkt-messaging";
}

/** The first doc this agent owns, or the state file. */
function targetOf(P, agent) {
  const doc = P.docs.find((d) => d.agent === agent);
  return doc ? doc.path : STEP_TARGET;
}

/** The request's agents: the area agents of the project (every agent but planning), in their order. */
function areaOf(P) {
  return P.agents.filter((a) => a.name !== "planning").map((a) => a.name);
}

/** Drops the driven rows of a project whose cycle is older than its kept cycles (the cycles of the project, one in each keys.length). */
function dropOld(P, cycle, projects) {
  const oldest = cycle - KEPT_CYCLES * projects;
  const old = (id) => cycleOf(id) <= oldest;
  const gone = (kind, id) => isDriven(P, kind, id) && old(id);
  P.tasks = P.tasks.filter((t) => !gone("task", t.id));
  P.runs = P.runs.filter((r) => !gone("run", r.id));
  P.pending = P.pending.filter((p) => !gone("pending", p.id));
  P.gap.messages = P.gap.messages.filter((m) => !gone("message", m.id));
  P.gap.chains = P.gap.chains.filter((c) => !gone("chain", c.id));
  P.gap.steps = P.gap.steps.filter((s) => !(isDriven(P, "task", s.task) && old(s.task)));
  P.gap.driven = P.gap.driven.filter((key) => {
    const at = key.indexOf(":");
    return !old(Number(key.slice(at + 1)));
  });
}

/**
 * One beat of one cycle on one project. Every branch acts only on its own rows, and only when they are still in the state the beat expects.
 * Returns true when it changed something.
 */
function beatOf(ctx, P, cycle, beat, projects) {
  const area = areaOf(P);
  if (area.length === 0) return false;
  const base = ACTIVITY_ID + cycle * 10;
  const worker = area[cycle % area.length];
  const helper = area[(cycle + 1) % area.length];
  const title = TITLES[cycle % TITLES.length];
  const stamp = iso(ctx);
  const request = find(P.tasks, base);
  const child = find(P.tasks, base + 1);
  const chain = P.gap.chains.find((c) => c.id === base) || null;
  const run = find(P.runs, base + 1);
  const item = P.pending.find((p) => p.id === base + 1 && isDriven(P, "pending", p.id)) || null;

  // Old rows are pruned at a cycle's first beat only: a catch-up that skips that beat leaves them until the next cycle's beat 0, so the rows stay bounded (WP-12 review).
  if (beat === 0) {
    dropOld(P, cycle, projects);
    P.tasks.push(taskRow(ctx, { id: base, title, text: title, state: "planned" }));
    mark(P, "task", base);
    P.tasks.push(taskRow(ctx, { id: base + 1, parent_id: base, agent: worker, skill: skillOf(P, worker), key: "a", title, text: title, state: "ready" }));
    mark(P, "task", base + 1);
    P.gap.chains.push({ id: base, starter: "page", at: stamp, hops: 1, limit: 8, budget: 2, spent: 0, state: "running", requests: [base], tasks: [base + 1], responsible: "planning" });
    mark(P, "chain", base);
    P.gap.messages.push({ id: base + 1, kind: "request", sender: "planning", receiver: worker, chain: base, at: stamp, text: `Please ${title.toLowerCase()}.`, artifacts: [] });
    mark(P, "message", base + 1);
    return true;
  }
  if (!request || !child) return false;

  if (beat === 1) {
    if (child.state !== "ready") return false;
    child.state = "running";
    child.updated_at = stamp;
    P.runs.push(runRow(ctx, { id: base + 1, task_id: base + 1, skill: child.skill, status: "running", attempts: 1, run_dir: runDir(P, base + 1) }));
    mark(P, "run", base + 1);
    P.gap.steps.push({ at: stamp, agent: worker, kind: "reading", target: targetOf(P, worker), task: base + 1, turn: null });
    return true;
  }
  if (beat === 2) {
    if (child.state !== "running") return false;
    P.gap.steps.push({ at: stamp, agent: worker, kind: "writing", target: targetOf(P, worker), task: base + 1, turn: null });
    return true;
  }
  if (beat === 3 || beat === 4) {
    if (helper === worker || !chain) return false;
    if (beat === 3) {
      if (child.state !== "running") return false;
      P.gap.messages.push({ id: base + 2, kind: "question", sender: worker, receiver: helper, chain: base, at: stamp, text: "Which wording do you prefer for this?", artifacts: [] });
      mark(P, "message", base + 2);
      chain.hops = 2;
      return true;
    }
    if (!P.gap.messages.some((m) => m.id === base + 2)) return false;
    P.gap.messages.push({ id: base + 3, kind: "delivery", sender: helper, receiver: worker, chain: base, answers: base + 2, at: stamp, text: "The shorter one. It reads better on a small screen.", artifacts: [] });
    mark(P, "message", base + 3);
    chain.hops = 3;
    return true;
  }
  if (beat === 5) {
    if (child.state !== "running" || !run || run.status !== "running") return false;
    child.state = "waiting";
    child.updated_at = stamp;
    Object.assign(run, { status: "ok", ending: "done", ended_at: stamp, duration_ms: 4 * BEAT_MS });
    // itemRow advances the world's own decision counter; the driver's row takes its id and the counter goes back.
    const saved = P.next.pending;
    const review = itemRow(ctx, P, "review", { id: base + 1, task_id: base + 1, run_id: base + 1, agent: worker, title: `${title}: done`, payload: runPayload("review", base + 1, P) });
    P.next.pending = saved;
    P.pending.push(review);
    mark(P, "pending", base + 1);
    return true;
  }
  if (beat === 6) {
    let changed = false;
    if (item && item.status === "open") {
      resolve(ctx, item, "released");
      item.resolved_by = "planning";
      changed = true;
    }
    if (child.state === "waiting") {
      child.state = "done";
      child.updated_at = stamp;
      changed = true;
    }
    const kids = P.tasks.filter((t) => t.parent_id === base);
    if (request.state !== "cancelled" && request.state !== "done" && kids.length && kids.every((t) => t.state === "done" || t.state === "failed")) {
      request.state = "done";
      request.updated_at = stamp;
      changed = true;
    }
    if (chain && chain.state === "running") {
      chain.state = "done";
      changed = true;
    }
    return changed;
  }
  if (beat === 7) {
    if (cycle % 2 !== 1 || request.state === "cancelled") return false;
    const broken = `Check the links of ${title.toLowerCase()}`;
    P.tasks.push(taskRow(ctx, { id: base + 2, parent_id: base, agent: helper, skill: skillOf(P, helper), key: "b", title: broken, text: broken, state: "failed" }));
    mark(P, "task", base + 2);
    P.runs.push(runRow(ctx, { id: base + 2, task_id: base + 2, skill: skillOf(P, helper), status: "failed", failure: "adapter", ending: null, attempts: 1, ended_at: stamp, run_dir: runDir(P, base + 2) }));
    mark(P, "run", base + 2);
    return true;
  }
  return false;
}

/**
 * The driver of one world. `play(ctx, state, touch)` plays the beats due at `ctx.now()`, at most CATCH_UP of them; `reset()` forgets the origin
 * (the next play starts at beat 0); `set(on)` turns it on or off; `on` says whether it plays at all.
 * Beat b is due once a full beat has passed since the origin, so the first answer moves nothing.
 * A beat that throws turns the driver off: the world keeps answering.
 * @param {{ on?: boolean }} [options]
 */
export function createActivity({ on = true } = {}) {
  let origin = null;
  let done = -1;
  let playing = Boolean(on);

  return {
    play(ctx, state, touch) {
      if (!playing) return;
      if (origin === null) {
        origin = ctx.now();
        done = -1;
      }
      const due = Math.floor((ctx.now() - origin) / BEAT_MS) - 1;
      if (due <= done) return;
      const from = Math.max(done + 1, due - CATCH_UP + 1);
      const keys = Object.keys(state.projects);
      if (keys.length === 0) return;
      try {
        for (let b = from; b <= due; b += 1) {
          const cycle = Math.floor(b / BEATS);
          const beat = b % BEATS;
          const P = state.projects[keys[cycle % keys.length]];
          if (beatOf(ctx, P, cycle, beat, keys.length)) touch(P);
          done = b;
        }
      } catch {
        playing = false;
      }
    },
    reset() {
      origin = null;
      done = -1;
    },
    set(onNow) {
      playing = Boolean(onNow);
    },
    get on() {
      return playing;
    },
  };
}
