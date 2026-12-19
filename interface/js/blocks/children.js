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

/** The tags that take the focus with no tabindex of their own. */
const FOCUSABLE_TAGS = new Set(["BUTTON", "INPUT", "A", "TEXTAREA", "SELECT", "SUMMARY"]);

/** The nodes of `root` that can take the focus, in page order (buttons, links, fields, selects, summaries and what has a tabindex). */
function focusables(/** @type {HTMLElement} */ root) {
  /** @type {HTMLElement[]} */
  const found = [];
  const walk = (/** @type {HTMLElement} */ node) => {
    for (const child of Array.from(node.children)) {
      const el = /** @type {HTMLElement} */ (child);
      if (typeof el.getAttribute !== "function") continue;   // a text node of a test document has no attributes
      if (FOCUSABLE_TAGS.has(el.tagName) || el.getAttribute("tabindex") !== null) found.push(el);
      walk(el);
    }
  };
  walk(root);
  return found;
}

/**
 * Runs `rebuild`, which replaces or reorders what is inside `root`, and keeps the keyboard focus where the person left it when it was inside: on the same node
 * when the rebuild kept it; else on the new node with the same `data-key` (a block puts a key on what it rebuilds and can reorder: a project, a row, a line);
 * else on the node at the same place among the focusable nodes, or on nothing when the content has fewer.
 * @param {HTMLElement} root
 * @param {() => void} rebuild
 */
export function keepFocus(root, rebuild) {
  const active = /** @type {HTMLElement | null} */ (document.activeElement);
  const at = active && root.contains(active) ? focusables(root).indexOf(active) : -1;
  const key = at >= 0 && active ? active.getAttribute("data-key") : null;
  rebuild();
  if (at < 0 || !active) return;
  if (root.contains(active)) {   // kept by the rebuild: a moved node loses the focus in a browser, so it is given back
    if (document.activeElement !== active) active.focus({ preventScroll: true });
    return;
  }
  const now = focusables(root);
  const next = (key !== null && now.find((el) => el.getAttribute("data-key") === key)) || now[at];
  if (next) next.focus({ preventScroll: true });
}
