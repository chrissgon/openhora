// @ts-check
// The parts the Control room's three tabs share (SCREEN-18 Skills, SCREEN-19 Costs, SCREEN-20 Connections), so that the room is one place whichever tab
// is open: the tab bar under the place panel's head (one keyboard model: the arrow keys, Home and End move to a tab and open it, as a click does), the tab
// panel that holds the open tab's body, and where the room stands. On a computer the room is the frame's wide drawer (700 px) and the frame carries a mark
// while it is open, so that the decision toasts stand left of the drawer (SCREEN-18's section of screens.css). On the phone the room is in the bottom sheet,
// its position kept under one name for the three tabs. However the room closes (Close, Escape, the phone's sheet dragged or stepped down), the screen's
// `onClose` hears it once.

import { h } from "../dom.js";
import { createDesktopFrame, createPhoneFrame, backdropOf, shows, heldLast } from "./frame.js";

/** @typedef {"skills" | "costs" | "connections"} RoomTab */

/** The three tabs of the Control room, in the boards' order: [key, word]. */
export const ROOM_TABS = Object.freeze(/** @type {const} */ ([["skills", "Skills"], ["costs", "Costs"], ["connections", "Connections"]]));

/** The name the phone sheet keeps the room's position under, the same for the three tabs. */
export const ROOM_VIEW = "control-room";

/** The mark the computer frame carries while the room stands in its wide drawer: the toasts then stand left of the drawer. */
export const ROOM_OPEN = "wb-scr-18-room";

let made = 0;

/**
 * The tab bar of the Control room, `current` open. The open tab is the one Tab stop and names the tab panel it controls; the arrow keys, Home and End move
 * to a tab and open it (`onTab` hears every tab but the open one, whose screen is already drawn). `panel(...parts)` makes the tab panel that holds the
 * open tab's body, labelled by its tab.
 * @param {RoomTab} current
 * @param {(tab: RoomTab) => void} onTab
 */
export function roomTabs(current, onTab) {
  made += 1;
  const prefix = `wb-scr-18-room-${made}`;
  const panelId = `${prefix}-panel`;
  const keys = ROOM_TABS.map(([key]) => /** @type {RoomTab} */ (key));
  const choose = (/** @type {RoomTab} */ key) => { if (key !== current) onTab(key); };
  const tabs = ROOM_TABS.map(([key, word]) => {
    const on = key === current;
    const tab = h("button", { class: "pui-btn pui-link pui-surface wb-scr-18-tab", type: "button", role: "tab", id: `${prefix}-tab-${key}`,
      "aria-selected": on ? "true" : "false", "aria-controls": on ? panelId : null, tabindex: on ? "0" : "-1", "data-tab": key, "data-key": `tab ${key}`, text: word });
    tab.addEventListener("click", () => choose(key));
    return tab;
  });
  const el = h("div", { class: "wb-scr-18-tabs", role: "tablist", "aria-label": "Control room" }, ...tabs);
  el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    const focused = tabs.findIndex((t) => t === document.activeElement);
    const at = focused >= 0 ? focused : keys.indexOf(current);
    const to = event.key === "ArrowRight" ? (at + 1) % keys.length : event.key === "ArrowLeft" ? (at + keys.length - 1) % keys.length
      : event.key === "Home" ? 0 : event.key === "End" ? keys.length - 1 : -1;
    if (to < 0) return;
    event.preventDefault();
    tabs[to].focus();
    choose(keys[to]);
  });

  /** The tab panel: the open tab's body, labelled by its tab. @param {...(HTMLElement | null)} parts */
  const panel = (...parts) => h("div", { class: "wb-scr-18-panel", role: "tabpanel", id: panelId, "aria-labelledby": `${prefix}-tab-${current}` },
    ...parts.filter((p) => p !== null));
  return { el, panel };
}

/**
 * The frame of a Control room screen and the room's place in it. `show(el)` puts the room's panel in the wide drawer (computer) or in the sheet (phone)
 * when it is not there; `close()` takes it away and tells `onClose` once. The phone's sheet brought down by a drag, its handle or Escape tells `onClose`
 * once too, then the caller's own `frame.phone.onSheetClose`.
 * Given a frame (`frame`, the live page's one frame per base screen), it builds none: the room stands in that frame's wide drawer or sheet, the frame's
 * handlers stay the host's (the sheet going down with the room tells `onClose` through the frame's hook), and the room takes away only the panel it put
 * there. When another screen of the hosting frame took the place, `close()` only marks the room closed and tells nothing, and the computer frame's mark is
 * taken off then.
 * @param {{ layout?: "desk" | "phone", backdrop?: import("./frame.js").Backdrop, frameHandlers?: import("./frame.js").FrameHandlers,
 *   agentLook?: import("./frame.js").LookOf, onClose?: () => void, frame?: import("./frame.js").Frame }} options
 */
export function roomFrame({ layout = "desk", backdrop, frameHandlers = {}, agentLook, onClose, frame: host }) {
  let open = false;
  /** @type {HTMLElement | null} the room's panel, once shown */
  let held = null;
  function closed() {
    if (!open) return;
    open = false;
    if (onClose) onClose();
  }
  const own = frameHandlers.phone;
  const phoneHandlers = { ...own, onSheetClose() {
    closed();
    if (own && own.onSheetClose) own.onSheetClose();
  } };
  /** @type {import("./frame.js").Frame} */
  const frame = host || (layout === "phone" ? createPhoneFrame({ backdrop: backdropOf(backdrop), handlers: { ...frameHandlers, phone: phoneHandlers }, agentLook })
    : createDesktopFrame({ backdrop: backdropOf(backdrop), handlers: frameHandlers, agentLook }));
  const phone = "shell" in frame ? frame : null;
  const desk = "shell" in frame ? null : frame;
  // hosted, the room hears the sheet go down through the frame's hook, and only when the sheet held its panel
  if (host && phone) phone.onSheetClose(() => { if (held && heldLast(phone, held)) closed(); });

  /** @param {HTMLElement} el the room's panel */
  function show(el) {
    held = el;
    // put in its place again too when another screen of the hosting frame took it meanwhile
    if (open && shows(frame, el)) return;
    open = true;
    if (phone) phone.shell.sheet.open({ el, name: "Control room", kind: "list", view: ROOM_VIEW });   // a long list opens the sheet at full
    else if (desk) { desk.setOverlay(el, "wide"); desk.el.classList.add(ROOM_OPEN); }
  }

  function close() {
    if (!open) return;
    // another screen of the hosting frame holds the place now: the room is already off the screen, so it is only marked closed and nobody is told
    if (!held || !shows(frame, held)) {
      open = false;
      if (desk) desk.el.classList.remove(ROOM_OPEN);
      return;
    }
    if (phone) {
      phone.shell.sheet.close();   // the sheet's onClose reaches closed()
      closed();
    } else if (desk) {
      desk.setOverlay(null);
      desk.el.classList.remove(ROOM_OPEN);
      closed();
    }
  }

  return { frame, desk, phone, show, close, isOpen: () => open };
}
