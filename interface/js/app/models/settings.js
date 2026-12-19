// @ts-check
// The settings popover's model (SCREEN-21, FLOW-24): the values the settings block shows, from the five preferences (`js/app/prefs.js`) and the address
// the page was opened on. Pure: no document, no client, no storage; the mount (`js/app/mount/settings.js`) reads the preferences and gives them here.
// The popover shows "Pairing a phone is asked on the computer." in place of the Pair a phone link on the LAN page (SCREEN-21 "LAN page"; SCREEN-22 is
// "never on the LAN page"): the page is the LAN page when the host it was opened on is not the loopback host the service binds by default (the plan's
// section 4 row 21: `lan` from `location.host`). An address the page cannot tell (none) is read as the loopback page, which offers the link.

/** @typedef {import("../../blocks/settings.js").SettingsValues} SettingsValues */
/** @typedef {import("../prefs.js").PrefValues} PrefValues */

/** The loopback host names: the page opened on one of them is the computer's own page. */
export const LOOPBACK = Object.freeze(["127.0.0.1", "localhost", "[::1]", "::1"]);

/** The words of the settings block's link that opens the pairing dialog (`blocks/settings.js`). */
export const PAIR_LINK = "Pair a phone";

/**
 * The host of an address (`host:port`, `[v6]:port`, or a host alone), lower case, without its port.
 * @param {string | null | undefined} address
 * @returns {string}
 */
export function hostOf(address) {
  const text = String(address || "").trim().toLowerCase();
  if (text.startsWith("[")) {
    const end = text.indexOf("]");
    return end < 0 ? text : text.slice(0, end + 1);
  }
  // a bare IPv6 address holds more than one colon and no port
  if ((text.match(/:/g) || []).length > 1) return text;
  const at = text.indexOf(":");
  return at < 0 ? text : text.slice(0, at);
}

/**
 * Whether the page was opened on the local network rather than on the computer's loopback address: true for any host that is not a loopback name or
 * address (`127.0.0.0/8` included); false for an address the page cannot tell.
 * @param {string | null | undefined} address
 */
export function isLan(address) {
  const host = hostOf(address);
  if (!host) return false;
  if (LOOPBACK.includes(host) || host.endsWith(".localhost")) return false;
  return !/^127\.\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(host);
}

/**
 * The values the settings block shows: the five preferences with the storage state, whether this is the LAN page, and no control disabled.
 * @param {PrefValues} prefs
 * @param {string | null | undefined} address
 * @returns {SettingsValues}
 */
export function settingsOf(prefs, address) {
  return {
    mode: prefs.mode, bubbles: prefs.bubbles, daylight: prefs.daylight, sound: Boolean(prefs.sound), seasons: Boolean(prefs.seasons),
    storage: prefs.storage === "refused" ? "refused" : "ok", lan: isLan(address), disabled: false,
  };
}
