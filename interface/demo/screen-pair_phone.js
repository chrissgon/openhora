// @ts-check
// The screens page's demo of SCREEN-22, the "Pair a phone" dialog: the two frames of its boards (s22-c and s22-p), the building's default chrome dimmed and
// the dialog over it with a live code. Fictional data only; nothing here reaches the network. One of the boards' strings is written differently here, as
// in the blocks' gallery: the address under the QR is written without its scheme (no file of the page holds an absolute address).

import { createScreen } from "../js/screens/pair_phone.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** The code of the boards: live, four minutes left, its check code, the service's address and the QR that holds it (25 x 25 modules, "1" a dark one). */
export const CODE = Object.freeze({
  state: /** @type {const} */ ("live"), minutes: 4, code: "K7M2QX", check: "YX4 4K2", address: "192.0.2.10:8443",
  qr: [
    "1111111011010110101111111", "1000001011110110001000001", "1011101001010111101011101", "1011101001001011101011101", "1011101001101100101011101",
    "1000001000001011001000001", "1111111010100001001111111", "0000000000100101000000000", "0001101111101110110000111", "0011110011110000001000011",
    "1011111111111001111100101", "1110110010100001110001100", "0000101111100100011111000", "1001000011010011001110010", "0010110000100111101110110",
    "0100001111011001000101100", "0001000010100001000111111", "0000000000010010010100011", "1111111001110101110010001", "1000001011011100110001101",
    "1011101010001010110011011", "1011101011111010111110011", "1011101001010010001000111", "1000001011011100011111110", "1111111000101111101011111",
  ],
});

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame));
  desk.set({ code: { ...CODE, qr: [...CODE.qr] } });

  // the phone's board draws no toast stack: the decisions waiting are the inbox's count
  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame), { toasts: { ...CHROME.toasts, items: [] } });
  phone.set({ code: { ...CODE, qr: [...CODE.qr] } });

  return {
    "s22-c": { el: desk.el, caption: "1440 px, default (a live code)" },
    "s22-p": { el: phone.el, caption: "390 px, default (a narrow computer window)" },
  };
}
