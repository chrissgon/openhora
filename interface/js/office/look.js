// @ts-check
// The look of an agent's figure: pure and deterministic. The agent's name is hashed (fnv1a32) and the hash seeds every choice (skin, hair style and
// colour, top, bottom and the rest), so the same agent always looks the same and two agents usually differ. The agent's hue (the name's hash
// modulo 360, the colour the office always gave it) stays its accent: it is the colour of the top, so that agents are told apart at a glance.
// The lists below are this office's own palettes; the person choosing a look is a later slice.

import { ACCESSORIES, BOTTOM_STYLES, FACIAL_HAIR, HAIR_STYLES, TOP_STYLES } from "./art/character/appearance.js";
import { hslToRgb, toHex } from "./art/core/color.js";
import { fnv1a32 } from "./hash.js";

/** @typedef {import("./art/api.js").Appearance} Appearance */

const SKINS = ["#f7d9c4", "#f1c9a5", "#e3b184", "#c98f5f", "#a56b43", "#7a4a2b", "#5a3520"];
const HAIRS = ["#2a1b14", "#40291b", "#6b4226", "#9a6a35", "#c79a52", "#e0c58a", "#1d1d22", "#7d7f86", "#a1402b"];
const EYES = ["#2f5f8f", "#3f7a52", "#5a3a22", "#252a33", "#6b5b8c"];
const BOTTOMS = ["#2b3445", "#3c4354", "#5b4a3a", "#232834", "#4a5a6a"];
const SHOES = ["#20222a", "#3f3f46", "#6b4a32", "#e8e6e0"];
const ACCESSORY_COLOURS = ["#2b2f3a", "#c0392b", "#d99a29", "#2e7d6b", "#3b6fb5"];
/** Hair styles that a cap or a beanie does not sit on, and the ones a bow has nothing to be tied to. */
const TALL_HAIR = ["afro", "bun", "mohawk", "pigtails"];
const SHORT_HAIR = ["bald", "buzz"];

/**
 * One choice from `list`, seeded by the name and a salt that names what is chosen.
 * @template T
 * @param {readonly T[]} list
 * @param {string} name
 * @param {string} what
 * @returns {T}
 */
function pick(list, name, what) {
  return list[fnv1a32(`${name}|${what}`) % list.length];
}

/** The agent's accent hue, 0 to 359: the name's hash modulo 360. */
export function hueOf(/** @type {string} */ name) {
  return fnv1a32(name) % 360;
}

/**
 * The look of the agent called `name`.
 * @param {string} name
 * @returns {Appearance}
 */
export function lookFor(name) {
  const hue = hueOf(name);
  const [r, g, b] = hslToRgb(hue, 0.55, 0.5);
  const [ar, ag, ab] = hslToRgb(hue, 0.5, 0.72);
  const side = pick(/** @type {const} */ (["f", "m"]), name, "side");
  const hairStyle = pick(HAIR_STYLES, name, "hair-style");
  let accessory = pick(ACCESSORIES, name, "accessory");
  if ((accessory === "cap" || accessory === "beanie") && TALL_HAIR.includes(hairStyle)) accessory = "none";
  if (accessory === "bow" && SHORT_HAIR.includes(hairStyle)) accessory = "none";
  return {
    skin: pick(SKINS, name, "skin"),
    hair: pick(HAIRS, name, "hair"),
    hairStyle,
    eyes: pick(EYES, name, "eyes"),
    top: toHex(r, g, b),
    topAccent: toHex(ar, ag, ab),
    topStyle: pick(TOP_STYLES, name, "top-style"),
    bottom: pick(BOTTOMS, name, "bottom"),
    shoes: pick(SHOES, name, "shoes"),
    accessory,
    accessoryColor: pick(ACCESSORY_COLOURS, name, "accessory-colour"),
    lanyard: null,
    look: side,
    facialHair: side === "m" ? pick(FACIAL_HAIR, name, "facial-hair") : "none",
    bottomStyle: pick(side === "f" ? BOTTOM_STYLES : BOTTOM_STYLES.filter((style) => style !== "skirt"), name, "bottom-style"),
  };
}
