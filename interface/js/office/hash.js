// @ts-check
// The one hash of the office: a stable number for a name. It seeds the figure's look (look.js) and the phase of its animation (walk.js).

/**
 * 32-bit FNV-1a over the UTF-16 code units of a text.
 * @param {string} text
 * @returns {number}
 */
export function fnv1a32(text) {
  let hash = 2166136261;
  const value = String(text);
  for (let i = 0; i < value.length; i++) {
    hash ^= value.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}
