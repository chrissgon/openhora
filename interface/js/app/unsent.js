// @ts-check
// What a person typed on the page and did not send or save (KEEP-TYPED): one store per page, kept by project, place and agent or source, in page memory
// only. Nothing of it goes to the browser's storage, so a reload drops it. Only the mounts write to it, on `input`. An entry is cleared by what takes
// its text (`begin`'s `taken`), by the person (Discard, Cancel, an emptied message field) and by "Forget the token" (`forget`).
// A refusal nobody is shown is "late": the shell says it once, in the toasts' stack, until a mount shows its place or the person closes it.
// The closed `PLACES` list is what may be kept: never the token, the pairing code or a file.
// No document.

/** The places a typed text may be kept for. */
export const PLACES = Object.freeze(/** @type {const} */ (["chat", "profile", "memory", "instructions", "description", "routine", "reminder"]));

/**
 * @typedef {typeof PLACES[number]} Place
 * @typedef {{ text: string, after: number, until?: number, refused?: boolean, sent?: number | true, ended?: number | true, lost?: number | true, job?: string }} Line a chat line the service did
 *   not take, or (`sent`) took and the conversation read does not hold yet (`models/drawer.js`)
 * @typedef {{
 *   text?: string | null, base?: string | null, item?: number | null, values?: Record<string, string> | null, after?: string | null, from?: string | null, wait?: number | null, written?: string | null, was?: number | null,
 *   unanswered?: { text: string, after: number } | null, created?: boolean | null,
 *   refused?: string | null, late?: number | null, lines?: Line[] | null, note?: string | null, posting?: boolean, onWay?: boolean, press?: { id: string, words: string } | null
 * }} Entry `text`; `base`, the hash (or, for a description, the text) given with what the person began from; `item`, the memory in edit; `values`, the
 *   form's (New routine, New reminder); `after`, the text a Save wrote, until it is read; `from`, what the last Save was sent over; `wait`, the mark a read must start after to
 *   end the wait, and `written`, the hash the Save answered with; `was`, the memory item of a Save that is not read yet; `unanswered`, the chat line given up with no answer; `created`, a routine
 *   created while its form was away; `refused`, the service's sentence; `late`, its order while nobody saw
 *   it; for the chat also its lines, the sentence under them and whether a line is being posted or answered
 * @typedef {{ taken: (patch?: Entry) => void, refused: (words: string, patch?: Entry) => void, unknown: (patch?: Entry) => void }} Trip
 * @typedef {{ key: string, project: string, place: Place, id: string, order: number }} Late
 * @typedef {ReturnType<typeof createUnsent>} Unsent
 */

/** A field that holds nothing. An empty text is something: it empties what is saved. @param {unknown} value */
const empty = (value) => value === undefined || value === null || value === false || (Array.isArray(value) && value.length === 0);

/**
 * @param {{ changed?: () => void }} [options] `changed`: called when the oldest late refusal may be another one (the shell draws again)
 */
export function createUnsent({ changed = () => {} } = {}) {
  /** @type {Map<string, Entry>} */
  const entries = new Map();
  /** @type {Map<object, { keys: string[], redraw: () => void }>} what each mount shows now */
  const shown = new Map();
  /** @type {Map<string, number>} how often a saved text moved under each field: a Save taken, and its wait ended */
  const turns = new Map();
  /** @param {string} key */
  const turned = (key) => turns.set(key, (turns.get(key) || 0) + 1);
  let age = 0;     // moves with `forget`: what was begun before it does nothing from then on
  let order = 0;

  /** @param {string} key @param {Entry} patch */
  function put(key, patch) {
    const next = /** @type {Record<string, unknown>} */ ({ ...entries.get(key), ...patch });
    for (const name of Object.keys(next)) if (empty(next[name])) delete next[name];
    if (Object.keys(next).length) entries.set(key, /** @type {Entry} */ (next));
    else entries.delete(key);
  }

  /** @param {string} key */
  const owners = (key) => [...shown.values()].filter((own) => own.keys.includes(key));

  return {
    /**
     * The key of one place of one project: the route's ids, never a shown name.
     * @param {string | null} project @param {Place} place @param {string} [id] the agent, or the source
     */
    key(project, place, id = "") {
      if (!(/** @type {readonly string[]} */ (PLACES)).includes(place)) throw new Error(`nothing is kept for the place ${place}`);
      if (typeof project !== "string" || !project) throw new Error("what is typed is kept by project");
      return JSON.stringify([project, place, id]);
    },
    /** The entry, or null; read only. @param {string} key @returns {Readonly<Entry> | null} */
    get: (key) => entries.get(key) || null,
    /**
     * What a read of a saved text says of what is kept. After a Save the text just written stands for the saved one (`ahead`) until a read that started
     * after its answer has come (`ended`; `since` says so), and that read says what is saved, whatever it holds. What was typed on is built on the text
     * written when the read holds it (`rebased`); when it holds another, the kept hash does not move to it. A text that is the saved one is kept no
     * longer, nor is its refusal (`dropped`): the Save worked, also where its answer was lost. While what is read is still what a Save was sent over
     * (`from`), that Save wrote nothing, so a Save of the unchanged text keeps its refusal.
     * @param {string} key @param {string} saved the text read @param {string} hash of it @param {(a: string, b: string) => boolean} same
     * @param {(wait: number, from: string) => boolean} since
     */
    settle(key, saved, hash, same, since) {
      let entry = entries.get(key);
      let ended = false;
      let rebased = false;
      if (typeof entry?.after === "string" && since(Number(entry.wait), String(entry.from))) {
        ended = true;
        const typed = typeof entry.text === "string";
        const held = typeof entry.written === "string" ? hash === entry.written : same(entry.after, saved);
        rebased = typed && held;
        // a text put back to what it was typed over still reads as changed, also when the answer carried no hash
        const before = entry.base === hash ? "unread" : entry.base ?? null;
        const base = !typed ? null : held ? hash : entry.written ?? before;
        put(key, { after: null, from: null, wait: null, written: null, was: null, base, ...(rebased ? { refused: null, late: null } : {}) });
        turned(key);
        entry = entries.get(key);
      }
      const ahead = typeof entry?.after === "string" ? { text: entry.after, hash: String(entry.written ?? entry.from) } : null;
      const unwritten = !ahead && entry?.from === hash;
      const dropped = !unwritten && typeof entry?.text === "string" && same(entry.text, ahead ? ahead.text : saved);
      if (dropped) put(key, { text: null, base: null, from: ahead ? ahead.hash : null, refused: null, late: null });
      return { ahead, dropped, rebased, ended };
    },
    /** How often the saved text of a place moved: a field follows it then, also while it holds the focus. @param {string} key */
    turn: (key) => turns.get(key) || 0,
    /** The mounts that show this place draw it again. @param {string} key */
    tell(key) { owners(key).forEach((own) => own.redraw()); },
    /** Merge into the entry; an entry left with nothing in it is deleted. Nobody is told: typing never draws again. */
    put,
    /** @param {string} key */
    drop(key) { entries.delete(key); },
    /**
     * Before a request: how it ended, said once. `taken` clears the text when it is still the text that was sent (what was typed since stays);
     * `refused` keeps the service's sentence, drawn now where the place is shown and late where it is not; `unknown` says nothing of the text.
     * @param {string} key @returns {Trip}
     */
    begin(key) {
      const mine = age;
      const before = entries.get(key) || {};
      const sent = { text: before.text, values: JSON.stringify(before.values) };
      let ended = false;
      /** @param {() => void} fn */
      const end = (fn) => {
        if (ended || mine !== age) return;
        ended = true;
        fn();
      };
      return {
        taken: (patch = {}) => end(() => {
          const now = entries.get(key) || {};
          const same = now.text === sent.text && JSON.stringify(now.values) === sent.values;
          const cleared = same ? { text: null, base: null, item: null, values: null, after: null, from: null, wait: null, written: null, was: null } : {};
          // typed on since the press: what is typed is built on what that Save wrote
          const built = !same && typeof now.text === "string" && patch.written ? { base: patch.written } : {};
          put(key, { ...cleared, refused: null, late: null, ...patch, ...built });
          if (typeof patch.after === "string") turned(key);
        }),
        refused: (words, patch = {}) => end(() => {
          const here = owners(key);
          put(key, { ...patch, refused: words, late: here.length ? null : (order += 1) });
          if (here.length) here.forEach((own) => own.redraw());
          else changed();
        }),
        unknown: (patch = {}) => end(() => put(key, patch)),
      };
    },
    /**
     * The places a mount shows now; none at its dispose. A late refusal of one of them has been seen.
     * @param {object} owner @param {string[]} keys @param {(() => void) | null} redraw
     */
    show(owner, keys, redraw) {
      if (!keys.length || !redraw) { shown.delete(owner); return; }
      shown.set(owner, { keys, redraw });
      let seen = false;
      for (const key of keys) {
        if (!entries.get(key)?.late) continue;
        put(key, { late: null });
        seen = true;
      }
      if (seen) changed();
    },
    /** The oldest refusal nobody has seen. @returns {Late | null} */
    late() {
      /** @type {Late | null} */
      let found = null;
      for (const [key, entry] of entries) {
        if (!entry.late || (found && found.order < entry.late)) continue;
        const [project, place, id] = JSON.parse(key);
        // no notice names a reminder yet (`models/chrome.js`), and one that names another text is never shown: its refusal waits in its form
        if (place === "reminder") continue;
        found = { key, project, place, id, order: entry.late };
      }
      return found;
    },
    /** No longer late; the text and the words stay. @param {string} key */
    seen(key) {
      if (!entries.get(key)?.late) return;
      put(key, { late: null });
      changed();
    },
    /** "Forget the token": everything goes. */
    forget() {
      entries.clear();
      turns.clear();
      age += 1;
    },
  };
}
