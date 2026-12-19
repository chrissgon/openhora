// @ts-check
// The screens page's demo of SCREEN-13, the Archive panel: the four sources of Northwind site, opened over the building as its two boards draw it (s13-c
// and s13-p). On the computer the panel stands in the right drawer and the toast stands left of it; on the phone it is in the bottom sheet at full and no
// toast is shown. New source is drawn (the page may write sources). Every name, file and date is fictional.

import { createScreen } from "../js/screens/archive_panel.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** @typedef {import("../js/blocks/place-archive.js").ArchiveModel} ArchiveModel */

/** The Archive of the boards: four sources, one of them stale and one missing, and nothing removed. */
/** @type {ArchiveModel} */
export const ARCHIVE = {
  state: "ready", canWrite: true,
  sources: [
    { id: "brand-guide", type: "file", status: "ok", date: "28 Nov", file: "guide.pdf", description: "The brand guide: logo, colours and voice." },
    { id: "pricing-notes", type: "mail", status: "ok", stale: true, date: "27 Nov", description: "Mail about prices." },
    { id: "launch-plan", type: "notion", status: "ok", date: "30 Nov", description: "The launch plan, week by week." },
    { id: "team-drive", type: "drive", status: "missing", date: "20 Nov", description: "The shared folder of the team." },
  ],
  removedList: [],
};

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame), { toasts: { ...CHROME.toasts, shifted: true } });
  desk.set({ archive: ARCHIVE });

  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame), { toasts: { ...CHROME.toasts, items: [] } });
  phone.set({ archive: ARCHIVE });

  return {
    "s13-c": { el: desk.el, caption: "1440 px, default" },
    "s13-p": { el: phone.el, caption: "390 px, default" },
  };
}
