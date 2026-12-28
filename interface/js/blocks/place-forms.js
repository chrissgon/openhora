// @ts-check
// The long-form panels (UB-18c, SCREEN-16): today's long forms carried into the drawer, each opened from its world object: the project's standing
// instructions, the held files, the routines and the videos. Views for the place panel's shell: they draw and call their handlers, and every word that
// came from data is set as text. No hash is shown: the screen sends today's hash with each operation.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { section, kv, button, failure, emptyBlock, note, field, ofProject } from "./place-panel.js";
import { dropZone } from "./dropzone.js";
import { createUnsaved, sameText } from "./unsaved.js";
import { RECORDING_MAX_BYTES, byteSize } from "../format.js";

/** The longest text the instructions take. */
export const INSTRUCTIONS_MAX = 4000;

/**
 * `saved` and `savedBase` are the saved text read now and its hash (absent where it is not read), `began` the saved text the field was filled from, and
 * `guard` the hash a Save sends.
 * @typedef {{ state: "ready" | "error", error?: string | null, text: string, refused?: string | null, saved?: string | null, savedBase?: string | null,
 *   began?: string | null, guard?: string | null, project?: string | null, sheet?: "half" | "full" | null }} InstructionsModel
 */

/**
 * The project's standing instructions: the text, its count against 4,000 and Save; while the text is another than the saved one, "Not saved yet." and
 * "Discard changes", and over a text changed meanwhile the newer one and "Save mine instead".
 * @param {InstructionsModel} model
 * @param {{ onSave?: (text: string) => void, onSaveMine?: (text: string, base: string) => void, onDiscardText?: () => void, onRetry?: () => void }} handlers
 * @param {string} [prefix]
 * @returns {import("./place-panel.js").PanelView}
 */
export function instructionsView(model, { onSave, onSaveMine, onDiscardText, onRetry }, prefix = "wb-blk-ins") {
  const base = { title: "Instructions", name: "Instructions", sheet: model.sheet, of: model.project };
  if (model.state === "error") return { ...base, body: [failure(model.error, onRetry)] };
  const area = h("textarea", { class: "pui-input wb-blk-pl-textarea", rows: "8", maxlength: String(INSTRUCTIONS_MAX), text: model.text });
  const counted = (/** @type {string} */ t) => `${t.length} of ${INSTRUCTIONS_MAX} characters`;
  area.setAttribute("data-key", ofProject(model.project, "instructions"));
  const made = field({ label: "Standing instructions of the project", control: area, error: model.refused || null, count: counted(model.text), id: `${prefix}-text`, of: model.project });
  const count = /** @type {HTMLElement} */ (made.querySelector(".wb-blk-pl-count"));
  const written = /** @type {HTMLTextAreaElement} */ (area);
  written.value = model.text;
  area.addEventListener("input", () => { count.textContent = counted(written.value); });
  const row = h("div", { class: "wb-blk-actions wb-blk-pl-btns is-end" }, button("Save", () => { if (onSave) onSave(written.value); }, { kind: "solid", key: "save instructions" }));
  /** @type {HTMLElement | null} */
  let after = null;
  const saved = model.saved;
  if (typeof saved === "string") {
    const began = typeof model.began === "string" ? model.began : saved;
    const parts = createUnsaved({
      area: written, row, label: "The new version of the instructions",
      written: () => !sameText(written.value, began) && !sameText(written.value, saved),
      changed: () => Boolean(model.savedBase) && model.guard !== model.savedBase, newer: () => saved,
      saveMine: () => { if (onSaveMine) onSaveMine(written.value, String(model.savedBase)); },
      discard: () => {
        written.value = saved;
        count.textContent = counted(saved);
        parts.sync();
        if (onDiscardText) onDiscardText();
      },
    });
    area.addEventListener("input", () => parts.sync());
    after = parts.after;
  }
  return { ...base, body: [
    h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-note", text: "Every model run of this project receives this text. It never replaces a skill's stop rules, a confirmation gate or an approval." }),
    made,
    row,
    ...(after ? [after] : []),
  ] };
}

/**
 * @typedef {{ id: string, name: string, what: string, line: string, noted?: boolean }} HeldFile
 * @typedef {{ state: "ready" | "error", error?: string | null, files: HeldFile[], decisions: string[], project?: string | null, sheet?: "half" | "full" | null }} HeldModel
 */

/**
 * The held files: each with what it is, the source it would become and when it expires, Discard and Add as a source; then the latest decisions.
 * @param {HeldModel} model
 * @param {{ onDiscard?: (id: string) => void, onAdd?: (id: string) => void, onRetry?: () => void }} handlers
 * @returns {import("./place-panel.js").PanelView}
 */
export function heldFilesView(model, { onDiscard, onAdd, onRetry }) {
  const base = { title: "Held files", name: "Held files", sheet: model.sheet, of: model.project };
  if (model.state === "error") return { ...base, body: [failure(model.error, onRetry)] };
  if (!model.files.length && !model.decisions.length) {
    return { ...base, body: [emptyBlock("No file is held. A file sent from a messaging app waits here until you add it as a source or discard it.")] };
  }
  /** @type {HTMLElement[]} the lines that answer a press */
  const said = [];
  const files = model.files.length ? section("Files waiting for your answer", { count: model.files.length },
    h("ul", { class: "pui-list wb-blk-pl-files" }, ...model.files.map((f) => {
      const line = h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-file-l", "data-heed": f.id, text: f.line });
      if (f.noted) said.push(line);
      return h("li", { class: "pui-list-item wb-blk-pl-filerow" },
        h("p", { class: "wb-blk-pl-file-name" }, h("b", { text: f.name }), " ", h("span", { class: "wb-blk-t-muted", text: f.what })),
        line,
        h("div", { class: "wb-blk-actions wb-blk-pl-btns" },
          button("Discard", () => { if (onDiscard) onDiscard(f.id); }, { key: `discard ${f.id}` }), button("Add as a source", () => { if (onAdd) onAdd(f.id); }, { kind: "solid", key: `add ${f.id}` })));
    }))) : null;
  const decisions = model.decisions.length ? section("Latest decisions", { count: model.decisions.length, note: "What was decided about held files, newest first." },
    h("ul", { class: "wb-blk-pl-bullets" }, ...model.decisions.map((d) => h("li", { text: d })))) : null;
  return { ...base, heed: said, body: [
    h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-note", text: "A file sent from a messaging app waits here until you add it as a source or discard it. It is not read by any task until you add it." }),
    files, decisions,
  ] };
}

/**
 * @typedef {{ name: string, flow: string, schedule: string, state: string, lastFire: string, paused?: boolean, draft?: boolean, noted?: boolean }} RoutineRow
 * @typedef {{ name: string, schedule: string, flow: string, model: string, covers: Array<[string, string]>, warning?: string | null, changed?: boolean }} RoutinePreview
 * @typedef {{ state: "ready" | "error", error?: string | null, routines: RoutineRow[], preview?: RoutinePreview | null, canWrite?: boolean, project?: string | null, sheet?: "half" | "full" | null }} RoutinesModel
 */

/**
 * The routines: each with its state and last fire, Cancel and Pause (or Resume, or Review and approve), the approval of one routine's exact content,
 * and New routine. Pause and Cancel are brakes and are never withheld; Review and approve, Resume and New routine need the write permission.
 * @param {RoutinesModel} model
 * @param {{ onCancel?: (name: string) => void, onPause?: (name: string) => void, onResume?: (name: string) => void, onReview?: (name: string) => void,
 *   onApprove?: (name: string) => void, onConsent?: (name: string) => void, onClosePreview?: () => void, onRetry?: () => void, newRoutine?: HTMLElement | null }} handlers
 * @returns {import("./place-panel.js").PanelView}
 */
export function routinesView(model, handlers) {
  const base = { title: "Routines", name: "Routines", sheet: model.sheet, of: model.project };
  if (model.state === "error") return { ...base, body: [failure(model.error, handlers.onRetry)] };
  const canWrite = Boolean(model.canWrite);
  const newRoutine = canWrite ? h("details", { class: "wb-blk-pl-new", "data-part": "new-routine" }, h("summary", { "data-key": "new routine" }, icon("chevron-right", 16), h("span", { text: "New routine" })), handlers.newRoutine || null) : null;
  if (!model.routines.length) {
    return { ...base, body: [emptyBlock("No routine yet. A routine starts a flow on a schedule, after you approve its exact content."), newRoutine] };
  }
  const call = (/** @type {((name: string) => void) | undefined} */ fn, /** @type {string} */ name) => () => { if (fn) fn(name); };
  /** @type {HTMLElement[]} the lines that answer a press */
  const said = [];
  const rows = model.routines.map((r) => {
    const buttons = [button("Cancel", call(handlers.onCancel, r.name), { key: `cancel ${r.name}` })];
    if (r.draft) { if (canWrite) buttons.push(button("Review and approve", call(handlers.onReview, r.name), { key: `review ${r.name}` })); }
    else if (r.paused) { if (canWrite) buttons.push(button("Resume", call(handlers.onResume, r.name), { key: `pause ${r.name}` })); }
    else buttons.push(button("Pause", call(handlers.onPause, r.name), { key: `pause ${r.name}` }));
    const state = h("p", { class: "wb-blk-t-small wb-blk-pl-rt-s", "data-heed": r.name, text: r.state });
    if (r.noted) said.push(state);
    return h("li", { class: "pui-list-item wb-blk-pl-filerow" },
      h("p", { class: "wb-blk-pl-file-name" }, h("b", { text: r.name }), " ", h("span", { class: "wb-blk-t-muted", text: `· ${r.flow} · ${r.schedule}` })),
      state,
      h("p", { class: "wb-blk-t-small wb-blk-t-muted", text: r.lastFire }),
      h("div", { class: "wb-blk-actions wb-blk-pl-btns" }, ...buttons));
  });
  const p = canWrite ? model.preview || null : null;
  const preview = p ? h("div", { class: "wb-blk-pl-preview", "data-part": "routine-preview", role: "group", "aria-label": `Approve ${p.name}` },
    p.changed ? h("div", { role: "status", tabindex: "-1", "data-key": `changed ${p.name}` }, note("warn", "The content changed. Read it again before you approve.")) : null,
    h("p", { class: "wb-blk-pl-preview-t" }, h("b", { text: `Approve ${p.name}` })),
    h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-note", text: `${p.schedule} · flow ${p.flow} · model ${p.model}` }),
    h("p", { class: "wb-blk-pl-sub", text: "What the approval covers" }),
    kv(p.covers),
    p.warning ? note("warn", p.warning) : null,
    h("div", { class: "wb-blk-actions wb-blk-pl-btns is-wrap" },
      button("Close", handlers.onClosePreview, { key: `close preview ${p.name}` }), p.warning ? button("Give this routine's consent", call(handlers.onConsent, p.name), { key: `consent ${p.name}` }) : null,
      button("Approve this content", call(handlers.onApprove, p.name), { kind: "solid", key: `approve ${p.name}` }))) : null;
  return { ...base, heed: said, body: [h("ul", { class: "pui-list wb-blk-pl-files" }, ...rows), preview, newRoutine] };
}

/**
 * @typedef {{ title: string, state: string, waiting?: boolean, actions: string[] }} VideoRow
 * @typedef {{ state: "ready" | "error", error?: string | null, posts: string[], videos: VideoRow[], lan?: boolean, recording?: import("./dropzone.js").DropFile | null,
 *   recordingError?: string | null, project?: string | null, sheet?: "half" | "full" | null }} VideosModel
 */

/** The sentence that stands for the upload and the download on the LAN page. */
export const LAN_LINE = "Recordings, stills and videos are added, seen and downloaded only on the page opened where the platform runs.";

/**
 * The videos: a new video from a recording and a post, then each video with its state and what it offers. On the LAN page the upload and the download
 * are replaced by their sentence.
 * @param {VideosModel} model
 * @param {{ onRecording?: (files: FileList | File[]) => void, onRemoveRecording?: (name: string) => void, onStart?: (post: string) => void,
 *   onVideoAction?: (title: string, action: string) => void, onRetry?: () => void }} handlers
 * @param {string} [prefix]
 * @returns {import("./place-panel.js").PanelView}
 */
export function videosView(model, handlers, prefix = "wb-blk-vid") {
  const base = { title: "Videos", name: "Videos", sheet: model.sheet, of: model.project };
  if (model.state === "error") return { ...base, body: [failure(model.error, handlers.onRetry)] };
  const lanLine = () => h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-lan", text: LAN_LINE });
  const select = h("select", { class: "pui-input wb-blk-pl-select" }, ...model.posts.map((p) => h("option", { text: p })), h("option", { value: "", text: "Choose a post" }));
  select.setAttribute("data-key", ofProject(model.project, "post"));
  const post = field({ label: "Post", control: select, id: `${prefix}-post` });
  const start = button("Upload and start", () => { if (handlers.onStart) handlers.onStart(/** @type {HTMLSelectElement} */ (select).value); }, { kind: "solid", key: "upload and start" });
  const recording = model.recording || null;
  const newVideo = section("New video", {},
    model.lan ? lanLine() : dropZone({ id: `${prefix}-rec`, label: "Recording", hint: `MP4 or MOV · up to ${byteSize(RECORDING_MAX_BYTES, true)}`, files: recording ? [recording] : [],
      error: model.recordingError || null, onFiles: handlers.onRecording, onRemove: handlers.onRemoveRecording }),
    post, model.lan ? null : h("div", { class: "wb-blk-actions wb-blk-pl-btns" }, start));
  /** @param {string} action */
  const sendsFile = (action) => action === "Download";
  const list = model.videos.length ? section("Videos, newest first", { count: model.videos.length },
    h("ul", { class: "pui-list wb-blk-pl-files" }, ...model.videos.map((v) => {
      const offered = model.lan ? v.actions.filter((a) => !sendsFile(a) && a !== "Watch the video") : v.actions;
      const buttons = offered.map((a) => button(a, () => { if (handlers.onVideoAction) handlers.onVideoAction(v.title, a); }, { key: `${a} ${v.title}` }));
      return h("li", { class: "pui-list-item wb-blk-pl-filerow" },
        h("p", { class: "wb-blk-pl-file-name" }, h("b", { text: v.title })),
        v.waiting ? h("p", { class: "wb-blk-t-small" }, h("span", { class: "wb-blk-pl-sw is-waiting", text: v.state })) : h("p", { class: "wb-blk-t-small wb-blk-t-muted", text: v.state }),
        buttons.length ? h("div", { class: "wb-blk-actions wb-blk-pl-btns" }, ...buttons) : null,
        model.lan && offered.length < v.actions.length ? lanLine() : null);
    }))) : null;
  return { ...base, body: [
    h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-note", text: "A new video starts from a recording and a post. It stops for you twice: to check the captions, and to approve the delivery." }),
    newVideo, list,
  ] };
}
