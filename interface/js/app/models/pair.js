// @ts-check
// The "Pair a phone" dialog's model (SCREEN-22, FLOW-29). Pure: no document, no client. The dialog draws the one-time code the service makes
// (`POST /pair-code`, phone F-30) or the refusal it gives when it makes none. That route is not in the service yet (gap G-38, the phone delivery), so
// the dialog draws the one sentence the page shows for every part whose read is missing (the plan's answer Q-1), with no command and no code: never an
// invented one (D-4). The page switch of G-38 adds the client function and turns this model to the service's answer.
// The dialog is offered on the computer's loopback page only, at every width, and never on the LAN page (SCREEN-22 "Breakpoints").

import { isLan } from "./settings.js";

/** @typedef {import("../../screens/pair_phone.js").PairPhoneModel} PairPhoneModel */

/** The sentence of a part whose read the service lacks (Q-1). */
export const NEEDS_NEWER = "This needs a newer openhora service.";

/**
 * Whether the page offers the pairing dialog: on the loopback page only.
 * @param {string | null | undefined} address the address the page was opened on (`host:port`)
 */
export function offered(address) {
  return !isLan(address);
}

/**
 * What the dialog draws: until the service makes pairing codes (G-38), the sentence that a newer service is needed, with no command.
 * @returns {PairPhoneModel}
 */
export function pairOf() {
  return { refusal: { sentence: NEEDS_NEWER } };
}
