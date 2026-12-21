// @ts-check
// The setup guide's pictures: which part has a picture, and the file of each theme. The files are written by `scripts/guide_pictures.py` from fictional data
// (never by hand); this module is the one place that writes their names. The list below is held to the script's table of places by a test. Pure: no DOM.

/** @typedef {import("../../blocks/guide-model.js").GuidePicture} GuidePicture */

/** The size of every picture, in pixels (16:9). */
export const PICTURE_SIZE = Object.freeze({ width: 720, height: 405 });

/** The parts that have a picture, in the guide's order. */
export const PICTURES = Object.freeze([
  "project", "areas", "agents",
  "channels", "integrations", "sources", "phone-pairing",
  "profiles", "delegations", "autonomous-mode", "agent-chains",
]);

/**
 * The picture of a part, or null when none is listed. `base` is the folder relative to the document: "./guide/" on the page, "../guide/" from a page one folder down.
 * @param {string} id
 * @param {string} [base]
 * @returns {GuidePicture | null}
 */
export function pictureOf(id, base = "./guide/") {
  if (!PICTURES.includes(id)) return null;
  return { light: `${base}${id}-light.webp`, dark: `${base}${id}-dark.webp`, width: PICTURE_SIZE.width, height: PICTURE_SIZE.height };
}
