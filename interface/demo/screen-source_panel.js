// @ts-check
// The screens page's demo of SCREEN-14 Source panel: the source brand-guide of Northwind site, opened from its row in the Archive panel, as the boards s14-c
// (1440 px, the panel in the right drawer over the building view, the toast beside it) and s14-p (390 px, the panel in the bottom sheet at half, the world
// live above it) draw it. The chrome is the shared default; only the toasts change (beside the drawer on a computer, none on the phone). Every name is made up.

import { createScreen } from "../js/screens/source_panel.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** @typedef {import("../js/blocks/place-source.js").SourceModel} SourceModel */

/** The source the boards draw: a file with four versions, three shown, its command and Remove from Archive. */
/** @type {SourceModel} */
export const BRAND_GUIDE = {
  state: "ready", id: "brand-guide", status: "ok", type: "file", versionsCount: 4, updated: "28 Nov", description: "The brand guide: logo, colours and voice.",
  canWrite: true, canOpen: true, origin: "docs/brand/guide.pdf", back: "Archive",
  newest: { name: "guide.pdf", fileType: "pdf", size: "2.1 MiB", date: "28 Nov 2026 10:00", warnings: "none" },
  versions: [
    { label: "v4 · guide.pdf · 28 Nov 10:00", name: "v4 guide.pdf" }, { label: "v3 · guide.pdf · 21 Nov 09:30", name: "v3 guide.pdf" },
    { label: "v2 · guide.pdf · 14 Nov 16:45", name: "v2 guide.pdf" }, { label: "v1 · guide.pdf · 7 Nov 11:20", name: "v1 guide.pdf" },
  ],
  leave: ["Passages of this source, in quick conversation turns and in run prompts, to the model provider"],
  never: ["The files themselves", "The origin path", "Earlier versions"],
  command: { label: "Check for updates", text: "openhora source refresh brand-guide --project northwind-site" },
};

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame), { toasts: { ...CHROME.toasts, shifted: true } });
  desk.set({ source: BRAND_GUIDE });

  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame), { toasts: { ...CHROME.toasts, items: [] } });
  phone.set({ source: BRAND_GUIDE, position: "half" });

  return {
    "s14-c": { el: desk.el, caption: "1440 px, ok" },
    "s14-p": { el: phone.el, caption: "390 px, ok" },
  };
}
