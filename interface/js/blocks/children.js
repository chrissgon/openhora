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

/** Whether a node may be given the focus by its place alone: never a button or an input, which decide, send or start. */
const byPlace = (/** @type {HTMLElement} */ el) => el.getAttribute("role") === "tab" || !["BUTTON", "INPUT"].includes(el.tagName);

/** What an element says of itself. */
const ownName = (/** @type {Element} */ el) => el.getAttribute("aria-label") || el.getAttribute("name") || el.getAttribute("id") || el.getAttribute("href") || el.textContent || "";

/** The heading a section or a panel starts with, or nothing. @param {Element} el */
function headingOf(el) {
  const found = el.querySelector("h2") || el.querySelector("h3");
  return (found && found.textContent) || "";
}

/**
 * What a button or an input with no key is for: its own name, with what stands around it: the names of the regions it is in, the whole text of its row and
 * the headings of its sections and panel. A node of another row or another thing never reads the same.
 * @param {HTMLElement} el @param {HTMLElement} root
 */
function purposeOf(el, root) {
  const parts = [el.tagName, ownName(el)];
  for (let at = el.parentElement; at && at !== root; at = at.parentElement) {
    const label = at.getAttribute("aria-label");
    if (label) parts.push(label);
    if (["LI", "TR", "ARTICLE"].includes(at.tagName)) parts.push(at.textContent || "");
    if (at.tagName === "SECTION") parts.push(headingOf(at));
  }
  parts.push(root.getAttribute("aria-label") || "", headingOf(root));
  return JSON.stringify(parts);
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
 * Gives every node of `root` that can take the focus and has no key one that says what it is for: the thing drawn (`scope`: a task, a decision) and the node's
 * own name. Called inside a `keepFocus` rebuild, so that a button of the same thing is found again and a button of another never is.
 * @param {HTMLElement} root @param {string} scope
 */
export function stampKeys(root, scope) {
  for (const el of focusables(root)) {
    if (el.getAttribute("data-key") !== null) continue;
    const name = el.getAttribute("data-word") || el.getAttribute("data-verdict") || el.getAttribute("aria-label") || el.getAttribute("id") || el.getAttribute("href") || el.textContent;
    el.setAttribute("data-key", `${scope} ${el.tagName} ${name}`);
  }
}

/**
 * Runs `rebuild`, which replaces or reorders what is inside `root`, and keeps the keyboard focus where the person left it when it was inside: on the same node
 * when the rebuild kept it; else on the new node with the same `data-key` (a block puts on what it rebuilds a key that says what the node is for, with the
 * thing it acts on). A button or an input with no key is found by what it is for (`purposeOf`), when one node before and one after read the same; any other
 * node with no key (a link, a tab, a text area) by its place. A button is never found by its place, so that a second Enter cannot press what belongs to
 * something else: the focus then goes to the panel's Close, or to `root`.
 * @param {HTMLElement} root
 * @param {() => void} rebuild
 */
export function keepFocus(root, rebuild) {
  const active = /** @type {HTMLElement | null} */ (document.activeElement);
  const before = active && root.contains(active) ? focusables(root) : [];
  const at = active ? before.indexOf(active) : -1;
  const key = at >= 0 && active ? active.getAttribute("data-key") : null;
  const reads = (/** @type {HTMLElement[]} */ nodes, /** @type {string} */ purpose) => nodes.filter((el) => el.getAttribute("data-key") === null && !byPlace(el) && purposeOf(el, root) === purpose);
  const mark = at >= 0 && active && key === null && !byPlace(active) ? purposeOf(active, root) : null;
  const alone = mark !== null && reads(before, mark).length === 1;
  rebuild();
  if (at < 0 || !active) return;
  if (root.contains(active)) {   // kept by the rebuild: a moved node loses the focus in a browser, so it is given back
    if (document.activeElement !== active) active.focus({ preventScroll: true });
    return;
  }
  const now = focusables(root);
  const same = alone && mark !== null ? reads(now, mark) : [];
  const found = key !== null ? now.find((el) => el.getAttribute("data-key") === key)
    : mark !== null ? (same.length === 1 ? same[0] : undefined) : now[at] && byPlace(now[at]) ? now[at] : undefined;
  (found || safePlace(root, ["INPUT", "TEXTAREA"].includes(active.tagName))).focus({ preventScroll: true });
}
