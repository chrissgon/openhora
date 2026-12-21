// @ts-check
// The "Pair a phone" dialog's model (SCREEN-22, FLOW-29). Pure: no document, no client. The dialog draws the one-time code the service makes
// (`POST /pair-code`, phone F-30, gap G-38: `api.pairCode`, answered by its mock until the service has it) with the check code and the address of the
// phone page that `GET /phone-access` gives (G-38, `api.phoneAccess`), or the refusal the service gives when it makes none. A service that lacks the
// route answers 404 with no sentence of its own: the dialog then draws the one sentence the page shows for every part whose read is missing (the plan's
// answer Q-1), with no command and no code: never an invented one (D-4). The page draws no QR of the address (no encoder is shipped): the address stands
// alone under the code.
// The dialog is offered on the computer's loopback page only, at every width, and never on the LAN page (SCREEN-22 "Breakpoints").

import { isLan } from "./settings.js";

/** @typedef {import("../../screens/pair_phone.js").PairPhoneModel} PairPhoneModel */
/** @typedef {import("../../blocks/pairing.js").CodeState} CodeState */

/** The sentence of a part whose read the service lacks (Q-1). */
export const NEEDS_NEWER = "This needs a newer openhora service.";

/** The sentence when the service is not open to the local network, so a phone cannot reach the page the code is for. */
export const NOT_ON_LAN = "The service is not open to the local network, so a phone cannot reach it.";

/** The sentence when an answer is not one the dialog can draw. */
export const UNREADABLE = "The service's answer could not be read.";

/** The service's code states and the dialog's: the code made void after five wrong tries is the dialog's "cancelled". */
const STATES = Object.freeze(/** @type {Record<string, CodeState>} */ ({ live: "live", used: "used", expired: "expired", void: "cancelled" }));

/** @param {unknown} value @returns {value is Record<string, unknown>} */
const isObject = (value) => typeof value === "object" && value !== null && !Array.isArray(value);

/**
 * Whether the page offers the pairing dialog: on the loopback page only.
 * @param {string | null | undefined} address the address the page was opened on (`host:port`)
 */
export function offered(address) {
  return !isLan(address);
}

/**
 * The sentence a refusal draws: NEEDS_NEWER for a route the service does not have (404 with no sentence of its own), else the service's sentence.
 * @param {{ status?: number, word?: string, message?: string } | null | undefined} error
 */
export function refusalOf(error) {
  if (!error) return UNREADABLE;
  if (error.status === 404 && (!error.message || error.message === error.word)) return NEEDS_NEWER;
  return error.message || UNREADABLE;
}

/**
 * What the dialog draws. Nothing answered yet: the loading line (`{}`). A refusal of either request: its sentence. The service not open to the local
 * network: that sentence with the start line to copy. Else the code (`made`, the answer of `POST /pair-code`) with its state (the newer state of
 * `GET /phone-access` when it gives one), the minutes left (or passed) by `now`, the check code and the address (`access`).
 * @param {{ made?: unknown, access?: unknown, error?: { status?: number, word?: string, message?: string } | null, now?: number }} [answers]
 * @returns {PairPhoneModel}
 */
export function pairOf({ made, access, error, now = Date.now() } = {}) {
  if (error) return { refusal: { sentence: refusalOf(error) } };
  if (made === undefined || access === undefined) return {};
  if (!isObject(made) || typeof made.code !== "string" || typeof made.expires_at !== "string" || !isObject(access)) return { refusal: { sentence: UNREADABLE } };
  if (access.lan !== true || typeof access.address !== "string" || typeof access.check_code !== "string") {
    const start = isObject(access.start_line) && typeof access.start_line.command === "string" ? access.start_line.command : undefined;
    return { refusal: start ? { sentence: NOT_ON_LAN, command: start } : { sentence: NOT_ON_LAN } };
  }
  const expires = Date.parse(made.expires_at);
  const said = isObject(access.code) && typeof access.code.state === "string" ? access.code.state : made.state;
  /** @type {CodeState} */
  let state = typeof said === "string" && Object.prototype.hasOwnProperty.call(STATES, said) ? STATES[said] : "live";
  if (state === "live" && Number.isFinite(expires) && expires <= now) state = "expired";
  const minutes = Number.isFinite(expires) ? Math.max(1, Math.ceil(Math.abs(expires - now) / 60000)) : undefined;
  return { code: { state, code: made.code, check: access.check_code, address: access.address, qr: null, ...(minutes === undefined ? {} : { minutes }) } };
}
