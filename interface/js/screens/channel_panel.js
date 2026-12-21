// @ts-check
// SCREEN-12, the channel panel: one messaging channel (a Telegram or WhatsApp row of the Places tab, or its object in the world) opened over the building.
// On a computer the place panel (UB-18) stands in the frame's right drawer, under the top bar and the follow bar, left of the agent rail, over the world;
// the list, the rail, the toasts (shifted left of the drawer by the caller's toasts model), the world controls and the closed feed stay. On the phone the
// same panel opens in the phone shell's bottom sheet (UB-19) at half, the world live above it. The panel's body is the channel view of UB-18: Details,
// Commands, What leaves this machine, Senders with the link to the holders table, Widening with the link to the control room's Connections tab (where a
// widening is accepted in the terminal, FLOW-23) and the Interpreter line. Close, or Escape, closes the panel and goes back to the building.
// The screen draws and calls its handlers: it reaches no service and holds no data but what `set` gives it.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: the panel stands in that frame's drawer place
// or sheet, the frame's handlers stay the host's, and the screen takes away only the panel it put there.

import { createPlacePanel } from "../blocks/place-panel.js";
import { channelView } from "../blocks/place-channel.js";
import { createDesktopFrame, createPhoneFrame, panelFocus, backdropOf, shows, heldLast } from "./frame.js";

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
 * `frame`, when given, is the host's frame the panel opens in (its layout is the frame's; `backdrop` and `handlers.frame` are then not used); without it
 * the screen builds its own over `backdrop`.
 * @param {{ layout?: "desk" | "phone", backdrop?: import("./frame.js").Backdrop, handlers?: ChannelScreenHandlers, agentLook?: import("./frame.js").LookOf,
 *   frame?: import("./frame.js").Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  const { onClose, onRetry, onOpenHolders, onOpenConnections } = handlers;
  const onCopy = handlers.onCopy || clipboardCopy;
  const frameHandlers = handlers.frame || {};
  const phone = host ? "shell" in host : layout === "phone";
  let open = false;
  /** the view the phone's sheet holds the panel under while it is open */
  let shownView = "";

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

  /** @param {ChannelScreenModel} model */
  function set(model) {
    const channel = model.channel;
    if (!channel) { close(); return; }
    panel.set(channelView({ ...channel, back: null, sheet: null }, { onCopy, onRetry, onOpenHolders, onOpenConnections }));
    const view = sheetView(channel);
    // another platform shown in the open sheet takes the sheet again: its name, and the position kept under its own view
    // put in its place again too when another screen of the hosting frame took it meanwhile
    const here = open && shows(frame, panel.el);
    if (here && (!phone || view === shownView)) return;
    const fresh = !here;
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
