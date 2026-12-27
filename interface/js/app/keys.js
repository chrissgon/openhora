// @ts-check
// What a mount or the waiting panel does with a key on its own element. It stands alone so that both may read it (`app/waiting.js` imports no mount).

/**
 * Mark an Escape the screen's own block took (it closed its view and told the mount) as handled, so that the shell's key handler does not close a second
 * layer with the same press: the listener stands after the block's on the same element.
 * @param {HTMLElement} el
 */
export function keepEscape(el) {
  el.addEventListener("keydown", (/** @type {{ key?: string, preventDefault?: () => void }} */ event) => {
    if (event && event.key === "Escape" && typeof event.preventDefault === "function") event.preventDefault();
  });
}
