// @ts-check
// The mount of SCREEN-12, 13, 14 and 17, the channel, archive, source and reminders panels (`#/p/<id>/object/<kind>/<id>`), package C-6 of the new
// interface. One controller for the four place panels: it puts the screen of the route's kind in the base's frame (D-2: the screen builds no frame of
// its own), registers the one read that screen needs (`reads.use`: the project list for a channel, whose `messaging` names the bridges; `sources` for
// the Archive and a source; `reminders`), builds its model with `models/places.js` and wires its handlers to the client:
//   - the Archive's New source → `source-add`, then `source-import` with the file (`api.sourceAdd`, `api.sourceImport`: `…/sources/{name}/files`), file by
//     file, one after the other (a source is registered before its file is sent); the New source view (`blocks/place-new-source.js`) is drawn in the
//     Archive screen's own panel, since the screen draws the list alone; a row → the source's route, with "Back to Archive";
//   - the source's Upload → `source-import` with the file; Check for updates and Keep as version → `source-refresh` with no body (`…/refresh`); the
//     description's Save → `source-describe`; Remove from Archive → NEEDS_NEWER (G-28: no operation yet);
//   - the reminders' Set reminder → `remind`; Forget → `reminder-forget`; Restore → `reminder-restore`;
//   - the channel's links → the control room's Connections tab.
// No route of the service is named here: every call goes through the client the shell gives (`ctx.api`), and nothing is written that the person did
// not press. The refusal of a write is drawn as the service's own sentence where the control stands; a write's answer asks one reload of every read
// (the client's `onWrite`, which the shell registers).
//
// Close and Escape: a panel's Close goes to the route's parent (`ctx.close`). Escape inside a panel reaches the panel first and the shell's key handler
// after it, and both would close: so a close or a Back that an Escape caused is left to the shell's Escape (this mount's `escape` answers it), and done
// here only when the shell did not take that Escape (a field kept it).

import { createScreen as createChannelScreen } from "../../screens/channel_panel.js";
import { createScreen as createArchiveScreen } from "../../screens/archive_panel.js";
import { createScreen as createSourceScreen } from "../../screens/source_panel.js";
import { createScreen as createRemindersScreen } from "../../screens/reminders_panel.js";
import { shows } from "../../screens/frame.js";
import { newSourceView } from "../../blocks/place-new-source.js";
import { controlHash, objectHash } from "../routes.js";
import * as M from "../models/places.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("./index.js").Mounted} Mounted
 * @typedef {import("./index.js").Reads} Reads
 * @typedef {import("../reads.js").ReadHandle} ReadHandle
 * @typedef {import("../layers.js").EscapeStep} EscapeStep
 * @typedef {import("../../screens/frame.js").Frame} Frame
 * @typedef {"channel" | "archive" | "source" | "reminders"} PlaceKind
 * @typedef {{ name: string, size: number, arrayBuffer: () => Promise<ArrayBuffer> }} FileLike
 * @typedef {{ kind: PlaceKind, draw: () => void, close: () => void }} Controller
 */

/** The object kinds this mount draws (`mount/index.js` OBJECT_MOUNTS). */
export const KINDS = Object.freeze(/** @type {PlaceKind[]} */ (["channel", "archive", "source", "reminders"]));

/** The read each kind holds, by its name in the read cache. */
const READ_OF = Object.freeze(/** @type {Record<PlaceKind, "projects" | "sources" | "reminders">} */ ({
  channel: "projects", archive: "sources", source: "sources", reminders: "reminders",
}));

/**
 * The bytes of a file the person chose, in base64, as `source-import` takes them (`content_base64`).
 * @param {FileLike} file
 * @returns {Promise<string>}
 */
export async function base64Of(file) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let text = "";
  for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode.apply(null, Array.from(bytes.subarray(i, i + 0x8000)));
  return btoa(text);
}

/**
 * The sentence of a refused write: the service's own (`ApiError`), else a plain one.
 * @param {unknown} e
 */
function refusal(e) {
  const found = /** @type {{ message?: unknown }} */ (e && typeof e === "object" ? e : {});
  return typeof found.message === "string" && found.message ? found.message : "The service refused it.";
}

/** A copy of `errors` without the row `id`'s. @param {Record<string, string>} errors @param {number} id */
const without = (errors, id) => Object.fromEntries(Object.entries(errors).filter(([key]) => key !== String(id)));

/** @param {unknown} value @returns {value is Record<string, unknown>} */
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

/** @type {import("./index.js").Mount} */
export function mount(first) {
  let ctx = first;
  /** @type {Frame | null} */
  const frame = first.frame;
  let disposed = false;
  /** @type {string | null} */
  let project = null;
  /** @type {Map<string, ReadHandle>} */
  const held = new Map();
  /** @type {Controller | null} */
  let shown = null;
  // a close the mount makes itself (a route that left, another kind) tells nobody
  let quiet = false;
  // the panel the route's source was opened from on this page ("Back to Archive"); a deep link opens it with Close alone
  /** @type {string | null} */
  let from = null;
  // the Escape being handled now: a close it caused waits for the shell's own Escape (pending), a Back it caused is done here (handled)
  let escaping = false;
  let pending = false;
  let handled = false;

  // --- the reads ---------------------------------------------------------------------------------------------------------------------------

  /** The handle of the read `name` for the route's project, registered once. @param {"projects" | "sources" | "reminders"} name */
  function hold(name) {
    const found = held.get(name);
    if (found) return found;
    const p = /** @type {string} */ (project);
    const handle = name === "projects" ? ctx.reads.use({ read: "projects" }, ctx.api.projects)
      : name === "sources" ? ctx.reads.use({ project: p, read: "sources" }, ctx.api.sources, p)
        : ctx.reads.use({ project: p, read: "reminders" }, ctx.api.reminders, p);
    held.set(name, handle);
    return handle;
  }

  /** Let go of every read but `keep`. @param {string | null} keep */
  function releaseBut(keep) {
    for (const [name, handle] of [...held]) {
      if (name === keep) continue;
      handle.release();
      held.delete(name);
    }
  }

  /** @param {"projects" | "sources" | "reminders"} name */
  const stateOf = (name) => hold(name).state();
  /** @param {{ loaded: boolean, value: unknown }} state */
  const valueOf = (state) => (state.loaded ? state.value ?? null : null);

  // --- closing, Back and Escape ----------------------------------------------------------------------------------------------------------

  /** A panel closed itself (Close, Escape, the phone's sheet brought down): the route goes to its parent, unless an Escape leaves that to the shell. */
  function closed() {
    if (quiet || disposed) return;
    if (escaping) { pending = true; return; }
    ctx.close();
  }

  /** "Back to <opener>": the opener's route. @param {string} hash */
  function goBack(hash) {
    if (escaping) handled = true;
    ctx.go(hash);
  }

  /** The Escape key, seen before the panel's own listener: what it causes is settled once the shell has seen it too. @param {KeyboardEvent} event */
  function onKeyCapture(event) {
    if (!event || event.key !== "Escape") return;
    escaping = true;
    pending = false;
    handled = false;
    setTimeout(() => {
      const wait = pending;
      escaping = false;
      pending = false;
      handled = false;
      if (wait && !disposed) ctx.close();     // the shell left this Escape alone (a field kept it): the panel closed, so the route follows
    }, 0);
  }
  if (frame) frame.el.addEventListener("keydown", onKeyCapture, true);

  /** Take the shown panel away without telling anyone. */
  function closeShown() {
    if (!shown) return;
    const was = shown;
    shown = null;
    quiet = true;
    try { was.close(); } finally { quiet = false; }
  }

  // --- the channel panel (SCREEN-12) -------------------------------------------------------------------------------------------------------

  /** @returns {Controller} */
  function channelController() {
    const f = /** @type {Frame} */ (frame);
    const screen = createChannelScreen({ frame: f, agentLook: ctx.agentLook, handlers: {
      onClose: closed,
      onRetry: () => { hold("projects").reload(); },
      onOpenHolders: () => ctx.go(controlHash(/** @type {string} */ (project), "connections")),
      onOpenConnections: () => ctx.go(controlHash(/** @type {string} */ (project), "connections")),
    } });
    let last = "";
    return {
      kind: "channel",
      draw() {
        const state = stateOf("projects");
        const model = M.channelModel({ platform: String(ctx.route.objectId || ""), projects: valueOf(state), error: state.error });
        if (!model) return;
        const key = JSON.stringify(model);
        if (key === last && shows(f, screen.panel.el)) return;
        last = key;
        screen.set({ channel: model });
      },
      close() { screen.set({ channel: null }); },
    };
  }

  // --- the Archive (SCREEN-13) and its New source view -------------------------------------------------------------------------------------

  /** @returns {Controller} */
  function archiveController() {
    const f = /** @type {Frame} */ (frame);
    /** @type {"list" | "new"} */
    let view = "list";
    /** @type {import("../../blocks/place-new-source.js").NewSourceModel["place"]} */
    let place = null;
    /** @type {Array<M.PickedFile & { file: FileLike }>} */
    let picked = [];
    /** @type {{ short: string, description: string } | null} */
    let one = null;
    /** @type {string[]} the ids added on this page, drawn "just added" */
    let added = [];
    let busy = false;
    let last = "";

    const screen = createArchiveScreen({ frame: f, agentLook: ctx.agentLook, handlers: {
      onClose: closed,
      onNewSource: () => { view = "new"; place = null; picked = []; one = null; draw(); },
      onOpenSource: (id) => { from = "Archive"; ctx.go(objectHash(/** @type {string} */ (project), "source", id)); },
      onRetry: () => { hold("sources").reload(); },
    } });

    const viewHandlers = {
      onBack: () => { view = "list"; picked = []; one = null; place = null; draw(); },
      onPlace: (/** @type {string} */ key) => { place = /** @type {typeof place} */ (key); draw(); },
      onFiles: (/** @type {FileList | File[]} */ files) => {
        const chosen = /** @type {FileLike[]} */ (Array.from(/** @type {ArrayLike<File>} */ (files)));
        const fresh = chosen.map((file) => ({ name: String(file.name), size: Number(file.size) || 0, file, refused: null }));
        // one file shown in its own drop zone is replaced; the list of several gains the new ones (a name already there is kept once)
        picked = picked.length === 1 ? fresh : [...picked.filter((p) => !fresh.some((n) => n.name === p.name)), ...fresh];
        one = null;
        draw();
      },
      onRemoveFile: (/** @type {string} */ name) => { picked = picked.filter((p) => p.name !== name); one = null; draw(); },
      onAdd: (/** @type {{ short: string, description: string } | null} */ given) => { add(given); },
    };

    /**
     * Register and import each file the person chose, one after the other: a source is registered before its file is sent, and a file refused (by the
     * page's checks or by the service) stays in the view with its sentence while the others are added.
     * @param {{ short: string, description: string } | null} given
     */
    async function add(given) {
      if (busy || !project) return;
      busy = true;
      const p = project;
      const caps = valueOf(stateOf("sources"));
      const cap = isObject(caps) && isObject(caps.caps) && typeof caps.caps.original_bytes === "number" ? caps.caps.original_bytes : null;
      const plan = M.addPlan({ files: picked, one: given, cap });
      /** @type {string[]} */
      const done = [];
      /** @type {typeof picked} */
      const left = [];
      for (const [i, item] of plan.entries()) {
        const entry = picked[i];
        if (item.refused) { left.push({ ...entry, refused: item.refused }); continue; }
        try {
          await ctx.api.sourceAdd(p, item.short, "file", item.name, item.description ? { description: item.description } : {});
          await ctx.api.sourceImport(p, item.short, item.name, await base64Of(entry.file));
          done.push(item.short);
        } catch (e) {
          left.push({ ...entry, refused: refusal(e) });
        }
      }
      busy = false;
      if (disposed || project !== p) return;
      if (done.length) added = done;
      if (left.length) {
        picked = left;
        one = given;
      } else {
        view = "list";
        picked = [];
        one = null;
        place = null;
      }
      last = "";
      draw();
    }

    function draw() {
      if (disposed || !shown || shown.kind !== "archive") return;
      const state = stateOf("sources");
      const archive = M.archiveModel({ sources: valueOf(state), error: state.error, canWrite: ctx.can("source-add") && ctx.can("source-import"), added });
      if (!archive) return;
      // New source is offered only where the page may add a source and the list was read
      if (view === "new" && (!archive.canWrite || archive.state === "error")) view = "list";
      if (view === "new") {
        const model = M.newSourceModel({ place, files: picked, one });
        const key = `new ${JSON.stringify(model)}`;
        if (key === last && shows(f, screen.panel.el)) return;
        if (!shows(f, screen.panel.el)) screen.set({ archive });
        last = key;
        screen.panel.set(newSourceView(model, viewHandlers, "wb-app-ns"));
        return;
      }
      const key = `list ${JSON.stringify(archive)}`;
      if (key === last && shows(f, screen.panel.el)) return;
      last = key;
      screen.set({ archive });
    }

    return { kind: "archive", draw, close() { screen.set({ archive: null }); } };
  }

  // --- the source panel (SCREEN-14) --------------------------------------------------------------------------------------------------------

  /** @returns {Controller} */
  function sourceController() {
    const f = /** @type {Frame} */ (frame);
    /** @type {M.SourceMemory} */
    let memory = {};
    /** @type {FileLike | null} */
    let file = null;
    /** @type {string | null} the source the memory is of */
    let of = null;
    let busy = false;
    let last = "";

    const id = () => String(ctx.route.objectId || "");
    /** The newest version of the source as the read gives it: its file name and number. */
    function newest() {
      const found = M.sourcesOf(valueOf(stateOf("sources"))).find((s) => s.id === id());
      return found ? { name: found.catalog && found.catalog.name ? String(found.catalog.name) : "", version: typeof found.version === "number" ? found.version : null } : null;
    }
    /** The service's limit on a file's size, from the read. */
    function cap() {
      const value = valueOf(stateOf("sources"));
      return isObject(value) && isObject(value.caps) && typeof value.caps.original_bytes === "number" ? value.caps.original_bytes : null;
    }

    /**
     * Send one write of this source and draw its line or its refusal. `done` turns the answer into the memory after it; `failed` the refusal.
     * @param {() => Promise<unknown>} send @param {(answer: unknown) => M.SourceMemory} done @param {(sentence: string) => M.SourceMemory} failed
     */
    async function write(send, done, failed) {
      if (busy) return;
      busy = true;
      const at = id();
      /** @type {M.SourceMemory} */
      let next;
      try {
        next = done(await send());
      } catch (e) {
        next = failed(refusal(e));
      }
      busy = false;
      if (disposed || at !== id()) return;
      memory = next;
      draw();
    }

    const actions = {
      onUpload: (/** @type {FileList | File[]} */ files) => {
        const chosen = /** @type {FileLike[]} */ (Array.from(/** @type {ArrayLike<File>} */ (files)))[0];
        if (!chosen) return;
        file = chosen;
        const limit = cap();
        const n = newest();
        const size = Number(chosen.size) || 0;
        memory = { ...memory, line: null, upload: { open: true, file: { name: String(chosen.name), size },
          error: limit !== null && size > limit ? `${chosen.name} is larger than ${M.sizeWords(limit)}.` : null,
          warning: n ? M.typeWarning(String(chosen.name), n.name, n.version) : null } };
        draw();
      },
      onRemoveUpload: () => { file = null; memory = { ...memory, upload: { open: true, file: null } }; draw(); },
      onUploadCancel: () => { file = null; memory = { ...memory, upload: null }; draw(); },
      onUploadSend: () => {
        const chosen = file;
        if (!chosen || !project || (memory.upload && memory.upload.error)) return;
        const p = project;
        write(async () => ctx.api.sourceImport(p, id(), String(chosen.name), await base64Of(chosen)),
          (answer) => { file = null; return { line: M.importWords(answer) }; },
          (sentence) => ({ ...memory, upload: { ...(memory.upload || {}), open: true, error: sentence } }));
      },
      onCheck: () => refresh(),
      onKeep: () => refresh(),
      onSaveDescription: (/** @type {string} */ text) => {
        if (!project) return;
        const p = project;
        memory = { ...memory, editing: true, draft: text };
        write(() => ctx.api.sourceDescribe(p, id(), text),
          () => ({ line: text.trim() ? "Description saved." : "Description cleared." }),
          (sentence) => ({ ...memory, editing: true, draft: text, line: sentence }));
      },
      // Remove from Archive has no operation yet (G-28)
      onRemove: () => { memory = { ...memory, line: M.NEEDS_NEWER }; draw(); },
      onRetry: () => { hold("sources").reload(); },
    };

    /** Check for updates, or keep a file changed outside openhora as a version: `source-refresh` with no body. */
    function refresh() {
      if (!project) return;
      const p = project;
      write(() => ctx.api.sourceRefresh(p, id()), (answer) => ({ line: M.refreshWords(answer) }), (sentence) => ({ ...memory, line: sentence }));
    }

    const screen = createSourceScreen({ frame: f, agentLook: ctx.agentLook, handlers: {
      source: actions,
      onClose: closed,
      onBack: () => { goBack(objectHash(/** @type {string} */ (project), "archive", "sources")); },
    } });

    function draw() {
      if (disposed || !shown || shown.kind !== "source") return;
      if (of !== id()) { of = id(); memory = {}; file = null; last = ""; }
      const state = stateOf("sources");
      const model = M.sourceModel({ id: id(), sources: valueOf(state), error: state.error, canWrite: ctx.can("source-describe") && ctx.can("source-import")
        && ctx.can("source-refresh"), back: from, memory });
      if (!model) return;
      const key = JSON.stringify(model);
      if (key === last && shows(f, screen.panel.el)) return;
      last = key;
      screen.set({ source: model });
    }

    return { kind: "source", draw, close() { screen.set({ source: null }); } };
  }

  // --- the reminders panel (SCREEN-17) -----------------------------------------------------------------------------------------------------

  /** @returns {Controller} */
  function remindersController() {
    const f = /** @type {Frame} */ (frame);
    /** @type {import("../models/places.js").Reminder[]} */
    let forgotten = [];
    /** @type {Record<string, string>} */
    let rowErrors = {};
    /** @type {string | null} */
    let saved = null;
    /** @type {number | null} */
    let fresh = null;
    /** @type {{ sent: { time: string, text: string, recipient: string } | null, error: string | null }} */
    let form = { sent: null, error: null };
    // the form is given to the screen only when it changed (the screen keeps what the person typed otherwise), and the list's view after a set
    let formVersion = 1;
    let formDrawn = 0;
    /** @type {"list" | null} */
    let toList = null;
    let busy = false;
    let last = "";

    /**
     * Send one write and draw what it left. @param {() => Promise<unknown>} send @param {(answer: unknown) => void} done
     * @param {(sentence: string) => void} failed
     */
    async function write(send, done, failed) {
      if (busy) return;
      busy = true;
      const p = project;
      try {
        done(await send());
      } catch (e) {
        failed(refusal(e));
      }
      busy = false;
      if (disposed || project !== p) return;
      draw();
    }

    const screen = createRemindersScreen({ frame: f, agentLook: ctx.agentLook, handlers: {
      onClose: closed,
      onSet: (value) => {
        if (!project) return;
        const p = project;
        write(() => ctx.api.remind(p, value.time, value.text, { to: value.recipient }), (answer) => {
          const a = isObject(answer) ? answer : {};
          const made = isObject(a.reminder) && typeof a.reminder.id === "number" ? a.reminder.id : null;
          saved = typeof a.reply === "string" ? a.reply : null;
          fresh = made;
          form = { sent: null, error: null };
          formVersion += 1;
          toList = "list";
        }, (sentence) => { form = { sent: value, error: sentence }; formVersion += 1; });
      },
      onForget: (id) => {
        if (!project) return;
        const p = project;
        write(() => ctx.api.reminderForget(p, id), (answer) => {
          const a = isObject(answer) ? answer : {};
          const gone = isObject(a.reminder) && typeof a.reminder.id === "number" ? /** @type {import("../models/places.js").Reminder} */ (a.reminder) : null;
          if (gone) forgotten = [gone, ...forgotten.filter((r) => r.id !== gone.id)];
          saved = typeof a.reply === "string" ? a.reply : null;
          rowErrors = without(rowErrors, id);
        }, (sentence) => { rowErrors = { ...rowErrors, [String(id)]: sentence }; });
      },
      onRestore: (id) => {
        if (!project) return;
        const p = project;
        write(() => ctx.api.reminderRestore(p, id), (answer) => {
          const a = isObject(answer) ? answer : {};
          if (a.none === true) { rowErrors = { ...rowErrors, [String(id)]: M.NOTHING_BACK }; return; }
          forgotten = forgotten.filter((r) => r.id !== id);
          saved = typeof a.reply === "string" ? a.reply : null;
          fresh = isObject(a.reminder) && typeof a.reminder.id === "number" ? a.reminder.id : null;
          rowErrors = without(rowErrors, id);
        }, (sentence) => { rowErrors = { ...rowErrors, [String(id)]: sentence }; });
      },
      onRetry: () => { hold("reminders").reload(); },
    } });

    function draw() {
      if (disposed || !shown || shown.kind !== "reminders") return;
      const state = stateOf("reminders");
      const reminders = M.remindersModel({ reminders: valueOf(state), error: state.error, canWrite: ctx.can("remind") && ctx.can("reminder-forget")
        && ctx.can("reminder-restore"), memory: { forgotten, rowErrors, saved, fresh } });
      if (!reminders) return;
      const newForm = formVersion !== formDrawn;
      const key = JSON.stringify(reminders);
      if (key === last && !newForm && !toList && shows(f, screen.panel.el)) return;
      last = key;
      /** @type {Parameters<typeof screen.set>[0]} */
      const model = { reminders };
      if (newForm) { model.form = M.reminderFormModel({ sent: form.sent, error: form.error }); formDrawn = formVersion; }
      if (toList) { model.view = toList; toList = null; }
      screen.set(model);
    }

    return { kind: "reminders", draw, close() { screen.set({ reminders: null }); } };
  }

  // --- the route ---------------------------------------------------------------------------------------------------------------------------

  /** @param {PlaceKind} kind @returns {Controller} */
  function controllerOf(kind) {
    if (kind === "channel") return channelController();
    if (kind === "archive") return archiveController();
    if (kind === "source") return sourceController();
    return remindersController();
  }

  /** Draw the route's panel: its read held, its screen made when the kind changed, its model set. */
  function draw() {
    if (disposed || !frame) return;
    const route = ctx.route;
    const kind = route.name === "object" && route.kind && (/** @type {readonly string[]} */ (KINDS)).includes(route.kind)
      ? /** @type {PlaceKind} */ (route.kind) : null;
    if (!kind || !route.project) { closeShown(); releaseBut(null); return; }
    if (project !== route.project) {
      // another project: nothing of the last one is kept, its reads or its panel's memory
      closeShown();
      releaseBut(null);
      project = route.project;
      from = null;
    }
    if (kind !== "source") from = null;
    hold(READ_OF[kind]);
    if (!shown || shown.kind !== kind) {
      const was = shown;
      shown = controllerOf(kind);
      shown.draw();
      // the panel shown before goes once the new one stands in its place (a hosted screen takes away only what it put there)
      if (was) { quiet = true; try { was.close(); } finally { quiet = false; } }
    } else {
      shown.draw();
    }
    releaseBut(READ_OF[kind]);
  }

  draw();

  return {
    update(next) {
      ctx = next;
      draw();
    },
    dispose() {
      if (disposed) return;
      closeShown();
      disposed = true;
      releaseBut(null);
      if (frame) frame.el.removeEventListener("keydown", onKeyCapture, true);
    },
    /** One press of Escape: a Back this mount did for it is the whole step; a close it left to the shell lets the shell close to the parent. */
    escape(/** @type {EscapeStep} */ _step) {
      if (!escaping) return false;
      if (handled) { handled = false; return true; }
      pending = false;
      return false;
    },
  };
}
