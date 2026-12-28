// @ts-check
// The mount of SCREEN-15, the board of a room (`#/p/<id>/object/board/<area or reception>`, FLOW-25), in the base's frame (its drawer on a computer,
// its sheet at half on a phone; D-2). It holds the project's `status` and `agents` through the read cache, and for the Done column the runtime's clock
// (G-6), builds the board with `models/board.js`,
// and wires its rows: a waiting row opens its decision's card, any other row its task's detail. It sends nothing: a held row's command is copied. While
// the board cannot be drawn, the waiting panel says why under the room's name (`app/waiting.js`, worded by `models/panel-state.js`), and reads it again
// with Try again, which reads what failed; a room no agent stands in is said the same way. A clock that alone failed is said on the board, with Try again,
// and so is one whose day is over and whose read failed. A row's press takes the focus into what it opens, and coming back gives it to the board. Close, Escape and the sheet put down close the panel to its parent route.

import { createScreen } from "../../screens/room_board.js";
import { objectHash } from "../routes.js";
import { boardOf, roomName as nameOfRoom, rowTarget } from "../models/board.js";
import { LOADING, panelStateOf } from "../models/panel-state.js";
import { createFollow, createWaiting } from "../waiting.js";
import { openCard } from "./card.js";
import { keepEscape } from "../keys.js";
import { copyText, createHolds, openTask, valueOf } from "./detail.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../models/board.js").StatusAnswer} StatusAnswer
 * @typedef {import("../models/board.js").AgentsAnswer} AgentsAnswer
 * @typedef {import("../models/board.js").ClockAnswer} ClockAnswer
 */

/** Kept across mounts: the board a row's press left takes the focus again when the person comes back to it. */
const follow = createFollow();

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  let alive = true;
  /** @type {ReturnType<typeof createScreen> | null} */
  let screen = null;
  /** @type {ReturnType<typeof createWaiting> | null} the panel of a board that cannot be drawn */
  let waiting = null;
  const holds = createHolds(() => ctx);
  /** @type {(() => unknown) | null} what Try again reads again */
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
    follow.press(ctx.frame, `${project}/board/${objectId}`);
    if (target.kind === "card") openCard(ctx, project, target.decision, opener);
    else openTask(ctx, project, target.task, opener);
  }

  function build() {
    if (screen || !ctx.frame) return screen;
    screen = createScreen({
      frame: ctx.frame, agentLook: ctx.agentLook,
      handlers: { onClose, onOpenCard: open, onOpenTask: open, onCopy: (text) => copyText(text), onRetry: () => again?.() },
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
    // the clock (G-6): without it no Done row is drawn, and the board says why
    const clock = holds.use(null, "clock", api.clock);
    const statusValue = /** @type {StatusAnswer | null} */ (valueOf(status));
    const agentsValue = /** @type {AgentsAnswer | null} */ (valueOf(agents));
    holds.end();
    again = () => Promise.all([status, agents, clock].filter((handle) => handle.state().error).map((handle) => handle.reload()));
    if (!ctx.frame) return;
    const id = route.objectId;
    // a day that is over, of a clock that cannot be read again, is not today's: nothing is counted by it
    const clockError = Boolean(clock.state().error);
    const last = /** @type {ClockAnswer | null} */ (valueOf(clock));
    const over = clockError && Date.now() >= Date.parse(last?.day_end || "");
    const board = boardOf({ id, status: statusValue, agents: agentsValue, clock: over ? null : last, clockError });
    roomName = board ? board.room : nameOfRoom(id);
    if (!waiting) waiting = createWaiting(ctx.frame, { onClose, onRetry: () => again?.() });
    const of = `${project}/board/${id}`;
    /** @type {import("../models/panel-state.js").PanelState | null} */
    let state = panelStateOf(ctx.service, [status.state(), agents.state()]);
    if (!state && !board) state = { kind: "loading", text: LOADING, retry: false };
    else if (!state && board && board.state === "error") state = { kind: "gone", text: String(board.error), retry: false };
    if (state || !board) {
      if (state) waiting.show({ of, title: roomName, name: `${roomName} board`, state, sheet: { kind: "panel", view: `board/${roomName.toLowerCase()}` } });
      follow.drawn(ctx.frame, of);
      return;
    }
    waiting.give(() => { const made = build(); if (made) made.set({ board }); }, of);
    follow.drawn(ctx.frame, of);
  }

  return {
    update(next) {
      ctx = next;
      draw();
    },
    dispose() {
      alive = false;
      holds.release();
      if (screen) { screen.set({ board: null }); screen.dispose(); }
      screen = null;
      if (waiting) waiting.dispose();
      waiting = null;      // a screen the frame still hears keeps this mount: it does not keep the panel too
      follow.disposed();      // the shell draws what a pressed row opened right after this
    },
  };
}
