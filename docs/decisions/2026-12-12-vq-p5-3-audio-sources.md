## 2026-12-12: Sounds found online: find, listen, keep, credits and the warning (VQ-P5-3b)

**What it builds on.** Package VQ-P5-3a (PR #1171) added the audio kinds `music` and `sfx` to the class `stock:media` (the verbs `search` and `fetch`, the closed answers, the caps, one keyed source, the source files as data). The rule of 2026-12-11 (`docs/decisions/2026-12-11-vq-p5-media-conditions.md`) says what a media source needs: enabled once, fetched by the fenced fetcher, normalised offline, approved by hash, licence recorded and shown, kept or purged by retention. This package is the runtime's side of it.

**What was built.**

- **Operations.** `audio-find`, `audio-fetch` and `audio-keep`, each with `--confirm`: without it nothing is sent and nothing is kept, and the answer says what would be. `audio-listen-file` (page only) serves the listen copy to the player. All four are class G rows of the group `media`, refused over the local network; `audio-find` and `audio-fetch` are jobs. No argument is a URL, a path or a file. No source is named in `runtime/`: the kinds, the licence tier and the warning of a source are read from its data file, and a test reads the contents of every file of `runtime/` for the four names.
- **The library.** Index version 2: an item gains `author` and `credit` (null when none). An index of version 1 is `unreadable`; there is no migration and no fallback (no legacy data yet). `source_sha256` is the hash of the downloaded file, so keeping the same file twice is `replayed`; the item's licence line names the licence id, the source and the item.
- **Credits.** A sound under a licence that asks for credit has its credit line built by code, as a picture's is. It appears in `video-credits` (after the pictures' lines) and in the delivery document as `audio_credits`, a count and the sha256 of the lines; the text is on this computer's page, never on a card. A video whose sounds are the person's own or CC0 has the delivery document, body and card it had, byte for byte (tested against the digest the code before this package gave).
- **The warning.** A source's data file may carry a one-line `warning`. It is shown in the find answer, in the widening item's `means`, and once per source in the delivery body and card (`audio_warnings`).
- **The page.** The Sound section of the caption review gains a search per kind (the words are previewed and sent only on confirm), the candidates with their warning, Listen (a download, then a player on a blob URL) and Keep (a preview, then the keep). It is drawn on this computer's own page only.
- **Provider hardening** (`providers/stock/_stock.py`). The check that a source's answer never holds its key is now a raw walk of keys and string values, not `json.dumps` (an escaped key would have passed it); a cached answer is checked again when the key is at hand.

**Readings of the spec** (each is a choice where the brief left room):

1. The widening group of a source that serves sounds ends in `+audio`. The digest binds only the group, so changing the `means` alone would not make an earlier acceptance void; this makes a project that accepted such a source for pictures (Openverse, for example) accept it again, which the brief asked for. A source that serves no sound keeps its group.
2. `audio-find` is all or nothing like the picture find: every source that serves the kind must be accepted (`stock_not_accepted`), and none serving it is `stock_off`. A picture find ignores a source that serves only sounds.
3. A find gives at most 2 candidates per source, merged round robin to 6. Handles `c1` to `c6` resolve in the newest find, narrowed by `--sound-kind` when given. The find is a file `.found-<sha12 of kind and query>.json` in the library's private folder, swept after a day; the listen copy is `.listen-<sha12 of the normalised file>.wav`, mode 0400, swept after a day.
4. The credit of sounds is a separate delivery key, not merged into the pictures' `credits`, so the wording and hash of a picture credit never change. `video-credits` joins the lines in its `credits` list.
5. The fetch and the keep re-check the acceptance of the source, so a change of `media.stock` after the find is refused.
6. The set document the person approves carries `credit` only for an item that has one, so its hash is unchanged for own and CC0 sounds.
7. The cache check calls the key resolver once for a cached search of a keyed source (a cached answer is the one case that did not need the key); when the key is not at hand the path is as it was.
8. `audio-list` does not show the author. The delivery rows are the five keys they were.

**What is not here.** `contracts/secrets.md` is not changed (the key's row belongs to the package that wires the key into a project). No real source has been called: the tests use a fake of the class and fictional `.example` hosts.
