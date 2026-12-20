// @ts-check
// The Agents filter of the replay tab (UB-12c), drawn only for a project of more than 5 agents: a select-style button (the users icon, "Agents", the busts
// of the agents it shows, each 6 px over the one before, a chevron), its accessible name giving the count ("Agents, 5 of 12 shown"), and the library's
// dropdown menu floating under it: the top line "5 of 12 shown", the note "Up to 5 agents" at 5, and one row for each agent (a checkbox, the bust and the
// name as a plain label). At 5 checked the other rows are disabled. The filter chooses lanes only; it keeps nothing: `onChange` gets the agents to show.

import { h } from "../dom.js";
import { shownAgent } from "../format.js";
import { icon } from "../frame/icons.js";
import { avatarOf, setDisabled } from "./time-bar.js";
import { MAX_LANES, WORDS, shownWords } from "./replay-model.js";

/** @typedef {import("../office/art/character/appearance.js").Appearance} Look */

let counter = 0;

/**
 * @param {{ onChange: (shown: string[]) => void, agentLook?: (agent: string) => Look | undefined }} handlers
 */
export function createAgentsFilter({ onChange, agentLook }) {
  counter += 1;
  const menuId = `wb-blk-rp-menu-${counter}`;
  const faces = h("span", { class: "wb-blk-rp-faces", "aria-hidden": "true" });
  const button = h("button", { type: "button", class: "pui-input wb-blk-rp-agents-btn", "aria-haspopup": "true", "aria-expanded": "false", "aria-controls": menuId },
    icon("users", 16), h("span", { text: WORDS.agents }), faces, icon("chevron-down", 16));
  const top = h("strong");
  const note = h("p", { class: "wb-blk-rp-agents-note", text: WORDS.upTo });
  const list = h("ul", { class: "wb-blk-rp-agents-list", "aria-label": WORDS.agents });
  const menu = h("div", { class: "pui-dropdown wb-blk-rp-menu", id: menuId, role: "group", "aria-label": WORDS.agents, hidden: true },
    h("p", { class: "wb-blk-rp-agents-top", "aria-live": "polite" }, top), list);
  const el = h("div", { class: "wb-blk wb-blk-rp-agents" }, button, menu);

  /** @type {string[]} */
  let agents = [];
  /** @type {string[]} */
  let shown = [];
  /** @type {Map<string, HTMLInputElement>} */
  let boxes = new Map();
  let open = false;

  /** @param {boolean} next */
  function setOpen(next) {
    open = next;
    menu.hidden = !next;
    button.setAttribute("aria-expanded", next ? "true" : "false");
  }

  /** @param {boolean} [refocus] */
  const close = (refocus = true) => {
    if (!open) return;
    setOpen(false);
    if (refocus) button.focus({ preventScroll: true });
  };

  button.addEventListener("click", () => setOpen(!open));
  el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key === "Escape" && open) {
      event.stopPropagation();
      if (event.preventDefault) event.preventDefault();
      close(true);
    }
  });
  // the arrow keys move between the rows; Space checks or unchecks (the checkbox's own); Tab leaves the list
  list.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    const enabled = agents.map((a) => boxes.get(a)).filter((b) => b && !b.disabled);
    const at = enabled.indexOf(/** @type {HTMLInputElement} */ (document.activeElement));
    const step = event.key === "ArrowDown" ? 1 : -1;
    const next = enabled[at < 0 ? 0 : Math.min(enabled.length - 1, Math.max(0, at + step))];
    if (next) { if (event.preventDefault) event.preventDefault(); next.focus({ preventScroll: true }); }
  });
  el.addEventListener("focusout", (/** @type {FocusEvent} */ event) => {
    const next = /** @type {Node | null} */ (event.relatedTarget);
    if (next && !el.contains(next)) close(false);
  });

  function draw() {
    const full = shown.length >= MAX_LANES;
    const count = shownWords(shown.length, agents.length);
    button.setAttribute("aria-label", `${WORDS.agents}, ${count}`);
    faces.replaceChildren(...agents.filter((a) => shown.includes(a)).map((a) => avatarOf(agentLook, a)));
    top.textContent = count;
    if (full && !menu.contains(note)) menu.insertBefore(note, list);   // never moves the list, which may hold the focus
    if (!full && menu.contains(note)) note.remove();
    for (const agent of agents) {
      const box = /** @type {HTMLInputElement} */ (boxes.get(agent));
      box.checked = shown.includes(agent);
      setDisabled(box, full && !box.checked);
    }
  }

  /**
   * `agents`: every agent of the project, in the left list's order; `shown`: the agents whose lanes are drawn (at most 5).
   * @param {{ agents: string[], shown: string[] }} model
   */
  function set(model) {
    const changed = model.agents.join("\n") !== agents.join("\n");
    agents = [...model.agents];
    shown = model.agents.filter((a) => model.shown.includes(a)).slice(0, MAX_LANES);
    if (changed) {
      boxes = new Map();
      list.replaceChildren(...agents.map((agent) => {
        const box = /** @type {HTMLInputElement} */ (h("input", { type: "checkbox", class: "pui-checkbox" }));
        box.addEventListener("change", () => {
          const next = box.checked ? [...shown, agent] : shown.filter((a) => a !== agent);
          if (next.length > MAX_LANES) { box.checked = false; return; }
          shown = agents.filter((a) => next.includes(a));
          draw();
          onChange([...shown]);
        });
        boxes.set(agent, box);
        return h("li", {}, h("label", { class: "wb-blk-rp-arow" }, box, avatarOf(agentLook, agent), h("span", { class: "wb-blk-rp-alabel", text: shownAgent(agent) })));
      }));
    }
    draw();
  }

  return {
    el, set, button, menu, open: () => setOpen(true), close: () => close(false),
    /** The checkbox of an agent's row, or null. @param {string} agent */
    boxOf: (agent) => boxes.get(agent) || null,
  };
}
