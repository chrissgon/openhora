// @ts-check
// The mount of SCREEN-9, the audit view of one chain (`#/p/<id>/chain/<n>`, FLOW-15), in the base's frame (its drawer on a computer, its sheet at full
// on a phone; D-2). It registers one read, the chain (`api.chain`, G-34: the chain's head and its messages, G-33), and draws it with the agents' state
// words of the rail and the project's pending decisions the chrome already reads (`reads.pending`, never a read of its own). While the chain cannot
// be drawn, the waiting panel says why (`app/waiting.js`, worded by `models/panel-state.js`). It sends nothing.
// Close, Escape and the sheet put down close the view to its parent route.

import { createScreen } from "../../screens/chain_audit.js";
import { agentHash } from "../routes.js";
import { chainView } from "../models/chain.js";
import { goneWords, panelStateOf } from "../models/panel-state.js";
import { keepEscape } from "../keys.js";
import { createHolds } from "./detail.js";
import { createWaiting } from "../waiting.js";

/** @typedef {import("./index.js").MountContext} MountContext */

/**
 * The agents' state words of the rail (the route's project's agents, by key), or null while the agents are not read.
 * @param {MountContext} ctx
 * @returns {Map<string, string> | null}
 */
export function statesOf(ctx) {
  const rail = ctx.chrome && ctx.chrome.rail;
  if (!rail || !Array.isArray(rail.agents)) return null;
  return new Map(rail.agents.map((a) => [a.id, String(a.state)]));
}

/**
 * The project's pending decisions as the chrome reads them (`reads.pending`, the one read of them), or none before they are read.
 * @param {MountContext} ctx @param {string} project
 * @returns {import("../models/chain.js").PendingRow[]}
 */
export function pendingOf(ctx, project) {
  const state = typeof ctx.reads.pending === "function" ? ctx.reads.pending(project) : null;
  const value = /** @type {{ pending?: unknown } | null} */ (state && state.loaded ? state.value : null);
  return value && Array.isArray(value.pending) ? /** @type {import("../models/chain.js").PendingRow[]} */ (value.pending) : [];
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  let alive = true;
  const holds = createHolds(() => ctx);
  /** @type {ReturnType<typeof createWaiting> | null} the panel of a chain that cannot be drawn */
  let waiting = null;
  /** @type {import("../reads.js").ReadHandle | null} */
  let handle = null;
  /** @type {{ project: string, screen: ReturnType<typeof createScreen> } | null} */
  let built = null;

  /** Close the view to its parent route, once, while the route still names a chain. */
  function onClose() {
    if (!alive) return;
    if (ctx.route.name === "chain") ctx.close();
  }

  /** The screen of the route's project (its agents' links name the project). @param {string} project */
  function screenFor(project) {
    if (built && built.project === project) return built.screen;
    if (built) { built.screen.set({ open: false, auditHref: "#" }); built.screen.dispose(); }
    built = null;
    if (!ctx.frame) return null;
    const screen = createScreen({
      frame: ctx.frame, agentLook: ctx.agentLook,
      handlers: { chain: { onClose, onBack: onClose, onRetry: () => { if (handle) handle.reload(); }, agentHref: (agent) => agentHash(project, agent), pathHref: () => "#" } },
    });
    keepEscape(screen.view.el);
    built = { project, screen };
    return screen;
  }

  function draw() {
    if (!alive) return;
    const { route } = ctx;
    if (route.name !== "chain" || !route.project || route.chain === null) return;
    if (!ctx.frame) return;
    const project = route.project;
    const chain = route.chain;
    holds.begin();
    handle = holds.use(route.project, "chain", ctx.api.chain, route.project, route.chain);
    holds.end();
    const read = handle.state();
    if (!waiting) waiting = createWaiting(ctx.frame, { onClose, onRetry: () => handle?.reload() });
    const state = panelStateOf(ctx.service, [read], { gone: goneWords("chain", chain) });
    const of = `${project}/chain/${chain}`;
    if (state) { waiting.show({ of, title: "Messages of this chain", state, sheet: { kind: "list" } }); return; }
    waiting.give(() => {
      const screen = screenFor(project);
      const view = chainView({ project, chain, read, states: statesOf(ctx), pending: pendingOf(ctx, project) });
      if (screen && view) screen.set(view);
    }, of);
  }

  return {
    update(next) {
      ctx = next;
      draw();
    },
    dispose() {
      alive = false;
      holds.release();
      handle = null;
      if (built) { built.screen.set({ open: false, auditHref: "#" }); built.screen.dispose(); }
      built = null;
      if (waiting) waiting.dispose();
      waiting = null;      // a screen the frame still hears keeps this mount: it does not keep the panel too
    },
  };
}
