// @ts-check
// The mount of SCREEN-10, the audit screen (`#/p/<id>/audit[?<filters>]`, FLOW-16), a base of its own (D-2): on a computer the full view under the top
// bar with the agent rail, on a phone the bottom sheet at full under the icon bar. It draws the frame's chrome the shell gives (`ctx.chrome`) and the
// screen's model from `models/audit.js`. The service has no read of the messages between agents (G-33) nor of the delegations (G-36): the screen draws
// "loading" while the project list is read, then its error state with the one sentence of a part whose read the service lacks and no command (the
// plan's Q-1). The filters are the route's: a choice replaces the route with the one that holds it; the agent filter's values come from the `agents`
// read. It sends nothing. Close, Escape and the sheet put down close the screen to the project's building.

import { h } from "../../dom.js";
import { createScreen } from "../../screens/audit.js";
import { agentHash } from "../routes.js";
import { auditView } from "../models/audit.js";
import { sayNotAvailable } from "./chain.js";
import { copyText, createHolds, keepEscape, valueOf } from "./detail.js";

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

  /** Close the screen to the project's building, once, while the route is still the audit's. */
  function onClose() {
    if (!alive) return;
    if (ctx.route.name === "audit") ctx.close();
  }

  const screen = createScreen({
    layout: first.layout, backdrop: () => h("div"), agentLook: first.agentLook,
    handlers: {
      frame: first.handlers, onClose, onOlder: () => {}, onRetry: () => {}, onCopy: (command) => copyText(command),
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
    const agents = holds.use(route.project, "agents", ctx.api.agents, route.project);
    holds.end();
    screen.set(auditView({ project: route.project, filters: route.filters, service: ctx.service, agents: /** @type {AgentsAnswer | null} */ (valueOf(agents)) }));
    sayNotAvailable(screen.view.el);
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
    },
  };
}
