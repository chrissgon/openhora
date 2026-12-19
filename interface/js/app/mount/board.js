// @ts-check
// The mount of SCREEN-15, the board of a room (`#/p/<id>/object/board/<area or reception>`, FLOW-25), in the base's frame (its drawer on a computer,
// its sheet at half on a phone; D-2). It holds the project's `status` and `agents` through the read cache, builds the board with `models/board.js`,
// and wires its rows: a waiting row opens its decision's card, any other row its task's detail. It sends nothing: a held row's command is copied, a
// failed read is read again with Try again. Close, Escape and the sheet put down close the panel to its parent route.

import { createScreen } from "../../screens/room_board.js";
import { cardHash, taskHash } from "../routes.js";
import { boardOf, rowTarget } from "../models/board.js";
import { copyText, createHolds, keepEscape, valueOf } from "./detail.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../models/board.js").StatusAnswer} StatusAnswer
 * @typedef {import("../models/board.js").AgentsAnswer} AgentsAnswer
 */

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  let alive = true;
  /** @type {ReturnType<typeof createScreen> | null} */
  let screen = null;
  const holds = createHolds(() => ctx);
  /** @type {(() => void) | null} what Try again reads again */
  let again = null;

  /** Close the panel to its parent route, once, while the route still names a board. */
  function onClose() {
    if (!alive) return;
    if (ctx.route.name === "object" && ctx.route.kind === "board") ctx.close();
  }

  /** Open what a row leads to. @param {string} id */
  function open(id) {
    const project = ctx.route.project;
    const target = rowTarget(id);
    if (!alive || !project || !target) return;
    ctx.go(target.kind === "card" ? cardHash(project, target.decision) : taskHash(project, target.task));
  }

  function build() {
    if (screen || !ctx.frame) return screen;
    screen = createScreen({
      frame: ctx.frame, agentLook: ctx.agentLook,
      handlers: { onClose, onOpenCard: open, onOpenTask: open, onCopy: (text) => copyText(text), onRetry: () => { if (again) again(); } },
    });
    keepEscape(screen.panel.el);
    return screen;
  }

  function draw() {
    if (!alive) return;
    const { route } = ctx;
    const project = route.project;
    holds.begin();
    if (!project || route.name !== "object" || route.kind !== "board" || !route.objectId) { holds.end(); return; }
    const api = ctx.api;
    const status = holds.use(project, "status", api.status, project);
    const agents = holds.use(project, "agents", api.agents, project);
    holds.end();
    again = () => { status.reload(); agents.reload(); };
    const board = boardOf({
      id: route.objectId, status: /** @type {StatusAnswer | null} */ (valueOf(status)), agents: /** @type {AgentsAnswer | null} */ (valueOf(agents)),
      errors: [status.state().error, agents.state().error],
    });
    const made = build();
    // a board not read yet waits closed: the panel opens on what the service answered
    if (made && board) made.set({ board });
  }

  return {
    update(next) {
      ctx = next;
      draw();
    },
    dispose() {
      alive = false;
      holds.release();
      if (screen) screen.set({ board: null });
      screen = null;
    },
  };
}
