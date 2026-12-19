// @ts-check
// SCREEN-14, the source panel: one source of the project's Archive, opened from its row in the Archive panel (SCREEN-13), over the building. On a computer
// it is the place panel (UB-18) in the right drawer, with "Back to Archive" over its title, the chrome of the building view around it, the toasts beside
// it; on the phone it is the same panel in the shell's bottom sheet at half, the world live above it. The panel's body is the source view of the place
// panels (UB-18d): its summary, its row of actions, Details, Versions, what leaves this machine, the command and Remove from Archive. The screen composes
// the blocks and sends nothing: every action goes to the caller's handlers.

import { createPlacePanel } from "../blocks/place-panel.js";
import { sourceView } from "../blocks/place-source.js";
import { createDesktopFrame, createPhoneFrame, panelFocus } from "./frame.js";

/**
 * @typedef {import("../blocks/place-source.js").SourceModel} SourceModel
 * @typedef {Parameters<typeof sourceView>[1]} SourceHandlers
 * @typedef {import("./frame.js").FrameHandlers} FrameHandlers
 */

/**
 * What the screen draws: the source, or null when the panel is closed (the building view stands alone). `position` is where the phone's sheet stands
 * (half by default, as a source opens; full when the person raised it); a computer ignores it.
 * @typedef {{ source: SourceModel | null, position?: "half" | "full" }} SourcePanelModel
 */

/**
 * The caller's handlers: the frame's blocks (`frame`), the panel's head (`onClose`, `onBack`: Close and "Back to Archive"; Escape goes back first) and the
 * source view's actions (`source`).
 * @typedef {{ frame?: FrameHandlers, source?: SourceHandlers, onClose?: () => void, onBack?: () => void }} SourcePanelHandlers
 */

const none = () => {};

/**
 * @param {{ layout: import("./frame.js").Layout, backdrop: import("./frame.js").Backdrop, handlers?: SourcePanelHandlers, agentLook?: import("./frame.js").LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  const onClose = handlers.onClose || none;
  const onBack = handlers.onBack || none;
  const actions = handlers.source || {};
  const panel = createPlacePanel({ onClose, onBack, onGrip: none });
  const prefix = `wb-scr-14-src-${layout}`;

  if (layout === "phone") {
    const frameHandlers = handlers.frame || {};
    const phoneHandlers = frameHandlers.phone || {};
    let opened = false;
    // whether the panel shown has "Back to <opener>": Escape then goes back only, and the sheet stays open (the sheet's own Escape would close it)
    let hasBack = false;
    const frame = createPhoneFrame({
      backdrop, agentLook,
      handlers: { ...frameHandlers, phone: { ...phoneHandlers, onSheetClose() { opened = false; if (phoneHandlers.onSheetClose) phoneHandlers.onSheetClose(); } } },
    });
    const focus = panelFocus(frame.el);   // a panel the person opens takes the focus
    // added after the panel's own listener, so it runs once the panel has gone back
    panel.el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
      if (event.key === "Escape" && hasBack) event.stopPropagation();
    });
    /** @param {SourcePanelModel} model */
    function set(model) {
      const sheet = frame.shell.sheet;
      if (!model.source) {
        if (opened) {
          opened = false;
          // a focus left in the panel would stand on a control of the hidden sheet: it goes to the sheet's handle, where the sheet's own Escape puts it
          const held = panel.el.contains(document.activeElement);
          sheet.close();
          if (held) sheet.grip.focus({ preventScroll: true });
        }
        return;
      }
      // the shell's sheet holds the panel and draws its one grip; the panel itself is drawn as the drawer's card, which the sheet lays flat
      const view = sourceView({ ...model.source, sheet: null }, actions, prefix);
      hasBack = Boolean(view.back);
      panel.set({ ...view, sheet: null });
      const fresh = !opened;
      if (!opened) {
        opened = true;
        sheet.open({ el: panel.el, name: `Source ${model.source.id}`, kind: "panel" });
      }
      sheet.setPosition(model.position || "half");
      if (fresh) focus.opened(panel.el, panel.focus);
    }
    return { el: frame.el, set, frame, panel };
  }

  const frame = createDesktopFrame({ backdrop, handlers: handlers.frame || {}, agentLook });
  // a panel the person opens takes the focus; closed, it gives it back to what opened it
  const focus = panelFocus(frame.el);
  /** @param {SourcePanelModel} model */
  function set(model) {
    if (!model.source) {
      if (frame.overlay.children[0] === panel.el) focus.leave(panel.el, () => frame.setOverlay(null)); else frame.setOverlay(null);
      return;
    }
    panel.set({ ...sourceView({ ...model.source, sheet: null }, actions, prefix), sheet: null });
    if (frame.overlay.children[0] !== panel.el) {
      frame.setOverlay(panel.el, "drawer");
      focus.opened(panel.el, panel.focus);
    }
  }
  return { el: frame.el, set, frame, panel };
}
