// @ts-check
// Brings an element that lies in a scrolled panel into view by the panel's own `scrollTop`: the nearest ancestor that scrolls up and down. Never
// `scrollIntoView`, which also scrolls the boxes outside it, the world's among them.

/** @param {Element} node */
function rectOf(node) {
  if (typeof node.getBoundingClientRect !== "function") return null;
  const r = node.getBoundingClientRect();
  return r && typeof r.left === "number" ? r : null;
}

/**
 * @param {HTMLElement} node
 * @param {Element | null} [stop] the last ancestor to look at (none: all of them)
 */
export function scrollIn(node, stop = null) {
  const g = /** @type {any} */ (globalThis);
  if (typeof g.getComputedStyle !== "function") return;
  const r = rectOf(node);
  if (!r || (!r.top && !r.bottom)) return;      // nothing is drawn of it (a tab not shown): there is nowhere to go
  for (let a = node.parentElement; a; a = a.parentElement) {
    const overflow = g.getComputedStyle(a).overflowY;
    if ((overflow === "auto" || overflow === "scroll") && a.scrollHeight > a.clientHeight) {
      const b = rectOf(a);
      if (!b) return;
      if (r.top < b.top) a.scrollTop += r.top - (b.top + 8);
      else if (r.bottom > b.bottom) a.scrollTop += Math.max(0, Math.min(r.bottom - b.bottom + 8, r.top - (b.top + 8)));
      return;
    }
    if (a === stop) return;
  }
}
