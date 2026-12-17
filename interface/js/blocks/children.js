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
