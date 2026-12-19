// @ts-check
// SCREEN-16, the long-form panel: today's long forms carried into the place panel, each opened from its object in the building (FLOW-26): the project's
// standing instructions (the Reception's notice board), the held files (the in-tray on the Reception desk), the routines (the wall calendar in the control
// room) and the videos (the camera). On a computer the place panel (UB-18) stands in the frame's right drawer, under the top bar and the follow bar, left of
// the agent rail, above the closed feed; the list, the rail and the world controls stay. On the phone the same panel opens in the phone shell's bottom sheet
// (UB-19) at full, as every long form does, the world inert under it. The panel's body is the long-form view of UB-18c for the form shown. Close, or Escape,
// closes the panel and goes back to the building.
// The screen draws and calls its handlers: it reaches no service and holds no data but what `set` gives it. No hash is shown: the caller sends today's hash
// with each operation.

// Open question for the long-form views' owner (UB-18c), with its recommendation: instructionsView puts Save at the left under the field, where the boards
// s16-c and s16-p put it at the right edge under the character count. Recommendation: give instructionsView's row of actions the end alignment the reminder
// form's row has (its is-end class).

import { createPlacePanel } from "../blocks/place-panel.js";
import { instructionsView, heldFilesView, routinesView, videosView } from "../blocks/place-forms.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";

/** @typedef {import("../blocks/place-forms.js").InstructionsModel} InstructionsModel */
/** @typedef {import("../blocks/place-forms.js").HeldModel} HeldModel */
/** @typedef {import("../blocks/place-forms.js").RoutinesModel} RoutinesModel */
/** @typedef {import("../blocks/place-forms.js").VideosModel} VideosModel */
/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */

/**
 * One long form and its data: the instructions, the held files, the routines or the videos.
 * @typedef {{ kind: "instructions", model: InstructionsModel } | { kind: "held", model: HeldModel } | { kind: "routines", model: RoutinesModel }
 *   | { kind: "videos", model: VideosModel }} LongForm
 */

/**
 * The screen's model: the long form shown in the panel, or null when the panel is closed (the building as it is).
 * @typedef {{ form: LongForm | null }} LongFormScreenModel
 */

/**
 * The screen's handlers. `onClose` is called once the panel has closed (Close, Escape, or the phone's sheet brought down); `onRetry` reads the form again
 * after a failed read. The instructions: `onSave` with the text. The held files: `onDiscard` and `onAdd` with the file's id. The routines: `onCancel`,
 * `onPause`, `onResume`, `onReview`, `onApprove` and `onConsent` with the routine's name, `onClosePreview`, and `newRoutine`, the form New routine opens.
 * The videos: `onRecording` and `onRemoveRecording` for the drop zone, `onStart` with the post, `onVideoAction` with the video and the action. `frame` is
 * passed to the frame's blocks.
 * @typedef {{
 *   onClose?: () => void, onRetry?: () => void,
 *   onSave?: (text: string) => void,
 *   onDiscard?: (id: string) => void, onAdd?: (id: string) => void,
 *   onCancel?: (name: string) => void, onPause?: (name: string) => void, onResume?: (name: string) => void, onReview?: (name: string) => void,
 *   onApprove?: (name: string) => void, onConsent?: (name: string) => void, onClosePreview?: () => void, newRoutine?: HTMLElement | null,
 *   onRecording?: (files: FileList | File[]) => void, onRemoveRecording?: (name: string) => void, onStart?: (post: string) => void,
 *   onVideoAction?: (title: string, action: string) => void,
 *   frame?: FrameHandlers,
 * }} LongFormScreenHandlers
 */

let made = 0;

/**
 * The panel's view of one long form. In the screen the panel never draws a grip of its own: on the phone the shell's sheet has the one handle.
 * @param {LongForm} form
 * @param {LongFormScreenHandlers} handlers
 * @param {string} prefix the ids of this screen's fields
 * @returns {import("../blocks/place-panel.js").PanelView}
 */
export function viewOf(form, handlers, prefix) {
  const { onRetry } = handlers;
  switch (form.kind) {
    case "instructions":
      return instructionsView({ ...form.model, sheet: null }, { onSave: handlers.onSave, onRetry }, `${prefix}-ins`);
    case "held":
      return heldFilesView({ ...form.model, sheet: null }, { onDiscard: handlers.onDiscard, onAdd: handlers.onAdd, onRetry });
    case "routines":
      return routinesView({ ...form.model, sheet: null }, { onCancel: handlers.onCancel, onPause: handlers.onPause, onResume: handlers.onResume,
        onReview: handlers.onReview, onApprove: handlers.onApprove, onConsent: handlers.onConsent, onClosePreview: handlers.onClosePreview,
        newRoutine: handlers.newRoutine || null, onRetry });
    case "videos":
      return videosView({ ...form.model, sheet: null }, { onRecording: handlers.onRecording, onRemoveRecording: handlers.onRemoveRecording,
        onStart: handlers.onStart, onVideoAction: handlers.onVideoAction, onRetry }, `${prefix}-vid`);
    default:
      throw new Error(`a long form is instructions, held, routines or videos, not ${/** @type {{ kind: string }} */ (form).kind}`);
  }
}

/**
 * @param {{ layout: "desk" | "phone", backdrop: import("./frame.js").Backdrop, handlers?: LongFormScreenHandlers, agentLook?: import("./frame.js").LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  made += 1;
  const prefix = `wb-scr-16-${made}`;
  const { onClose } = handlers;
  const frameHandlers = handlers.frame || {};
  const phone = layout === "phone";
  /** @type {LongForm["kind"] | null} */
  let shown = null;
  // the instructions the person typed and did not save: a new read of the same form keeps them, until Save, or until the panel closes or shows another
  // form; after Save the caller's text is drawn (the saved text, or the refused one with its reason)
  /** @type {string | null} */
  let draft = null;
  /** @type {LongFormScreenHandlers} */
  const formHandlers = { ...handlers, onSave(/** @type {string} */ text) { draft = null; if (handlers.onSave) handlers.onSave(text); } };

  function closed() {
    if (shown === null) return;
    shown = null;
    draft = null;
    if (onClose) onClose();
  }

  // the phone's sheet tells the screen when what it held was dropped (Close, Escape, a drag down), and the page's own handler hears it too
  const phoneHandlers = { ...frameHandlers.phone, onSheetClose() {
    closed();
    const own = frameHandlers.phone && frameHandlers.phone.onSheetClose;
    if (own) own();
  } };
  const frame = phone
    ? createPhoneFrame({ backdrop, handlers: { ...frameHandlers, phone: phoneHandlers }, agentLook })
    : createDesktopFrame({ backdrop, handlers: frameHandlers, agentLook });

  function close() {
    if (shown === null) return;
    if (phone) {
      const sheet = /** @type {ReturnType<typeof createPhoneFrame>} */ (frame).shell.sheet;
      // a focus left in the panel would stand on a control of the hidden sheet: it goes to the sheet's handle, where the sheet's own Escape puts it
      const held = panel.el.contains(document.activeElement);
      sheet.close();   // the sheet's onClose reaches closed()
      if (held) sheet.grip.focus({ preventScroll: true });
      if (shown !== null) closed();
    } else {
      frame.setOverlay(null);
      closed();
    }
  }

  const panel = createPlacePanel({ onClose: close });

  /** @param {LongFormScreenModel} model */
  function set(model) {
    const form = model.form;
    if (!form) { close(); return; }
    if (shown !== form.kind) draft = null;
    const drawn = form.kind === "instructions" && draft !== null ? { kind: form.kind, model: { ...form.model, text: draft } } : form;
    const view = viewOf(drawn, formHandlers, prefix);
    panel.set(view);
    if (form.kind === "instructions") {
      const area = /** @type {HTMLTextAreaElement | null} */ (panel.el.querySelector(`#${prefix}-ins-text`));
      if (area) area.addEventListener("input", () => { draft = area.value; });
    }
    if (shown === form.kind) return;
    shown = form.kind;
    if (phone) {
      // a long form opens at full on the phone (phone REQ-57); the sheet keeps each form's own position while the page lives
      /** @type {ReturnType<typeof createPhoneFrame>} */ (frame).shell.sheet.open({ el: panel.el, name: view.name, kind: "form", view: `long-form/${form.kind}` });
    } else {
      frame.setOverlay(panel.el, "drawer");
    }
  }

  return { el: frame.el, set, frame, panel };
}
