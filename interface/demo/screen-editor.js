// @ts-check
// The screens page's demo of SCREEN-23 Editor: the frames of its boards, s23-c and s23-p, drawn with fictional data. On the computer the editor is open on
// Engineering of Northwind site with nothing changed: the Edit tab in the list's place, the tile grid over the room, the top bar and the feed's closed line
// dimmed, the inbox icon (4 decisions) and Bruno's toast live. The chrome is the building view's default (screens-data.js) with what the board changes: the
// feed's line has no "3 new" pill and the world controls have no edit control. On the phone the editor is not offered: the building view's phone chrome as it
// stands, with no toast (the board draws none). The editor's data is in screen-editor-data.js.

import { createScreen } from "../js/screens/editor.js";
import { CHROME, agentLook, dressDesk, dressPhone } from "./screens-data.js";
import { CLEAN, MARKS } from "./screen-editor-data.js";

/** @typedef {import("./screens-data.js").DesktopFrame} DesktopFrame */
/** @typedef {import("./screens-data.js").PhoneFrame} PhoneFrame */

/**
 * The computer frame's caption. The grid stands where the board puts Engineering; the backdrop has no art for Engineering yet (its own note says so), so
 * the grid falls on the Break room's floor, which the caption says.
 */
export const GRID_CAPTION = "1440 px, default; the grid stands where the board puts Engineering, whose art is not exported yet, so it falls on the Break room";

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  dressDesk(/** @type {DesktopFrame} */ (desk.frame), { panel: { ...CHROME.panel, newCount: 0 }, controls: { canEdit: false } });
  desk.set({ editor: CLEAN, marks: MARKS, inbox: CHROME.top.inbox, toasts: CHROME.toasts });

  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  dressPhone(/** @type {PhoneFrame} */ (phone.frame), { toasts: { ...CHROME.toasts, items: [] } });
  phone.set({ editor: CLEAN, marks: MARKS });

  return {
    "s23-c": { el: desk.el, caption: GRID_CAPTION },
    "s23-p": { el: phone.el, caption: "390 px, default" },
  };
}
