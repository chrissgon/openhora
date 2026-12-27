// @ts-check
// SCREEN-24, the setup guide (boards s24-c and s24-p): the building's chrome with the setup guide (UB-13) open over it. On a computer the guide stands in
// the frame's drawer place, 380 px at the right under the follow bar, left of the agent rail, above the closed feed; on the phone it fills the bottom sheet
// at half, the sheet's own handle on top. The guide opens on the first tab with a part not done (Connections when the required parts are done), or on the
// tab of the part a tour started from. The screen keeps one view state, whether the guide is open: Close, Escape and the sheet going down close it, and
// the help tool of the top bar (the icon bar on the phone) opens it again with the guide it last drew. Every other control (Copy, the link to the panel that
// does the step, "Tour this part", Try again) goes to the caller's handlers: the screen copies nothing, opens no panel, starts no tour and reads nothing.
// Closing gives the focus back to what opened the guide, or to the help tool. On the phone the world is lifted 118 px while the sheet stands at half, as
// the s24-p board moves it (the frame's `lift`), so that Bruno and the Marketing tab stay above the agents' row and the sheet.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: the guide stands in that frame's drawer place
// or sheet, the frame's handlers stay the host's (its help tool and its lift included), and the screen takes away only the guide it put there.

import { h } from "../dom.js";
import { createDesktopFrame, createPhoneFrame, backdropOf, shows, heldLast } from "./frame.js";
import { createGuide } from "../blocks/guide.js";

/** @typedef {import("./frame.js").Backdrop} Backdrop */
/** @typedef {import("./frame.js").LookOf} LookOf */
/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */
/** @typedef {import("./frame.js").Frame} Frame */
/** @typedef {import("../blocks/guide-model.js").Part} Part */
/** @typedef {import("../blocks/guide-model.js").Lane} Lane */
/** @typedef {import("../blocks/guide.js").PartHandlers} PartHandlers */

/**
 * What the guide draws: the setup read's state, its parts and the quick conversation block; `at` is the part a tour started from (the guide opens on its
 * tab), `tab` names the open tab directly.
 * @typedef {{ state: "ready" | "loading" | "error" | "start", parts?: Part[], lane?: Lane | null, at?: string | null, tab?: string, said?: import("../app/models/panel-state.js").PanelState, reception?: boolean | null,
 *   waiting?: number, say?: boolean }} GuideData
 */

/**
 * The screen's model. `guide` null: the guide is closed (the building view, SCREEN-3). `focus`: put the focus on the tour button of the part `guide.at`
 * names, as the end of a tour asks (FLOW-31).
 * @typedef {{ guide: GuideData | null, focus?: boolean }} SetupScreenModel
 */

/**
 * The guide's handlers, merged over handlers that do nothing: `onClose` is called after the screen closed the guide, `onRetry` when the read failed and the
 * person asks again; `onCopy`, `onLink` and `onTour` as the block gives them.
 * @typedef {Partial<PartHandlers & { onClose: () => void, onRetry: () => void }>} GuideHandlers
 */

/** @typedef {FrameHandlers & { guide?: GuideHandlers }} SetupGuideHandlers */

const none = () => {};

/** How far the phone board s24-p moves the world up while the guide's sheet stands at half: its art stands at top -854 px, s23-p's (no sheet) at -736 px. */
export const PHONE_LIFT = 118;

/**
 * `frame`, when given, is the host's frame the guide opens in (its layout is the frame's; `backdrop` and the frame's handlers are then not used, and the host
 * wires its own help tool); without it the screen builds its own over `backdrop`.
 * @param {{ layout?: "desk" | "phone", backdrop?: Backdrop, handlers?: SetupGuideHandlers, agentLook?: LookOf, frame?: Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  const desk = host ? !("shell" in host) : layout === "desk";
  const own = handlers.guide || {};
  /** @type {SetupScreenModel} */
  let model = { guide: null };
  /** The guide last drawn, which the help tool opens again. @type {GuideData | null} */
  let last = null;
  let open = false;
  /** The element that had the focus when the guide opened (the help tool, most often), which gets it back when the guide closes. @type {HTMLElement | null} */
  let opener = null;

  /** The help tool that opens the guide again: the top bar's on a computer, the icon bar's on the phone. @returns {HTMLElement | null} */
  function helpTool() {
    if ("shell" in frame) return frame.shell.bar.buttons.help;
    if (!frame.top) return null;
    return Array.from(frame.top.el.querySelectorAll("button")).find((b) => b.getAttribute("aria-label") === "Help") || null;
  }

  function close() {
    if (!model.guide) return;
    // closing takes the guide out of the page (the drawer place) or hides it (the collapsed sheet): a focus that was in it goes back to the element that
    // opened it, or to the help tool, never to the page's body or a hidden control; a focus outside it (the sheet's handle, which drags the sheet down)
    // stays where it is
    const active = /** @type {HTMLElement | null} */ (document.activeElement);
    const lost = !active || active === document.body || guide.el.contains(active);
    set({ guide: null });
    if (lost) {
      const back = opener && opener.isConnected && !guide.el.contains(opener) ? opener : helpTool();
      if (back) back.focus();
    }
    opener = null;
    if (own.onClose) own.onClose();
  }

  function help() {
    if (model.guide) close(); else if (last) set({ guide: last });
  }

  const top = { ...handlers.top, onHelp: () => { help(); if (handlers.top && handlers.top.onHelp) handlers.top.onHelp(); } };
  const phone = {
    ...handlers.phone,
    onHelp: () => { help(); if (handlers.phone && handlers.phone.onHelp) handlers.phone.onHelp(); },
  };
  // the phone board draws no toast over the world while the sheet holds the guide
  /** @type {Frame} */
  const frame = host || (desk ? createDesktopFrame({ backdrop: backdropOf(backdrop), handlers: { ...handlers, top }, agentLook })
    : createPhoneFrame({ backdrop: backdropOf(backdrop), parts: { toasts: false }, handlers: { ...handlers, phone }, agentLook, lift: PHONE_LIFT }));

  // the phone's sheet brings its own handle, so the guide is drawn as the drawer there too, never with the block's sheet handle beside the shell's
  const guide = createGuide({
    onCopy: none, onLink: none, onTour: none, onRetry: none, agentHref: () => "#", agentLook,
    ...own,
    onClose: close,
  });

  // the sheet went down (its handle, a drag, Escape): the guide closes and the caller hears it, when the sheet held the guide
  if ("shell" in frame) frame.onSheetClose(() => { if (heldLast(frame, guide.el)) close(); });

  const el = host ? host.el : h("div", { class: `wb-scr-24 is-${desk ? "desk" : "phone"}` }, frame.el);

  /** @param {SetupScreenModel} next */
  function set(next) {
    model = next;
    const g = model.guide;
    if (g) { last = g; guide.set(g); }
    // put in its place when it opens, and again if a hosting frame's place was given to another screen meanwhile; taken away only while it is there
    if (Boolean(g) !== open || (g && !shows(frame, guide.el))) {
      if (g && !open) {
        const active = /** @type {HTMLElement | null} */ (document.activeElement);
        opener = active && active !== document.body && !guide.el.contains(active) ? active : null;
      }
      open = Boolean(g);
      if ("setPanel" in frame) { if (g) frame.setOverlay(guide.el, "drawer"); else if (shows(frame, guide.el)) frame.setOverlay(null); }
      else if (g) frame.shell.sheet.open({ el: guide.el, name: "Setup guide", kind: "panel" });
      else if (shows(frame, guide.el)) frame.shell.sheet.close();
    }
    if (g && model.focus && g.at) guide.focusTour(g.at);
  }

  return { el, set, frame, guide };
}
