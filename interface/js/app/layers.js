// @ts-check
// The layers of the page and the way out of each: the Escape order of world-layout REQ-19, the opener stack of the designs' decision 26 and the
// close-to-parent rule of the plan's section 2.3. Pure: no document, no window, no history and no location. The shell (`js/app/main.js`) describes
// what is open as a list of layers, asks this module what one press of Escape (or a Close, or a "Back to <opener>") does, and acts on the answer
// itself: it moves the focus, calls `history.back()` or `location.replace(...)`, and records what it did here. This module knows no route form: every
// hash it returns is one the caller gave it (a layer's `parent`, an opener's `hash`), so it never builds a route of its own (`js/app/routes.js` does).
//
// REQ-19, one layer per press, stopping at the first that applies:
//   1. a dialog, a popover or the tour closes (a dialog whose request is in flight holds: the press is taken and nothing closes, the dialog rule of
//      the designs' decision 33);
//   2. content opened from another drawer content goes back to that opener (its head shows "Back to <opener>"), in the bottom sheet as in the drawer;
//   3. the drawer, or the audit screen, closes at the drawer's place; on the team route the team channel's tab closes and the route returns to the
//      building;
//   4. a replay goes back to live;
//   5. the edit mode closes, asking first when the draft changed (EDGE-9);
//   6. the follow stops;
//   7. a building with no other layer goes back to the city.
// Before all of them a focused field that holds typed text keeps Escape for itself, so a draft is never thrown away by the key (today's rule).

/**
 * A layer the page has open. `dialog`, `popover` and `tour` are step 1; `drawer` (any right-side or bottom-sheet content: an agent, a card, a place
 * panel, the control room, the guide, the inbox, a detail, a chain, a day's list), `audit` and `team` are step 3; `replay` step 4; `edit` step 5;
 * `follow` step 6; `building` step 7 (the building itself, the lowest layer; the city has none).
 * @typedef {"dialog" | "popover" | "tour" | "drawer" | "audit" | "team" | "replay" | "edit" | "follow" | "building"} LayerKind
 */

/**
 * One open layer. `parent` is the route its close goes to (the drawer's and the audit's building, the team route's building, the replay's building,
 * the editor's building, the building's city); a layer with no route of its own (a dialog, a popover, the tour, the follow) has none. `busy` marks a
 * dialog whose request is in flight; `changed` an edit mode whose draft changed.
 * @typedef {{ kind: LayerKind, parent?: string, busy?: boolean, changed?: boolean }} Layer
 */

/**
 * One entry of the opener stack: the content at `over` was opened from the content at `hash`, whose name is `name` ("Back to <name>").
 * @typedef {{ hash: string, name: string, over: string }} Opener
 */

/**
 * What one press of Escape does. `step` is the REQ-19 step that applies, or `none` when nothing does (the press is left to the page), `field` when a
 * focused field keeps it and `held` when a dialog's request is in flight (the press is taken, nothing closes). `kind` is the layer that closes, `hash`
 * the route to go to (absent when the step changes no route), and `ask` is true when the edit mode must ask before it closes.
 * @typedef {{ step: "none" | "field" | "held" | "dialog" | "opener" | "drawer" | "replay" | "edit" | "follow" | "city", kind?: LayerKind,
 *   hash?: string, ask?: boolean }} EscapeStep
 */

/**
 * The app's own record of the routes of this tab: the hashes it went through, in order, and where it stands among them, as the browser's history
 * does. It is kept in memory only, so a reload starts it again from the route the page opened on.
 * @typedef {{ entries: readonly string[], index: number }} Trail
 */

/** How a close leaves: `back` is `history.back()`, `replace` is `location.replace(hash)`. @typedef {{ how: "back" } | { how: "replace", hash: string }} Close */

/** The REQ-19 rank of each layer kind: the lower closes first. */
export const ORDER = Object.freeze(/** @type {Record<LayerKind, number>} */ ({
  dialog: 1, popover: 1, tour: 1, drawer: 3, audit: 3, team: 3, replay: 4, edit: 5, follow: 6, building: 7,
}));

/** The rank of the opener stack's step: between the dialogs and the drawer. */
export const OPENER_RANK = 2;

/** At most this many routes are kept in a trail; past it the oldest go (a route the trail no longer holds is replaced, never gone back to). */
export const TRAIL_LIMIT = 200;

const STEP_OF = Object.freeze(/** @type {Record<LayerKind, EscapeStep["step"]>} */ ({
  dialog: "dialog", popover: "dialog", tour: "dialog", drawer: "drawer", audit: "drawer", team: "drawer", replay: "replay", edit: "edit", follow: "follow",
  building: "city",
}));

/**
 * True when the element is a field that holds typed text, which keeps Escape for itself: an input, a text area or an editable element with a value
 * or a text that is not empty. A field with nothing typed lets Escape through. Reads only the given object's own properties.
 * @param {{ tagName?: string, type?: string, value?: unknown, isContentEditable?: boolean, textContent?: string | null } | null | undefined} element
 */
export function keepsEscape(element) {
  if (!element) return false;
  const tag = String(element.tagName || "").toUpperCase();
  if (tag === "INPUT") {
    const type = String(element.type || "text").toLowerCase();
    if (["button", "submit", "reset", "checkbox", "radio", "range", "color", "file", "image", "hidden"].includes(type)) return false;
    return typeof element.value === "string" && element.value !== "";
  }
  if (tag === "TEXTAREA") return typeof element.value === "string" && element.value !== "";
  if (element.isContentEditable) return Boolean(element.textContent && element.textContent.trim() !== "");
  return false;
}

/**
 * The opener the content at `hash` goes back to, or null when it has none (it was opened from no other drawer content, or the page was reloaded):
 * its head then shows Close only.
 * @param {readonly Opener[]} openers
 * @param {string} hash
 * @returns {Opener | null}
 */
export function openerOf(openers, hash) {
  const top = openers.length ? openers[openers.length - 1] : null;
  return top && top.over === hash ? top : null;
}

/**
 * What one press of Escape does, given what is open. `layers` in any order (the most recently opened last: among layers of one rank the last
 * closes first); `openers` the opener stack; `hash` the current route; `draft` true when a focused field holds typed text (`keepsEscape`).
 * @param {{ layers?: readonly Layer[], openers?: readonly Opener[], hash?: string, draft?: boolean }} state
 * @returns {EscapeStep}
 */
export function escapeStep({ layers = [], openers = [], hash = "", draft = false }) {
  if (draft) return { step: "field" };
  /** @type {Layer | null} */
  let first = null;
  for (const layer of layers) {
    if (!Object.prototype.hasOwnProperty.call(ORDER, layer.kind)) continue;
    if (!first || ORDER[layer.kind] <= ORDER[first.kind]) first = layer;
  }
  if (first && ORDER[first.kind] < OPENER_RANK) return first.busy ? { step: "held", kind: first.kind } : { step: "dialog", kind: first.kind };
  const opener = openerOf(openers, hash);
  if (opener) return { step: "opener", hash: opener.hash };
  if (!first) return { step: "none" };
  const step = STEP_OF[first.kind];
  /** @type {EscapeStep} */
  const out = { step, kind: first.kind };
  if (first.parent !== undefined) out.hash = first.parent;
  if (first.kind === "edit") out.ask = Boolean(first.changed);
  return out;
}

/**
 * The opener stack after content at `over` was opened from the drawer content at `hash`, named `name`. Opening from content that is itself over an
 * opener keeps that one below, so each "Back to" pops one step; entries that do not lead to `hash` go first (`sync`). A content "opened" over itself
 * changes nothing.
 * @param {readonly Opener[]} openers
 * @param {Opener} opener
 * @returns {readonly Opener[]}
 */
export function pushOpener(openers, { hash, name, over }) {
  if (over === hash) return openers;
  return Object.freeze([...sync(openers, hash), Object.freeze({ hash, name, over })]);
}

/**
 * The opener stack after "Back to <opener>" (or Escape's step 2): the top goes. Returns the stack and the hash to go to, or null when there is none.
 * @param {readonly Opener[]} openers
 * @param {string} hash the current route
 * @returns {{ openers: readonly Opener[], hash: string | null }}
 */
export function popOpener(openers, hash) {
  const opener = openerOf(openers, hash);
  if (!opener) return { openers, hash: null };
  return { openers: Object.freeze(openers.slice(0, -1)), hash: opener.hash };
}

/**
 * The opener stack after the route became `hash` by any other way (the browser's Back or Forward, a link, a project switch, a close): it keeps the
 * entries up to the one whose content is `hash`; at an opener's own route it keeps those below it; anywhere else it is empty.
 * @param {readonly Opener[]} openers
 * @param {string} hash
 * @returns {readonly Opener[]}
 */
export function sync(openers, hash) {
  for (let i = openers.length - 1; i >= 0; i -= 1) {
    if (openers[i].over === hash) return i === openers.length - 1 ? openers : Object.freeze(openers.slice(0, i + 1));
    if (openers[i].hash === hash) return Object.freeze(openers.slice(0, i));
  }
  return openers.length ? Object.freeze([]) : openers;
}

/** A trail that starts at `hash`, the route the page opened on. @param {string} hash @returns {Trail} */
export function startTrail(hash) {
  return Object.freeze({ entries: Object.freeze([hash]), index: 0 });
}

/**
 * The trail after the app pushed `hash` (`location.hash = hash`): the routes after the current one go, as the browser drops its forward entries.
 * @param {Trail} trail
 * @param {string} hash
 * @returns {Trail}
 */
export function pushTrail(trail, hash) {
  if (trail.entries[trail.index] === hash) return trail;
  const entries = [...trail.entries.slice(0, trail.index + 1), hash];
  const cut = Math.max(0, entries.length - TRAIL_LIMIT);
  return Object.freeze({ entries: Object.freeze(entries.slice(cut)), index: entries.length - 1 - cut });
}

/** The trail after the app replaced the current route with `hash` (`location.replace`). @param {Trail} trail @param {string} hash @returns {Trail} */
export function replaceTrail(trail, hash) {
  if (trail.entries[trail.index] === hash) return trail;
  const entries = [...trail.entries];
  entries[trail.index] = hash;
  return Object.freeze({ entries: Object.freeze(entries), index: trail.index });
}

/**
 * The trail after the route became `hash` with no call of the app (the browser's Back or Forward, a typed address, a followed link): the entry just
 * before or just after the current one when it is that route, else a new route pushed.
 * @param {Trail} trail
 * @param {string} hash
 * @returns {Trail}
 */
export function seenTrail(trail, hash) {
  if (trail.entries[trail.index] === hash) return trail;
  if (trail.index > 0 && trail.entries[trail.index - 1] === hash) return Object.freeze({ entries: trail.entries, index: trail.index - 1 });
  if (trail.entries[trail.index + 1] === hash) return Object.freeze({ entries: trail.entries, index: trail.index + 1 });
  return pushTrail(trail, hash);
}

/**
 * How closing a layer reaches `parent` (section 2.3 of the plan): `history.back()` when the app's own trail says the entry before the current one is
 * that parent, so that Back never reopens what was just closed; else `location.replace(parent)`, so that the closed route leaves no entry to go
 * back to. The caller records it with `seenTrail` (after back) or `replaceTrail` (after replace).
 * @param {Trail} trail
 * @param {string} parent
 * @returns {Close}
 */
export function closeTo(trail, parent) {
  if (trail.index > 0 && trail.entries[trail.index - 1] === parent) return { how: "back" };
  return { how: "replace", hash: parent };
}
