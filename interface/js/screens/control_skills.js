// @ts-check
// SCREEN-18, the Control room's Skills tab (boards s18-c and s18-p): the building's chrome, and over it the Control room as a place panel (UB-18), 700 px wide
// at the right on a computer and in the phone's bottom sheet at full. Under its head the tabs Skills, Costs and Connections; the Skills tab's body holds three
// sections: Skills (the note on what `auto` would choose, the filters, the legend of the three bands, the skills table whose skill rows open a row for each
// model, the proof-checks notice: UB-10), Imported (the imported skills' table, what holds the skill and its commands with Copy) and Interpreter (its status,
// routes and retention, its bands per model, route and language, what leaves this machine, the profiles that hold the group, the command).
// The screen draws the model it is given and calls its handlers: it reads nothing, sends nothing and stores nothing. The filters and the open skill rows are
// the page's own state, kept in this module while it lives.

import { h } from "../dom.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";
import { createPlacePanel, section, command, emptyBlock } from "../blocks/place-panel.js";
import { toolbar, selectField, searchField, legend, tableBox, proofNotice, keyValues, skillName, modelName } from "../blocks/table.js";
import { badge, agentCell, noFigure, price } from "../blocks/cells.js";
import { cutValue } from "../blocks/tip.js";

/**
 * @typedef {"reliable" | "watch" | "needs a test"} Band
 * @typedef {"success" | "muted" | "error" | "warn" | "theme"} Tone
 * @typedef {import("./frame.js").Backdrop} Backdrop
 * @typedef {import("./frame.js").LookOf} LookOf
 * @typedef {import("./frame.js").FrameHandlers} FrameHandlers
 */

/**
 * One model of a skill: its band on that model and why, the pessimistic score and the mean (null: no run measured it), the runs, where the evidence comes
 * from, the price (its words) and the expected cost (null: no price is known). `marks` are "recommended" and "auto".
 * @typedef {{ model: string, marks?: string[], band: Band, cause: string, score: string | null, mean: string | null, runs: string, evidence: string,
 *   price: string, cost: string | null }} ModelRow
 */
/**
 * A skill in scope: its version, its area, the best band of its models, and its models.
 * @typedef {{ name: string, version: string, area: string, band: Band, models: ModelRow[] }} SkillRow
 */
/**
 * An imported skill: where it came from, its step and audit, its keys, area and owner, its band on the person's machine with its marks, what holds it, and
 * the command that tests it and the next command.
 * @typedef {{ name: string, origin: string, commit: string, step: string, audit: { word: string, tone: Tone }, keys: string, area: string,
 *   owner: { name: string, state: import("../blocks/cells.js").AgentState }, band: { model: string, band: Band, marks: string[] }, held: string[],
 *   command: string, next: string }} ImportedSkill
 */
/**
 * The interpreter: its status, its two routes with what each provider keeps, its bands, what leaves this machine, the profiles that hold `interpret`, the
 * sentence that says how it is turned on, and its command.
 * @typedef {{ status: { word: string, tone: Tone, language: string }, daily: { model: string, provider: string, retention: string },
 *   fallback: { model: string, provider: string, retention: string }, bands: { model: string, route: string, language: string, band: string, tone: Tone }[],
 *   leaves: string[], profiles: [string, string][], turnOn: string, command: string }} Interpreter
 */
/**
 * What the Skills tab draws. `choice`: the note on what `auto` would choose for a skill and the recommended model. `open`: the skills whose model rows are
 * shown when the screen is first drawn. `areas`: the areas the Area filter offers.
 * @typedef {{ skills: SkillRow[], areas: string[], open?: string[], choice?: { skill: string, auto: string, recommended: string } | null,
 *   checks: { measurement: string, image: string }, imported: ImportedSkill[], importCommand?: string | null, interpreter: Interpreter }} SkillsModel
 */
/**
 * The screen's own handlers. `onTab` is called with "skills", "costs" or "connections"; `onCopy` copies a command (false when it could not);
 * `agentHref` gives the hash link of an agent's drawer.
 * @typedef {{ onClose?: () => void, onTab?: (tab: string) => void, onToggle?: (skill: string, open: boolean) => void,
 *   onFilter?: (filters: Filters) => void, onCopy?: (text: string) => unknown, agentHref?: (agent: string) => string }} ScreenHandlers
 * @typedef {{ area: string, band: string, query: string }} Filters
 */

/** The three tabs of the Control room, in order: [key, word]. */
export const TABS = Object.freeze(/** @type {const} */ ([["skills", "Skills"], ["costs", "Costs"], ["connections", "Connections"]]));
/** The words of the two filters that keep every skill. */
export const ALL_AREAS = "All areas";
export const ALL_BANDS = "All bands";
/** The bands, in the order the legend and the Band filter give them, with the tone of each badge. */
export const BANDS = Object.freeze(/** @type {Band[]} */ (["reliable", "watch", "needs a test"]));
const BAND_TONES = /** @type {Record<Band, Tone>} */ ({ reliable: "success", watch: "muted", "needs a test": "error" });

const SKILL_COLUMNS = [
  { head: "Skill or model" }, { head: "Version" }, { head: "Area" }, { head: "Band" }, { head: "Cause" }, { head: "Score", num: true }, { head: "Mean", num: true },
  { head: "Runs", num: true }, { head: "Evidence" }, { head: "Price" }, { head: "Expected cost", num: true },
];
const IMPORTED_COLUMNS = [{ head: "Skill" }, { head: "Origin" }, { head: "Commit" }, { head: "Step" }, { head: "Audit" }, { head: "Keys" }, { head: "Area" },
  { head: "Owner" }, { head: "Band" }];
const INTERPRETER_COLUMNS = [{ head: "Model" }, { head: "Route" }, { head: "Language" }, { head: "Band" }];

/** @param {Band} word */
const band = (word) => badge(word, BAND_TONES[word] || "muted");

/**
 * The skills the filters keep: the area and the best band match when they are set, and the name holds the search's words (case ignored).
 * @param {SkillRow[]} skills
 * @param {Filters} filters
 */
export function visibleSkills(skills, { area, band: wanted, query }) {
  const words = query.trim().toLowerCase();
  return skills.filter((s) => (area === ALL_AREAS || s.area === area) && (wanted === ALL_BANDS || s.band === wanted) && (!words || s.name.toLowerCase().includes(words)));
}

/**
 * The table's rows: each skill, then a row for each of its models when it is open.
 * @param {SkillRow[]} skills
 * @param {Set<string>} open
 * @param {(name: string) => void} onToggle
 * @returns {import("../blocks/table.js").Row[]}
 */
export function skillRows(skills, open, onToggle) {
  const blanks = () => Array.from({ length: SKILL_COLUMNS.length - 4 }, () => null);
  return skills.flatMap((s) => {
    const expanded = open.has(s.name);
    const head = { kind: /** @type {const} */ ("skill"), cells: [skillName(s.name, { expanded, onToggle }), s.version, s.area, band(s.band), ...blanks()] };
    if (!expanded) return [head];
    return [head, ...s.models.map((m) => ({
      kind: /** @type {const} */ ("model"),
      cells: [modelName(cutValue(m.model, { size: "l", code: true }), m.marks || []), null, null, band(m.band), cutValue(m.cause, { size: "m" }),
        m.score ?? noFigure("no run measured it yet"), m.mean ?? noFigure("no run measured it yet"), m.runs, m.evidence, price(m.price, { size: "s" }),
        m.cost ?? noFigure("no price is known for this model")],
    }))];
  });
}

/** A line with words in the code face among plain ones. @param {string} cls @param {...(string | { code: string })} parts */
function line(cls, ...parts) {
  return h("p", { class: cls }, ...parts.map((p) => (typeof p === "string" ? p : h("code", { class: "wb-scr-18-code", text: p.code }))));
}

/** A bulleted list; an item given as a pair starts with its name in bold. @param {(string | [string, string])[]} items */
function bullets(items) {
  return h("ul", { class: "wb-scr-18-list" }, ...items.map((item) => (typeof item === "string" ? h("li", { text: item })
    : h("li", {}, h("b", { text: item[0] }), `: ${item[1]}`))));
}

/** A small muted heading inside a section. @param {string} text */
const sub = (text) => h("p", { class: "wb-scr-18-sub", text });
/** Words after a value, muted. @param {string} text */
const after = (text) => h("span", { class: "wb-scr-18-muted", text });

/**
 * The tab bar under the panel's head: Skills, Costs, Connections. The open tab is the one Tab stop; the arrow keys, Home and End move among them and open
 * the tab they reach, as a click does.
 * @param {string} current
 * @param {(tab: string) => void} onTab
 */
function tabBar(current, onTab) {
  const keys = TABS.map(([key]) => /** @type {string} */ (key));
  const tabs = TABS.map(([key, word]) => {
    const on = key === current;
    const tab = h("button", { class: "pui-btn pui-link pui-surface wb-scr-18-tab", type: "button", role: "tab", "aria-selected": on ? "true" : "false",
      "aria-current": on ? "page" : null, tabindex: on ? "0" : "-1", "data-tab": key, text: word });
    tab.addEventListener("click", () => onTab(key));
    return tab;
  });
  const bar = h("div", { class: "wb-scr-18-tabs", role: "tablist", "aria-label": "Control room" }, ...tabs);
  bar.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    const at = keys.indexOf(current);
    const to = event.key === "ArrowRight" ? (at + 1) % keys.length : event.key === "ArrowLeft" ? (at + keys.length - 1) % keys.length
      : event.key === "Home" ? 0 : event.key === "End" ? keys.length - 1 : -1;
    if (to < 0) return;
    event.preventDefault();
    tabs[to].focus();
    onTab(keys[to]);
  });
  return bar;
}

/**
 * SCREEN-18. `options.layout` picks the computer frame (the panel in the overlay's wide place) or the phone frame (the panel in the sheet, at full). The
 * frame is returned for the caller to dress its chrome (on a computer, the toasts stand beside the open drawer: `shifted`).
 * @param {{ layout: "desk" | "phone", backdrop: Backdrop, handlers?: ScreenHandlers & { frame?: FrameHandlers }, agentLook?: LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  const { onClose = () => {}, onTab = () => {}, onToggle, onFilter, onCopy, agentHref = () => "#" } = handlers;
  const panel = createPlacePanel({ onClose });
  const tabs = tabBar("skills", onTab);

  /** @type {SkillsModel | null} */
  let model = null;
  /** @type {Filters} */
  const filters = { area: ALL_AREAS, band: ALL_BANDS, query: "" };
  /** @type {Set<string>} */
  let open = new Set();
  /** @type {HTMLElement | null} */
  let bar = null;
  let barAreas = "";
  let ids = 0;

  const changed = () => { if (onFilter) onFilter({ ...filters }); draw(); };
  /** @param {string} name */
  const toggle = (name) => {
    const now = !open.has(name);
    if (now) open.add(name); else open.delete(name);
    if (onToggle) onToggle(name, now);
    draw();
  };

  /** The filters, made once for a list of areas, so that a redraw keeps what the person chose and typed. @param {string[]} areas */
  function filterBar(areas) {
    const key = areas.join("\n");
    if (bar && key === barAreas) return bar;
    barAreas = key;
    ids += 1;
    filters.area = ALL_AREAS;   // a new list of areas makes new fields: the area and the search start again, the band is kept
    filters.query = "";
    bar = toolbar(
      selectField({ id: `wb-scr-18-area-${ids}`, label: "Area", options: [ALL_AREAS, ...areas], onChange: (v) => { filters.area = v; changed(); } }),
      selectField({ id: `wb-scr-18-band-${ids}`, label: "Band", options: [ALL_BANDS, ...BANDS], value: filters.band, onChange: (v) => { filters.band = v; changed(); } }),
      searchField({ id: `wb-scr-18-search-${ids}`, label: "Search by name", placeholder: "Search skills", onInput: (v) => { filters.query = v; changed(); } }));
    return bar;
  }

  /** @param {SkillsModel} m */
  function skillsSection(m) {
    const fields = filterBar(m.areas);
    const shown = visibleSkills(m.skills, filters);
    const choice = m.choice
      ? line("wb-scr-18-note", `For ${m.choice.skill}, `, { code: "auto" }, " would choose ", { code: m.choice.auto }, "; recommended: ", { code: m.choice.recommended }, ".")
      : null;
    const table = shown.length
      ? tableBox({ label: "Skills", caption: "Skills in scope with their band on each model", columns: SKILL_COLUMNS, rows: skillRows(shown, open, toggle) })
      : emptyBlock("No skill matches the filters.");
    return section("Skills", { count: shown.length }, choice, fields,
      legend("The three bands", BANDS.map(band), "best band of the skill's models"), table, proofNotice(m.checks));
  }

  /** @param {SkillsModel} m */
  function importedSection(m) {
    if (!m.imported.length) {
      return section("Imported", {}, emptyBlock("No imported skill yet."),
        m.importCommand ? command("", m.importCommand, { onCopy, name: "Copy the command that brings in a skill" }) : null);
    }
    const rows = m.imported.map((s) => ({ cells: [
      cutValue(s.name, { size: "s" }), cutValue(s.origin, { size: "m" }), cutValue(s.commit, { size: "s", code: true }), s.step, badge(s.audit.word, s.audit.tone),
      s.keys, s.area, agentCell({ name: s.owner.name, state: s.owner.state, href: agentHref(s.owner.name), look: agentLook ? agentLook(s.owner.name) : undefined }),
      h("span", { class: "wb-scr-18-marks" }, cutValue(s.band.model, { size: "m", code: true }), band(s.band.band), ...s.band.marks.map((w) => badge(w, "muted", { outline: true }))),
    ] }));
    const tail = m.imported.flatMap((s) => [
      s.held.length ? sub("Held") : null, s.held.length ? bullets(s.held) : null,
      command("", s.command, { onCopy, name: `Copy the command for ${s.name}` }),
      command("Next command", s.next, { onCopy, name: `Copy the next command for ${s.name}` }),
    ]);
    return section("Imported", { count: m.imported.length, note: "A task of an imported skill always waits for your review and runs without the web." },
      tableBox({ label: "Imported skills", caption: "Imported", columns: IMPORTED_COLUMNS, rows }), ...tail);
  }

  /** @param {Interpreter} it */
  function interpreterSection(it) {
    const rows = it.bands.map((b) => ({ cells: [cutValue(b.model, { size: "m", code: true }), b.route, b.language, badge(b.band, b.tone)] }));
    return section("Interpreter", {},
      keyValues([
        ["Status", badge(it.status.word, it.status.tone), " ", after(it.status.language)],
        ["Daily", cutValue(it.daily.model, { size: "l", code: true }), " ", after(it.daily.provider)],
        ["Retention", it.daily.retention],
        ["Fallback", cutValue(it.fallback.model, { size: "l", code: true }), " ", after(it.fallback.provider)],
        ["Retention", it.fallback.retention],
      ]),
      sub("Bands per model, route and language"),
      tableBox({ label: "Interpreter bands", caption: "Bands per model, route and language", columns: INTERPRETER_COLUMNS, rows }),
      sub("What leaves this machine, kind by kind:"), bullets(it.leaves),
      line("wb-scr-18-sub", "Profiles that hold ", { code: "interpret" }), bullets(it.profiles),
      line("wb-scr-18-para", it.turnOn),
      command("", it.command, { onCopy, name: "Copy the command for the interpreter" }));
  }

  function draw() {
    if (!model) return;
    panel.set({ title: "Control room", name: "Control room, Skills", under: tabs,
      body: [skillsSection(model), importedSection(model), interpreterSection(model.interpreter)] });
  }

  /** @type {ReturnType<typeof createDesktopFrame> | ReturnType<typeof createPhoneFrame>} */
  let frame;
  if (layout === "phone") {
    const phone = createPhoneFrame({ backdrop, handlers: handlers.frame, agentLook });
    phone.shell.sheet.open({ el: panel.el, name: "Control room", kind: "list", view: "control" });   // a long list opens the sheet at full
    frame = phone;
  } else {
    const desk = createDesktopFrame({ backdrop, handlers: handlers.frame, agentLook });
    desk.setOverlay(panel.el, "wide");
    frame = desk;
  }

  /** @param {SkillsModel} next */
  function set(next) {
    if (!model) open = new Set(next.open || []);
    model = next;
    draw();
  }

  const el = frame.el;
  return { el, set, frame, panel, filters: () => ({ ...filters }) };
}
