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

/** Whether `el` is a panel or a part of one. */
const isBlock = (/** @type {Element} */ el) => String(el.getAttribute("class") || "").split(" ").includes("wb-blk");

/** Where the focus goes when its thing is gone: the Close of the panel `root` is in (a hosted card has none of its own), else `root` itself (also when the person was typing:
 * a key meant for a field must not close the panel). */
export function safePlace(/** @type {HTMLElement} */ root, /** @type {boolean} */ typing = false) {
  for (let at = /** @type {HTMLElement | null} */ (root); !typing && at; at = at.parentElement) {
    const close = /** @type {HTMLElement | null} */ (at.querySelector('[aria-label="Close"]'));
    if (close) return close;
    let outer = at.parentElement;
    while (outer && !isBlock(outer)) outer = outer.parentElement;
    if (isBlock(at) && !outer) break;
  }
  if (root.getAttribute("tabindex") === null) root.setAttribute("tabindex", "-1");
  return root;
}

/**
 * Puts the id of a row in the key of every node of `row` that can take the focus, for a part whose things are stamped as a whole afterwards (`stampKeys`):
 * two rows of one list may link to the same place.
 * @param {HTMLElement} row @param {string} thing
 */
export function rowKeys(row, thing) {
  for (const el of focusables(row)) {
    const named = ["data-key", "data-word", "data-value", "href", "id"].map((name) => el.getAttribute(name)).find(Boolean);
    if (named) el.setAttribute("data-key", `${thing} ${named}`);
  }
}

/**
 * Puts the id of a thing in the key of every node of `root` that can take the focus (a task, a decision, a row): each is keyed by what it is for, its
 * `data-key` or else an attribute that names it (never its words or its label, which change), after `scope`. Stamping the same nodes again is safe.
 * @param {HTMLElement} root @param {string} scope
 */
export function stampKeys(root, scope) {
  for (const el of focusables(root)) {
    let base = el.getAttribute("data-base");
    if (base === null) {
      base = ["data-key", "data-word", "data-verdict", "data-value", "data-tab", "data-preset", "href", "id"].map((name) => el.getAttribute(name)).find(Boolean) || null;
      if (base === null) continue;   // nothing says what it is for: it stays with no key
      el.setAttribute("data-base", base);
    }
    el.setAttribute("data-key", `${scope} ${base}`);
  }
}

/**
 * Takes note of where the keyboard focus is inside `root`, before anything is built or moved, and returns the step that gives it back once `root` is drawn
 * again. The focus is given back by a key and by nothing else: to the node that carries the `data-key` the focused one carried (every control of a panel
 * drawn again has one, made of what it is for and of the id of its thing). With no key, with its thing gone or with two nodes of that key, the focus goes to
 * the panel's Close, from a field to `root` (`safePlace`), or where `instead` says.
 * @param {HTMLElement} root
 * @param {(key: string | null) => HTMLElement | null} [instead]
 * @returns {() => void}
 */
export function holdFocus(root, instead) {
  const active = /** @type {HTMLElement | null} */ (document.activeElement);
  if (!active || active === root || !root.contains(active)) return () => {};
  const key = active.getAttribute("data-key");
  const typing = ["INPUT", "TEXTAREA"].includes(active.tagName);
  const field = /** @type {HTMLInputElement} */ (active);
  const caret = typing ? { from: field.selectionStart, to: field.selectionEnd, value: field.value } : null;
  return () => {
    // the node itself when it stayed and is still for the same thing (a moved node loses the focus in a browser, so it is given back)
    let found = key !== null && root.contains(active) && active.getAttribute("data-key") === key ? active : null;
    if (!found && key !== null) {
      const same = focusables(root).filter((el) => el.getAttribute("data-key") === key);
      if (same.length === 1) found = same[0];
    }
    if (found && document.activeElement === found) return;
    (found || (instead && instead(key)) || safePlace(root, typing)).focus({ preventScroll: true });
    // a field built anew with the same text keeps the person's place in it (a field of a kind that has no selection has none to keep)
    const made = /** @type {HTMLInputElement | null} */ (found);
    if (made && caret && caret.from !== null && caret.to !== null && made.value === caret.value) made.setSelectionRange?.(caret.from, caret.to);
  };
}

/**
 * Runs `rebuild`, which replaces or reorders what is inside `root`, and keeps the keyboard focus where the person left it when it was inside (`holdFocus`).
 * @param {HTMLElement} root
 * @param {() => void} rebuild
 * @param {(key: string | null) => HTMLElement | null} [instead] where the focus goes when its key is gone, for a node whose place is not the panel's Close
 */
export function keepFocus(root, rebuild, instead) {
  const giveBack = holdFocus(root, instead);
  rebuild();
  giveBack();
}
