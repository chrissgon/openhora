// @ts-check
// The mount of SCREEN-10, the audit screen (`#/p/<id>/audit[?<filters>]`, FLOW-16), a base of its own (D-2): on a computer the full view under the top
// bar with the agent rail, on a phone the bottom sheet at full under the icon bar. It draws the frame's chrome the shell gives (`ctx.chrome`) and the
// screen's model from `models/audit.js`. It registers three reads: the agents (the agent filter's values), the record of messages between agents with
// the route's filters (`api.agentMessages`, G-33) and the delegations (`api.delegations`, G-36); "Show older" registers the next older page of the
// record, with the cursor the last page gave, and a change of the filters starts from the newest page again. The agents' state words are the rail's and
// the pending decisions the chrome's (`reads.pending`). A failed record draws the error state worded by the model (a route the service does not have:
// the one sentence of the plan's Q-1, no Try again). The filters are the route's: a choice replaces the route with the one that holds it. It sends
// nothing. Close, Escape and the sheet put down close the screen to the project's building.

import { h } from "../../dom.js";
import { createScreen } from "../../screens/audit.js";
import { sayFailure } from "../../blocks/chain-view.js";
import { agentHash } from "../routes.js";
import { auditView, queryOf } from "../models/audit.js";
import { pendingOf, statesOf } from "./chain.js";
import { keepEscape } from "../keys.js";
import { copyText, createHolds, valueOf } from "./detail.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../models/board.js").AgentsAnswer} AgentsAnswer
 */

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  let alive = true;
  const holds = createHolds(() => ctx);
  /** The cursors of the older pages "Show older" asked for, and the project and filters they belong to (another clears them). */
  let pages = { key: "", cursors: /** @type {number[]} */ ([]) };
  /** @type {import("../reads.js").ReadHandle | null} */
  let record = null;
  /** The cursor of the next older page, from the last draw. @type {number | null} */
  let before = null;

  /** Close the screen to the project's building, once, while the route is still the audit's. */
  function onClose() {
    if (!alive) return;
    if (ctx.route.name === "audit") ctx.close();
  }

  const screen = createScreen({
    layout: first.layout, backdrop: () => h("div"), agentLook: first.agentLook,
    handlers: {
      frame: first.handlers, onClose, onOlder: () => { if (alive && before !== null && !pages.cursors.includes(before)) { pages.cursors.push(before); draw(); } },
      onRetry: () => { if (record) record.reload(); }, onCopy: (command) => copyText(command),
      agentHref: (agent) => (ctx.route.project ? agentHash(ctx.route.project, agent) : "#"),
      onFilter: (chosen, href) => { if (alive && ctx.route.name === "audit") ctx.replace(href); },
    },
  });
  keepEscape(screen.view.el);
  const frame = screen.frame;

  /** The frame's chrome: the top bar and the agent rail on a computer; the icon bar and its parts on a phone. */
  function drawChrome() {
    const chrome = ctx.chrome;
    if ("shell" in frame) {
      frame.setPhone(chrome.phone);
      if (frame.rail) frame.rail.set(chrome.rail);
      if (frame.toasts) frame.toasts.set(chrome.toasts);
      if (frame.panel) frame.panel.set(ctx.panel);
      return;
    }
    if (frame.top) frame.top.set(chrome.top);
    if (frame.rail) frame.rail.set(chrome.rail);
  }

  function draw() {
    if (!alive) return;
    const { route } = ctx;
    drawChrome();
    holds.begin();
    if (route.name !== "audit" || !route.project) { holds.end(); return; }
    const project = route.project;
    const agents = holds.use(project, "agents", ctx.api.agents, project);
    const query = queryOf(route.filters);
    const key = JSON.stringify([project, query]);
    if (pages.key !== key) pages = { key, cursors: [] };
    record = holds.use(project, "agent-messages", ctx.api.agentMessages, project, query);
    const older = pages.cursors.map((cursor) => holds.use(project, "agent-messages", ctx.api.agentMessages, project, { ...query, before: cursor }).state());
    const delegations = holds.use(project, "delegations", ctx.api.delegations, project);
    holds.end();
    const view = auditView({ project, filters: route.filters, service: ctx.service, agents: /** @type {AgentsAnswer | null} */ (valueOf(agents)), read: record.state(),
      older, delegations: delegations.state(), states: statesOf(ctx), pending: pendingOf(ctx, project) });
    before = view.before;
    screen.set(view);
    if (view.notice) sayFailure(screen.view.el, view.notice.text, { retry: view.notice.retry });
  }

  return {
    el: screen.el,
    frame,
    update(next) {
      ctx = next;
      draw();
    },
    dispose() {
      alive = false;
      holds.release();
      frame.destroy();     // the frame's listeners leave the document with it (the page builds a new frame per base)
    },
  };
}
