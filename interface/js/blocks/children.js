// @ts-check
// Brings a parent's children to a given list without detaching a node that stays: a re-render must never remove the button or the switch
// that holds the keyboard focus (a detached node loses it). Nodes not in the list are removed; the others keep their place or are moved
// only when the order changes.

/**
 * @param {HTMLElement} parent
 * @param {HTMLElement[]} wanted
 */
export function syncChildren(parent, wanted) {
  const keep = new Set(wanted);
  for (const child of Array.from(parent.children)) if (!keep.has(/** @type {HTMLElement} */ (child))) child.remove();
  wanted.forEach((node, i) => {
    if (parent.children[i] !== node) parent.insertBefore(node, parent.children[i] || null);
  });
}

/** The nodes of `root` that can take the focus, in page order (buttons, links, inputs and what has a tabindex). */
function focusables(/** @type {HTMLElement} */ root) {
  /** @type {HTMLElement[]} */
  const found = [];
  const walk = (/** @type {HTMLElement} */ node) => {
    for (const child of Array.from(node.children)) {
      const el = /** @type {HTMLElement} */ (child);
      if (typeof el.getAttribute !== "function") continue;   // a text node of a test document has no attributes
      if (el.tagName === "BUTTON" || el.tagName === "INPUT" || el.tagName === "A" || el.getAttribute("tabindex") !== null) found.push(el);
      walk(el);
    }
  };
  walk(root);
  return found;
}

/**
 * Runs `rebuild`, which replaces what is inside `root`; when the focus was inside, it goes to the node at the same place in the new content
 * (the same position among the focusable nodes), or to nothing when the content has fewer. For content that is rebuilt as a whole.
 * @param {HTMLElement} root
 * @param {() => void} rebuild
 */
export function keepFocus(root, rebuild) {
  const active = /** @type {HTMLElement | null} */ (document.activeElement);
  const at = active && root.contains(active) ? focusables(root).indexOf(active) : -1;
  rebuild();
  if (at >= 0) {
    const next = focusables(root)[at];
    if (next) next.focus({ preventScroll: true });
  }
}
