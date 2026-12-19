// @ts-check
// The screens page's demo of SCREEN-21, the settings popover, as its two boards draw it (s21-c and s21-p), the default state: the popover open over the
// building of Northwind site with Dark, important and automatic chosen, Sound off, Seasons and holidays on, and the Pair a phone link (FLOW-29 starts
// there). On the computer the popover is the top bar's, under Settings at the right; the toast and the closed feed stay. On the phone it stands under the
// icon bar across the column, and the board draws no toast. The page shows still pictures, so a press elsewhere does not close them. Every name is fictional.

import { createScreen } from "../js/screens/settings_popover.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** The values the boards show: the shared chrome's own. */
/** @type {import("../js/blocks/settings.js").SettingsValues} */
export const SETTINGS = { ...CHROME.top.settings };

/** Where Pair a phone leads on the screens page: SCREEN-22's section. */
export const PAIR_HREF = "#screen-22";

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const handlers = { pairHref: PAIR_HREF, outsideClose: false };

  const desk = createScreen({ layout: "desk", backdrop, handlers, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame));
  desk.set({ open: true, settings: SETTINGS, top: CHROME.top });

  const phone = createScreen({ layout: "phone", backdrop, handlers, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame), { toasts: { ...CHROME.toasts, items: [] } });
  phone.set({ open: true, settings: SETTINGS, phone: CHROME.phone });

  return {
    "s21-c": { el: desk.el, caption: "1440 px, default" },
    "s21-p": { el: phone.el, caption: "390 px, default" },
  };
}
