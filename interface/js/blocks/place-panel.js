// @ts-check
// The place panels' shell (UB-18): the right drawer on a computer and the bottom sheet on the phone, with its head (the title, cut with an ellipsis and
// whole in a tooltip, "Back to <opener>" when it was opened from another panel, Close), its body of plain titled sections and an optional fixed foot;
// and the parts every place panel is made of: a section, a key and value list, a command to copy, what leaves this machine, a failed read, an empty
// block, a link button, a note. It draws and calls its handlers: it sends nothing, reads nothing and holds nothing. Every word that came from data is set
// as text.

import { h } from "../dom.js";
import { READ_FAILED } from "../format.js";
import { icon } from "../frame/icons.js";
import { syncChildren, holdFocus } from "./children.js";
import { spinner, loadingLine, heedRetry } from "./spinner.js";
import { scrollIn } from "./scroll-in.js";

/** @typedef {HTMLElement | null | undefined | false} Part */
/** @typedef {"success" | "error" | "warn" | "theme" | "muted"} Tone */

/**
 * What a place panel shows: its title (its data: a platform, a source id, a room, or the place's word), the region's name, "Back to <back>" when it was
 * opened from another panel, the head's write controls (drawn only when the page's permissions allow them), the body's parts and the fixed foot.
 * `cut`: the title is longer than its line, so it takes the focus and shows whole in the tooltip. `sheet`: the phone's bottom sheet at half or full.
 * `under`: what stands between the head and the body and does not scroll (the reminders' tabs). `of`: the project of what is drawn, where two projects
 * can have the same title. A panel drawn again for the same title, name, `back` and `of` stays where it was scrolled. `heed`: the lines of the body that answer
 * a press (a refusal), each with the key of its row in `data-heed` where two can say the same: a new one is brought into view.
 * @typedef {{ title: string, name: string, back?: string | null, cut?: boolean, actions?: HTMLElement[], under?: Part, body: Part[], of?: string | null, heed?: Part | Part[], foot?: Part, sheet?: "half" | "full" | null }} PanelView
 */

let counter = 0;

/**
 * @param {{ onClose: () => void, onBack?: () => void, onGrip?: () => void, id?: string }} handlers
 */
export function createPlacePanel({ onClose, onBack, onGrip, id }) {
  counter += 1;
  const tipId = `wb-blk-pl-tip-${counter}`;
  const el = h("section", { class: "wb-blk pui-card wb-blk-drawer wb-blk-pl", role: "region", ...(id ? { id } : {}) });
  /** @type {string | null} */
  let back = null;
  // Escape goes back to the opener first, then closes the drawer
  el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "Escape") return;
    if (back && onBack) onBack(); else onClose();
  });

  // the head's parts are made once: a re-render never takes the focused Close or Back button out of the page
  const close = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Close", title: "Close", "data-key": "close" }, icon("x", 16));
  close.addEventListener("click", () => onClose());
  const backText = h("span", { class: "wb-blk-pl-back-t" });
  const backBtn = h("button", { class: "pui-btn pui-link pui-surface wb-blk-pl-back", type: "button", "data-key": "back" }, icon("arrow-left", 16), backText);
  backBtn.addEventListener("click", () => { if (onBack) onBack(); });
  const title = h("h2", { class: "wb-blk-t-title wb-blk-pl-title", "data-key": "title" });
  const tip = h("span", { class: "pui-tooltip wb-blk-pl-tip", role: "tooltip", id: tipId, hidden: true });
  const titleWrap = h("span", { class: "wb-blk-pl-tipwrap" }, title);
  const gap = h("span", { class: "wb-blk-head-gap" });
  const backRow = h("div", { class: "wb-blk-pl-backrow" });
  const head = h("div", { class: "pui-card-header wb-blk-card-head wb-blk-pl-head" });
  const grip = h("button", { class: "pui-btn pui-link pui-surface wb-blk-pl-grip", type: "button", "data-key": "size" }, h("span", { class: "wb-blk-pl-grip-bar" }));
  grip.addEventListener("click", () => { if (onGrip) onGrip(); });

  /** @param {boolean} shown */
  const showTip = (shown) => { tip.hidden = !shown; };
  /** @param {HTMLElement} node */
  const keyboardFocus = (node) => {
    try { return typeof node.matches !== "function" || node.matches(":focus-visible"); } catch { return true; }
  };
  title.addEventListener("mouseenter", () => { if (title.getAttribute("tabindex") !== null) showTip(true); });
  title.addEventListener("mouseleave", () => { if (document.activeElement !== title || !keyboardFocus(title)) showTip(false); });
  title.addEventListener("focus", () => { if (keyboardFocus(title)) showTip(true); });
  title.addEventListener("blur", () => showTip(false));
  // Escape with the tooltip shown closes the tooltip only
  title.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key === "Escape" && !tip.hidden) { showTip(false); event.stopPropagation(); }
  });

  /** @type {{ of: string, body: HTMLElement } | null} the body drawn last and what it was of */
  let drawn = null;
  /** @type {Set<string>} the answering lines drawn last, each with what it was of */
  let heeded = new Set();

  /** @param {PanelView} view */
  function set(view) {
    const of = JSON.stringify([view.title, view.name, view.back || null, view.of || null]);
    const at = drawn && drawn.of === of ? drawn.body.scrollTop || 0 : 0;      // read before anything moves out of the old body
    const giveBack = holdFocus(el);   // before the body is built: a node the view keeps (a form) is moved into it, and a moved node loses the focus
    back = view.back || null;
    const sheet = view.sheet || null;
    el.setAttribute("class", sheet ? "wb-blk pui-card wb-blk-pl wb-blk-pl-sheet" : "wb-blk pui-card wb-blk-drawer wb-blk-pl");
    el.setAttribute("aria-label", sheet ? `${view.name}, ${sheet}` : view.name);
    const size = `Panel size, ${sheet || "half"}`;
    grip.setAttribute("aria-label", size);
    grip.setAttribute("title", size);

    title.textContent = view.title;
    title.setAttribute("title", view.title);
    tip.textContent = view.title;
    if (view.cut) {
      title.setAttribute("tabindex", "0");
      title.setAttribute("aria-describedby", tipId);
      syncChildren(titleWrap, [title, tip]);
    } else {
      title.removeAttribute("tabindex");
      title.removeAttribute("aria-describedby");
      showTip(false);
      syncChildren(titleWrap, [title]);
    }
    const actions = view.actions || [];
    if (back) {
      backText.textContent = `Back to ${back}`;
      syncChildren(backRow, [backBtn, gap, close]);
      head.classList.add("is-stacked");
      syncChildren(head, [backRow, titleWrap, ...actions]);
    } else {
      head.classList.remove("is-stacked");
      syncChildren(head, [titleWrap, gap, ...actions, close]);
    }
    const body = h("div", { class: "pui-card-content wb-blk-pl-body" }, ...view.body.filter(Boolean));
    const parts = [...(sheet ? [grip] : []), head, ...(view.under ? [view.under] : []), body];
    if (view.foot) parts.push(view.foot);
    syncChildren(el, parts);
    if (at) body.scrollTop = at;
    drawn = { of, body };
    giveBack();
    const lines = /** @type {HTMLElement[]} */ ([view.heed].flat().filter(Boolean));
    const said = lines.map((node) => JSON.stringify([of, node.getAttribute("data-heed"), node.textContent]));
    const fresh = lines.find((_, i) => !heeded.has(said[i]));
    heeded = new Set(said);
    if (fresh) scrollIn(fresh);
  }

  /** Move the focus into the panel, as a panel the person opens takes it: on "Back to <opener>" when the panel has one, else on Close. */
  function focus() {
    (back ? backBtn : close).focus({ preventScroll: true });
  }
  return { el, set, focus };
}

// --- the parts --------------------------------------------------------------------------------------------------------------------

/**
 * A section of a panel: its title with the count right after it, a muted line saying what it holds, then its rows.
 * @param {string} title
 * @param {{ count?: string | number | HTMLElement | null, note?: string | null, tone?: "theme" | "muted" }} options `count` may be a badge the caller updates
 * @param {...Part} children
 */
export function section(title, { count = null, note = null, tone = "theme" }, ...children) {
  const mark = count === null || count === undefined ? null
    : typeof count === "object" ? count : h("span", { class: `pui-badge pui-soft pui-${tone} pui-rounded-full`, text: String(count) });
  const head = h("h3", { class: "wb-blk-pl-sect-h" }, h("span", { class: "wb-blk-t-section", text: title }), mark);
  return h("section", { class: "wb-blk-pl-sect", "aria-label": title }, head,
    note ? h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-note", text: note }) : null, ...children);
}

/**
 * A key and value list; a value given as text is cut with an ellipsis and whole in its title.
 * @param {Array<[string, string | HTMLElement]>} rows
 */
export function kv(rows) {
  return h("dl", { class: "wb-blk-pl-kv" }, ...rows.flatMap(([key, value]) => [
    h("dt", { text: key }),
    typeof value === "string" ? h("dd", { title: value, text: value }) : h("dd", {}, value),
  ]));
}

/**
 * A badge of the library in one tone.
 * @param {string} word
 * @param {Tone} tone
 */
export function badge(word, tone) {
  return h("span", { class: `pui-badge pui-soft pui-${tone}`, text: word });
}

/**
 * A button of the library: outline (the default), solid in the theme, or a link.
 * @param {string} word
 * @param {(() => void) | undefined} onPress
 * `key` says what the button is for and of which thing (`keepFocus`); a `name` that holds the thing's id serves as one. With neither it has no key.
 * With `busy` (its in-flight words, such as "Adding...") the button reads them with the small spinner, is disabled and is marked `aria-busy`.
 * @param {{ kind?: "outline" | "solid" | "link", glyph?: string, name?: string, disabled?: boolean, cls?: string, busy?: string | null, key?: string }} [options]
 */
export function button(word, onPress, { kind = "outline", glyph, name, disabled = false, cls = "", busy = null, key } = {}) {
  const look = kind === "solid" ? "pui-btn pui-solid pui-theme" : kind === "link" ? "pui-btn pui-link pui-surface" : "pui-btn pui-outline pui-surface";
  const node = h("button", { class: `${look}${cls ? ` ${cls}` : ""}`, type: "button", "aria-label": name, "data-key": key || name || null, "aria-busy": busy ? "true" : null, disabled: disabled || Boolean(busy) },
    busy ? spinner(12) : glyph ? icon(glyph, 16) : null, h("span", { text: busy || word }));
  if (onPress) node.addEventListener("click", () => onPress());
  return node;
}

/**
 * A link that opens another screen: a library link button with the arrow before its words.
 * @param {string} word
 * @param {(() => void) | undefined} onPress
 */
export function linkButton(word, onPress) {
  return button(word, onPress, { kind: "link", glyph: "arrow-right", cls: "wb-blk-pl-link", key: `open ${word}` });
}

/** The time "Copied" stays on a Copy button, in milliseconds. */
export const COPIED_MS = 2000;

/**
 * A command to copy: the runtime's ready string, shown whole and wrapping; Copy, then "Copied" for 2 seconds. `onCopy` copies the text (the screen
 * owns the clipboard) and answers false when it could not; `copied` draws the button as just pressed.
 * @param {string} label
 * @param {string} text
 * @param {{ onCopy?: (text: string) => unknown, copied?: boolean, name?: string, key?: string }} [options]
 */
export function command(label, text, { onCopy, copied = false, name, key } = {}) {
  const copyName = name || `Copy: ${label}`;
  const copy = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-pl-copy", type: "button", "data-key": key || copyName });
  /** @type {ReturnType<typeof setTimeout> | null} */
  let timer = null;
  /** @param {boolean} done */
  const show = (done) => {
    copy.replaceChildren(...(done ? [icon("check", 12), h("span", { text: "Copied" })] : [h("span", { text: "Copy" })]));
    copy.setAttribute("aria-label", done ? "Copied" : copyName);
  };
  show(copied);
  copy.addEventListener("click", () => {
    Promise.resolve(onCopy ? onCopy(text) : undefined).then((result) => {
      if (result === false) return;
      show(true);
      if (timer) clearTimeout(timer);
      timer = setTimeout(() => { timer = null; show(false); }, COPIED_MS);
    });
  });
  return h("div", { class: "wb-blk-pl-cmd" }, label ? h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: label }) : null,
    h("div", { class: "wb-blk-pl-command" }, h("code", { class: "wb-blk-t-code wb-blk-pl-code", text }), copy));
}

/**
 * What leaves this machine: the runtime's fixed text, as two bulleted lists.
 * @param {string[]} leave
 * @param {string[]} never
 */
export function leaves(leave, never) {
  const list = (/** @type {string[]} */ items) => h("ul", { class: "wb-blk-pl-bullets" }, ...items.map((t) => h("li", { text: t })));
  return section("What leaves the platform", {},
    h("p", { class: "wb-blk-pl-sub", text: "Leaves" }), list(leave),
    h("p", { class: "wb-blk-pl-sub", text: "Never leaves" }), list(never));
}

/**
 * A note in the warning tone (the triangle) or the error tone (the circle), with optional parts after its text.
 * @param {"warn" | "error"} tone
 * @param {string} text
 * @param {...Part} extra
 */
export function note(tone, text, ...extra) {
  return h("div", { class: `wb-blk-note pui-soft pui-${tone}`, ...(tone === "error" ? { role: "alert" } : {}) },
    icon(tone === "error" ? "circle-alert" : "triangle-alert", 16), h("span", { class: "wb-blk-note-text", text }), ...extra);
}

/**
 * A read that failed: the failure notice with the service's message, else READ_FAILED of `format.js`, and Try again. Nothing is drawn from old data.
 * @param {string | null | undefined} message
 * @param {(() => void) | undefined} onRetry
 * @param {string} [of] the thing whose read it asks again, where one panel serves more than one
 */
export function failure(message, onRetry, of = "") {
  const again = button("Try again", undefined, { key: `again ${of}` });
  heedRetry(again, onRetry);
  return h("div", { class: "wb-blk-tfail" }, note("error", message || READ_FAILED), again);
}

/**
 * What a panel says in place of its content (`app/models/panel-state.js`): the loading line; the failure with Try again when asking again may help; the
 * soft note of a project that cannot be read or waits; a plain box for what is not there. Each is told to a screen reader when it is put in the page.
 * @param {{ kind: string, text: string, retry: boolean }} state @param {(() => void) | undefined} onRetry
 * @returns {HTMLElement[]}
 */
export function stateParts({ kind, text, retry }, onRetry) {
  if (kind === "loading") return [loadingLine(text)];
  if (kind === "closed") return [h("div", { class: "wb-blk-note pui-soft pui-warn", role: "status" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text }))];
  if (kind === "gone" || kind === "newer") return [emptyBlock(text)];
  return [retry ? failure(text, onRetry) : note("error", text)];
}

/**
 * The empty block: a dashed box with one muted sentence, and optional parts under it.
 * @param {string} text
 * @param {...Part} extra
 */
export function emptyBlock(text, ...extra) {
  return h("div", { class: "wb-blk-pl-empty", role: "status" }, h("span", { text }), ...extra);
}

/**
 * A paragraph of the panel; `cls` adds a tone (wb-blk-pl-warn, wb-blk-pl-err).
 * @param {string} text
 * @param {string} [cls]
 */
export function para(text, cls = "") {
  return h("p", { class: `wb-blk-pl-para${cls ? ` ${cls}` : ""}`, text });
}

/**
 * A line with a muted icon before its words.
 * @param {string} glyph
 * @param {string} text
 */
export function line(glyph, text) {
  const mark = icon(glyph, 16);
  mark.classList.add("wb-blk-t-muted");
  return h("p", { class: "wb-blk-pl-line" }, mark, h("span", { text }));
}

/**
 * A status line above a list ("Source added: launch-plan."), with an optional control after it.
 * @param {string} text
 * @param {...Part} extra
 */
export function statusLine(text, ...extra) {
  return h("p", { class: "wb-blk-pl-status", role: "status" }, h("span", { text }), ...extra);
}

/** A key with the project of its thing before it, where the model names one (ids are numbered in each project). @param {string | null | undefined} project @param {string} key */
export const ofProject = (project, key) => (project ? `${project} ${key}` : key);

/**
 * A field of a form: its label, the control, its help line, its error in the error ink and a count, each when given.
 * `of`: the project the field writes in: the same field of another project is another one, so the focus is never carried from one to the other.
 * @param {{ label: string | null, control: HTMLElement, help?: string | null, error?: string | null, count?: string | null, info?: string | null, id: string, of?: string | null }} spec
 */
export function field({ label, control, help = null, error = null, count = null, info = null, id, of = null }) {
  control.setAttribute("id", id);
  if (control.getAttribute("data-key") === null) control.setAttribute("data-key", ofProject(of, id));
  if (error) control.setAttribute("aria-invalid", "true");
  const described = [help ? `${id}-help` : null, error ? `${id}-err` : null].filter(Boolean).join(" ");
  if (described) control.setAttribute("aria-describedby", described);
  const tipMark = info ? h("span", { class: "wb-blk-pl-info", role: "img", tabindex: "0", "data-key": `about ${id}`, "aria-label": info, title: info }, icon("info", 14)) : null;
  return h("div", { class: `pui-field-group wb-blk-pl-fld${error ? " is-invalid" : ""}` },
    label ? h("label", { class: "wb-blk-pl-label", for: id }, h("span", { text: label }), tipMark) : null,
    control,
    help ? h("span", { class: "wb-blk-pl-help", id: `${id}-help`, text: help }) : null,
    error ? h("span", { class: "wb-blk-pl-error", id: `${id}-err`, text: error }) : null,
    count ? h("span", { class: "wb-blk-pl-count", text: count }) : null);
}

/**
 * The fixed foot of a panel: a muted count at the left (or nothing) and the action at the right.
 * @param {string | null} status
 * @param {HTMLElement} action
 */
export function foot(status, action) {
  return h("div", { class: `wb-blk-pl-foot${status ? "" : " is-end"}` }, status ? h("span", { class: "wb-blk-t-small", role: "status", text: status }) : null, action);
}

/**
 * A row that opens and closes what is under it (About reminders, Removed <n>): the button says whether it is open, and the body is hidden when closed.
 * The open state is the page's own: it is kept in the element, never sent.
 * @param {string} word
 * @param {number | null} count
 * @param {boolean} open
 * @param {...Part} children
 */
export function disclosure(word, count, open, ...children) {
  const chevron = h("span", { class: "wb-blk-pl-chev" });
  const toggle = h("button", { class: "pui-btn pui-link pui-surface wb-blk-pl-about-btn", type: "button", "data-key": `disclose ${word}` },
    h("span", { class: "wb-blk-pl-about-w" }, h("span", { text: word }), count === null ? null : h("span", { class: "pui-badge pui-soft pui-theme pui-rounded-full", text: String(count) })), chevron);
  const body = h("div", { class: "wb-blk-pl-about-body" }, ...children);
  /** @param {boolean} shown */
  const show = (shown) => {
    toggle.setAttribute("aria-expanded", shown ? "true" : "false");
    body.hidden = !shown;
    chevron.replaceChildren(icon(shown ? "chevron-up" : "chevron-down", 16));
  };
  show(open);
  toggle.addEventListener("click", () => show(toggle.getAttribute("aria-expanded") !== "true"));
  return h("div", { class: "wb-blk-pl-about" }, toggle, body);
}
