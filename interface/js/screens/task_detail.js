// @ts-check
// SCREEN-8, Request and task detail: the building's chrome as the main screen draws it, and over it the detail of one task (UB-16, createTaskDetail) or of
// one request (UB-16, createRequestDetail). On a computer the detail stands in the frame's 380 px drawer place, at the right under the bars, left of the agent
// rail, above the feed's closed line; on the phone it opens in the shell's bottom sheet at half, its handle on top. The screen draws what it is given and
// sends nothing: Retry, Copy, Back, a step's link and the two request links call the caller's handlers; Close (and Escape, and the sheet closing on the
// phone) takes the detail off the screen and tells the caller.
// The chrome's own data goes in through the frame's blocks (`frame.top.set(...)`); while the detail is open on a computer the caller gives the toasts
// `shifted: true`, so that the stack stands left of the drawer as the board draws it.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: the detail stands in that frame's drawer place
// or sheet, the frame's handlers stay the host's, and the screen takes away only the detail it put there.

import { createDesktopFrame, createPhoneFrame, backdropOf, shows, heldLast, restingPlace } from "./frame.js";
import { createTaskDetail } from "../blocks/task-detail.js";
import { createRequestDetail } from "../blocks/request-detail.js";

/** @typedef {import("../blocks/task-detail-model.js").Task} Task */
/** @typedef {import("../blocks/task-detail-model.js").Request} Request */
/** @typedef {{ permitted: boolean, status?: "idle" | "sending" | "refused", refusal?: string }} RetryOffer */

/**
 * The task's own half: the read of one task, the opener's name when it was opened from another drawer content ("Ada", "Engineering"), and whether the page
 * may retry it.
 * @typedef {{ kind: "task", task: Task, back?: string | null, retry?: RetryOffer, scope?: string }} TaskView
 */
/**
 * The request's half: the read of one request with its steps.
 * @typedef {{ kind: "request", request: Request, back?: string | null }} RequestView
 */
/**
 * The screen's model: the detail it shows, or null when nothing is open (the building alone).
 * @typedef {{ detail: TaskView | RequestView | null }} TaskDetailModel
 */

/**
 * What the detail's controls call. Every one is optional; a missing one does nothing.
 * @typedef {{
 *   onClose?: () => void, onBack?: () => void, onRetry?: (id: string) => void, onGoOn?: (id: string) => void, onCopy?: (command: string) => void,
 *   stepHref?: (taskId: string) => string, decisionsHref?: string, messagesHref?: string,
 * }} DetailHandlers
 */
/** @typedef {import("./frame.js").FrameHandlers & { detail?: DetailHandlers }} ScreenHandlers */

const none = () => {};

/**
 * The drawer leaves the computer frame. When it held the focus, the focus goes back to what opened it, else to the feed's selected tab (UB-17: Escape closes
 * it and the focus returns to the feed's line), else to the frame itself, never to the page's body.
 * @param {ReturnType<typeof createDesktopFrame>} frame
 * @param {HTMLElement | null} opener
 */
function focusBack(frame, opener) {
  const at = document.activeElement;
  if (!at || !frame.overlay.contains(at)) return;
  const usable = (/** @type {HTMLElement | null | undefined} */ node) => Boolean(node) && frame.el.contains(/** @type {Node} */ (node)) && !frame.overlay.contains(/** @type {Node} */ (node));
  (usable(opener) ? /** @type {HTMLElement} */ (opener) : restingPlace(frame)).focus({ preventScroll: true });
}

/**
 * What has the focus as a drawer opens, when it is in the frame and not in the drawer place: where the focus goes back when the drawer closes.
 * @param {ReturnType<typeof createDesktopFrame>} frame
 */
function openerIn(frame) {
  const at = /** @type {HTMLElement | null} */ (document.activeElement);
  return at && frame.el.contains(at) && !frame.overlay.contains(at) ? at : null;
}

/** The sheet's name of what it holds: "Task t-0415", "Request #12". @param {TaskView | RequestView} view */
export function sheetName(view) {
  return view.kind === "task" ? `Task ${view.task.id}` : `Request #${view.request.number}`;
}

/**
 * `frame`, when given, is the host's frame the detail opens in (its layout is the frame's; `backdrop` and the frame's handlers are then not used); without it
 * the screen builds its own over `backdrop`.
 * @param {{ layout?: import("./frame.js").Layout, backdrop?: import("./frame.js").Backdrop, handlers?: ScreenHandlers, agentLook?: import("./frame.js").LookOf,
 *   frame?: import("./frame.js").Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  const { detail: given = {}, ...frameHandlers } = handlers;
  const on = { onClose: none, onBack: none, onRetry: none, onGoOn: none, onCopy: none, ...given };
  const phone = host ? "shell" in host : layout === "phone";
  /** @type {"task" | "request" | null} */
  let shown = null;
  /** @type {HTMLElement | null} */
  let opener = null;

  /** The detail left the screen (Close, Escape, the sheet closed): the caller is told once. */
  function closed() {
    if (!shown) return;
    shown = null;
    on.onClose();
  }

  const built = host || (phone ? createPhoneFrame({ backdrop: backdropOf(backdrop), agentLook, handlers: frameHandlers })
    : createDesktopFrame({ backdrop: backdropOf(backdrop), handlers: frameHandlers, agentLook }));
  const desk = "shell" in built ? null : built;
  const pocket = "shell" in built ? built : null;

  /** The detail's element in the drawer place or the sheet now, if this screen put it there. */
  const mine = () => [task.el, request.el].find((el) => shows(built, el)) || null;

  /** Close, from the block's button or its Escape: off the drawer place, or the sheet back to its one line (which tells `closed`). */
  function close() {
    if (pocket) {
      if (mine()) pocket.shell.sheet.close(); else closed();
      pocket.shell.sheet.grip.focus({ preventScroll: true });
      return;
    }
    if (desk && mine()) { focusBack(desk, opener); desk.setOverlay(null); }
    closed();
  }

  const task = createTaskDetail({ onClose: close, onBack: () => on.onBack(), onRetry: (id) => on.onRetry(id), onGoOn: (id) => on.onGoOn(id), onCopy: (command) => on.onCopy(command) });
  const request = createRequestDetail({ onClose: close, onBack: () => on.onBack(), stepHref: on.stepHref || (() => "#"), decisionsHref: on.decisionsHref || "#",
    messagesHref: on.messagesHref || "#", lookOf: agentLook });
  // the sheet went down (its handle, a drag, Escape, or Close above): the caller hears it once, when it held this detail
  const unhook = pocket ? pocket.onSheetClose(() => { if (heldLast(pocket, task.el) || heldLast(pocket, request.el)) closed(); }) : none;

  /** @param {TaskDetailModel} model */
  function set({ detail }) {
    if (!detail) {
      shown = null;
      if (!mine()) return;
      if (pocket) pocket.shell.sheet.setPosition("collapsed"); else if (desk) { focusBack(desk, opener); desk.setOverlay(null); }
      return;
    }
    if (detail.kind === "task") {
      task.set({ task: detail.task, scope: detail.scope, back: detail.back || null, retry: detail.retry || { permitted: true } });
    } else {
      request.set({ request: detail.request, back: detail.back || null });
    }
    const el = detail.kind === "task" ? task.el : request.el;
    shown = detail.kind;
    if (pocket) {
      const sheet = pocket.shell.sheet;
      const now = sheet.content();
      if (!now || now.el !== el) sheet.open({ el, name: sheetName(detail), kind: "panel", view: `task_detail-${detail.kind}` });
    } else if (desk && desk.overlay.children[0] !== el) {
      // a panel that takes another's place keeps its opener, unless something else was just pressed
      opener = openerIn(desk) || (desk.overlay.children[0] ? opener : null);
      desk.setOverlay(el, "drawer");
    }
  }

  /** For a mount that ends: the frame hears this screen no more. */
  const dispose = () => unhook();

  return { el: built.el, set, frame: built, task, request, dispose };
}
