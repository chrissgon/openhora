// @ts-check
// SCREEN-12, the channel panel: one messaging channel (a Telegram or WhatsApp row of the Places tab, or its object in the world) opened over the building.
// On a computer the place panel (UB-18) stands in the frame's right drawer, under the top bar and the follow bar, left of the agent rail, over the world;
// the list, the rail, the toasts (shifted left of the drawer by the caller's toasts model), the world controls and the closed feed stay. On the phone the
// same panel opens in the phone shell's bottom sheet (UB-19) at half, the world live above it. The panel's body is the channel view of UB-18: Details,
// Commands, What leaves this machine, Senders with the link to the holders table, Widening with the link to the control room's Connections tab (where a
// widening is accepted in the terminal, FLOW-23) and the Interpreter line. Close, or Escape, closes the panel and goes back to the building.
// The screen draws and calls its handlers: it reaches no service and holds no data but what `set` gives it.

import { createPlacePanel } from "../blocks/place-panel.js";
import { channelView } from "../blocks/place-channel.js";
import { createDesktopFrame, createPhoneFrame, panelFocus } from "./frame.js";

/** @typedef {import("../blocks/place-channel.js").ChannelModel} ChannelModel */
/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */

/**
 * The screen's model: the channel shown in the panel, or null when the panel is closed (the building as it is).
 * @typedef {{ channel: ChannelModel | null }} ChannelScreenModel
 */

/**
 * The screen's handlers. `onClose` is called once the panel has closed (Close, Escape, or the phone's sheet brought down); `onCopy` copies a command and
 * answers false when it could not (without it the screen writes to the clipboard itself); `onOpenHolders` opens the holders table and `onOpenConnections`
 * the control room's Connections tab (SCREEN-20); `onRetry` reads the channel again after a failed read. `frame` is passed to the frame's blocks.
 * @typedef {{
 *   onClose?: () => void, onCopy?: (text: string) => unknown, onRetry?: () => void, onOpenHolders?: () => void, onOpenConnections?: () => void,
 *   frame?: FrameHandlers,
 * }} ChannelScreenHandlers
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
 * The name the phone sheet keeps the panel's position under: one per platform.
 * @param {ChannelModel} channel
 */
function sheetView(channel) {
  return `channel/${channel.platform.toLowerCase()}`;
}

/**
 * @param {{ layout: "desk" | "phone", backdrop: import("./frame.js").Backdrop, handlers?: ChannelScreenHandlers, agentLook?: import("./frame.js").LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  const { onClose, onRetry, onOpenHolders, onOpenConnections } = handlers;
  const onCopy = handlers.onCopy || clipboardCopy;
  const frameHandlers = handlers.frame || {};
  const phone = layout === "phone";
  let open = false;
  /** the view the phone's sheet holds the panel under while it is open */
  let shownView = "";

  function closed() {
    if (!open) return;
    open = false;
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
  // a panel the person opens takes the focus; closed on a computer, it gives it back to what opened it
  const focus = panelFocus(frame.el);

  function close() {
    if (!open) return;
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

  /** @param {ChannelScreenModel} model */
  function set(model) {
    const channel = model.channel;
    if (!channel) { close(); return; }
    panel.set(channelView({ ...channel, back: null, sheet: null }, { onCopy, onRetry, onOpenHolders, onOpenConnections }));
    const view = sheetView(channel);
    // another platform shown in the open sheet takes the sheet again: its name, and the position kept under its own view
    if (open && (!phone || view === shownView)) return;
    const fresh = !open;
    open = true;
    if (phone) {
      shownView = view;
      /** @type {ReturnType<typeof createPhoneFrame>} */ (frame).shell.sheet.open({ el: panel.el, name: `${channel.platform} channel`, kind: "panel", view });
    } else {
      frame.setOverlay(panel.el, "drawer");
    }
    if (fresh) focus.opened(panel.el, panel.focus);
  }

  return { el: frame.el, set, frame, panel };
}
