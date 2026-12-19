// @ts-check
// SCREEN-13, the Archive panel: every source of the project (the Archive's label tab in the world, or the Archive row of the Places tab) opened over the
// building. On a computer the place panel (UB-18) stands in the frame's right drawer, under the top bar and the follow bar, left of the agent rail, over the
// world; the list, the rail, the toasts (shifted left of the drawer by the caller's toasts model), the world controls and the closed feed stay. On the phone
// the same panel opens in the phone shell's bottom sheet (UB-19) at full, as a long list does (phone REQ-57), the world inert above it. The panel's body is
// the Archive view of UB-18: the head's New source (drawn only when the page's permissions allow writes) and Close, Sources with its count, Search sources
// (it filters in the page, with no request) and every source with its status and last activity; a row opens that source's panel (SCREEN-14). Close, or
// Escape, closes the panel and goes back to the building.
// The screen draws and calls its handlers: it reaches no service and holds no data but what `set` gives it and the search the person typed.

// Open question for the Archive view's owner (UB-18b), with its recommendation: a notion source draws the people glyph (place-archive.js maps notion to
// "users") where the boards s13-c and s13-p draw a notebook. Recommendation: map notion to a notebook glyph, added to the icon set if it lacks one.

import { createPlacePanel } from "../blocks/place-panel.js";
import { archiveView } from "../blocks/place-archive.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";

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
 * @param {{ layout: "desk" | "phone", backdrop: import("./frame.js").Backdrop, handlers?: ArchiveScreenHandlers, agentLook?: import("./frame.js").LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  const { onClose, onNewSource, onOpenSource, onRestore, onUndo, onRetry } = handlers;
  const onCopy = handlers.onCopy || clipboardCopy;
  const frameHandlers = handlers.frame || {};
  const phone = layout === "phone";
  let open = false;
  // the search the person typed: a redraw that brings no query of its own keeps it, so a new read never empties the field under the person's hands
  let typed = "";

  function closed() {
    if (!open) return;
    open = false;
    typed = "";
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
    if (!open) return;
    if (phone) {
      const sheet = /** @type {ReturnType<typeof createPhoneFrame>} */ (frame).shell.sheet;
      // a focus left in the panel would stand on a control of the hidden sheet: it goes to the sheet's handle, where the sheet's own Escape puts it
      const held = panel.el.contains(document.activeElement);
      sheet.close();   // the sheet's onClose reaches closed()
      if (held) sheet.grip.focus({ preventScroll: true });
      if (open) closed();
    } else {
      frame.setOverlay(null);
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
    if (open) return;
    open = true;
    if (phone) {
      /** @type {ReturnType<typeof createPhoneFrame>} */ (frame).shell.sheet.open({ el: panel.el, name: "Archive", kind: "list", view: "archive/sources" });
    } else {
      frame.setOverlay(panel.el, "drawer");
    }
  }

  return { el: frame.el, set, frame, panel };
}
