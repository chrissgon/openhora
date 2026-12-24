// @ts-check
// The screens page's demo of SCREEN-24, the setup guide: the guide open over the building's default chrome, on a computer in the right drawer (s24-c) and on
// the phone in the bottom sheet at half (s24-p), with the required parts done, so it opens on Connections. The chrome changes only where the boards change
// it: the decision toast stands beside the drawer on a computer, and the phone draws no toast. The tabs, Close and the help tool work in the page; a part's
// link and its tour button go to the section of the screen the board links to, and Copy copies when the browser lets the page. Nothing is fetched.

import { pictureOf } from "../js/app/models/guide-pictures.js";
import { createScreen } from "../js/screens/setup_guide.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";
import { PARTS, LANE, LINKS, TOUR } from "./screen-setup_guide-data.js";

/** @typedef {import("./screens-data.js").DesktopFrame} DesktopFrame */
/** @typedef {import("./screens-data.js").PhoneFrame} PhoneFrame */
/** @typedef {Parameters<import("./screens.js").FramesOf>[0]["backdrop"]} Backdrop */

/** Go to a section of the screens page, when there is a page to go in. @param {string | undefined} hash */
function go(hash) {
  if (hash && typeof location !== "undefined") location.hash = hash;
}

/** Copy a command when the browser lets the page do it. @param {string} text */
function copy(text) {
  const clip = typeof navigator !== "undefined" ? navigator.clipboard : undefined;
  if (clip) clip.writeText(text).catch(() => {});
}

const HANDLERS = {
  guide: { onCopy: copy, onLink: (/** @type {string} */ id) => go(LINKS[id]), onTour: () => go(TOUR), agentHref: () => "#screen-04", pictureOf: (/** @type {string} */ id) => pictureOf(id, "../guide/") },
};

const GUIDE = { state: /** @type {const} */ ("ready"), parts: PARTS, lane: LANE };

/** @param {Backdrop} backdrop */
function desk(backdrop) {
  const screen = createScreen({ layout: "desk", backdrop, agentLook, handlers: HANDLERS });
  dressDesk(/** @type {DesktopFrame} */ (screen.frame), { toasts: { ...CHROME.toasts, shifted: true } });
  screen.set({ guide: GUIDE });
  return screen.el;
}

/** @param {Backdrop} backdrop */
function phone(backdrop) {
  const screen = createScreen({ layout: "phone", backdrop, agentLook, handlers: HANDLERS });
  dressPhone(/** @type {PhoneFrame} */ (screen.frame));
  screen.set({ guide: GUIDE });
  return screen.el;
}

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  return {
    "s24-c": { el: desk(backdrop), caption: "1440 px, default" },
    "s24-p": { el: phone(backdrop), caption: "390 px, default" },
  };
}
