// @ts-check
// The mount of SCREEN-29, the inbox (`#/inbox` over the city, `#/p/<id>/inbox` over a building): "Waiting for you" over every accepted project, from
// each project's pending decisions, which the shell's read cache keeps for the chrome (`reads.pending`); this mount registers only the read of the
// decision it expands (through `createDecision`, `mount/card.js`).
//
// The expanded decision (the oldest of the first group, decisions REQ-48) is the decision card block, hosted in the inbox block's place for it
// (`handlers.inbox.hosted`): it answers by the exact content it drew and sends the hash bound in its markup, never one read at the click. The inbox
// block's own `onAnswer`, which carries no hash, is not wired, and the collapsed rows carry no action word. Once answered, the decision stays expanded
// with its resolved line and "Next decision (n left)", which expands the next one (FLOW-4 step 4). Any other row opens its card at its route, with
// "Back to the inbox" (FLOW-4 step 5).
// A click never waits for a read: the expanded decision is drawn from its row of the list until its read answers (a loading line in place of its
// content), and once it is read the decisions of the other rows are read once each and let go (`reads.prefetch`), so that the card a row opens draws
// at once (the cache keeps a read nobody holds). `PREFETCH` caps how many.

import { createScreen } from "../../screens/inbox.js";
import { createDecisionCard } from "../../blocks/decision-card.js";
import { agentHash, inboxHash } from "../routes.js";
import { createDecision, openCard } from "./card.js";
import { keepFieldEscape } from "./detail.js";
import { expandedOf, inboxModelOf, inboxRowsOf, nextOf, sameKey } from "../models/inbox.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../models/inbox.js").DecisionKey} DecisionKey
 * @typedef {import("../models/inbox.js").InboxRow} InboxRow
 * @typedef {import("../models/inbox.js").InboxBlockModel} InboxBlockModel
 * @typedef {import("./card.js").Opener} Opener
 */

/** At most this many decisions of the collapsed rows are read ahead, once each per opening of the inbox. */
export const PREFETCH = 8;

/** The name a card opened from the inbox goes back to ("Back to the inbox"). */
export const OPENER_NAME = "the inbox";

/**
 * The projects of the list, or null while the list has not answered (the shell gives an empty list then): a list that answered holds the route's
 * project, or the service holds no project (the city's `empty`, a building's `unknown-project`).
 * @param {MountContext} ctx
 */
export function listedProjects(ctx) {
  const state = ctx.service.state;
  return ctx.projects.length || state === "empty" || state === "unknown-project" ? ctx.projects : null;
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  let closing = false;
  const memory = {
    /** @type {DecisionKey | null} the decision expanded */
    expanded: null,
    /** @type {InboxRow | null} its row, kept while its card stays (answered here, it leaves the pending list at the next reload) */
    kept: null,
    /** @type {DecisionKey | null} the decision that was expanded when its project was marked or set to wait */
    away: null,
  };
  /** @type {Map<number, DecisionKey>} the decision of each row's number, as last drawn */
  let keys = new Map();
  /** Whether the hosted card holds a decision to draw. */
  let hosted = false;
  /** @type {InboxBlockModel | null} */
  let last = null;
  /** @type {string} the hosted card's last model, as text: a redraw that changed nothing there leaves the card as it is (its focus, caret and scroll) */
  let cardShape = "";
  /** @type {Set<string>} the decisions read ahead since the inbox opened */
  const ahead = new Set();

  /** @type {Map<string, import("../reads.js").ReadHandle>} the status of each project with an open decision, for the request its row names */
  const statuses = new Map();
  const decision = createDecision({ redraw: () => draw(), onNext: () => next() });
  // the expanded decision stands inside the drawer, which names its project and closes it: its head has neither (board s29)
  const card = createDecisionCard({ ...decision.handlers, agentLook: first.agentLook, onClose: () => close(), onBack: () => {}, bare: true });

  const screen = createScreen({
    layout: first.layout, agentLook: first.agentLook, ...(first.frame ? { frame: first.frame } : {}),
    handlers: {
      inbox: {
        onClose: () => close(),
        onOpenItem: (number) => open(number),
        onRetry: () => ctx.reload(),
        agentHref: (agent) => (ctx.route.project ? agentHash(ctx.route.project, agent) : "#"),
        hosted: (number) => (hosted && sameKey(keys.get(number), memory.expanded) ? card.el : null),
      },
    },
  });
  // a focused field with typed text (the expanded card's note or answer) keeps Escape: the press stops before the drawer closes
  keepFieldEscape(screen.inbox.el);
  // the drawer's own Escape (its block, and the hosted card inside it) closes it: the shell does not close a second layer for the same press
  screen.inbox.el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => { if (event.key === "Escape") event.preventDefault(); });

  /** Close the inbox to its parent route, once. */
  function close() {
    if (closing) return;
    closing = true;
    ctx.close();
  }

  /** A collapsed row: its decision's card at its route, with "Back to the inbox". @param {number} number */
  function open(number) {
    const key = keys.get(number);
    if (!key) return;
    /** @type {Opener} */
    const opener = { name: OPENER_NAME, hash: inboxHash(ctx.route.project) };
    openCard(ctx, key.project, key.id, opener);
  }

  /** The rows read now, with the expanded decision's row kept while its card stays. */
  function rowsNow() {
    const read = inboxRowsOf(listedProjects(ctx), (id) => ctx.reads.pending(id), { failed: ctx.service.state === "unreachable" && !ctx.projects.length });
    const target = decision.target();
    // a project that is marked or waits has no card above its note; what was typed on it is kept, and its card comes back with it
    const entry = memory.expanded ? /** @type {Record<string, any> | null} */ (ctx.reads.project(memory.expanded.project)) : null;
    const shut = Boolean(entry && (entry.problem || (entry.config && entry.config.accepted === false)));
    const keep = !shut && Boolean(memory.expanded && memory.kept && sameKey(target.project && target.id !== null ? { project: target.project, id: target.id } : null,
      memory.expanded) && decision.item());
    const listed = memory.expanded ? read.rows.some((row) => sameKey(memory.expanded, row)) : false;
    const rows = keep && !listed && memory.kept ? [...read.rows, memory.kept] : read.rows;
    return { read: { ...read, rows }, kept: keep && !listed };
  }

  /** "Next decision (n left)": the next decision of the drawer's order is expanded. */
  function next() {
    const { read } = rowsNow();
    memory.expanded = nextOf(read.rows, ctx.route.project, memory.expanded);
    memory.kept = null;
    draw();
  }

  /** Hold the status of the projects with an open decision, and of no other. @param {InboxRow[]} rows */
  function holdStatuses(rows) {
    const fn = ctx.api.status;
    const wanted = new Set(typeof fn === "function" ? rows.map((row) => row.project) : []);
    for (const [project, handle] of statuses) {
      if (wanted.has(project)) continue;
      handle.release();
      statuses.delete(project);
    }
    for (const project of wanted) if (!statuses.has(project)) statuses.set(project, ctx.reads.use({ project, read: "status" }, fn, project));
  }

  /** A project's status as last read, or null. @param {string} project */
  const statusOf = (project) => { const handle = statuses.get(project); return handle ? handle.state().value : null; };

  function draw() {
    const chosen = ctx.route.project;
    const { read, kept } = rowsNow();
    if (read.state === "ready") {
      // the decision that left because its project was shut is expanded again when it is listed again, unless the person is in another card
      const was = memory.away;
      if (was && read.rows.some((r) => sameKey(was, r)) && !card.el.contains(document.activeElement)) { memory.expanded = was; memory.away = null; }
      const open = memory.expanded;
      const entry = open ? /** @type {Record<string, any> | null} */ (ctx.reads.project(open.project)) : null;
      if (open && entry && (entry.problem || (entry.config && entry.config.accepted === false))) memory.away = open;
      memory.expanded = expandedOf(read.rows, chosen, memory.expanded, kept);
      const row = memory.expanded ? read.rows.find((r) => sameKey(memory.expanded, r)) || null : null;
      memory.kept = row;
    }
    const key = memory.expanded;
    decision.aim(ctx, key ? key.project : null, key ? key.id : null);
    const row = memory.kept;
    const model = key && row ? decision.model({ projectName: row.projectName, left: read.rows.filter((r) => !sameKey(key, r)).length }) : null;
    hosted = Boolean(model);
    const shape = model ? JSON.stringify(model) : "";
    if (model && shape !== cardShape) card.set(model);
    cardShape = shape;
    if (read.state === "ready") holdStatuses(read.rows);
    const built = inboxModelOf(read, { chosen, now: new Date(), expanded: key, statusOf });
    keys = built.keys;
    last = built.model;
    screen.set({ inbox: built.model });
    if (read.state === "ready" && (!key || decision.item() || decision.error())) readAhead(read.rows, key);
  }

  /**
   * Read the decisions of the collapsed rows once each, after the expanded one: each is let go at once and kept by the cache, so that its card opens
   * with it in hand (a decision read already and unchanged since asks nothing).
   * @param {InboxRow[]} rows @param {DecisionKey | null} expanded
   */
  function readAhead(rows, expanded) {
    const fn = ctx.api.pendingItem;
    if (typeof fn !== "function") return;
    for (const row of rows) {
      if (ahead.size >= PREFETCH) return;
      const id = `${row.project}/${row.id}`;
      if (ahead.has(id) || sameKey(row, expanded)) continue;
      ahead.add(id);
      ctx.reads.prefetch({ project: row.project, read: "pending-item" }, fn, row.project, row.id);
    }
  }

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    draw();
  }

  update(first);

  return {
    update,
    dispose() {
      decision.dispose();
      holdStatuses([]);
      hosted = false;
      if (last) screen.set({ inbox: last, open: false });
    },
  };
}
