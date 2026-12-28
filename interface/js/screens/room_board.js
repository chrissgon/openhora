// @ts-check
// SCREEN-15, the room board: one room's real task list (a room's board in the world, or its row of the Places tab) opened over the building. On a computer
// the place panel (UB-18) stands in the frame's right drawer, under the top bar and the follow bar, left of the agent rail, over the world; the list, the rail,
// the toasts (shifted left of the drawer by the caller's toasts model), the world controls and the closed feed stay. On the phone the same panel opens in
// the phone shell's bottom sheet (UB-19) at half, the world live above it. The panel's body is the board view of UB-18: the waiting rows first, then To do,
// In progress and Done (today only), each with its count; a held row carries the pin, its reason and its command. A waiting row opens its decision's card
// (SCREEN-5), any other row the task's detail (SCREEN-8), FLOW-25. Close, or Escape, closes the panel and goes back to the building.
// The screen draws and calls its handlers: it reaches no service and holds no data but what `set` gives it.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: the panel stands in that frame's drawer place
// or sheet, the frame's handlers stay the host's, and the screen takes away only the panel it put there.

import { createPlacePanel } from "../blocks/place-panel.js";
import { boardView } from "../blocks/place-board.js";
import { createDesktopFrame, createPhoneFrame, panelFocus, backdropOf, shows, heldLast } from "./frame.js";

/** @typedef {import("../blocks/place-board.js").BoardModel} BoardModel */
/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */

/**
 * The screen's model: the room's board shown in the panel, or null when the panel is closed (the building as it is).
 * @typedef {{ board: BoardModel | null }} RoomBoardModel
 */

/**
 * The screen's handlers. `onClose` is called once the panel has closed (Close, Escape, or the phone's sheet brought down); `onOpenCard` opens the decision
 * card of a waiting row (SCREEN-5) and `onOpenTask` the detail of any other row (SCREEN-8), each with the row's task id; `onCopy` copies a held row's
 * command and answers false when it could not (without it the screen writes to the clipboard itself); `onRetry` reads the board again after a failed read
 * and returns when it answered.
 * `frame` is passed to the frame's blocks.
 * @typedef {{
 *   onClose?: () => void, onOpenCard?: (id: string) => void, onOpenTask?: (id: string) => void, onCopy?: (text: string) => unknown, onRetry?: () => unknown,
 *   frame?: FrameHandlers,
 * }} RoomBoardHandlers
 */

/**
 * Copy a command with the page's clipboard; false when there is none or the write fails, so that the Copy button stays as it was.
 * @param {string} text
 * @returns {Promise<boolean>}
 */
async function clipboardCopy(text) {
  try {
    const clip = typeof navigator !== "undefined" ? navigator.clipboard : undefined;
    if (!clip) return false;
    await clip.writeText(text);
    return true;
  } catch {
    return false;
  }
}

/**
 * The name the phone sheet keeps the panel's position under: one per room.
 * @param {BoardModel} board
 */
function sheetView(board) {
  return `board/${board.room.toLowerCase()}`;
}

/**
 * `frame`, when given, is the host's frame the panel opens in (its layout is the frame's; `backdrop` and `handlers.frame` are then not used); without it
 * the screen builds its own over `backdrop`.
 * @param {{ layout?: "desk" | "phone", backdrop?: import("./frame.js").Backdrop, handlers?: RoomBoardHandlers, agentLook?: import("./frame.js").LookOf,
 *   frame?: import("./frame.js").Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  const { onClose, onOpenCard, onOpenTask, onRetry } = handlers;
  const onCopy = handlers.onCopy || clipboardCopy;
  const frameHandlers = handlers.frame || {};
  const phone = host ? "shell" in host : layout === "phone";
  let open = false;
  /** the view the phone's sheet holds the panel under while it is open */
  let shownView = "";
  /** @type {import("../blocks/place-board.js").Kept} */
  const kept = { key: "", node: null };
  /** @type {BoardModel | null} the board drawn last */
  let last = null;
  /** @type {Set<string>} the ids of the rows that wait for the person: they open a decision's card */
  let waiting = new Set();

  /** @param {boolean} [tell] whether the caller hears it (not when the panel was already taken off by another screen) */
  function closed(tell = true) {
    if (!open) return;
    open = false;
    if (tell && onClose) onClose();
  }

  // the phone's sheet tells the screen when what it held was dropped (Close, Escape, a drag down), and the page's own handler hears it too
  const phoneHandlers = { ...frameHandlers.phone, onSheetClose() {
    closed();
    const own = frameHandlers.phone && frameHandlers.phone.onSheetClose;
    if (own) own();
  } };
  /** @type {import("./frame.js").Frame} */
  const frame = host || (phone
    ? createPhoneFrame({ backdrop: backdropOf(backdrop), handlers: { ...frameHandlers, phone: phoneHandlers }, agentLook })
    : createDesktopFrame({ backdrop: backdropOf(backdrop), handlers: frameHandlers, agentLook }));
  // hosted in a frame it did not build, the screen hears the sheet go down through the frame's hook, and only when the sheet held its panel
  const unhook = host && "shell" in host ? host.onSheetClose(() => { if (heldLast(host, panel.el)) closed(); }) : () => {};
  // a panel the person opens takes the focus; closed on a computer, it gives it back to what opened it
  const focus = panelFocus(frame.el);

  function close() {
    if (!open) return;
    // another screen of the hosting frame holds the place now: the panel is already off the screen, so it is only marked closed and nobody is told
    if (!shows(frame, panel.el)) { closed(false); return; }
    if (phone) {
      const sheet = /** @type {ReturnType<typeof createPhoneFrame>} */ (frame).shell.sheet;
      // a focus left in the panel would stand on a control of the hidden sheet: it goes to the sheet's handle, where the sheet's own Escape puts it
      const held = panel.el.contains(document.activeElement);
      sheet.close();   // the sheet's onClose reaches closed()
      if (held) sheet.grip.focus({ preventScroll: true });
      if (open) closed();
    } else {
      focus.leave(panel.el, () => frame.setOverlay(null));   // the focus goes back to what opened the panel
      closed();
    }
  }

  const panel = createPlacePanel({ onClose: close });

  /** @param {string} id */
  function openRow(id) {
    if (waiting.has(id)) { if (onOpenCard) onOpenCard(id); } else if (onOpenTask) onOpenTask(id);
  }

  /** Read again; once the reads answered, a failure that stands is drawn anew, so that it is told once more. */
  function retry() {
    const answer = /** @type {any} */ (onRetry ? onRetry() : undefined);
    if (!answer || typeof answer.then !== "function") return answer;
    return Promise.resolve(answer).finally(() => {
      kept.key = "";
      if (last && open && shows(frame, panel.el)) draw(last);
    });
  }

  /** @param {BoardModel} board */
  function draw(board) {
    last = board;
    // the phone's handle is the sheet's own, so the panel is drawn as in the drawer and the shell gives it the sheet
    panel.set(boardView({ ...board, sheet: null }, { onOpenTask: openRow, onCopy, onRetry: retry, agentLook, kept }));
  }

  /** @param {RoomBoardModel} model */
  function set(model) {
    const board = model.board;
    if (!board) { close(); return; }
    waiting = new Set((board.waiting || []).map((task) => task.id));
    draw(board);
    const view = sheetView(board);
    // another room shown in the open sheet takes the sheet again: its name, and the position kept under its own view
    // put in its place again too when another screen of the hosting frame took it meanwhile
    const here = open && shows(frame, panel.el);
    if (here && (!phone || view === shownView)) return;
    const fresh = !here;
    open = true;
    if (phone) {
      shownView = view;
      /** @type {ReturnType<typeof createPhoneFrame>} */ (frame).shell.sheet.open({ el: panel.el, name: `${board.room} board`, kind: "panel", view });
    } else {
      frame.setOverlay(panel.el, "drawer");
    }
    if (fresh) focus.opened(panel.el, panel.focus);
  }

  /** For a mount that ends: the frame hears this screen no more. */
  const dispose = () => unhook();

  return { el: frame.el, set, frame, panel, dispose };
}
