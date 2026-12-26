// @ts-check
// The editor tools' pure part (UB-14): the closed lists, the words of the status line, the facings, the refusals and the notices, the catalog's
// search, and the rules that decide what a control does (leave at once or ask first, the size limit, the width the editor needs). No DOM.

/** The categories of the catalog's select, in order (world-layout REQ-87). */
export const CATEGORIES = Object.freeze(["All categories", "Desks and seats", "Storage", "Plants", "Wall", "Break room", "Owl"]);
/** The floor kinds of the Room section's select, in order (world-layout REQ-91). */
export const FLOOR_KINDS = Object.freeze(["Carpet", "Wood", "Checked tile", "White tile", "Concrete", "Marble"]);
/** The four facings, a quarter turn apart, in the order Rotate goes through them. */
export const FACINGS = Object.freeze(/** @type {const} */ (["up", "right", "down", "left"]));
/** The largest room side, in tiles (world-layout REQ-32, REQ-91). */
export const ROOM_MAX = 64;
/** The steps the history keeps (world-layout REQ-26). */
export const UNDO_MAX = 50;
/** The narrowest viewport the editor is offered at, in px (world-layout REQ-69). */
export const EDITOR_MIN_WIDTH = 900;
/** How long "Layout saved" stands before the editor closes, in ms (world-layout REQ-92). */
export const SAVED_MS = 2000;

/** @typedef {"up" | "right" | "down" | "left"} Facing */
/** @typedef {"clean" | "dirty" | "saving" | "saved"} Phase */
/**
 * A piece of the catalog. `exported: false` is a piece whose art the renderer has not exported yet: it is drawn as missing, never by hand.
 * `art` is the address of the exported art at 2x (a blob: or a same-origin address the screen gives); without it the art slot stays empty.
 * @typedef {{ id: string, name: string, category: string, w: number, h: number, exported?: boolean, art?: string }} Piece
 */
/**
 * Why a spot is refused (world-layout REQ-89): a tile taken by `piece`, outside the room, a seat of `agent` cut off from the door, or an `object` cut off.
 * @typedef {{ kind: "taken", piece: string } | { kind: "outside" } | { kind: "seat", agent: string } | { kind: "object", object: string }} Refusal
 */
/** @typedef {{ kind: "changed" | "base" | "unreadable" } | { kind: "check", problem: string } | { kind: "config", command: string }} Notice */

/**
 * The words after the badge: "1 step to undo", "<n> steps to undo".
 * @param {number} steps
 */
export function stepsLine(steps) {
  return `${steps} step${steps === 1 ? "" : "s"} to undo`;
}

/**
 * "Facing up", "Facing right", "Facing down" or "Facing left".
 * @param {Facing} facing
 */
export function facingWord(facing) {
  return `Facing ${facing}`;
}

/**
 * The facing after one more press of Rotate: a quarter turn.
 * @param {Facing} facing
 * @returns {Facing}
 */
export function nextFacing(facing) {
  return FACINGS[(FACINGS.indexOf(facing) + 1) % FACINGS.length];
}

/**
 * The size line of a piece: "Engineering · 2 × 1 tiles".
 * @param {string} room @param {number} w @param {number} h
 */
export function sizeLine(room, w, h) {
  return `${room} · ${w} × ${h} tiles`;
}

/** @param {string} word */
function article(word) {
  return /^[aeiou]/i.test(word) ? "An" : "A";
}

/**
 * The sentence of a refused spot, in the error ink under the fields (world-layout REQ-89).
 * @param {Refusal} refusal
 */
export function refusalText(refusal) {
  if (refusal.kind === "taken") {
    const piece = refusal.piece.toLowerCase();
    return `${article(piece)} ${piece} is already on that tile.`;
  }
  if (refusal.kind === "outside") return "Outside the room.";
  if (refusal.kind === "seat") return `${refusal.agent}'s seat would have no path to the door.`;
  return `The ${refusal.object.toLowerCase()} would have no path to the door.`;
}

/**
 * The notice's tone and words (world-layout REQ-92, EDGE-1, EDGE-5 to EDGE-7, EDGE-12). `action` is the button under the note, if any.
 * @param {Notice} notice
 * @returns {{ tone: "warn" | "error", text: string, action: "load" | "copy" | null }}
 */
export function noticeOf(notice) {
  if (notice.kind === "changed") return { tone: "warn", text: "The layout changed since you opened the editor.", action: "load" };
  if (notice.kind === "base") return { tone: "error", text: "The layout changed since you opened the editor. Nothing was written.", action: "load" };
  if (notice.kind === "check") return { tone: "error", text: `Not saved: ${notice.problem}.`, action: null };
  if (notice.kind === "config") return { tone: "error", text: "Not saved: this project's settings wait to be accepted. Until then its agents do not work.", action: "copy" };
  return { tone: "warn", text: "The stored layout could not be read; the default layout is shown. Saving replaces it.", action: null };
}

/**
 * Save is refused while the stored layout changed under the draft and has not been loaded (the change notice and the base refusal).
 * @param {Notice | null | undefined} notice
 */
export function blocksSave(notice) {
  return Boolean(notice && (notice.kind === "changed" || notice.kind === "base"));
}

/**
 * The pieces a search and a category show, in the catalog's order: the name matches the text (case and outer spaces ignored).
 * @param {readonly Piece[]} pieces @param {string} query @param {string} category
 */
export function matchPieces(pieces, query, category) {
  const text = query.trim().toLowerCase();
  return pieces.filter((p) => (category === CATEGORIES[0] || p.category === category) && (text === "" || p.name.toLowerCase().includes(text)));
}

/**
 * The sentence of a search with no match: "No piece matches “<text>”." (the text as typed).
 * @param {string} query
 */
export function noMatchText(query) {
  return `No piece matches “${query}”.`;
}

/**
 * The error of a room side, or null: over the limit "At most 64 tiles." (world-layout REQ-91).
 * @param {number} tiles
 */
export function sizeError(tiles) {
  return tiles > ROOM_MAX ? `At most ${ROOM_MAX} tiles.` : null;
}

/**
 * What Cancel, Escape, "Back to the city" and a link do: leave at once while the draft equals the stored layout, otherwise ask first (REQ-92, EDGE-9).
 * While saving they do nothing.
 * @param {Phase} phase
 * @returns {"leave" | "ask" | "none"}
 */
export function leaveAction(phase) {
  if (phase === "saving") return "none";
  return phase === "dirty" ? "ask" : "leave";
}

/**
 * The editor is offered only at 900 px wide or more; below it no edit control is drawn and its route shows the building (REQ-69).
 * @param {number} width
 */
export function editorOffered(width) {
  return width >= EDITOR_MIN_WIDTH;
}

/**
 * A hex colour as the text field shows it (a "#" and six hex digits, upper case), or null when the text is not one.
 * @param {string} text
 */
export function hexOf(text) {
  const t = text.trim();
  return /^#[0-9a-fA-F]{6}$/.test(t) ? t.toUpperCase() : null;
}
