// @ts-check
// SCREEN-23, the editor (boards s23-c and s23-p): the building's layout rearranged in place. On a computer the Edit tab (UB-14) takes the left list's place
// under the top bar, with "Back to the city" and the tabs Rooms, Places and Edit; the tile grid and the marks (UB-14) stand over the room being edited; the
// top bar and the feed's closed line are dimmed and inert, the inbox icon and the decision toasts stay live above the dimming, and the world controls (UB-03)
// keep their stack without "Edit the office". No follow bar and no agent rail are drawn. Leaving with a changed draft (Cancel, Escape, "Back to the city")
// opens the discard dialog in the frame's dialog place, "Keep editing" first and holding the focus. Below 900 px wide the editor is not offered: the phone
// frame is the building with its zoom buttons only, no edit control and no draft. The screen keeps no draft: it draws the model it is given and calls its
// handlers; the caller saves, loads and leaves. Save is refused while the notice says the stored layout changed under the draft and was not loaded.

import { h } from "../dom.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";
import { createEditorTab, editorDim } from "../blocks/editor-tab.js";
import { createEditorMarks } from "../blocks/editor-marks.js";
import { createDiscardDialog } from "../blocks/editor-dialog.js";
import { blocksSave, editorOffered } from "../blocks/editor-model.js";
import { createInboxButton } from "../blocks/inbox-button.js";
import { createToasts } from "../blocks/toasts.js";

/**
 * @typedef {import("./frame.js").Backdrop} Backdrop
 * @typedef {import("./frame.js").Layout} Layout
 * @typedef {import("./frame.js").LookOf} LookOf
 * @typedef {import("./frame.js").FrameHandlers} FrameHandlers
 * @typedef {import("../blocks/editor-tab.js").EditorModel} EditorModel
 * @typedef {import("../blocks/editor-tab.js").EditorHandlers} EditorHandlers
 * @typedef {import("../blocks/editor-marks.js").MarksModel} MarksModel
 * @typedef {import("../blocks/toasts.js").ToastHandlers} ToastHandlers
 * @typedef {Parameters<ReturnType<typeof createToasts>["set"]>[0]} ToastsModel
 * @typedef {{ state: "ready" | "loading", count: number }} InboxModel
 */

/**
 * The screen's model. `editor`: the Edit tab (its phase, history, notice, selection, catalog and room). `marks`: the grid and the marks over the room
 * being edited, at the box the camera gives. `leaving`: true opens the discard dialog over a changed draft, false closes it, left out keeps it as it stands
 * (the tab opens it itself when Cancel, Escape or "Back to the city" meet a changed draft). `inbox` and `toasts`: the live inbox icon and the decision toasts that
 * stay above the dimming. The phone draws none of it: the editor is not offered there.
 * @typedef {{ editor: EditorModel, marks: MarksModel, leaving?: boolean, inbox?: InboxModel, toasts?: ToastsModel }} EditorScreen
 */

/**
 * The handlers: the frame's blocks' (merged over handlers that do nothing), the Edit tab's, the discard dialog's answers, the live inbox and the toasts.
 * `onAskDiscard` is told when the dialog opens; `onKeep` when "Keep editing", Close or Escape closes it; `onDiscard` when "Discard" is pressed (the caller
 * throws the draft away and leaves).
 * @typedef {{ frame?: FrameHandlers, editor?: Partial<EditorHandlers>, onKeep?: () => void, onDiscard?: () => void, onInbox?: () => void,
 *   toasts?: Partial<ToastHandlers> }} EditorScreenHandlers
 */

const none = () => {};

/**
 * Whether the editor is offered at a viewport this wide (900 px or more); below it the route shows the building with no edit control.
 * @param {number} width
 */
export function offered(width) {
  return editorOffered(width);
}

/**
 * Put a dimming layer over one of the frame's parts and make that part inert: the top bar and the feed while the editor is open.
 * @param {HTMLElement} root @param {string} selector
 */
function dimPart(root, selector) {
  const part = /** @type {HTMLElement | null} */ (root.querySelector(selector));
  if (!part) return null;
  part.setAttribute("inert", "");
  part.append(h("span", { class: "wb-scr-23-dim" }, editorDim()));
  return part;
}

/**
 * @param {{ layout: Layout, backdrop: Backdrop, handlers?: EditorScreenHandlers, agentLook?: LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  if (layout === "phone") {
    // the editor is not offered below 900 px: the building as the phone draws it, its zoom buttons only, no draft
    const frame = createPhoneFrame({ backdrop, agentLook, handlers: handlers.frame });
    /** @param {EditorScreen} _model */
    const set = (_model) => {};
    return { el: frame.el, set, frame, tab: null, toasts: frame.toasts, inbox: null };
  }

  const frame = createDesktopFrame({ backdrop, agentLook, handlers: handlers.frame, parts: { follow: false, list: false, rail: false, toasts: false } });
  const own = handlers.editor || {};
  let leaving = false;
  /** @type {EditorModel | null} */
  let current = null;

  const dialog = createDiscardDialog({
    onKeep() { close(); (handlers.onKeep || none)(); },
    onDiscard() { close(); (handlers.onDiscard || none)(); },
  });

  function ask() {
    if (leaving) return;
    leaving = true;
    frame.setOverlay(dialog.el, "dialog");
    dialog.open();
  }

  function close() {
    if (!leaving) return;
    leaving = false;
    dialog.close();
    frame.setOverlay(null);
  }

  /** @type {EditorHandlers} */
  const tabHandlers = {
    onLeave: none, onTab: none, onUndo: none, onRedo: none, onLoad: none, onCopy: none, onStopPlacing: none, onMove: none, onRotate: none,
    onColour: none, onRemove: none, onPlace: none, onSearch: none, onCategory: none, onPick: none, onFloorKind: none, onFloorColour: none, onPaint: none,
    onWallColour: none, onSize: none, onSlot: none, ...own,
    onAskDiscard() { ask(); (own.onAskDiscard || none)(); },
    // Save is refused while the stored layout changed under the draft and has not been loaded (the change notice and the base refusal)
    onSave() { if (!(current && blocksSave(current.notice))) (own.onSave || none)(); },
  };
  const tab = createEditorTab(tabHandlers);
  const marks = createEditorMarks();
  const inbox = createInboxButton({ onOpen: () => (handlers.onInbox || none)() });
  const toasts = createToasts({ onAnswer: none, onClose: none, agentHref: () => "#", agentLook, ...handlers.toasts });

  frame.world.append(h("div", { class: "wb-scr-23-room" }, marks.el));
  dimPart(frame.el, ".wb-scr-top");
  dimPart(frame.el, ".wb-scr-panel");
  const list = h("div", { class: "wb-scr-23-list" }, tab.el);
  const live = h("div", { class: "wb-scr-23-live" }, h("div", { class: "wb-scr-23-inbox" }, inbox.el), toasts.el);
  frame.el.append(list, live);
  frame.el.classList.add("wb-scr-23-desk");

  /** @param {EditorScreen} next */
  function set(next) {
    current = next.editor;
    tab.set(next.editor);
    marks.set(next.marks);
    if (frame.controls) frame.controls.set({ canEdit: false });   // the editor is open: the stack has no "Edit the office"
    inbox.set(next.inbox || { state: "ready", count: 0 });
    toasts.set(next.toasts || { items: [] });
    if (next.leaving === true && next.editor.phase === "dirty") ask();
    else if (next.leaving === false || next.editor.phase !== "dirty") close();   // left out, the dialog stays as the person left it
  }

  return { el: frame.el, set, frame, tab, toasts, inbox, dialog, marks };
}
