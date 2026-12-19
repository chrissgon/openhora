// @ts-check
// SCREEN-14, the source panel: one source of the project's Archive, opened from its row in the Archive panel (SCREEN-13), over the building. On a computer
// it is the place panel (UB-18) in the right drawer, with "Back to Archive" over its title, the chrome of the building view around it, the toasts beside
// it; on the phone it is the same panel in the shell's bottom sheet at half, the world live above it. The panel's body is the source view of the place
// panels (UB-18d): its summary, its row of actions, Details, Versions, what leaves this machine, the command and Remove from Archive. The screen composes
// the blocks and sends nothing: every action goes to the caller's handlers.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: the panel stands in that frame's drawer place
// or sheet, the frame's handlers stay the host's, and the screen takes away only the panel it put there.

import { createPlacePanel } from "../blocks/place-panel.js";
import { sourceView } from "../blocks/place-source.js";
import { createDesktopFrame, createPhoneFrame, panelFocus, backdropOf, shows, heldLast } from "./frame.js";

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
 * `frame`, when given, is the host's frame the panel opens in (its layout is the frame's; `backdrop` and `handlers.frame` are then not used); without it
 * the screen builds its own over `backdrop`. Hosted on the phone, the sheet brought down with the panel (its handle, a drag) tells `onClose` once,
 * since the frame's own sheet handler is the host's, unless the panel's Close or Escape told it already; closed by the caller (`set({ source: null })`),
 * it tells nothing.
 * @param {{ layout?: import("./frame.js").Layout, backdrop?: import("./frame.js").Backdrop, handlers?: SourcePanelHandlers, agentLook?: import("./frame.js").LookOf,
 *   frame?: import("./frame.js").Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  const onClose = handlers.onClose || none;
  const onBack = handlers.onBack || none;
  const actions = handlers.source || {};
  // whether the panel's Close (or its Escape) told the caller since the panel last opened: the hosting sheet going down after it then tells nothing more
  let told = false;
  const panel = createPlacePanel({ onClose: () => { told = true; onClose(); }, onBack, onGrip: none });
  const phoneLayout = host ? "shell" in host : layout === "phone";
  const prefix = `wb-scr-14-src-${phoneLayout ? "phone" : "desk"}`;

  if (phoneLayout) {
    const frameHandlers = handlers.frame || {};
    const phoneHandlers = frameHandlers.phone || {};
    let opened = false;
    // whether the panel shown has "Back to <opener>": Escape then goes back only, and the sheet stays open (the sheet's own Escape would close it)
    let hasBack = false;
    const frame = host && "shell" in host ? host : createPhoneFrame({
      backdrop: backdropOf(backdrop), agentLook,
      handlers: { ...frameHandlers, phone: { ...phoneHandlers, onSheetClose() { opened = false; if (phoneHandlers.onSheetClose) phoneHandlers.onSheetClose(); } } },
    });
    // hosted, the screen hears the sheet go down through the frame's hook, and only when the sheet held its panel: the caller hears it through onClose
    if (host) frame.onSheetClose(() => { if (opened && heldLast(frame, panel.el)) { opened = false; if (!told) onClose(); } });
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
          // another screen of the hosting frame holds the sheet now: the panel is already off the screen, and that screen's content stays
          if (!shows(frame, panel.el)) return;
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
      // put in the sheet again too when another screen of the hosting frame took it meanwhile
      const fresh = !opened || !shows(frame, panel.el);
      if (fresh) {
        opened = true;
        told = false;
        sheet.open({ el: panel.el, name: `Source ${model.source.id}`, kind: "panel" });
      }
      sheet.setPosition(model.position || "half");
      if (fresh) focus.opened(panel.el, panel.focus);
    }
    return { el: frame.el, set, frame, panel };
  }

  const frame = host && !("shell" in host) ? host : createDesktopFrame({ backdrop: backdropOf(backdrop), handlers: handlers.frame || {}, agentLook });
  // a panel the person opens takes the focus; closed, it gives it back to what opened it
  const focus = panelFocus(frame.el);
  /** @param {SourcePanelModel} model */
  function set(model) {
    if (!model.source) {
      // only the panel this screen put there is taken away, never another screen's content of the hosting frame
      if (shows(frame, panel.el)) focus.leave(panel.el, () => frame.setOverlay(null));
      return;
    }
    panel.set({ ...sourceView({ ...model.source, sheet: null }, actions, prefix), sheet: null });
    if (!shows(frame, panel.el)) {
      frame.setOverlay(panel.el, "drawer");
      focus.opened(panel.el, panel.focus);
    }
  }
  return { el: frame.el, set, frame, panel };
}
