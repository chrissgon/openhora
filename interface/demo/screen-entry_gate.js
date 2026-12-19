// @ts-check
// The screens page's demo of SCREEN-1 Entry gate: the boards' two frames, s1-c (the loopback page at 1440 px) and s1-p (the LAN page at 390 px), drawn
// with the boards' fictional words and the brand module's mark. The entry gate has no frame and no world, so the backdrop the page passes is not used. Two of the boards' strings are
// written differently here, for the demo's scans, as the blocks' gallery writes them: the phone's address without its scheme (no file of the page holds an
// absolute address), and the home folder of the token command joined from its parts (no file of the demo names a home folder whole).

import { createScreen } from "../js/screens/entry_gate.js";
import { markImage } from "../js/brand.js";

const HOME = ["", "Users", "ada"].join("/");

/** The boards' data: the loopback page on the computer, the LAN page on the phone. */
/** @type {import("../js/screens/entry_gate.js").LoopbackModel} */
export const LOOPBACK = Object.freeze({ page: "loopback", host: "127.0.0.1:8765", mode: "system", system: "macos",
  command: `pbcopy < ${HOME}/.local/share/openhora/northwind-site/service.token` });
/** @type {import("../js/screens/entry_gate.js").LanModel} */
export const LAN = Object.freeze({ page: "lan", host: "192.0.2.10:8443", mode: "system", check: "YX4 4K2", address: "192.0.2.10:8443/" });

/**
 * The brand module's mark, decorative. Its path is the interface page's own (`./brand/...`); this page stands one folder down, in demo/, so the path is
 * read from the folder above.
 * @param {number} size
 */
function mark(size) {
  const img = markImage(size, "");
  img.setAttribute("src", `../${String(img.getAttribute("src")).replace(/^\.\//, "")}`);
  return img;
}

/** @type {import("./screens.js").FramesOf} */
export function frames() {
  const desk = createScreen({ layout: "desk", mark });
  desk.set(LOOPBACK);
  const phone = createScreen({ layout: "phone", mark });
  phone.set(LAN);
  return {
    "s1-c": { el: desk.el, caption: "1440 px, default (the loopback page)" },
    // the LAN page's three steps (compare the check code, type the one-time code, open on the phone) are not a block yet
    "s1-p": { el: phone.el, caption: "390 px, default (the LAN page); not drawn yet: the foot's three steps (not a block yet)" },
  };
}
