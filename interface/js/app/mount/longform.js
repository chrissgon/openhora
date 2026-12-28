// @ts-check
// The mount of SCREEN-16, the long-form panel (`#/p/<id>/object/<kind>/project` for the instructions, the held files, the routines and the videos;
// FLOW-26). One screen (`screens/long_form_panel.js`) stands in the base's frame, in its right drawer or the phone's sheet, and shows the form of the
// route; a route to another long form of the same project shows that form in the same panel. The instructions, the held files and the routines are the
// built views of `blocks/place-forms.js` (the plan's Q-12), fed by `models/longform.js` from the reads this mount registers (`reads.use`); the videos
// are the kept video modules (`js/longform/lobby-videos.js`, with the caption review of `lobby-captions.js`) mounted unchanged in the same panel, and
// they read, write and follow their jobs for themselves.
//
// The hard limit of these forms (principle 11, the plan's 7.3 paths 3 and 7): a write bound to a hash sends the hash the service gave with the content
// that was drawn, kept beside it when it was drawn, never a hash read at the click. A Save of the instructions sends the base sha256 of the answer
// whose text the field was filled from (a file changed since is refused by the service, and the person's text stays with the refusal); "Approve this
// content" sends the sha256 of the `routines` answer whose preview was drawn, with the routine's language that same preview showed, and sends nothing
// when a newer answer with other content came in and is not drawn yet; the
// routine's own consent sends the sha256 the browser computes of the warning text the preview drew (none without `crypto.subtle`), and only where
// the page's policy lists both `routine-change` and `give-consent`. No hash is shown (connections-control decision 31).
//
// The block's handlers carry names, never hashes: a held file's id and a routine's name, which the mount looks up in the answers it drew. A refusal is
// the service's sentence, drawn where the block has room for it: under the instructions' field, after a held file's line, after a routine's state.
// A write the page may not send (the project's `permissions`) is not sent; the line says so. Pause and Cancel are brakes and are always sent.
//
// Instructions typed and not saved are kept in the page's store (`unsent.js`) with the sha256 they were typed over, so they come back after the panel
// closed, the project changed or the token was asked again; "Save mine instead" sends the sha256 of the newer text the panel drew.

import { keepFocus } from "../../blocks/children.js";
import { h } from "../../dom.js";
import { failureText } from "../../cards/plan-rows.js";
import { button, field, note } from "../../blocks/place-panel.js";
import { createDialog, leadLine } from "../../blocks/dialog.js";
import { wordSelect, formLine, formButtons } from "../../blocks/routine-form.js";
import { createScreen } from "../../screens/long_form_panel.js";
import { createVideos } from "../../longform/lobby-videos.js";
import { createUnsent } from "../unsent.js";
import { sameText } from "../../blocks/unsaved.js";
import { createCaptionReview } from "../../longform/lobby-captions.js";
import { cardHash, inboxHash } from "../routes.js";
import * as model from "../models/longform.js";
import { panelStateOf } from "../models/panel-state.js";
import { keepFieldEscape } from "./detail.js";
import { createWaiting } from "../waiting.js";
import { sha256Hex, subtleOf } from "./drawer.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("./index.js").Mounted} Mounted
 * @typedef {import("../reads.js").ReadHandle} ReadHandle
 * @typedef {import("../layers.js").Layer} Layer
 * @typedef {import("../layers.js").EscapeStep} EscapeStep
 * @typedef {import("../../screens/long_form_panel.js").LongForm} LongForm
 * @typedef {import("../../screens/long_form_panel.js").LongFormScreenHandlers} LongFormScreenHandlers
 * @typedef {import("../models/longform.js").InstructionsAnswer} InstructionsAnswer
 * @typedef {import("../models/longform.js").RoutineAnswer} RoutineAnswer
 */

/**
 * The routine preview as it was drawn: the routine, the sha256 of the content the preview showed, the routine's own language as it showed it (null
 * when none), the consent's warning text as drawn (null when no consent was asked), and whether its content changed since it was opened. The approval
 * sends that sha256 and that language, the consent the sha256 the browser computes of that text; nothing read later.
 * @typedef {{ id: number, name: string, sha256: string, language: string | null, consent: boolean, warning: string | null, changed: boolean }} DrawnPreview
 */

/** The sentences of a write the page may not send, and of the checks the mount makes before a write. */
export const NOT_HERE = Object.freeze({
  instructions: "This page may not change the instructions of this project; write them in the terminal: instructions-set with --base-sha256.",
  add: "This page may not add held files as sources in this project.",
  discard: "This page may not discard held files in this project.",
  saveOnly: "This picture is never added as a source: save it to a Drive or OneDrive from the messaging app, or discard it.",
  resume: "This page may not resume routines in this project.",
  approve: "This page may not approve routines in this project; approve it in the terminal with routine-approve.",
  consent: "This page may not change routines in this project; give the routine's consent in the terminal with routine-change --consent.",
  hash: "This browser cannot compute the hash of the warning it shows (no crypto.subtle); give the routine's consent in the terminal with routine-change --consent.",
  consentGroup: "This page may not give consents in this project; give the routine's consent in the terminal with routine-change --consent.",
  create: "This page may not create routines in this project; create one in the terminal with routine-create.",
});

/** The words of the dialog Discard opens: a held file is deleted for good (runtime/ops_attachments.py attachment_discard). */
export const DISCARD = Object.freeze({
  title: "Discard this file", safe: "Cancel", act: "Discard", busy: "Discarding...",
  wait: "A file is being added; discard this one when it is done.",
  lead: (/** @type {string} */ name) => `This deletes ${name} for good. It is not added as a source, and it cannot be brought back.`,
});

/** A routine whose content moved after its preview was drawn: nothing is approved until the new content is drawn and approved. */
export const CHANGED = "Its content changed since the preview was drawn: check the new content, then approve it.";

/** A consent asked of a routine whose model needs none. */
export const NO_CONSENT = "Its model needs no consent of its own.";

/** What the panel says once a new routine is created. */
export const CREATED = "Created as a draft: it fires nothing until you review and approve it in the list.";

/** The videos' panel before the kept module draws: an empty list, replaced by the module's own section at once. */
const VIDEOS_SEED = Object.freeze(/** @type {LongForm} */ ({ kind: "videos", model: { state: "ready", posts: [], videos: [] } }));

/** @param {unknown} value @returns {value is Record<string, any>} */
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

let made = 0;

// The service's own rule for a routine's name: providers/store/sqlite.py:3797 `ROUTINE_NAME_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")`, checked with
// `fullmatch` in `routine_add` (:3841). The form checks the typed name with the same pattern before it sends anything.
const NAME_RULE = /^[a-z0-9]+(-[a-z0-9]+)*$/;
const NAME_HINT = "Lowercase words joined by hyphens, for example weekly-report.";

/**
 * The form "New routine" opens: the fields of a routine, sent as typed (the service checks the flow, the schedule and the model). One element for the
 * life of the mount, so that what the person typed stays when the list is drawn again.
 * @param {(fields: Record<string, unknown>) => Promise<string | null | undefined>} onCreate answers the sentence to show (a refusal), null when it was
 *   created, or undefined when the form shows another project by then
 * @param {(values: Record<string, string> | null) => void} onType what the nine fields hold after a key; null when they are all as at first
 */
function newRoutineForm(onCreate, onType) {
  made += 1;
  const id = (/** @type {string} */ name) => `wb-app-lf-${made}-${name}`;
  const input = (/** @type {string} */ value = "") => h("input", { class: "pui-input", type: "text", autocomplete: "off", value });
  const select = (/** @type {string[]} */ words) => wordSelect(words);
  const name = /** @type {HTMLInputElement} */ (input());
  const flow = /** @type {HTMLSelectElement} */ (select([]));
  const every = /** @type {HTMLSelectElement} */ (select(["day", "week", "minutes"]));
  const at = /** @type {HTMLInputElement} */ (input("08:00"));
  const weekday = /** @type {HTMLInputElement} */ (input("1"));
  const minutes = /** @type {HTMLInputElement} */ (input("60"));
  const modelField = /** @type {HTMLInputElement} */ (input());
  const providers = /** @type {HTMLInputElement} */ (input());
  const params = /** @type {HTMLInputElement} */ (input());
  const said = h("div", { role: "status" });
  let busy = false;
  let shown = "";
  /** The nine fields by name, and what each holds at first (the flow: the first offered). */
  const all = { name, flow, every, at, weekday, minutes, model: modelField, providers, params };
  const FIRST = /** @type {Record<string, string>} */ ({ name: "", flow: "", every: "day", at: "08:00", weekday: "1", minutes: "60", model: "", providers: "", params: "" });
  /** @type {string} the flow to choose once the flows are read */
  let wanted = "";
  const read = () => Object.fromEntries(Object.entries(all).map(([key, el]) => [key, el.value || (key === "flow" ? wanted : "")]));
  const atFirst = (/** @type {Record<string, string>} */ values) => Object.entries(values).every(([key, v]) =>
    key === "flow" ? !v || v === (flow.querySelector("option")?.getAttribute("value") ?? "") : v === FIRST[key]);
  function typed() {
    wanted = flow.value || wanted;
    const values = read();
    onType(atFirst(values) ? null : values);
  }
  /** @param {Record<string, string> | null | undefined} values */
  function write(values) {
    for (const [key, el] of Object.entries(all)) {
      if (key === "flow") continue;
      el.value = values?.[key] ?? FIRST[key];
    }
    wanted = values?.flow || "";
    const first = flow.querySelector("option")?.getAttribute("value") ?? "";
    flow.value = wanted || first;
  }
  for (const el of Object.values(all)) { el.addEventListener("input", typed); el.addEventListener("change", typed); }
  const send = button("Create the routine (a draft)", async () => {
    if (busy) return;
    if (!NAME_RULE.test(name.value.trim())) { said.replaceChildren(note("error", NAME_HINT)); return; }   // nothing is sent for a name the service would refuse
    busy = true;
    said.replaceChildren();
    const refused = await onCreate(model.routineFields({ name: name.value, flow: flow.value, every: every.value, at: at.value, weekday: weekday.value,
      minutes: minutes.value, model: modelField.value, providers: providers.value, params: params.value }));
    busy = false;
    if (refused) said.replaceChildren(note("error", refused));
    else if (refused === null) said.replaceChildren(formLine(CREATED));
  }, { kind: "solid", key: "create routine" });
  const fields = h("div", {},
    field({ label: "Name", control: name, help: NAME_HINT, id: id("name") }), field({ label: "Flow", control: flow, id: id("flow") }),
    field({ label: "Every", control: every, id: id("every") }), field({ label: "At (HH:MM)", control: at, id: id("at") }),
    field({ label: "Weekday (1 Monday to 7 Sunday)", control: weekday, id: id("weekday") }),
    field({ label: "Minutes (15 to 720, dividing 1440)", control: minutes, id: id("minutes") }),
    field({ label: "Model (an id, auto, or empty for the project's default)", control: modelField, id: id("model"),
      // the service's rule: providers/ops_routines.py `_check_providers` (a routine on auto names the providers it may use), and an empty model is the project's default
      help: "Left empty, the routine runs on the project's default model; on auto it needs the providers it may use, named in the Providers field below. Name a model here to run on it." }),
    field({ label: "Providers for auto, separated by commas", control: providers, id: id("providers") }),
    field({ label: "Fixed arguments, name=value separated by commas", control: params, id: id("params") }),
    formButtons(send));
  const terminal = formLine(NOT_HERE.create, { hidden: true });
  const el = h("div", {}, fields, terminal, said);
  return {
    el,
    values: read,
    /** The fields show what is kept (or what they hold at first), and the refusal kept with it. @param {Record<string, string> | null | undefined} values
     * @param {string | null | undefined} refused */
    give(values, refused) {
      write(values);
      said.replaceChildren(...(refused ? [note("error", refused)] : []));
    },
    /** A refusal that arrived while the form is shown. @param {string} refused */
    refused(refused) { said.replaceChildren(note("error", refused)); },
    clear() { write(null); },
    says: () => said.children.length > 0,
    reveal() { said.scrollIntoView?.({ block: "nearest" }); },
    created() { said.replaceChildren(formLine(CREATED)); },
    /**
     * The flows it offers (the answer of `flows`) and whether the page may create a routine.
     * @param {Array<{ flow: string, title: string }>} offered
     * @param {boolean} allowed
     */
    set(offered, allowed) {
      fields.hidden = !allowed;
      terminal.hidden = allowed;
      const signature = JSON.stringify(offered);
      if (signature === shown) return;
      shown = signature;
      const chosen = wanted || flow.value;
      flow.replaceChildren(...offered.map((f) => h("option", { value: f.flow, text: f.title })));
      flow.value = offered.some((f) => f.flow === chosen) ? chosen : offered[0]?.flow ?? "";
    },
  };
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  let ctx = first;
  /** @type {ReturnType<typeof createScreen> | null} */
  let screen = null;
  /** @type {ReturnType<typeof createWaiting> | null} the panel of a form that cannot be drawn */
  let waiting = null;
  /** @type {string | null} */
  let project = null;
  /** @type {LongForm["kind"] | null} */
  let form = null;
  /** @type {Map<string, ReadHandle>} */
  const handles = new Map();
  /** @type {string | null} what the screen was last given, so that a draw that changes nothing does not draw the panel again */
  let drawn = null;
  let disposed = false;
  let quiet = false;           // a close the mount makes itself (its dispose) tells nobody
  /** @type {ReturnType<typeof setTimeout> | null} */
  let pendingClose = null;     // the person closed the panel: the route closes once the key's own handling is over
  let generation = 0;          // moves with each form or project shown: an answer that comes back after it moved draws nothing

  // the instructions: the answer whose text the field was filled from (kept while the person types), the text sent while it is saved or after a
  // refusal (or that was kept when the panel opened), the hash kept with it, and the refusal's sentence
  const ins = { answer: /** @type {InstructionsAnswer | null} */ (null), typed: false, sent: /** @type {string | null} */ (null),
    base: /** @type {string | null} */ (null), refused: /** @type {string | null} */ (null), saving: false };
  /** The store a context built by hand does not give (a test). */
  const spare = createUnsent();
  const store = () => ctx.unsent || spare;
  /** The store knows the places this mount shows by this. */
  const shower = {};
  const instructionsKey = () => store().key(project, "instructions");
  // the held files: the sentence after each file's line, by its id
  const held = { notes: /** @type {Record<string, string>} */ ({}), busy: false };
  /** @type {ReturnType<typeof createDialog> | null} */
  let discarding = null;   // the dialog that asks before a held file is discarded
  // the routines: the sentence after each routine's state, by its name; the preview open and what it drew
  const rt = { notes: /** @type {Record<string, string>} */ ({}), busy: false, preview: /** @type {ReadHandle | null} */ (null),
    drawn: /** @type {DrawnPreview | null} */ (null), seen: /** @type {DrawnPreview | null} */ (null),
    say: false, unfold: /** @type {boolean | null} */ (null) };

  /** @type {ReturnType<typeof createVideos> | null} */
  let videos = null;
  /** @type {ReturnType<typeof createCaptionReview> | null} */
  let captions = null;

  /** @param {string} read @param {(...args: any[]) => Promise<unknown>} fn @param {...unknown} args */
  const use = (read, fn, ...args) => ctx.reads.use({ project, read }, fn, ...args);
  /** @param {string} key */
  const stateOf = (key) => { const handle = handles.get(key); return handle ? handle.state() : null; };

  const routineKey = () => store().key(project, "routine");
  /** A refusal of the new routine arrived, or its creation is still to be said, while the form is shown. */
  function heardRoutine() {
    const entry = store().get(routineKey());
    if (entry?.created) {
      if (!entry.values) newRoutine.clear();     // what was typed since stays
      newRoutine.created();
      rt.say = true;
      store().put(routineKey(), { created: null });
    } else if (entry?.refused) {
      newRoutine.refused(entry.refused);
      rt.say = true;
    }
  }

  /** @type {WeakSet<Element>} */
  const bound = new WeakSet();
  /** The disclosure of "New routine": open as the person left it, or when something is kept or said in it; what is newly said comes into view. */
  function reveal() {
    const details = /** @type {HTMLDetailsElement | null} */ (screen?.panel.el.querySelector("details[data-part=new-routine]") || null);
    if (!details) return;
    if (!bound.has(details)) {
      bound.add(details);
      details.querySelector("summary")?.addEventListener("click", () => { rt.unfold = !details.open; });
      details.open = rt.unfold ?? (Boolean(store().get(routineKey())?.values) || newRoutine.says());
    }
    if (rt.say && newRoutine.says()) {
      rt.say = false;
      details.open = true;
      newRoutine.reveal();
      // the list read now may add rows above the form and push the sentence out of view: it is brought back once, after that read is drawn
      handles.get("main")?.reload().then(() => setTimeout(() => { if (newRoutine.says()) newRoutine.reveal(); }));
    }
  }
  /** What the store says of the routine changed while the form is shown. */
  function toldRoutine() {
    heardRoutine();
    reveal();
  }

  const newRoutine = newRoutineForm(async (fields) => {
    const p = project;
    if (!p) return undefined;
    if (!ctx.can("routine-create")) return NOT_HERE.create;
    const kept = store();
    const key = routineKey();
    const values = newRoutine.values();
    const mine = generation;
    kept.put(key, { values, refused: null, late: null });
    const trip = kept.begin(key);
    try {
      await ctx.api.routineCreate(p, fields);
    } catch (e) {
      const words = failureText(e);
      if (isObject(e) && e.status === 401) trip.unknown();
      else trip.refused(words, kept.get(key)?.values ? {} : { values });
      return mine === generation ? words : undefined;
    }
    const main = handles.get("main");
    if (main && p === project) await main.reload();
    // created while the form was away: the form that shows it next says so, so that nobody makes it twice
    trip.taken(mine === generation ? {} : { created: true });
    if (mine !== generation) { kept.tell(key); return undefined; }
    if (!kept.get(key)?.values) newRoutine.clear();     // what was typed since stays
    return null;
  }, (values) => {
    if (!project) return;
    if (values) store().put(routineKey(), { values });
    else store().drop(routineKey());
  });

  /** @type {LongFormScreenHandlers} */
  const handlers = {
    onClose: () => panelClosed(),
    onRetry: () => { for (const handle of handles.values()) handle.reload(); },
    onSave: (text) => { save(text); },
    onSaveMine: (text, base) => { save(text, base); },
    onDiscardText: () => {
      store().drop(instructionsKey());
      Object.assign(ins, { answer: null, typed: false, sent: null, base: null, refused: null });
      draw();
      screen?.panel.el.querySelector("textarea")?.focus();
    },
    onDiscard: (id) => { askDiscard(id); },
    onAdd: (id) => { decide("add", id); },
    onCancel: (name) => { brake("cancel", name); },
    onPause: (name) => { brake("pause", name); },
    onResume: (name) => { brake("resume", name); },
    onReview: (name) => review(name),
    onApprove: (name) => { approve(name); },
    onConsent: (name) => { consent(name); },
    onClosePreview: () => closePreview(),
    newRoutine: newRoutine.el,
  };

  /** The person closed the panel (Close, Escape, the phone's sheet brought down): the route goes back to the building, after the key's own turn. */
  function panelClosed() {
    if (quiet || disposed || pendingClose !== null) return;
    pendingClose = setTimeout(() => {
      pendingClose = null;
      if (!disposed) ctx.close();
    }, 0);
  }

  // --- what each form registers, and the switch between forms ---------------------------------------------------------------------------------

  function releaseAll() {
    for (const handle of handles.values()) handle.release();
    handles.clear();
    if (rt.preview) rt.preview.release();
    rt.preview = null;
    rt.drawn = rt.seen = null;
  }

  /** Put the videos' modules away: their reads stop, their jobs are no longer followed, the caption review closes. */
  function stopVideos() {
    if (videos) videos.update(null, false);
    if (captions && captions.el.open && typeof captions.el.close === "function") captions.el.close();
  }

  /** @param {string} id @param {LongForm["kind"]} next */
  function show(id, next) {
    dropDiscard();
    generation += 1;
    releaseAll();
    store().show(shower, [], null);
    if (form === "videos" && (next !== "videos" || project !== id)) stopVideos();      // another project's videos: the review open over them closes
    project = id;
    form = next;
    drawn = null;
    const kept = next === "instructions" ? store().get(store().key(id, "instructions")) : null;
    Object.assign(ins, { answer: null, typed: false, sent: kept?.text ?? null, base: kept?.base ?? null, refused: kept?.refused ?? null, saving: false });
    Object.assign(held, { notes: {}, busy: false });
    if (next === "routines") {
      const routine = store().get(store().key(id, "routine"));
      newRoutine.give(routine?.values, routine?.refused);
      Object.assign(rt, { unfold: null, say: Boolean(routine?.refused) });
      heardRoutine();
    }
    Object.assign(rt, { notes: {}, busy: false });
    const api = ctx.api;
    if (next === "instructions") handles.set("main", use("instructions", api.instructions, id));
    else if (next === "held") handles.set("main", use("attachments", api.attachments, id));
    else if (next === "routines") {
      handles.set("main", use("routines", api.routines, id));
      handles.set("flows", use("flows", api.flows, id));
    } else {
      handles.set("status", use("status", api.status, id));
      // one read of the recordings before the kept modules draw: a transport that does not carry their routes gets the panel's own sentence
      handles.set("probe", use("media", api.mediaList, id));
    }
  }

  const NOT_READ = Object.freeze({ value: undefined, error: null, loaded: false });
  /** The titles of the forms, as their views write them. */
  const TITLES = { instructions: "Instructions", held: "Held files", routines: "Routines", videos: "Videos" };

  /**
   * The panel says its state in place of the form while the form cannot be drawn: whether it does. What the person typed stays in the store and in the
   * screen, and comes back with the form. @param {import("../models/panel-state.js").ReadState[]} reads
   */
  function waits(reads) {
    const state = panelStateOf(ctx.service, reads);
    if (!state || !form || !waiting) return false;
    drawn = null;
    waiting.show({ of: `${project}/${form}`, title: TITLES[form], state, sheet: { kind: "form", view: `long-form/${form}` } });
    return true;
  }

  /**
   * Give the screen a form, unless it is the one it shows already.
   * @param {LongForm} shown
   * @param {unknown} [extra] what else decides the drawing without being drawn (a preview's hash): a change of it draws again
   * @returns {boolean} whether the screen was given it
   */
  function put(shown, extra = null) {
    if (!screen) return false;
    const named = /** @type {LongForm} */ ({ ...shown, model: { ...shown.model, project } });   // the keys of its fields hold the project
    const signature = JSON.stringify([named, extra]);
    if (signature === drawn) return false;
    drawn = signature;
    const own = screen;
    if (waiting) waiting.give(() => own.set({ form: named }), `${project}/${shown.kind}`); else own.set({ form: named });
    return true;
  }

  function draw() {
    if (!screen || disposed || pendingClose !== null || !form) return;
    if (form === "instructions") drawInstructions();
    else if (form === "held") drawHeld();
    else if (form === "routines") drawRoutines();
    else drawVideos();
  }

  // --- the instructions ---------------------------------------------------------------------------------------------------------------------

  /** The answer of the instructions read now, or null. */
  function savedInstructions() {
    const value = stateOf("main")?.value;
    return isObject(value) ? /** @type {InstructionsAnswer} */ (value) : null;
  }

  /** What the store keeps for the instructions changed under this panel: a refusal arrived. */
  function heard() {
    ins.refused = store().get(instructionsKey())?.refused ?? ins.refused;
    ins.saving = false;
    draw();
  }

  function drawInstructions() {
    const state = stateOf("main") || NOT_READ;
    if (!model.notMocked(state) && waits([state])) return;
    if (model.notMocked(state)) { put({ kind: "instructions", model: { state: "error", error: model.NOT_MOCKED.instructions, text: "" } }); return; }
    const key = instructionsKey();
    store().show(shower, [key], heard);
    const read = savedInstructions();
    const main = handles.get("main");
    const { ahead, dropped, rebased, ended } = read ? store().settle(key, String(read.text || ""), model.instructionsBase(read), sameText, (wait) => main?.since?.(wait) ?? true)
      : { ahead: null, dropped: false, rebased: false, ended: false };
    const current = read && ahead ? { ...read, text: ahead.text, sha256: ahead.hash } : read;
    // a Save that is read as written after all leaves nothing pending, nor its refusal
    if (dropped) Object.assign(ins, { typed: false, sent: null, base: null, refused: null, answer: null });
    // while the person has typed nothing and no Save is pending or refused, the field shows the newest answer, and that answer is the base of a Save
    if (!ins.typed && (ins.sent === null || ins.answer === null)) ins.answer = current;
    // text typed on while its save was out stands on what was saved: once that is read, its hash is the one the next save sends
    const left = ended ? store().get(key) : null;
    if (typeof left?.text === "string") ins.base = left.base ?? ins.base;
    if (rebased) ins.refused = null;
    const shown = model.instructionsModel({ answer: ins.answer, text: ins.sent, refused: ins.refused });
    const compared = current ? { saved: String(current.text || ""), savedBase: model.instructionsBase(current), began: ins.answer ? String(ins.answer.text || "") : null,
      guard: ins.base ?? model.instructionsBase(ins.answer) } : {};
    if (put({ kind: "instructions", model: { ...shown, ...compared } }) && screen) {
      // a key typed in the field keeps the answer it was filled from as the base, whatever a later read brings (the screen keeps the person's text)
      const area = screen.panel.el.querySelector("textarea");
      if (area) area.addEventListener("input", () => typed(area.value));
    }
  }

  /** What is typed goes to the store with the hash it is typed over; the saved text typed again is nothing to keep. @param {string} text */
  function typed(text) {
    const key = instructionsKey();
    const current = savedInstructions();
    if (current && sameText(text, String(current.text || ""))) {
      const said = store().get(key)?.refused;
      store().put(key, { text: null, base: null, refused: null, late: null });
      Object.assign(ins, { answer: current, typed: true, sent: null, base: null });
      if (said) { ins.refused = null; draw(); }
      return;
    }
    ins.typed = true;
    store().put(key, { text, base: ins.base ?? model.instructionsBase(ins.answer) });
  }

  /** @param {string} text @param {string} [over] the hash of the newer text "Save mine instead" was pressed under */
  async function save(text, over) {
    if (!project) return;
    ins.sent = text;
    if (ins.saving) return;
    const p = project;
    const mine = generation;
    const key = instructionsKey();
    const kept = store();
    const base = model.instructionsBase(ins.answer);      // the sha256 of the answer that filled the field, never one read now
    const own = ins.base ?? base;     // the one kept with the typed text, when it is kept
    const sent = over ?? own;         // "Save mine instead": the one of the newer text drawn
    ins.typed = false;
    ins.base = own;
    if (!ctx.can("instructions-set")) {
      ins.refused = NOT_HERE.instructions;
      kept.put(key, { text, base: own });
      draw();
      return;
    }
    ins.refused = null;
    ins.saving = true;
    const from = model.instructionsBase(savedInstructions());
    const readNow = handles.get("main");
    kept.put(key, { text, base: own, from, refused: null, late: null });
    const trip = kept.begin(key);
    draw();
    try {
      const got = /** @type {{ sha256?: unknown } | null | undefined} */ (await ctx.api.instructionsSet(p, text, sent));
      // until a read that starts from here comes, the text written stands for the saved one
      trip.taken({ after: text, from, wait: readNow?.mark?.() ?? 0, written: typeof got?.sha256 === "string" ? got.sha256 : null });
      if (mine !== generation) return;
      // the field is free for the next press at once, which sends what this answer gave; what the store still keeps (text typed on meanwhile) comes
      // back with its hash
      const left = kept.get(key);
      Object.assign(ins, { saving: false, sent: left?.text ?? null, base: left?.base ?? null, answer: null });
      draw();
      await readNow?.fresh?.();
      if (mine === generation && !ins.saving) draw();
    } catch (e) {
      const unauthorized = isObject(e) && e.status === 401;
      const words = failureText(e);
      // a refusal of a text the person discarded meanwhile, or that is read as saved after all, says nothing
      const rebased = isObject(e) && e.status === 409 && kept.get(key)?.base !== own;     // by the read after an earlier Save, meanwhile
      const unsaid = unauthorized || rebased || typeof kept.get(key)?.text !== "string";
      // the text stays in the field with the reason; its base stays the one it was drawn from. Set before the trip ends: its redraw may find the saved
      // text read already (the reload after the write does not wait for the list of projects), and then takes the reason away again
      if (mine === generation) Object.assign(ins, { saving: false, refused: unsaid ? ins.refused : words });
      if (unsaid) trip.unknown();
      else trip.refused(words);
      if (mine !== generation) return;
      draw();
    }
  }

  // --- the held files -----------------------------------------------------------------------------------------------------------------------

  function drawHeld() {
    const state = stateOf("main") || NOT_READ;
    if (!model.notMocked(state) && waits([state])) return;
    if (model.notMocked(state)) { put({ kind: "held", model: { state: "error", error: model.NOT_MOCKED.held, files: [], decisions: [] } }); return; }
    put({ kind: "held", model: model.heldModel({ state, notes: held.notes }) });
  }

  /** @param {"add" | "discard"} word @param {string} id */
  async function decide(word, id) {
    if (held.busy || !project) return;
    const p = project;
    const mine = generation;
    const row = model.heldRow(stateOf("main"), id);
    if (!row) return;
    if (word === "add" && row.save_only) { held.notes[id] = NOT_HERE.saveOnly; draw(); return; }
    if (!ctx.can(word === "add" ? "attachment-add" : "attachment-discard")) { held.notes[id] = NOT_HERE[word]; draw(); return; }
    held.busy = true;
    delete held.notes[id];
    try {
      if (word === "add") await ctx.api.attachmentAdd(p, id);
      else await ctx.api.attachmentDiscard(p, id);
      const main = handles.get("main");
      if (main) await main.reload();
    } catch (e) {
      if (mine === generation) held.notes[id] = failureText(e);
    }
    if (mine !== generation) return;
    held.busy = false;
    draw();
  }

  /** "Discard": the dialog that asks first; its Discard sends the discard, its Cancel, Close and Escape send nothing. @param {string} id */
  function askDiscard(id) {
    if (held.busy || !project) return;
    const row = model.heldRow(stateOf("main"), id);
    if (!row) return;
    if (!ctx.can("attachment-discard")) { held.notes[id] = NOT_HERE.discard; draw(); return; }
    dropDiscard();
    const dialog = createDialog({ title: DISCARD.title, safe: DISCARD.safe, act: { word: DISCARD.act, tone: "error", busy: DISCARD.busy },
      onSafe: dropDiscard, onClose: dropDiscard,
      onAct: () => { dropDiscard(); if (held.busy) { held.notes[id] = DISCARD.wait; draw(); return; } decide("discard", id); } });
    dialog.set({ body: [leadLine(DISCARD.lead(String(row.name || "this file")))] });
    discarding = dialog;
    if (ctx.frame) ctx.frame.el.append(dialog.el);
    dialog.open();
  }
  /** Take the discard dialog away (after its answer, a Cancel, a form or project shown, or the dispose). */
  function dropDiscard() {
    if (!discarding) return;
    const was = discarding;
    discarding = null;
    if (was.el.open) was.shut();
    was.el.remove();
  }

  // --- the routines -------------------------------------------------------------------------------------------------------------------------

  function drawRoutines() {
    const state = stateOf("main") || NOT_READ;
    if (!model.notMocked(state) && waits([state])) return;
    if (model.notMocked(state)) {
      put({ kind: "routines", model: { state: "error", error: model.NOT_MOCKED.routines, routines: [], canWrite: false } });
      return;
    }
    const canWrite = ctx.can("routine-approve");
    /** @type {import("../models/longform.js").RoutinePreview | null} */
    let preview = null;
    /** @type {DrawnPreview | null} */
    let next = null;
    let moved = false;      // this drawing shows other content than the person last saw
    const answer = rt.preview ? /** @type {RoutineAnswer | undefined} */ (rt.preview.state().value) : undefined;
    if (canWrite && isObject(answer) && typeof answer.id === "number") {
      preview = model.routinePreview(answer);
      const a = answer.approve;
      if (preview && a && typeof a.sha256 === "string") {
        next = { id: answer.id, name: preview.name, sha256: a.sha256, language: model.languageOf(answer.content),
          consent: preview.warning !== null, warning: preview.warning ?? null, changed: false };
        // the same preview drawn again with other content says so until it is closed or opened again, also after an answer it could not be drawn from
        const before = rt.seen;
        if (before && before.id === next.id) {
          moved = before.sha256 !== next.sha256;
          next.changed = before.changed || moved;
        }
        preview.changed = next.changed;
      }
    }
    const flows = stateOf("flows");
    newRoutine.set(model.routineFlows(flows ? flows.value : null), ctx.can("routine-create"));
    store().show(shower, [routineKey()], toldRoutine);
    const inPreview = () => screen?.panel.el.querySelector("[data-part=routine-preview]") || null;
    const held = Boolean(inPreview()?.contains(document.activeElement));      // asked before the drawing, which gives the focus to a new button
    // New routine is shut in the panel just built until `reveal` opens it, and nothing inside a shut one takes the focus: held around both
    const drawn = () => { put({ kind: "routines", model: model.routinesModel({ state, preview, canWrite, notes: rt.notes }) }, next); reveal(); };
    if (screen) keepFocus(screen.panel.el, drawn); else drawn();
    rt.drawn = next;      // what the preview shows now: the approval and the consent send its hashes
    rt.seen = next || rt.seen;
    // other content is never one key press from its approval: the focus goes to the line that says it changed, or the line comes into view
    const line = /** @type {HTMLElement | null} */ (moved ? inPreview()?.querySelector("[role=status]") || null : null);
    if (line && held) line.focus();
    else if (line) line.scrollIntoView({ block: "nearest" });
  }

  /** @param {string} name @param {string} text */
  function noteRoutine(name, text) {
    rt.notes[name] = text;
    draw();
  }

  /** One write about a routine: the sentence of a refusal after its state, the list (and the preview) read again after it. @param {string} name @param {() => Promise<unknown>} call */
  async function act(name, call) {
    if (rt.busy) return;
    const mine = generation;
    rt.busy = true;
    delete rt.notes[name];
    try {
      await call();
    } catch (e) {
      if (mine === generation) rt.notes[name] = failureText(e);
    }
    if (mine !== generation) return;
    const main = handles.get("main");
    await Promise.all([main ? main.reload() : null, rt.preview ? rt.preview.reload() : null]);
    if (mine !== generation) return;
    rt.busy = false;
    draw();
  }

  /** @param {"pause" | "cancel" | "resume"} word @param {string} name */
  function brake(word, name) {
    const p = project;
    const r = model.routineNamed(stateOf("main"), name);
    if (!p || !r || typeof r.id !== "number") return;
    const id = r.id;
    if (word === "resume" && !ctx.can("routine-resume")) { noteRoutine(name, NOT_HERE.resume); return; }
    act(name, () => (word === "pause" ? ctx.api.routinePause(p, id) : word === "cancel" ? ctx.api.routineCancel(p, id) : ctx.api.routineResume(p, id)));
  }

  /** Open one routine's preview: its content as the approval covers it, read with its id. @param {string} name */
  function review(name) {
    const r = model.routineNamed(stateOf("main"), name);
    if (!project || !r || typeof r.id !== "number") return;
    if (rt.preview) rt.preview.release();
    delete rt.notes[name];
    rt.drawn = rt.seen = null;
    rt.preview = use("routines", ctx.api.routines, project, { id: r.id });
    draw();
  }

  function closePreview() {
    if (rt.preview) rt.preview.release();
    rt.preview = null;
    rt.drawn = rt.seen = null;
    draw();
  }

  /** "Approve this content": the sha256 of the content the preview drew and the language it showed, both kept when it was drawn. @param {string} name */
  function approve(name) {
    const shown = rt.drawn;
    const p = project;
    if (!p || !shown || shown.name !== name) return;
    if (!ctx.can("routine-approve")) { noteRoutine(name, NOT_HERE.approve); return; }
    // an answer that came in after the preview was drawn, and is not drawn yet, holds other content: nothing is sent for what the person did not see
    const latest = rt.preview ? rt.preview.state().value : undefined;
    const now = isObject(latest) && isObject(latest.approve) ? latest.approve.sha256 : null;
    if (now !== shown.sha256) { noteRoutine(name, CHANGED); return; }
    act(name, async () => {
      await ctx.api.routineApprove(p, shown.id, shown.sha256, shown.language);
      if (rt.preview) rt.preview.release();
      rt.preview = null;
      rt.drawn = rt.seen = null;
    });
  }

  /** "Give this routine's consent": the sha256 of the warning text the preview drew, computed here; the approval is a second click on the new content. @param {string} name */
  function consent(name) {
    const shown = rt.drawn;
    const p = project;
    if (!p || !shown || shown.name !== name) return;
    if (!shown.consent || !shown.warning) { noteRoutine(name, NO_CONSENT); return; }
    if (!ctx.can("routine-change")) { noteRoutine(name, NOT_HERE.consent); return; }
    if (!ctx.can("give-consent")) { noteRoutine(name, NOT_HERE.consentGroup); return; }   // decision D7: a consent of either kind needs the group consent
    // an answer that came in after the preview was drawn, and is not drawn yet, may name another model: no consent for what the person did not see
    const latest = rt.preview ? rt.preview.state().value : undefined;
    const now = isObject(latest) && isObject(latest.approve) ? latest.approve.sha256 : null;
    if (now !== shown.sha256) { noteRoutine(name, CHANGED); return; }
    const subtle = subtleOf();
    if (!subtle) { noteRoutine(name, NOT_HERE.hash); return; }
    const warning = shown.warning;
    act(name, async () => ctx.api.routineChange(p, shown.id, { consent: true, warning_sha256: await sha256Hex(warning, subtle) }));
  }

  // --- the videos: the kept modules, unchanged ------------------------------------------------------------------------------------------------

  function videoParts() {
    if (videos && captions) return { videos, captions };
    const env = {
      api: ctx.api,
      get project() { return project; },
      entry: () => (project ? ctx.reads.project(project) : null),
      refresh: async () => { await ctx.reads.reload("write"); },
      openReview: (/** @type {unknown} */ task, /** @type {unknown} */ mode) => { if (captions) captions.open(task, mode); },
      inboxHref: (/** @type {string} */ p, /** @type {number | undefined} */ pending) => (typeof pending === "number" ? cardHash(p, pending) : inboxHash(p)),
    };
    captions = createCaptionReview(env);
    videos = createVideos(env);
    return { videos, captions };
  }

  function drawVideos() {
    if (!screen) return;
    const probe = handles.get("probe");
    if (!probe && waits([])) return;      // a project that cannot be read any more
    if (probe) {
      const state = probe.state();
      if (!model.notMocked(state) && waits([state])) return;
      if (model.notMocked(state)) { put({ kind: "videos", model: { state: "error", error: model.NOT_MOCKED.videos, posts: [], videos: [] } }); return; }
      probe.release();
      handles.delete("probe");
    }
    const parts = videoParts();
    if (put(VIDEOS_SEED)) {
      // the panel's body is the kept section itself; it is put there once, so that a redraw never takes a playing video out of the page
      screen.panel.set({ title: "Videos", name: "Videos", body: [parts.videos.el] });
      // the caption review is a dialog of its own: it stands in the frame, beside the panel, so that its Escape closes it and not the panel
      if (ctx.frame && !ctx.frame.el.contains(parts.captions.el)) ctx.frame.el.append(parts.captions.el);
    }
    const status = stateOf("status");
    const detail = status && status.loaded && isObject(status.value) ? { status: status.value } : null;
    parts.videos.update(detail, ctx.service.state === "ready", ctx.reads.reloads());
  }

  // --- the mount's contract -----------------------------------------------------------------------------------------------------------------

  /** @param {MountContext} next */
  function update(next) {
    if (disposed) return;
    ctx = next;
    const route = next.route;
    const want = route.name === "object" ? model.formOf(route.kind) : null;
    if (!next.frame || !route.project || !want) return;
    if (!screen) {
      screen = createScreen({ frame: next.frame, handlers });
      waiting = createWaiting(next.frame, { onClose: panelClosed, onRetry: () => Promise.all([...handles.values()].map((handle) => handle.reload())) });
      keepFieldEscape(screen.panel.el);   // the instructions or a routine's fields, typed in, keep Escape: the panel does not close on it
    }
    if (route.project !== project || want !== form) show(route.project, want);
    draw();
  }

  update(first);

  return {
    update,
    /** A caption review open is a dialog of the page: Escape closes it first. @returns {Layer[]} */
    layers: () => ((captions && captions.el.open) || (discarding && discarding.el.open) ? [{ kind: "dialog" }] : []),
    /** @param {EscapeStep} step */
    escape(step) {
      // the discard dialog: the shell cancelled this Escape keydown, so the dialog closes here; nothing is sent
      if (step.step === "dialog" && discarding && discarding.el.open) { dropDiscard(); return true; }
      // the dialog closes itself on Escape (or holds while it sends): the press is taken, and nothing under it closes
      if (step.step === "dialog" && captions && captions.el.open) return true;
      // the panel already took this press (its own Escape closed it): the route closes once, from the panel
      return step.step === "drawer" && pendingClose !== null;
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      if (pendingClose !== null) clearTimeout(pendingClose);
      pendingClose = null;
      generation += 1;
      store().show(shower, [], null);
      releaseAll();
      stopVideos();
      if (captions) captions.el.remove();
      dropDiscard();
      if (waiting) waiting.dispose();
      waiting = null;      // a screen the frame still hears keeps this mount: it does not keep the panel too
      if (screen) {
        quiet = true;
        screen.set({ form: null });
        screen.dispose();
      }
    },
  };
}
