// @ts-check
// The mount of SCREEN-15, the board of a room (`#/p/<id>/object/board/<area or reception>`, FLOW-25), in the base's frame (its drawer on a computer,
// its sheet at half on a phone; D-2). It holds the project's `status` and `agents` through the read cache, and for the Done column the runtime's clock
// (G-6) and the history of each done task of the room (G-22), builds the board with `models/board.js`,
// and wires its rows: a waiting row opens its decision's card, any other row its task's detail. It sends nothing: a held row's command is copied, a
// failed read is read again with Try again. Close, Escape and the sheet put down close the panel to its parent route.

import { createScreen } from "../../screens/room_board.js";
import { objectHash } from "../routes.js";
import { boardOf, doneTasksOf, rowTarget } from "../models/board.js";
import { openCard } from "./card.js";
import { copyText, createHolds, keepEscape, openTask, valueOf } from "./detail.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../models/board.js").StatusAnswer} StatusAnswer
 * @typedef {import("../models/board.js").AgentsAnswer} AgentsAnswer
 * @typedef {import("../models/board.js").HistoryAnswer} HistoryAnswer
 * @typedef {import("../models/board.js").ClockAnswer} ClockAnswer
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

  /** @type {string} the room's name the last board drew: the "Back to <room>" of what a row opens */
  let roomName = "";

  /** Open what a row leads to, naming the board: the card's or the task's head shows "Back to <room>", and Back or Escape returns here. @param {string} id */
  function open(id) {
    const { project, objectId } = ctx.route;
    const target = rowTarget(id);
    if (!alive || !project || !target) return;
    const opener = objectId ? { name: roomName || objectId, hash: objectHash(project, "board", objectId) } : null;
    if (target.kind === "card") openCard(ctx, project, target.decision, opener);
    else openTask(ctx, project, target.task, opener);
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
    // the clock and the histories (G-6, G-22), when the client has them (a test's stand-in client may not): without them no Done row is drawn
    const clock = typeof api.clock === "function" ? holds.use(null, "clock", api.clock) : null;
    const statusValue = /** @type {StatusAnswer | null} */ (valueOf(status));
    const agentsValue = /** @type {AgentsAnswer | null} */ (valueOf(agents));
    /** @type {Map<number, HistoryAnswer | null>} */
    const histories = new Map();
    for (const task of typeof api.taskHistory === "function" ? doneTasksOf({ id: route.objectId, status: statusValue, agents: agentsValue }) : []) {
      histories.set(task, /** @type {HistoryAnswer | null} */ (valueOf(holds.use(project, "task-history", api.taskHistory, project, task))));
    }
    holds.end();
    again = () => { status.reload(); agents.reload(); };
    const board = boardOf({
      id: route.objectId, status: statusValue, agents: agentsValue, errors: [status.state().error, agents.state().error],
      clock: clock ? /** @type {ClockAnswer | null} */ (valueOf(clock)) : null, histories,
    });
    if (board) roomName = board.room;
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
