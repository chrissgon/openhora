// @ts-check
// The mount of SCREEN-18, 19 and 20, the control room (`#/p/<id>/control`, `#/p/<id>/control/<tab>`; package C-8): the room stands in the building's
// frame (its wide drawer on a computer, the sheet at full on a phone, D-2), on the tab the route names. Each tab is its own built screen
// (`control_skills.js`, `control_costs.js`, `control_connections.js`), made once when its tab first opens and given the base's frame; the tab bar moves
// between them by replacing the route (`#/p/<id>/control/<tab>`), so that Close and Escape go back to the building in one step.
// The mount registers the reads of the open tab with the read cache (`reads.use`: `skills`; `costs` and `agents`, the same reads the chrome holds, so
// they are read once; `connections`), and the reads of its parts (`PART_READS` of the model: `imported-skills` and `interpreter-status`; `live` and
// `runs`; `config-read`, `chain-holding` and the service's `devices`), and lets the others go. It builds each tab's model with `models/control.js` and
// draws it; it reaches the service through no write: the room's only controls are its filters, its tabs, Copy, Try again, Pair a phone and Close. The
// runs' filters choose among the rows of the page the runs read gave (no read is made again for a filter).
// What the screens cannot draw from their model alone, the mount draws over the tab it drew (the plan's D-4, Q-1): the loading line under the tab bar
// before the tab's first answer; what a panel says (`models/panel-state.js`) when the tab cannot be drawn (never older data); and in each part
// whose read cannot draw (`parts` of the model): its loading line, its failure with Try again, or, for a route the service does not have, the one
// sentence `UNAVAILABLE` in place of the section's content, adding the section when the screen draws none for it. The Skills screen redraws itself
// when a filter changes or a skill opens; the mount draws again right after.

import { section, emptyBlock, stateParts } from "../../blocks/place-panel.js";
import { mutedPara } from "../../blocks/table.js";
import { loadingLine } from "../../blocks/spinner.js";
import { createScreen as createSkills } from "../../screens/control_skills.js";
import { createScreen as createCosts } from "../../screens/control_costs.js";
import { createScreen as createConnections } from "../../screens/control_connections.js";
import { NAME, agentHash, buildingHash, controlHash, CONTROL_TABS } from "../routes.js";
import { PLANNING, RECEPTION } from "../models/chrome.js";
import { LOADING, PART_READS, TAB_READS, costsModel, connectionsModel, skillsModel, tabState } from "../models/control.js";
import { openPair } from "./pair.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../routes.js").ControlTab} ControlTab
 * @typedef {import("../models/control.js").Part} Part
 * @typedef {import("../models/control.js").TabState} TabState
 * @typedef {import("../reads.js").ReadHandle} ReadHandle
 * @typedef {import("../../blocks/cells.js").AgentState} AgentState
 * @typedef {{ el: HTMLElement }} PanelLike
 * @typedef {{ tab: ControlTab, panel: PanelLike, draw: () => void, close: () => void }} Room
 */

/** The page's day, YYYY-MM-DD, on the page's clock (the costs read counts by the local day too). */
function today() {
  const d = new Date();
  const two = (/** @type {number} */ n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
}

/** Copy a command; false when the clipboard refused, so that the Copy button does not say Copied. @param {string} text */
async function copy(text) {
  const nav = typeof navigator === "undefined" ? null : navigator;
  try {
    if (!nav || !nav.clipboard) return false;
    await nav.clipboard.writeText(text);
    return true;
  } catch (e) {
    return false;
  }
}

/** The agents' states now, by service name, as the chrome's rail read them (an agent it does not hold is drawn idle). @param {MountContext} ctx */
function statesOf(ctx) {
  /** @type {Record<string, AgentState>} */
  const out = {};
  const rail = ctx.chrome && ctx.chrome.rail;
  for (const agent of (rail && Array.isArray(rail.agents) ? rail.agents : [])) out[String(agent.id)] = agent.state || "idle";
  return out;
}

/** The sections a tab panel holds, by their accessible name. @param {Element} panel @returns {Element[]} */
const sectionsOf = (panel) => Array.from(panel.children).filter((n) => n.tagName === "SECTION");

/**
 * Draw one part over the tab: its sentence in place of the section's content (its heading stays), or a new section with the sentence where the screen
 * drew none. A part still loading draws the loading line, one whose read failed the failure with Try again (`retry`).
 * @param {Element} panel @param {Part} part @param {() => void} [retry]
 */
export function coverPart(panel, part, retry) {
  const line = part.kind === "empty" ? emptyBlock(part.text) : part.kind === "loading" ? loadingLine(part.text)
    : part.kind === "error" ? stateParts({ kind: "failed", text: part.text, retry: part.retry !== false }, retry)[0] : mutedPara(part.text);
  const sections = sectionsOf(panel);
  const found = sections.find((s) => s.getAttribute("aria-label") === part.section);
  if (found) {
    const head = Array.from(found.children).find((n) => /^H[1-6]$/.test(n.tagName));
    // the heading's count goes with the content: nothing was read, so there is no number to give
    if (head) for (const count of Array.from(head.querySelectorAll(".pui-badge"))) count.remove();
    found.replaceChildren(...(head ? [head] : []), line);
    return;
  }
  if (!part.insert) return;
  const before = part.insert.before ? sections.find((s) => s.getAttribute("aria-label") === /** @type {{ before: string }} */ (part.insert).before) : null;
  panel.insertBefore(section(part.section, {}, line), before || null);
}

/**
 * Draw what the tab's screen cannot draw from its model (see the header): the loading line, the failure, or each part's sentence.
 * @param {PanelLike} room the screen's place panel @param {ControlTab} tab @param {TabState} state @param {Part[]} parts @param {() => void} retry
 */
export function cover(room, tab, state, parts, retry) {
  const panel = room.el.querySelector('[role="tabpanel"]');
  if (!panel) return;
  if (state) { panel.replaceChildren(...stateParts(state.kind === "loading" ? { ...state, text: LOADING[tab] } : state, retry)); return; }
  for (const part of parts) coverPart(panel, part, retry);
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  /** @type {string | null} */
  let project = null;
  /** @type {Map<string, ReadHandle>} the open tab's reads */
  let handles = new Map();
  /** @type {Map<string, ReadHandle>} the reads of the open tab's parts, by read name */
  let partHandles = new Map();
  /** @type {Partial<Record<"agent" | "model" | "billing" | "status", string>>} the runs' filters chosen */
  let chosen = {};
  /** @type {Partial<Record<ControlTab, Room>>} */
  const rooms = {};
  /** @type {Room | null} */
  let shown = null;
  /** @type {string | null} the skill opened last on the Skills tab: the note on what `auto` would choose names it */
  let opened = null;
  /** while the mount itself takes a room away (another tab, the route left), the room's closing is not the person's Close */
  let quiet = false;
  /** the person closed the room: nothing is drawn again until the route has left it */
  let left = false;
  /** @type {unknown[]} what the last drawing was made from */
  let drawn = [];

  const tabOf = (/** @type {MountContext} */ c) => /** @type {ControlTab} */ (c.route.tab && CONTROL_TABS.includes(/** @type {ControlTab} */ (c.route.tab)) ? c.route.tab : "skills");
  const states = () => [...handles.values()].map((h) => h.state());
  const partStates = () => Object.fromEntries([...partHandles].map(([name, h]) => [name, h.state()]));
  const retry = () => Promise.all([...handles.values(), ...partHandles.values()].filter((handle) => handle.state().error).map((handle) => handle.reload()));
  const onClose = () => { if (quiet) return; left = true; ctx.close(); };
  const onTab = (/** @type {string} */ tab) => { if (project && CONTROL_TABS.includes(/** @type {ControlTab} */ (tab))) ctx.replace(controlHash(project, /** @type {ControlTab} */ (tab))); };
  /** An agent's drawer: the cells name the planning agent the Reception, as the page does (agents REQ-85). @param {string} name */
  const agentHref = (name) => {
    if (!project) return "#";
    const id = name === RECEPTION.name ? PLANNING : name;
    return NAME.test(id) ? agentHash(project, id) : buildingHash(project);
  };

  /** Hold the reads of one tab of one project, and let the others go. @param {string} id @param {ControlTab} tab */
  function hold(id, tab) {
    const wanted = TAB_READS[tab];
    const next = new Map();
    for (const [name, handle] of handles) {
      if (project === id && wanted.includes(/** @type {any} */ (name))) next.set(name, handle);
      else handle.release();
    }
    for (const name of wanted) {
      if (!next.has(name)) next.set(name, ctx.reads.use({ project: id, read: name }, ctx.api[name], id));
    }
    const parts = PART_READS[tab];
    const nextParts = new Map();
    for (const [name, handle] of partHandles) {
      const kept = parts.find((p) => p.read === name);
      if (kept && (kept.service || project === id)) nextParts.set(name, handle);
      else handle.release();
    }
    for (const part of parts) {
      const fn = /** @type {Record<string, unknown>} */ (/** @type {unknown} */ (ctx.api))[part.fn];
      if (nextParts.has(part.read) || typeof fn !== "function") continue;     // a client with no such function: the part is a route the service lacks
      nextParts.set(part.read, part.service ? ctx.reads.use({ project: null, read: part.read }, /** @type {any} */ (fn))
        : ctx.reads.use({ project: id, read: part.read }, /** @type {any} */ (fn), id));
    }
    handles = next;
    partHandles = nextParts;
    if (project !== id) chosen = {};
    project = id;
  }

  /** The value of one held read, or null. @param {string} name */
  const valueOf = (name) => { const handle = handles.get(name); return handle ? /** @type {any} */ (handle.state().value ?? null) : null; };

  /** The room of a tab, made when it first opens. @param {ControlTab} tab @param {NonNullable<MountContext["frame"]>} frame @returns {Room} */
  function roomOf(tab, frame) {
    const made = rooms[tab];
    if (made) return made;
    const agentLook = ctx.agentLook;
    /** @type {Room} */
    let room;
    if (tab === "skills") {
      const again = () => { queueMicrotask(() => { if (shown === room) redraw(room); }); };   // after the screen's own redraw
      const screen = createSkills({ frame, agentLook, handlers: { onClose, onTab, onCopy: copy, agentHref,
        onFilter: () => again(), onToggle: (name, open) => { opened = open ? name : (opened === name ? null : opened); again(); } } });
      room = { tab, panel: screen.panel, close: () => screen.close(), draw() {
        const state = tabState(ctx.service, states());
        const { model, parts } = skillsModel({ skills: valueOf("skills"), opened, reads: partStates(), states: statesOf(ctx) });
        screen.set(model);
        cover(screen.panel, tab, state, parts, retry);
      } };
    } else if (tab === "costs") {
      const onFilter = (/** @type {"agent" | "model" | "billing" | "status"} */ name, /** @type {string} */ value) => {
        chosen = { ...chosen, [name]: value };
        queueMicrotask(() => { if (shown === room) redraw(room); });
      };
      const screen = createCosts({ frame, agentLook, handlers: { onClose, onTab, agentHref, onFilter } });
      room = { tab, panel: screen.panel, close: () => screen.close(), draw() {
        const state = tabState(ctx.service, states());
        const { model, parts } = costsModel({ costs: valueOf("costs"), agents: valueOf("agents"), states: statesOf(ctx), today: today(), reads: partStates(), chosen });
        screen.set(model);
        cover(screen.panel, tab, state, parts, retry);
      } };
    } else {
      const screen = createConnections({ frame, agentLook, handlers: { onClose, onTab, onCopy: copy, onPair: () => openPair() } });
      room = { tab, panel: screen.panel, close: () => screen.set({ connections: null }), draw() {
        const state = tabState(ctx.service, states());
        const { model, parts } = connectionsModel({ connections: valueOf("connections"), reads: partStates() });
        screen.set({ connections: model });
        cover(screen.panel, tab, state, parts, retry);
      } };
    }
    rooms[tab] = room;
    return room;
  }

  /**
   * Draw a room. A focus it held stays in it when the drawing takes its control away (a Try again that answered, or that failed again): on the new Try
   * again, else on its Close.
   * @param {NonNullable<typeof shown>} room
   */
  function redraw(room) {
    const at = /** @type {HTMLElement | null} */ (document.activeElement);
    const word = at && room.panel.el.contains(at) ? at.textContent || "" : null;
    room.draw();
    if (word === null) return;
    // the parts drawn over the tab come after the screen's own drawing, so the focus may stand on Close already: the new Try again takes it back
    const tried = ["Try again", "Loading..."];
    const again = tried.includes(word) ? Array.from(room.panel.el.querySelectorAll("button")).find((button) => tried.includes(button.textContent || "")) : null;
    if (!again && room.panel.el.contains(document.activeElement)) return;
    /** @type {HTMLElement | null} */ (again || room.panel.el.querySelector("[aria-label=Close]"))?.focus({ preventScroll: true });
  }

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    const frame = next.frame;
    const id = next.route.project;
    if (left || next.route.name !== "control" || !id || !frame) return;
    const tab = tabOf(next);
    if (id !== project || !shown || shown.tab !== tab) hold(id, tab);
    const room = roomOf(tab, frame);
    const made = [room, project, opened, next.service.state, next.service.message, JSON.stringify(chosen), JSON.stringify(statesOf(next)),
      ...[...handles.values(), ...partHandles.values()].flatMap((h) => { const s = h.state(); return [s.value, s.error, s.loaded]; })];
    if (shown === room && made.length === drawn.length && made.every((v, i) => v === drawn[i])) return;
    drawn = made;
    const before = shown;
    shown = room;
    redraw(room);                    // the new tab takes the drawer or the sheet first, so that the one it leaves closes without telling anyone
    if (before && before !== room) {
      quiet = true;
      try { before.close(); } finally { quiet = false; }
    }
  }

  function dispose() {
    quiet = true;
    try {
      if (shown) shown.close();
    } finally {
      quiet = false;
    }
    shown = null;
    for (const handle of [...handles.values(), ...partHandles.values()]) handle.release();
    handles = new Map();
    partHandles = new Map();
    project = null;
  }

  update(first);
  return { update, dispose };
}
