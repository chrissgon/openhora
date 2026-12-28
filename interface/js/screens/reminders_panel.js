// @ts-check
// SCREEN-17, the reminders panel: the project's reminders, opened over the building from the Reception's wall clock or the Reminders row of the Places tab.
// On a computer the place panel (UB-18) stands in the frame's right drawer, under the top bar and the follow bar, left of the agent rail, over the world;
// the list, the rail, the world controls and the closed feed stay. On the phone the same panel opens in the phone shell's bottom sheet (UB-19) at full,
// as a long list does, the world inert under it. The panel's body is the reminders view of UB-18e: the tabs Waiting and Not sent with their counts, the
// waiting reminders soonest first with Forget, the ones not sent with Restore, and About reminders at the foot; New reminder in the head opens the form
// of a new reminder as its own view, and Back to reminders returns to the list (FLOW-27: set, forget and restore a reminder). Close, or Escape, closes the
// panel and goes back to the building.
// The screen draws and calls its handlers: it reaches no service and holds no data but what `set` gives it. Which view is shown (the list or the form)
// and the selected tab are the page's own, kept here and never sent.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: the panel stands in that frame's drawer place
// or sheet, the frame's handlers stay the host's, and the screen takes away only the panel it put there.

import { createPlacePanel } from "../blocks/place-panel.js";
import { remindersView, reminderFormView } from "../blocks/place-reminders.js";
import { createDesktopFrame, createPhoneFrame, panelFocus, backdropOf, shows, heldLast } from "./frame.js";

/** @typedef {import("../blocks/place-reminders.js").RemindersModel} RemindersModel */
/** @typedef {import("../blocks/place-reminders.js").ReminderFormModel} ReminderFormModel */
/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */

/**
 * The screen's model: the project's reminders, or null when the panel is closed (the building as it is). `view` says which view the panel shows: the
 * list (the default) or the form of a new reminder; `form` is the form's model (its recipients, and what was typed and refused, when the service refused
 * it). A view or a tab not given keeps the one the person chose; a form not given keeps the one drawn, with what the person typed in it.
 * @typedef {{ reminders: RemindersModel | null, view?: "list" | "form", form?: ReminderFormModel | null }} RemindersScreenModel
 */

/**
 * The screen's handlers. `onClose` is called once the panel has closed (Close, Escape, or the phone's sheet brought down); `onNew` when New reminder
 * opened the form and `onBack` when Back to reminders left it; `onSet` with the form's value when Set reminder is pressed (the caller sends it and sets the
 * list again with the confirmation line, or the form with the refusal); `onType` with the three values on every change, so that the caller keeps them; `onForget` and `onRestore` with a reminder's number; `onTab` with the tab chosen;
 * `onRetry` reads the reminders again after a failed read. `frame` is passed to the frame's blocks.
 * @typedef {{
 *   onClose?: () => void, onNew?: () => void, onBack?: () => void, onSet?: (value: { time: string, text: string, recipient: string }) => void,
 *   onType?: (value: { time: string, text: string, recipient: string }) => void, onForget?: (id: number) => void, onRestore?: (id: number) => void, onTab?: (tab: string) => void, onRetry?: () => void, frame?: FrameHandlers,
 * }} RemindersScreenHandlers
 */

/** The name the phone sheet keeps the panel's position under. */
const SHEET_VIEW = "reminders";

/** The form's fields: the key of the value, and the end of the field's id. */
const FIELDS = Object.freeze(/** @type {Array<["time" | "text" | "recipient", string]>} */ ([["time", "time"], ["text", "text"], ["recipient", "to"]]));

let made = 0;

/**
 * `frame`, when given, is the host's frame the panel opens in (its layout is the frame's; `backdrop` and `handlers.frame` are then not used); without it
 * the screen builds its own over `backdrop`.
 * @param {{ layout?: "desk" | "phone", backdrop?: import("./frame.js").Backdrop, handlers?: RemindersScreenHandlers, agentLook?: import("./frame.js").LookOf,
 *   frame?: import("./frame.js").Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  made += 1;
  const prefix = `wb-scr-17-${made}-rem`;   // the form's field ids, one set for each screen on the page
  const { onClose, onNew, onBack, onSet, onType, onForget, onRestore, onTab, onRetry } = handlers;
  const frameHandlers = handlers.frame || {};
  const phone = host ? "shell" in host : layout === "phone";
  let open = false;
  /** @type {RemindersScreenModel | null} */
  let current = null;
  /** @type {"list" | "form"} */
  let view = "list";
  /** @type {"waiting" | "notSent"} */
  let tab = "waiting";
  // what the person typed in the form shown: a redraw that brings no form of its own keeps it, so a new read never empties a field under the person's hands
  /** @type {{ time?: string, text?: string, recipient?: string }} */
  let typed = {};
  let told = "";   // the refusal the form last drew: the same one drawn again is no new alert
  let drawing = 0;   // the form's fields are heard only while they are the drawn ones: one that left the page may still say "change"

  /** @param {boolean} [tell] whether the caller hears it (not when the panel was already taken off by another screen) */
  function closed(tell = true) {
    if (!open) return;
    open = false;
    drawing += 1;
    view = "list";
    tab = "waiting";
    typed = {};
    told = "";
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
  if (host && "shell" in host) host.onSheetClose(() => { if (heldLast(host, panel.el)) closed(); });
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

  // the list's own controls: New reminder opens the form here, the tab chosen is kept for the next draw
  const listHandlers = {
    onNew() { view = "form"; draw(); if (onNew) onNew(); },
    onForget, onRestore, onRetry, agentLook,
    onTab(/** @type {string} */ key) { tab = key === "notSent" ? "notSent" : "waiting"; if (onTab) onTab(key); },
  };
  const formHandlers = {
    onBack() { view = "list"; draw(); if (onBack) onBack(); },
    onSet(/** @type {{ time: string, text: string, recipient: string }} */ value) { if (onSet) onSet(value); },
  };

  function draw() {
    const reminders = current && current.reminders;
    if (!reminders) return;
    // the form is offered only where the page's permissions allow writes, and only for a list that was read
    drawing += 1;
    const formShown = view === "form" && Boolean(reminders.canWrite) && reminders.state !== "error";
    if (formShown) {
      const form = (current && current.form) || { recipients: [] };
      const quiet = Boolean(form.error) && form.error === told;
      told = form.error || "";
      panel.set(reminderFormView({ ...form, ...typed, quiet, sheet: null }, formHandlers, prefix));
      const mine = drawing;
      for (const [key, end] of FIELDS) {
        const control = /** @type {HTMLInputElement | null} */ (panel.el.querySelector(`#${prefix}-${end}`));
        if (!control) continue;
        const keep = () => {
          if (mine !== drawing) return;
          typed[key] = control.value;
          if (onType) onType({ time: form.time || "", text: form.text || "", recipient: form.recipient || "", ...typed });
        };
        control.addEventListener("input", keep);
        control.addEventListener("change", keep);
      }
    } else {
      view = "list";
      panel.set(remindersView({ ...reminders, tab, sheet: null }, listHandlers));
    }
  }

  /** @param {RemindersScreenModel} model */
  function set(model) {
    const reminders = model.reminders;
    if (!reminders) { close(); current = null; return; }
    // a set with no form keeps the form drawn and what was typed in it; a form given (a refusal, a new list of recipients) is drawn as it is
    if (model.form !== undefined) typed = {};
    current = model.form === undefined && current ? { ...model, form: current.form } : model;
    if (model.view) view = model.view;
    if (reminders.tab) tab = reminders.tab;
    draw();
    // put in its place again too when another screen of the hosting frame took it meanwhile
    if (open && shows(frame, panel.el)) return;
    open = true;
    if (phone) {
      /** @type {ReturnType<typeof createPhoneFrame>} */ (frame).shell.sheet.open({ el: panel.el, name: "Reminders", kind: "list", view: SHEET_VIEW });
    } else {
      frame.setOverlay(panel.el, "drawer");
    }
    focus.opened(panel.el, panel.focus);
  }

  return { el: frame.el, set, frame, panel };
}
