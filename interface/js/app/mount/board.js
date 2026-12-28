// @ts-check
// The mount of SCREEN-15, the board of a room (`#/p/<id>/object/board/<area or reception>`, FLOW-25), in the base's frame (its drawer on a computer,
// its sheet at half on a phone; D-2). It holds the project's `status` and `agents` through the read cache, and for the Done column the runtime's clock
// (G-6), builds the board with `models/board.js`,
// and wires its rows: a waiting row opens its decision's card, any other row its task's detail. It sends nothing: a held row's command is copied. While
// the board cannot be drawn, the waiting panel says why under the room's name (`app/waiting.js`, worded by `models/panel-state.js`), and reads it again
// with Try again; a room no agent stands in is said the same way. A clock that alone failed is said on the board, with Try again. A row's press takes the
// focus into what it opens. Close, Escape and the sheet put down close the panel to its parent route.

import { createScreen } from "../../screens/room_board.js";
import { objectHash } from "../routes.js";
import { boardOf, roomName as nameOfRoom, rowTarget } from "../models/board.js";
import { LOADING, panelStateOf } from "../models/panel-state.js";
import { createWaiting } from "../waiting.js";
import { openCard } from "./card.js";
import { keepEscape } from "../keys.js";
import { copyText, createHolds, openTask, valueOf } from "./detail.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../models/board.js").StatusAnswer} StatusAnswer
 * @typedef {import("../models/board.js").AgentsAnswer} AgentsAnswer
 * @typedef {import("../models/board.js").ClockAnswer} ClockAnswer
 */

/** The focus goes to the Close of what stands in the drawer's place or the sheet, unless it is in it already. @param {import("../../screens/frame.js").Frame} frame */
function intoOpened(frame) {
  const opened = /** @type {HTMLElement | null | undefined} */ ("shell" in frame ? frame.shell.sheet.content()?.el : frame.overlay.children[0]);
  const close = /** @type {HTMLElement | null | undefined} */ (opened?.querySelector('[aria-label="Close"]'));
  if (opened && close && !opened.contains(document.activeElement)) close.focus({ preventScroll: true });
}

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
  /** @type {import("../../screens/frame.js").Frame | null} the frame a row's press leaves this board in: the focus follows into what it opens */
  let pressed = null;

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
    pressed = ctx.frame || null;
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
    again = () => Promise.all([status, agents, ...(clock.state().error ? [clock] : [])].map((handle) => handle.reload()));
    if (!ctx.frame) return;
    const id = route.objectId;
    const board = boardOf({
      id, status: statusValue, agents: agentsValue,
      clock: /** @type {ClockAnswer | null} */ (valueOf(clock)), clockError: Boolean(clock.state().error),
    });
    roomName = board ? board.room : nameOfRoom(id);
    if (!waiting) waiting = createWaiting(ctx.frame, { onClose, onRetry: () => again?.() });
    const of = `${project}/board/${id}`;
    /** @type {import("../models/panel-state.js").PanelState | null} */
    let state = panelStateOf(ctx.service, [status.state(), agents.state()]);
    if (!state && !board) state = { kind: "loading", text: LOADING, retry: false };
    else if (!state && board && board.state === "error") state = { kind: "gone", text: String(board.error), retry: false };
    if (state || !board) {
      if (state) waiting.show({ of, title: roomName, name: `${roomName} board`, state, sheet: { kind: "panel", view: `board/${roomName.toLowerCase()}` } });
      return;
    }
    waiting.give(() => { const made = build(); if (made) made.set({ board }); }, of);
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
      // the shell draws what the row opened right after this: the focus goes into it, never back to what opened the board
      const frame = pressed;
      pressed = null;
      if (frame) queueMicrotask(() => intoOpened(frame));
    },
  };
}
