// @ts-check
// The mount of SCREEN-12, 13, 14 and 17, the channel, archive, source and reminders panels (`#/p/<id>/object/<kind>/<id>`), package C-6 of the new
// interface. One controller for the four place panels: it puts the screen of the route's kind in the base's frame (D-2: the screen builds no frame of
// its own), registers the reads that screen needs (`reads.use`), builds its model with `models/places.js` and wires its handlers to the client:
//   - the channel: `platforms` (G-9), `config-read` (G-1), `what-leaves` (G-10), `interpreter-status` (G-14), and the project list, whose `messaging`
//     names the bridges for a service that lacks the platforms read; its links → the control room's Connections tab;
//   - the Archive: `sources` (with its removed sources, G-28); Restore and Undo → `source-restore`; New source → `source-add-and-import` (G-30) file by
//     file, or for a service that lacks it `source-add` then `source-import` with the file; the Drive, OneDrive and Notion pickers read
//     `source-connections` and `source-browse` (G-31) and add the items checked by `source-add-and-import`; the New source view
//     (`blocks/place-new-source.js`) is drawn in the Archive screen's own panel, since the screen draws the list alone; a row → the source's route;
//   - the source: `sources`, `source-versions` (Download → the version's original file, saved and never drawn) and `what-leaves`; Upload → `source-import` with the file;
//     Check for updates and Keep as version → `source-refresh` with no body; the description's Save → `source-describe`; Remove from Archive →
//     `source-remove` (G-28), then the Archive with the line and its Undo;
//   - the reminders: `reminders` (with the recently cancelled, G-12) and `reminder-recipients`; Set reminder → `remind` with the recipient's
//     reference (while the service lacks the recipients read, one line stands where New reminder would); Forget → `reminder-forget`; Restore →
//     `reminder-restore`.
// No route of the service is named here: every call goes through the client the shell gives (`ctx.api`), and nothing is written that the person did
// not press. The refusal of a write is drawn as the service's own sentence where the control stands; a write's answer asks one reload of every read
// (the client's `onWrite`, which the shell registers). A read is held while its panel shows it and let go when it no longer does (one read per resource).
//
// Close and Escape: a panel's Close goes to the route's parent (`ctx.close`). Escape inside a panel reaches the panel first and the shell's key handler
// after it, and both would close: so a close or a Back that an Escape caused is left to the shell's Escape (this mount's `escape` answers it). A focused
// field that holds typed text keeps Escape: the press stops at the panel before the panel sees it (`keepFieldEscape`), and nothing closes.

import { createScreen as createChannelScreen } from "../../screens/channel_panel.js";
import { createScreen as createArchiveScreen } from "../../screens/archive_panel.js";
import { createScreen as createSourceScreen } from "../../screens/source_panel.js";
import { createScreen as createRemindersScreen } from "../../screens/reminders_panel.js";
import { shows } from "../../screens/frame.js";
import { routeMissing } from "../models/gaps.js";
import { plainFileName } from "../models/upload-name.js";
import { newSourceView, PICKERS } from "../../blocks/place-new-source.js";
import { controlHash, objectHash } from "../routes.js";
import * as M from "../models/places.js";
import { failureOf, panelStateOf, waitsAcceptance } from "../models/panel-state.js";
import { createWaiting } from "../waiting.js";
import { newPress } from "../../longform/steps-running.js";
import { keepFieldEscape } from "./detail.js";
import { createUnsent } from "../unsent.js";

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

/** Set reminder with no answer after this long is given up: the person is told that it may be set, and nothing is sent again. */
const REMIND_WAIT_MS = 60000;
const NO_ANSWER = new Error("no answer to Set reminder");

/** The answer of a send, or `NO_ANSWER`. @param {Promise<unknown>} sent */
const answered = (sent) => new Promise((resolve, reject) => {
  const timer = setTimeout(() => reject(NO_ANSWER), REMIND_WAIT_MS);
  sent.then(resolve, reject).finally(() => clearTimeout(timer));
});

/** A copy of `errors` without the row `id`'s. @param {Record<string, string>} errors @param {number} id */
const without = (errors, id) => Object.fromEntries(Object.entries(errors).filter(([key]) => key !== String(id)));

/** @param {unknown} value @returns {value is Record<string, unknown>} */
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

/** Whether a refusal is a route the service does not have (a 404 with no sentence of its own, or a 405 method): an older service. @param {unknown} e */
function missing(e) {
  return routeMissing(/** @type {any} */ (e));
}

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
  // the object URL of the last version saved, let go when another is saved or the mount goes
  /** @type {string | null} */
  let openedUrl = null;
  // the source removed from its panel a moment ago: the Archive says so with Undo (G-28)
  /** @type {string | null} */
  let removedNow = null;
  // the Escape being handled now: a close it caused waits for the shell's own Escape (pending), a Back it caused is done here (handled)
  let escaping = false;
  let pending = false;
  let handled = false;
  /** The store a context built by hand does not give (a test). */
  const spare = createUnsent();
  const store = () => ctx.unsent || spare;
  /** The store knows the places this mount shows by this. */
  const shower = {};

  // --- the reads ---------------------------------------------------------------------------------------------------------------------------

  // the keys a draw touched: a read no draw of the shown panel touches any more is let go when that draw ends
  /** @type {Set<string> | null} */
  let touched = null;

  /**
   * The handle of the read `read` (its client function `fn` with `args`), registered once and held while a draw touches it.
   * @param {string} read @param {(...args: any[]) => Promise<unknown>} fn @param {unknown[]} args @param {boolean} [global] a read of the whole service
   */
  function hold(read, fn, args, global = false) {
    const key = `${read} ${JSON.stringify(args)}`;
    if (touched) touched.add(key);
    const found = held.get(key);
    if (found) return found;
    const handle = global ? ctx.reads.use({ read }, fn, ...args) : ctx.reads.use({ project: /** @type {string} */ (project), read }, fn, ...args);
    held.set(key, handle);
    return handle;
  }

  /** The state of a read: its answer (null while not read) and its error. @param {ReadHandle} handle */
  function stateOf(handle) {
    const state = handle.state();
    return { value: state.loaded ? state.value ?? null : null, error: state.error };
  }

  /** The reads the route's panel uses now, by name. */
  const R = {
    projects: () => hold("projects", ctx.api.projects, [], true),
    sources: () => hold("sources", ctx.api.sources, [project]),
    reminders: () => hold("reminders", ctx.api.reminders, [project]),
    recipients: () => hold("reminder-recipients", ctx.api.reminderRecipients, [project]),
    platforms: () => hold("platforms", ctx.api.platforms, [project]),
    config: () => hold("config-read", ctx.api.configRead, [project]),
    leaves: () => hold("what-leaves", ctx.api.whatLeaves, [project]),
    interpreter: () => hold("interpreter-status", ctx.api.interpreterStatus, [project]),
    versions: (/** @type {string} */ id) => hold("source-versions", ctx.api.sourceVersions, [project, id]),
    connections: () => hold("source-connections", ctx.api.sourceConnections, [project]),
    browse: (/** @type {string} */ provider, /** @type {{ folder?: string, search?: string }} */ where) => hold("source-browse", ctx.api.sourceBrowse, [project, provider, where]),
  };

  /** Let go of every read whose key is not in `keep` (null: every read). @param {Set<string> | null} keep */
  function releaseBut(keep) {
    for (const [key, handle] of [...held]) {
      if (keep && keep.has(key)) continue;
      handle.release();
      held.delete(key);
    }
  }

  /**
   * Run one draw of the shown panel and let go of the reads it no longer touched (a draw inside a draw is part of it).
   * @param {() => void} fn
   */
  function drawing(fn) {
    if (touched) { fn(); return; }
    touched = new Set();
    try { fn(); } finally {
      const keep = touched;
      touched = null;
      // a draw that touched no read (a panel no longer shown, a write's answer after the route moved) lets nothing go
      if (keep.size) releaseBut(keep);
    }
  }

  // --- closing, Back and Escape ----------------------------------------------------------------------------------------------------------

  /** A panel closed itself (Close, Escape, the phone's sheet brought down): the route goes to its parent, unless an Escape leaves that to the shell. */
  function closed() {
    if (quiet || disposed) return;
    if (escaping) { pending = true; return; }
    ctx.close();
  }

  /**
   * "Back to <opener>": the opener's route, reached by the close rule (Back when the entry before is the opener, else a replace), so that the browser's
   * Back never reopens the panel just left. @param {string} hash
   */
  function goBack(hash) {
    if (escaping) handled = true;
    ctx.close(hash);
  }

  /** The Escape key, seen before the panel's own listener: what it causes is settled once the shell has seen it too. @param {KeyboardEvent} event */
  function onKeyCapture(event) {
    if (!event || event.key !== "Escape") return;
    escaping = true;
    pending = false;
    handled = false;
    // the shell answers this press (`escape` below) in its own turn; a press it leaves alone closes nothing here either (a field that keeps Escape
    // never reaches the panel: `keepFieldEscape`)
    setTimeout(() => {
      escaping = false;
      pending = false;
      handled = false;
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
      onRetry: () => { for (const read of [R.projects(), R.platforms(), R.config(), R.leaves(), R.interpreter()]) read.reload(); },
      onOpenHolders: () => ctx.go(controlHash(/** @type {string} */ (project), "connections")),
      onOpenConnections: () => ctx.go(controlHash(/** @type {string} */ (project), "connections")),
    } });
    keepFieldEscape(screen.panel.el);   // a field with typed text keeps Escape: the panel does not close on it
    let last = "";
    return {
      kind: "channel",
      draw() {
        const list = stateOf(R.projects());
        const platforms = stateOf(R.platforms());
        const config = stateOf(R.config());
        const leaves = stateOf(R.leaves());
        const interpreter = stateOf(R.interpreter());
        const model = M.channelModel({ platform: String(ctx.route.objectId || ""), projects: list.value, error: list.error, platforms: platforms.value,
          platformsError: platforms.error, config: config.value, configError: config.error, leaves: leaves.value, leavesError: leaves.error,
          interpreter: interpreter.value, interpreterError: interpreter.error });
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
    /** @type {string | null} the refusal of the one item checked in a picker */
    let pickError = null;
    /** @type {string[]} the ids added on this page, drawn "just added" */
    let added = [];
    // a picker's place: the folders opened (their ids and names), the search, and the ids checked
    /** @type {Array<{ id: string, name: string }>} */
    let path = [];
    let query = "";
    /** @type {string[]} */
    let checked = [];
    /** @type {string | null} the last restore's line */
    let line = null;
    // the person is typing in the picker's search: the view drawn again gives the field the focus back, the caret at its end
    let searching = false;
    let busy = false;
    let last = "";

    /** Leave the New source view for the list. */
    function toList() { view = "list"; picked = []; one = null; place = null; path = []; query = ""; checked = []; pickError = null; }

    /** @param {string} id */
    async function restore(id) {
      if (busy || !project) return;
      busy = true;
      const p = project;
      try {
        await ctx.api.sourceRestore(p, id);
        line = `${id} is back in the Archive.`;
        if (removedNow === id) removedNow = null;
      } catch (e) {
        line = refusal(e);
      }
      busy = false;
      if (disposed || project !== p) return;
      last = "";
      draw();
    }

    const screen = createArchiveScreen({ frame: f, agentLook: ctx.agentLook, handlers: {
      onClose: closed,
      onNewSource: () => { toList(); view = "new"; line = null; draw(); },
      onOpenSource: (id) => { from = "Archive"; ctx.go(objectHash(/** @type {string} */ (project), "source", id)); },
      onRestore: (id) => { restore(id); },
      onUndo: () => { if (removedNow) restore(removedNow); },
      onRetry: () => { R.sources().reload(); },
    } });
    keepFieldEscape(screen.panel.el);   // a field with typed text keeps Escape: the panel does not close on it

    /** The picker's provider and the folder it lists, for the reads. */
    const provider = () => (place && place !== "computer" ? M.PROVIDERS[place] : null);
    const where = () => {
      /** @type {{ folder?: string, search?: string }} */
      const out = {};
      if (path.length) out.folder = path[path.length - 1].id;
      if (query.trim()) out.search = query.trim();
      return out;
    };
    /** The items of the picker's listing, as read. */
    const listed = () => {
      const kind = provider();
      return kind ? M.browseItems(stateOf(R.browse(kind, where())).value) : [];
    };

    const viewHandlers = {
      onBack: () => { searching = false; toList(); draw(); },
      onPlace: (/** @type {string} */ key) => { searching = false; place = /** @type {typeof place} */ (key); path = []; query = ""; checked = []; one = null; pickError = null; draw(); },
      onFiles: (/** @type {FileList | File[]} */ files) => {
        const chosen = /** @type {FileLike[]} */ (Array.from(/** @type {ArrayLike<File>} */ (files)));
        const fresh = chosen.map((file) => ({ name: String(file.name), size: Number(file.size) || 0, file, refused: null }));
        // one file shown in its own drop zone is replaced; the list of several gains the new ones (a name already there is kept once)
        picked = picked.length === 1 ? fresh : [...picked.filter((p) => !fresh.some((n) => n.name === p.name)), ...fresh];
        one = null;
        draw();
      },
      onRemoveFile: (/** @type {string} */ name) => { picked = picked.filter((p) => p.name !== name); one = null; draw(); },
      onAdd: (/** @type {{ short: string, description: string } | null} */ given) => { if (place === "computer") add(given); else addPicked(given); },
      onOpenFolder: (/** @type {string} */ name) => {
        const found = listed().find((i) => i.kind === "folder" && i.name === name);
        if (!found) return;
        searching = false;
        path = [...path, { id: found.id, name: found.name }];
        checked = [];
        one = null;
        draw();
      },
      onCrumb: (/** @type {number} */ index) => { searching = false; path = path.slice(0, Math.max(0, index)); checked = []; one = null; draw(); },
      onPick: (/** @type {string} */ name, /** @type {boolean} */ on) => {
        const found = listed().find((i) => i.name === name && i.kind !== "folder");
        if (!found) return;
        searching = false;
        checked = on ? [...checked.filter((id) => id !== found.id), found.id] : checked.filter((id) => id !== found.id);
        one = null;
        pickError = null;
        draw();
      },
      onSearch: (/** @type {string} */ text) => { query = text; checked = []; one = null; searching = true; draw(); },
      onRetry: () => { R.connections().reload(); const kind = provider(); if (kind) R.browse(kind, where()).reload(); },
    };

    /**
     * Register and import each file the person chose, one after the other: `source-add-and-import` (G-30) registers a source with its first version or
     * refuses it whole; a service that lacks it gets `source-add` then `source-import`. A file refused (by the page's checks or by the service) stays in
     * the view with its sentence while the others are added.
     * @param {{ short: string, description: string } | null} given
     */
    async function add(given) {
      if (busy || !project) return;
      busy = true;
      draw();
      const p = project;
      const caps = stateOf(R.sources()).value;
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
          const content = await base64Of(entry.file);
          const plain = plainFileName(item.name);
          /** @type {Record<string, string>} */
          const fields = { source_id: item.short, name: item.name, content_base64: content };
          if (item.description) fields.description = item.description;
          try {
            await ctx.api.sourceAddAndImport(p, fields);
          } catch (e) {
            if (!missing(e)) throw e;
            // a service that lacks the one-request add: the source is registered, then its file is sent
            await ctx.api.sourceAdd(p, item.short, "file", item.name, item.description ? { description: item.description } : {});
            await ctx.api.sourceImport(p, item.short, plain, content);
          }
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
        toList();
      }
      last = "";
      draw();
    }

    /**
     * Add each item checked in a picker by `source-add-and-import` (G-30) with its provider and its id, under the short name of its name (or the one the
     * person typed for one item). A refusal keeps the view with the service's sentence.
     * @param {{ short: string, description: string } | null} given
     */
    async function addPicked(given) {
      const kind = provider();
      if (busy || !project || !kind) return;
      busy = true;
      draw();
      const p = project;
      const items = listed().filter((i) => checked.includes(i.id));
      const plan = M.addPlan({ files: items.map((i) => ({ name: i.name, size: typeof i.bytes === "number" ? i.bytes : 0 })), one: items.length === 1 ? given : null });
      /** @type {string[]} */
      const done = [];
      /** @type {string[]} */
      const refused = [];
      for (const [n, item] of plan.entries()) {
        if (item.refused) { refused.push(item.refused); continue; }
        /** @type {Record<string, string>} */
        const fields = { source_id: item.short, provider: kind, item: items[n].id };
        if (item.description) fields.description = item.description;
        try {
          await ctx.api.sourceAddAndImport(p, fields);
          done.push(item.short);
        } catch (e) {
          refused.push(`${items[n].name}: ${refusal(e)}`);
        }
      }
      busy = false;
      if (disposed || project !== p) return;
      if (done.length) added = done;
      if (refused.length) {
        checked = items.filter((_i, n) => !done.includes(plan[n].short)).map((i) => i.id);
        one = given;
        pickError = refused.join(" ");
      } else {
        toList();
      }
      last = "";
      draw();
    }

    function draw() {
      if (disposed || !shown || shown.kind !== "archive") return;
      drawing(() => {
        const state = stateOf(R.sources());
        const archive = M.archiveModel({ sources: state.value, error: state.error, canWrite: ctx.can("source-add") && ctx.can("source-import"), added,
          removed: removedNow, line });
        if (!archive) return;
        if (!ctx.can("source-restore")) archive.removedList = [];
        // New source is offered only where the page may add a source and the list was read
        if (view === "new" && (!archive.canWrite || archive.state === "error")) toList();
        if (view === "new") {
          const kind = provider();
          /** @type {NonNullable<import("../../blocks/place-new-source.js").NewSourceModel["picker"]> | null} */
          let picker = null;
          /** @type {string[]} */
          let names = [];
          if (kind && place && place !== "computer") {
            const connections = stateOf(R.connections());
            // the listing is read once the account is known to be connected
            const listing = connections.value && !connections.error && M.isConnected(connections.value, place) ? stateOf(R.browse(kind, where()))
              : { value: null, error: null };
            const root = PICKERS[place].root;
            picker = M.pickerModel({ place, connections: connections.value, connectionsError: connections.error, browse: listing.value,
              browseError: listing.error, crumbs: root ? [root, ...path.map((x) => x.name)] : [], query, picked: checked });
            names = M.browseItems(listing.value).filter((i) => checked.includes(i.id)).map((i) => i.name);
          }
          const model = M.newSourceModel({ place, files: picked, one, picker, pickedNames: names, error: pickError, busy });
          const key = `new ${JSON.stringify(model)}`;
          if (key === last && shows(f, screen.panel.el)) return;
          if (!shows(f, screen.panel.el)) screen.set({ archive });
          last = key;
          screen.panel.set(newSourceView({ ...model, project }, viewHandlers, "wb-app-ns"));
          if (searching) {
            const field = /** @type {HTMLInputElement | null} */ (screen.panel.el.querySelector('input[type="search"]'));
            if (field) { field.focus(); const end = field.value.length; if (field.setSelectionRange) field.setSelectionRange(end, end); }
          }
          return;
        }
        const key = `list ${JSON.stringify(archive)}`;
        if (key === last && shows(f, screen.panel.el)) return;
        last = key;
        screen.set({ archive });
      });
    }

    return { kind: "archive", draw, close() { removedNow = null; screen.set({ archive: null }); } };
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
    // the download: the one file being read, and why the last one gave none. Apart from `memory`, which a write's answer replaces.
    /** @type {{ version: number, stop: AbortController } | null} */
    let saving = null;
    /** @type {string | null} */
    let notSavedWords = null;
    let allShown = false;
    /** The panel is of another source, or gone: its download is dropped. */
    function forget() {
      if (saving) saving.stop.abort();
      saving = null;
      notSavedWords = null;
      allShown = false;
    }

    const id = () => String(ctx.route.objectId || "");
    const descKey = () => store().key(project, "description", id());
    /** Whether a refusal says the project waits to be accepted: said then as the page says it, never with the service's path or command. @param {unknown} e */
    const waits = (e) => isObject(e) && waitsAcceptance(/** @type {any} */ (e), ctx.service.state !== "not-accepted" || Boolean(/** @type {{ accepted?: boolean }} */ (ctx.service).accepted));
    /** The sentence of a refused write of this source. @param {unknown} e */
    const why = (e) => (waits(e) ? failureOf({ status: 412 }).text : refusal(e));
    /** The description as the read gives it now. */
    function described() {
      const found = M.sourcesOf(stateOf(R.sources()).value).find((s) => s.id === id());
      return found && found.description ? String(found.description) : "";
    }
    /** A refusal of the description arrived while the panel is shown. */
    function heard() { last = ""; draw(); }

    /** The description is sent; it is kept until the service takes it. @param {string} text */
    function describe(text) {
      if (!project || busy) return;
      const p = project;
      const kept = store();
      const key = descKey();
      const began = kept.get(key)?.base ?? described();
      memory = { ...memory, editing: true, heldBack: false, line: null };
      const from = described().trim();
      kept.put(key, { text, base: began, from, refused: null, late: null });
      let discarded = false;
      const trip = kept.begin(key);
      write(async () => {
        try {
          await ctx.api.sourceDescribe(p, id(), text);
        } catch (e) {
          // a refusal of a text the person cancelled meanwhile, or that is read as saved after all, says nothing
          discarded = typeof kept.get(key)?.text !== "string";
          if (discarded || (isObject(e) && e.status === 401)) trip.unknown();
          else trip.refused(why(e));
          throw e;
        }
        trip.taken({ after: text, from });
      }, () => ({ line: text.trim() ? "Description saved." : "Description cleared." }),
      (sentence) => (discarded || typeof kept.get(key)?.text !== "string" ? memory : { ...memory, editing: true, line: sentence }));      // read as saved meanwhile: no refusal
    }
    /** The newest version of the source as the read gives it: its file name and number. */
    function newest() {
      const found = M.sourcesOf(stateOf(R.sources()).value).find((s) => s.id === id());
      return found ? { name: found.catalog && found.catalog.name ? String(found.catalog.name) : "", version: typeof found.version === "number" ? found.version : null } : null;
    }
    /** The service's limit on a file's size, from the read. */
    function cap() {
      const value = stateOf(R.sources()).value;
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
        next = failed(why(e));
      }
      busy = false;
      if (disposed || at !== id()) return;
      memory = next;
      last = "";     // the editor closes or stays by the answer, also when the answer's words are those of the one before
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
          error: limit !== null && size > limit ? `${chosen.name} is larger than ${M.sizeWords(limit, true)}.` : null,
          warning: n ? M.typeWarning(String(chosen.name), n.name, n.version) : null } };
        draw();
      },
      onRemoveUpload: () => { file = null; memory = { ...memory, upload: { open: true, file: null } }; draw(); },
      onUploadCancel: () => { file = null; memory = { ...memory, upload: null }; draw(); },
      onUploadSend: () => {
        const chosen = file;
        if (!chosen || !project || (memory.upload && memory.upload.error)) return;
        const p = project;
        if (busy) return;
        // the converter can take 20 to 30 seconds: Upload reads "Uploading..." and is off until the answer or the refusal
        memory = { ...memory, upload: { ...(memory.upload || {}), busy: true } };
        draw();
        write(async () => ctx.api.sourceImport(p, id(), plainFileName(String(chosen.name)), await base64Of(chosen)),
          (answer) => { file = null; return { line: M.importWords(answer) }; },
          (sentence) => ({ ...memory, upload: { ...(memory.upload || {}), open: true, busy: false, error: sentence } }));
      },
      onCheck: () => refresh(),
      onKeep: () => refresh(),
      onSaveDescription: (/** @type {string} */ text) => {
        const began = store().get(descKey())?.base;
        // a description changed meanwhile is not written over: nothing is sent, and the newer one is shown
        if (typeof began === "string" && began.trim() !== described().trim()) {
          store().put(descKey(), { text });
          memory = { ...memory, editing: true, heldBack: true };
          last = "";
          draw();
          return;
        }
        describe(text);
      },
      onSaveMineDescription: (/** @type {string} */ text) => {
        store().put(descKey(), { base: described() });
        describe(text);
      },
      onTypeDescription: (/** @type {string} */ text, /** @type {string} */ began) => {
        memory.editing = true;     // the editor stays open when the typed text is the saved one again
        if (text.trim() === described().trim()) store().put(descKey(), { text: null, base: null, refused: null, late: null });
        else store().put(descKey(), { text, base: store().get(descKey())?.base ?? began });
      },
      onCancelDescription: () => { store().drop(descKey()); memory = { ...memory, editing: false, heldBack: false }; },
      onShowAll: () => { allShown = true; },
      onUploadOpen: () => { memory = { ...memory, upload: { ...(memory.upload || {}), open: true } }; },
      onEditDescription: () => { memory = { ...memory, editing: true }; },
      // Download: the newest version's original file; a version's Download: that version's
      onOpen: () => { const v = M.versionsOf(stateOf(R.versions(id())).value).find((x) => x.kept !== false); if (v) save(v); },
      onOpenVersion: (/** @type {string} */ name) => {
        const v = M.versionsOf(stateOf(R.versions(id())).value).find((x) => M.versionName(x) === name);
        if (v) save(v);
      },
      // Remove from Archive (G-28): the Archive then says so, with Undo
      onRemove: () => {
        if (busy || !project) return;
        const p = project;
        const at = id();
        busy = true;
        ctx.api.sourceRemove(p, at).then(() => {
          busy = false;
          if (disposed || project !== p) return;
          removedNow = at;
          goBack(objectHash(p, "archive", "sources"));
        }, (e) => {
          busy = false;
          if (disposed || at !== id()) return;
          memory = { ...memory, line: missing(e) ? M.NEEDS_NEWER : why(e) };
          draw();
        });
      },
      onRetry: () => { again(); },
    };
    const again = () => Promise.all([R.sources(), R.versions(id()), R.leaves()].map((read) => read.reload()));

    /**
     * Save one version's original file on this device. It is never opened from here: an address made of the bytes has the page's own origin, so a web page
     * kept as a source would run with the page's token. One at a time. An answer that comes after the panel was left saves nothing.
     * @param {M.VersionEntry} v
     */
    async function save(v) {
      if (!project || saving) return;
      const p = project;
      const at = id();
      const press = { version: v.version, stop: new AbortController() };
      saving = press;
      notSavedWords = null;
      draw();
      const dropped = () => disposed || saving !== press || project !== p || at !== id();
      try {
        const { blob, name } = await ctx.api.sourceVersionFile(p, at, v.version, { signal: press.stop.signal });
        if (dropped()) return;
        // the bytes stay addressable while the browser saves them: the URL is let go when the next one is made, or when the mount goes
        if (openedUrl) URL.revokeObjectURL(openedUrl);
        openedUrl = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = openedUrl;
        link.download = name;
        link.click();
        saving = null;
      } catch (e) {
        if (dropped()) return;
        saving = null;
        notSavedWords = waits(e) ? why(e) : M.notSaved(e, v);
        R.versions(at).reload();      // a file cleaned meanwhile loses its Download
      }
      draw();
    }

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
    keepFieldEscape(screen.panel.el);   // a field with typed text keeps Escape: the panel does not close on it
    // why the panel cannot be drawn, under the source's own title: the panel opened before never stays under this address (PAGE-STATES)
    const waiting = createWaiting(f, { onClose: closed, onRetry: again, onBack: () => { goBack(objectHash(/** @type {string} */ (project), "archive", "sources")); } });

    function draw() {
      if (disposed || !shown || shown.kind !== "source") return;
      if (of !== id()) { of = id(); memory = {}; file = null; last = ""; forget(); }
      drawing(() => {
        const reads = [R.sources(), R.versions(id()), R.leaves()];
        const [state, versions, leaves] = reads.map(stateOf);
        const key_ = descKey();
        store().show(shower, [key_], heard);
        // a description has no hash: the text read, trimmed, is what a Save was sent over
        const { dropped } = store().settle(key_, described(), described().trim(), (a, b) => a.trim() === b.trim(), (_, from) => described().trim() !== from);
        // read as saved, also where its answer was lost: the editor closes, as the long texts do
        if (dropped) { memory = { ...memory, line: null, editing: false, heldBack: false }; last = ""; }
        const entry = store().get(key_);
        const written = typeof entry?.text === "string" ? { draft: entry.text, began: entry.base ?? null } : {};
        const shownMemory = { ...memory, ...written, editing: Boolean(memory.editing || written.draft !== undefined), line: memory.line || entry?.refused || null,
          opening: saving ? saving.version : null, openRefused: notSavedWords, allShown };
        const model = M.sourceModel({ id: id(), sources: state.value, error: state.error, versions: versions.value, versionsError: versions.error,
          leaves: leaves.value, leavesError: leaves.error, canWrite: ctx.can("source-describe") && ctx.can("source-import") && ctx.can("source-refresh"),
          canRemove: ctx.can("source-remove"), canDownload: ctx.can("source-version-file"), canReadMail: ctx.can("mail-read"), back: from, memory: shownMemory });
        // the list is what the panel cannot do without; the versions and what leaves are waited for, and a failed one is said in the panel
        const [listed, ...rest] = reads.map((read) => read.state());
        const blocked = panelStateOf(ctx.service, [listed]) || (model ? null : panelStateOf(ctx.service, rest.filter((read) => !read.error)));
        const of_ = `${project}/${id()}`;
        if (blocked || !model) {
          last = "";
          if (blocked) waiting.show({ of: of_, title: id(), name: `Source ${id()}`, back: from, sheet: { kind: "panel" }, state: blocked });
          return;
        }
        // what is typed is not in the key: a key press never draws the panel again
        const key = JSON.stringify({ ...model, description: model.saved ?? model.description, saved: undefined, began: undefined, editing: undefined });
        if (key === last && shows(f, screen.panel.el)) return;
        last = key;
        waiting.give(() => screen.set({ source: { ...model, project } }), of_);
      });
    }

    return { kind: "source", draw, close() { forget(); of = null; waiting.dispose(); store().show(shower, [], null); screen.set({ source: null }); } };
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
    /** @type {{ project: string | null, line: string } | null} said over the form, when the person typed on while their press was out */
    let formSaid = null;
    // what was typed and not set, and the refusal said beside it, are the page's store's (KEEP-TYPED): they come back after a close, never in another project
    const formKey = () => store().key(project, "reminder");
    const shower = {};
    /** An answer or a refusal of Set reminder arrived while the panel is shown: the form is drawn with it, and a refusal opens it. */
    function heard() {
      formVersion += 1;
      if (project && store().get(formKey())?.refused) toView = "form";
      draw();
    }
    /** @type {{ project: string | null, ref: string } | null} the person chosen in this form, by the person or by the page */
    let picked = null;
    const pickedHere = () => (picked && picked.project === project ? picked.ref : null);
    /** Say once that a reminder was set: its line, over the list. */
    function setSaid() {
      const entry = project ? store().get(formKey()) : null;
      if (!entry?.note) return;
      saved = entry.note;
      fresh = entry.item ?? null;
      // what was typed since the press is a new reminder: its form stays, with the line over it, and no button takes the place of a field
      if (entry.values) formSaid = { project, line: entry.note };
      else { picked = null; toView = "list"; }
      store().put(formKey(), { note: null, item: null });
    }
    // the form is given to the screen only when it changed (the screen keeps what the person typed otherwise), and the list's view after a set
    let formVersion = 1;
    let formDrawn = 0;
    /** @type {"list" | "form" | null} */
    let toView = project && store().get(formKey())?.refused ? "form" : null;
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
        const kept = store();
        const key = formKey();
        // one press is out at a time, also after the panel was closed and opened again
        if (kept.get(key)?.onWay) return;
        formSaid = null;
        // the same words with no answer yet go with the same press, so they make one reminder
        const words = JSON.stringify(value);
        const before = kept.get(key)?.press;
        const press = before && before.words === words ? before : { id: newPress(), words };
        picked = { project: p, ref: value.recipient };
        kept.put(key, { values: value, refused: null, late: null, note: null, onWay: true, press });
        const trip = kept.begin(key);
        /** The reminder is set: said, and the form emptied, by whatever panel shows it now. @param {unknown} answer */
        const taken = (answer) => {
          const a = isObject(answer) ? answer : {};
          const who = isObject(a.reminder) && a.reminder.for ? ` It goes to ${a.reminder.for}.` : "";
          const item = isObject(a.reminder) && typeof a.reminder.id === "number" ? a.reminder.id : null;
          return { onWay: false, press: null, note: typeof a.reply === "string" ? `${a.reply}${who}` : null, item };
        };
        /** Read both again, where the panel of this project still stands: the person may be gone from the list, a reminder with no answer may be in it. */
        const again = () => {
          if (disposed || project !== p || !shown || shown.kind !== "reminders") return;
          R.recipients().reload();
          R.reminders().reload();
          draw();
        };
        const sent = Promise.resolve(ctx.api.remind(p, value.time, value.text, { to: value.recipient, press: press.id }));
        /** The sentence of a request that did not answer well. A project that waits is said as the page says it, never with a command. @param {unknown} e */
        const why = (e) => {
          if (!isObject(e)) return refusal(e);
          if (e.status === 0) return M.MAYBE_SET;
          return e.status === 412 ? failureOf({ status: 412 }).text : refusal(e);
        };
        answered(sent).then((answer) => {
          trip.taken(taken(answer));
          kept.tell(key);
        }, (e) => {
          if (e === NO_ANSWER) {
            trip.refused(M.MAYBE_SET, { onWay: false });
            // an answer that comes late, a refusal too, takes the place of "may have been set"
            const waiting = () => { const now = kept.get(key); return now && !now.onWay && now.refused === M.MAYBE_SET && now.press?.id === press.id ? now : null; };
            sent.then((answer) => {
              const now = waiting();
              if (!now) return;
              const same = JSON.stringify(now.values) === words;
              kept.put(key, { ...taken(answer), refused: null, late: null, ...(same ? { values: null } : {}) });
              kept.tell(key);
            }, (later) => {
              if (!waiting() || (isObject(later) && (later.status === 0 || later.status === 401))) return;
              kept.put(key, { refused: why(later), press: null });
              kept.tell(key);
              again();
            });
          } else if (isObject(e) && e.status === 401) { trip.unknown({ onWay: false }); formVersion += 1; }
          else trip.refused(why(e), { onWay: false, ...(isObject(e) && e.status === 0 ? {} : { press: null }) });
          again();
        });
        formVersion += 1;
        draw();
      },
      onNew: () => { formSaid = null; formVersion += 1; draw(); },
      onType: (values) => {
        if (!project) return;
        // the entry stays while a press is out, also when the fields are emptied
        // a person chosen who left the list stays kept, so the one who is left is not taken for them
        const before = pickedHere() || store().get(formKey())?.values?.recipient || "";
        const listed = M.recipientsOf(stateOf(R.recipients()).value);
        const recipient = values.recipient || (listed.some((o) => o.value === before) ? "" : before);
        if (values.recipient) picked = { project, ref: values.recipient };
        else if (!recipient) picked = null;          // "Choose a person" chosen again, the one before still listed
        store().put(formKey(), { values: values.time || values.text || recipient ? { ...values, recipient } : null });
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
      onRetry: () => { R.reminders().reload(); R.recipients().reload(); },
    } });
    keepFieldEscape(screen.panel.el);   // a field with typed text keeps Escape: the panel does not close on it

    // the recipients the form was last given: when the read answers (or changes) the form is given again
    let recipientsDrawn = "";

    function draw() {
      if (disposed || !shown || shown.kind !== "reminders") return;
      drawing(() => {
        setSaid();
        const state = stateOf(R.reminders());
        const recipients = stateOf(R.recipients());
        const reminders = M.remindersModel({ reminders: state.value, error: state.error, canWrite: ctx.can("reminder-forget") && ctx.can("reminder-restore"),
          canSet: ctx.can("remind"), unsettable: M.isMissing(recipients.error), memory: { forgotten, rowErrors, saved, fresh } });
        if (!reminders) return;
        reminders.project = project;
        const people = JSON.stringify([recipients.value, recipients.error && recipients.error.word]);
        if (people !== recipientsDrawn) { recipientsDrawn = people; formVersion += 1; }
        const newForm = formVersion !== formDrawn;
        const key = JSON.stringify(reminders);
        if (key === last && !newForm && !toView && shows(f, screen.panel.el)) return;
        last = key;
        /** @type {Parameters<typeof screen.set>[0]} */
        const model = { reminders };
        if (newForm) {
          const kept = store().get(formKey());
          model.form = M.reminderFormModel({ recipients: recipients.value, recipientsError: recipients.error, kept: kept?.values, before: pickedHere(), error: kept?.refused, clock: state.value,
            onWay: Boolean(kept?.onWay) });
          if (recipients.error?.status === 412) {      // the page's own sentence for a project that waits, once in the form
            const waits = failureOf(recipients.error).text;
            model.form.recipientError = model.form.error === waits ? null : waits;
          }
          if (model.form.recipient) picked = { project, ref: model.form.recipient };
          model.form.project = project;
          if (formSaid && formSaid.project === project) model.form.saved = formSaid.line;
          formDrawn = formVersion;
        }
        if (toView) { model.view = toView; toView = null; }
        store().show(shower, [formKey()], heard);
        screen.set(model);
      });
    }

    return { kind: "reminders", draw, close() { store().show(shower, [], null); screen.set({ reminders: null }); } };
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
      removedNow = null;
    }
    if (kind !== "source") from = null;
    drawing(() => {
      if (!shown || shown.kind !== kind) {
        const was = shown;
        shown = controllerOf(kind);
        shown.draw();
        // the panel shown before goes once the new one stands in its place (a hosted screen takes away only what it put there)
        if (was) { const keep = removedNow; quiet = true; try { was.close(); } finally { quiet = false; } if (kind === "archive") removedNow = keep; }
      } else {
        shown.draw();
      }
    });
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
      if (openedUrl) { URL.revokeObjectURL(openedUrl); openedUrl = null; }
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
