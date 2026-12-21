// @ts-check
// SCREEN-13, the Archive panel: every source of the project (the Archive's label tab in the world, or the Archive row of the Places tab) opened over the
// building. On a computer the place panel (UB-18) stands in the frame's right drawer, under the top bar and the follow bar, left of the agent rail, over the
// world; the list, the rail, the toasts (shifted left of the drawer by the caller's toasts model), the world controls and the closed feed stay. On the phone
// the same panel opens in the phone shell's bottom sheet (UB-19) at full, as a long list does (phone REQ-57), the world inert above it. The panel's body is
// the Archive view of UB-18: the head's New source (drawn only when the page's permissions allow writes) and Close, Sources with its count, Search sources
// (it filters in the page, with no request) and every source with its status and last activity; a row opens that source's panel (SCREEN-14). Close, or
// Escape, closes the panel and goes back to the building.
// The screen draws and calls its handlers: it reaches no service and holds no data but what `set` gives it and the search the person typed.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: the panel stands in that frame's drawer place
// or sheet, the frame's handlers stay the host's, and the screen takes away only the panel it put there.

import { createPlacePanel } from "../blocks/place-panel.js";
import { archiveView } from "../blocks/place-archive.js";
import { createDesktopFrame, createPhoneFrame, panelFocus, backdropOf, shows, heldLast } from "./frame.js";

/** @typedef {import("../blocks/place-archive.js").ArchiveModel} ArchiveModel */
/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */

/**
 * The screen's model: the Archive shown in the panel, or null when the panel is closed (the building as it is).
 * @typedef {{ archive: ArchiveModel | null }} ArchiveScreenModel
 */

/**
 * The screen's handlers. `onClose` is called once the panel has closed (Close, Escape, or the phone's sheet brought down); `onNewSource` opens the New
 * source view; `onOpenSource` opens a source's panel (SCREEN-14, with "Back to Archive"); `onRestore` and `onUndo` bring a removed source back; `onSearch`
 * hears the search the person typed or cleared; `onCopy` copies the terminal command of the empty Archive and answers false when it could not (without it
 * the screen writes to the clipboard itself); `onRetry` reads the Archive again after a failed read. `frame` is passed to the frame's blocks.
 * @typedef {{
 *   onClose?: () => void, onNewSource?: () => void, onOpenSource?: (id: string) => void, onRestore?: (id: string) => void, onUndo?: () => void,
 *   onSearch?: (query: string) => void, onCopy?: (text: string) => unknown, onRetry?: () => void, frame?: FrameHandlers,
 * }} ArchiveScreenHandlers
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
 * `frame`, when given, is the host's frame the panel opens in (its layout is the frame's; `backdrop` and `handlers.frame` are then not used); without it
 * the screen builds its own over `backdrop`.
 * @param {{ layout?: "desk" | "phone", backdrop?: import("./frame.js").Backdrop, handlers?: ArchiveScreenHandlers, agentLook?: import("./frame.js").LookOf,
 *   frame?: import("./frame.js").Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  const { onClose, onNewSource, onOpenSource, onRestore, onUndo, onRetry } = handlers;
  const onCopy = handlers.onCopy || clipboardCopy;
  const frameHandlers = handlers.frame || {};
  const phone = host ? "shell" in host : layout === "phone";
  let open = false;
  // the search the person typed: a redraw that brings no query of its own keeps it, so a new read never empties the field under the person's hands
  let typed = "";

  /** @param {boolean} [tell] whether the caller hears it (not when the panel was already taken off by another screen) */
  function closed(tell = true) {
    if (!open) return;
    open = false;
    typed = "";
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

  /** @param {string} query */
  function search(query) {
    typed = query;
    if (handlers.onSearch) handlers.onSearch(query);
  }

  /** @param {ArchiveScreenModel} model */
  function set(model) {
    const archive = model.archive;
    if (!archive) { close(); return; }
    const query = archive.query !== undefined ? archive.query : typed;
    typed = query;
    // the phone's sheet draws its own handle, so the panel is drawn as the drawer's view in both layouts
    panel.set(archiveView({ ...archive, query, sheet: null }, { onNewSource, onOpenSource, onRestore, onUndo, onCopy, onRetry, onSearch: search }));
    // put in its place again too when another screen of the hosting frame took it meanwhile
    if (open && shows(frame, panel.el)) return;
    open = true;
    if (phone) {
      /** @type {ReturnType<typeof createPhoneFrame>} */ (frame).shell.sheet.open({ el: panel.el, name: "Archive", kind: "list", view: "archive/sources" });
    } else {
      frame.setOverlay(panel.el, "drawer");
    }
    focus.opened(panel.el, panel.focus);
  }

  return { el: frame.el, set, frame, panel };
}
