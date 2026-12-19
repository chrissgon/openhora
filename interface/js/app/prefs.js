// @ts-check
// The five preferences of the settings popover (SCREEN-21): the colour mode, the bubbles, day and night, sound, and seasons and holidays. Each lives in the
// tab's sessionStorage for the session, under its own key (world-layout NFR-9, connections-control REQ-28 and REQ-71, agents REQ-66):
// `openhora.pref.mode`, `.bubbles`, `.daylight`, `.sound` and `.seasons`. Nothing else is stored here: no project data, no identity, never the token
// (the token is `js/token.js`'s alone). A new session starts on the defaults: dark, important, automatic, off, on.
// The stored words are shared-contracts' "Preference values" (`dark`, `important`, `auto`, `off`, `auto`); the settings block shows other words for
// three of them (daylight `automatic`, sound and seasons as switches), so `values()` gives the block's shape and `set` takes either.
// A refused storage keeps the choices in this module's memory for the page load, and a reload returns to the defaults (agents EDGE-28). The storage is
// read inside a `try` on every call, never held in a constant, since the getter itself throws when the browser blocks it (as `token.js` does).
// This module also puts the colour mode on the root element (`data-pui-mode`), which `js/mode.js` did for the old page: it replaces that module.

/** @typedef {import("../blocks/settings.js").SettingsValues} SettingsValues */
/** @typedef {"mode" | "bubbles" | "daylight" | "sound" | "seasons"} PrefName */
/** The values the settings block shows, and whether the storage was refused (`lan` and `disabled` are not preferences: the caller adds them). */
/** @typedef {Pick<SettingsValues, "mode" | "bubbles" | "daylight" | "sound" | "seasons" | "storage">} PrefValues */

/** @type {readonly PrefName[]} */
export const NAMES = Object.freeze(["mode", "bubbles", "daylight", "sound", "seasons"]);

/** The sessionStorage key of each preference (NFR-9). */
export const KEYS = Object.freeze({
  mode: "openhora.pref.mode", bubbles: "openhora.pref.bubbles", daylight: "openhora.pref.daylight", sound: "openhora.pref.sound", seasons: "openhora.pref.seasons",
});

/** The stored words each preference may hold, its default first (shared-contracts "Preference values"). */
export const VALUES = Object.freeze({
  mode: Object.freeze(["dark", "light", "system"]),
  bubbles: Object.freeze(["important", "all", "none"]),
  daylight: Object.freeze(["auto", "day", "night"]),
  sound: Object.freeze(["off", "on"]),
  seasons: Object.freeze(["auto", "none"]),
});

/** The default of each preference: what a new session, a missing value, an unknown value and a refused storage read as. */
export const DEFAULTS = Object.freeze({ mode: "dark", bubbles: "important", daylight: "auto", sound: "off", seasons: "auto" });

/** The library's attribute for the colour mode on the root element: `light` or `dark`, none for `system` (the system's scheme decides). */
export const MODE_ATTRIBUTE = "data-pui-mode";

/** @type {Map<PrefName, string>} the choices of this page load, kept whether the storage took them or not */
const memory = new Map();
/** @type {Set<(name: PrefName, word: string) => void>} */
const listeners = new Set();
let refused = false;

/** @param {unknown} name @returns {name is PrefName} */
const isName = (name) => typeof name === "string" && NAMES.includes(/** @type {PrefName} */ (name));

/** @param {PrefName} name @param {unknown} word */
const allowed = (name, word) => typeof word === "string" && VALUES[name].includes(word);

/**
 * The tab's sessionStorage, read on every call: null when the browser refuses it (the getter throws, or there is none), and the refusal is remembered.
 * @returns {Storage | null}
 */
function storage() {
  try {
    const found = typeof window === "undefined" ? null : window.sessionStorage;
    if (!found) refused = true;
    return found || null;
  } catch (e) {
    refused = true;
    return null;
  }
}

/**
 * The stored word for a value the settings block gives (`automatic`, a switch's boolean) or for a stored word; null when it is neither.
 * @param {PrefName} name @param {unknown} value
 * @returns {string | null}
 */
export function wordOf(name, value) {
  if (name === "daylight" && value === "automatic") return "auto";
  if (name === "sound" && typeof value === "boolean") return value ? "on" : "off";
  if (name === "seasons" && typeof value === "boolean") return value ? "auto" : "none";
  return allowed(name, value) ? /** @type {string} */ (value) : null;
}

/**
 * The stored word of one preference: this page load's choice, else the tab's sessionStorage, else the default. An unknown or unreadable word is the default.
 * @param {PrefName} name
 * @returns {string}
 */
export function get(name) {
  if (!isName(name)) throw new Error(`not a preference: ${String(name)}`);
  const held = memory.get(name);
  if (held !== undefined) return held;
  const store = storage();
  if (store) {
    try {
      const word = store.getItem(KEYS[name]);
      if (allowed(name, word)) return /** @type {string} */ (word);
    } catch (e) {
      refused = true;
    }
  }
  return DEFAULTS[name];
}

/**
 * Keep a choice for the session: in memory at once, and in the tab's sessionStorage under its own key when the browser allows it. `value` is a stored word
 * or the settings block's value (`automatic`, a boolean). A value that is neither changes nothing. Returns the stored word in force afterwards.
 * @param {PrefName} name @param {string | boolean} value
 * @returns {string}
 */
export function set(name, value) {
  if (!isName(name)) throw new Error(`not a preference: ${String(name)}`);
  const word = wordOf(name, value);
  if (word === null) return get(name);
  memory.set(name, word);
  const store = storage();
  if (store) {
    try {
      store.setItem(KEYS[name], word);
    } catch (e) {
      refused = true;  // the choice holds for this page load only
    }
  }
  for (const fn of listeners) fn(name, word);
  return word;
}

/**
 * Whether the browser refused the storage: "refused" once a read or a write of it failed in this page load, else "ok". It reads one of the five keys and
 * never writes a key of its own to find out.
 * @returns {"ok" | "refused"}
 */
export function storageState() {
  const store = storage();
  if (store) {
    try {
      store.getItem(KEYS.mode);
    } catch (e) {
      refused = true;
    }
  }
  return refused ? "refused" : "ok";
}

/**
 * The five preferences in the settings block's words, with the storage state.
 * @returns {PrefValues}
 */
export function values() {
  const daylight = get("daylight");
  return {
    mode: /** @type {PrefValues["mode"]} */ (get("mode")),
    bubbles: /** @type {PrefValues["bubbles"]} */ (get("bubbles")),
    daylight: daylight === "auto" ? "automatic" : /** @type {"day" | "night"} */ (daylight),
    sound: get("sound") === "on",
    seasons: get("seasons") === "auto",
    storage: storageState(),
  };
}

/**
 * Put a colour mode on the root element: the library's attribute for `light` and `dark`, none for `system`. With no mode given, the stored one. Called once
 * before the page's first draw, and again after each choice. Returns the mode applied.
 * @param {string} [mode]
 * @param {Element | null} [root]
 * @returns {string}
 */
export function applyMode(mode = get("mode"), root = typeof document === "undefined" ? null : document.documentElement) {
  const chosen = allowed("mode", mode) ? mode : DEFAULTS.mode;
  if (!root) return chosen;
  if (chosen === "system") root.removeAttribute(MODE_ATTRIBUTE);
  else root.setAttribute(MODE_ATTRIBUTE, chosen);
  return chosen;
}

/**
 * Be told of each choice kept by `set` (the mount redraws the popover; the shell applies the colour mode). Returns the function that stops it.
 * @param {(name: PrefName, word: string) => void} fn
 * @returns {() => void}
 */
export function onChange(fn) {
  listeners.add(fn);
  return () => { listeners.delete(fn); };
}
