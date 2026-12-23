# Renderer provider (`renderer:video`)

Cuts a recording by silence, draws HTML presets over it frame by frame, and composes a vertical video, in a container, and checks the finished file in a second, fresh container before it is given its name. It is the
implementation of the class `renderer:video` (a class the runtime uses and no skill requires: decision VD2 of `docs/decisions/2026-11-07-v0-short-video-hyperframes.md`).
Interface: `providers/CONTRACT.md` ("Verbs per class"). No model is involved: the edit list is built by code from a transcript and the
beats come from the post file's script block.

## What is here

| File | What it is |
|------|------------|
| `ffmpeg.py` | The host side, the one implementation file of the folder: the drawing verbs (`render`, `storyboard`, `pin-blocks`, `block-params`), `build`, `pin-browser`, `reap` and `--check`; the verbs that need no browser come from `_host.py`. Python 3.9, standard library only. |
| `_host.py` | The host side of the engine: one job in a container (stage the inputs into a private job folder, build the `docker run` command, run it, read the result as untrusted), the limit flags, and the common verbs `analyse`, `base`, `align`, `check`, `cover`, `still`, `verify` and `asset-sheet` (V9b-2) (`COMMON_VERBS`, `add_common_parsers`). `verify --in MP4 --platform-file F [--sha256 H] [--edl EDL]` checks a stored render in a fresh container, as `render` checks its own candidate. Not in the image. |
| `_docker.py`, `_browser.py` | The host side's helpers: the container's limits, the build, the state folders; the browser pin and the maintainer's one-time `pin-browser`. Not in the image. |
| `_inner.py` | The container's entry point (`python3 -I /opt/renderer/_inner.py <verb>`): `analyse`, `base`, `align`, `check`, `render`, `storyboard`, `verify`, `cover`, `still`, `asset-sheet`, `selfcheck`. The tests run it directly on the host with a local Chromium. |
| `_audio.py` | The `audio-normalise` verb's inner side and the render's reading of the sound library (VQ-P5, common, in the image): sniffs a container from its first bytes, writes the library's form, checks a library file by hash and form. Standard library and the image's ffmpeg and ffprobe only; see "Sound" below. |
| `_asset_sheet.py` | The `asset-sheet` verb's inner side (V9b-2 and V9b-5a, common, in the image): checks and tiles pictures and clips, normalises the picked ones. Standard library and the image's ffmpeg and ffprobe only; see "The asset sheet" and "Clips" below. |
| `_retakes.py` | The retake rule (see "Retakes" below): standard library only, in the image. |
| `_edl.py`, `_timeline.py`, `_align.py`, `_vocab.py`, `_text.py`, `_media.py` | The common part, which imports nothing of the browser, the frames or the storyboard (a test walks the imports): the edit list and its check, the cuts, captions, the beats and their alignment, the vocabulary's typed parameters, the text rules, ffprobe/ffmpeg and the one compose command. |
| `_layout.py`, `_assets.py`, `_output.py` | Also common: the bands the face box leaves and the 1560 caption test (`zones`, `caption_hit`; there is no face test: nothing is refused for touching the face); the allow-listed fonts and the image assets with the safe read (`font_allowlist`, `load_fonts`, `load_assets`, `read_regular`); the platform file's read, `cover`, `still` and the never-rewriting write (`read_platform`, `make_cover`, `make_still`, `png_size`, `write_once`). The old modules import the moved names back. |
| `_cdp.py`, `_frames.py`, `_lint.py`, `_render.py` | The drawing part: the DevTools-pipe driver, the frame loop and what is served to the page, the determinism lint, the render. `_inner.py` imports them inside `render`, `storyboard` and `selfcheck` only. |
| `_preview.py` | The storyboard (`storyboard --post FILE --checker SCRIPT \| --beat FILE`): synthetic words at 2.5 a second, the render's own checks, the render's frame loop given only each beat's rest frame, a flat neutral picture behind it, and a contact sheet from one ffmpeg command. No recording, no transcript. The catalogue verb reuses it. |
| `_redact.py` | A generated copy of `shared/scripts/redact.py` (the credential formats `check` scans with). |
| `_lut_grade.py` | Common (VQ-P10a): the looks. Bakes a look into a 33-point `.cube` and the vignette into a PNG mask, with the standard library only; the numbers are `renderer-presets.json` `lut_grades`. Ported from the registry, `hf-runtime/NOTICE.md`. |
| `_blocks.py` | Common: the catalogue of animation blocks. Loads and checks `blocks/` (every file against `blocks/pins.json`), resolves the block that draws a beat on an engine and refuses one the engine cannot draw (`block_not_on_engine`), checks a block's parameters (the renderer-side checker, VD15), writes the pins and the generated catalogue. |
| `blocks/` | The blocks (V3b0): `oh/<name>/block.json` and `renderat.html` for `caption`, `keyword`, `list`, `number`, `quote`, `cutaway`, `pip`, `split`, `aside`, and since P2c `keyword-slab` (one more block of the `keyword` preset, never its default: a solid slab of colour that wipes in, the text rising in; it takes `text` and `color`, and a text with a space is drawn on one line or on two, split at the space nearest the middle, whichever gives the larger type), and since P4b `focus-card` (a review-only layout of the `focus_card` preset: a picture of the person's as a card in the look of the registry's `focus-swap`, in the middle of the frame, with an optional X or check stamp, over the speaker's own sharp shot), and since P4c `title-card` (a review-only layout of the `title_card` preset: one keyword large on a full-screen card, two `style`s taken from the registry, `calm` and `slam`, an optional small line above the `calm` one, over the speaker's own sharp shot), and since P4d `carousel` (a review-only layout of the `carousel` preset: one to six of the person's pictures as tall cards that turn one after another, as `ring`, `stack` or `row`, over the speaker's own blurred shot) (each page a pure `renderAt(t, data)`, byte for byte the old template; the `pip` page of V9e is a card: the speaker stays full frame, ffmpeg composes the asset into a rounded card below the face, `_layout.pip_cards` settles its box (the whole room from the face to the caption line) and the captions' band (the card's lower part, the caption drawn over it), a pip with no room is dropped with `pip_no_room` in the optional `beats_dropped_reasons`, and the page draws only the shadow and the label; the `split` page of V9f draws the person's picture in the half its `side` names and leaves the other half transparent: ffmpeg lays the speaker there, a crop of the picture centred on the face (`_layout.split_geometry`, `split_layouts`), the captions take a band in the picture's half that keeps clear of the seam and of the face as it was and as it is moved (for `left` and `right` an opaque bar across that band, so no seam runs under a caption), and a split with no such band is dropped with `split_no_room`); `engines/ffmpeg.json` (the runtimes the engine runs and its block per preset); `hf/allowlist.json` (empty: no registry component is admitted) and `hf/<name>/` (`block.json` and `gsap.html` of the five tier-B ports of V3b-4); `pins.json` (sha256 of every file above); `catalogue.json` (generated, VD13); `block.schema.json` (the schema, for readers). Not in the image: each render or storyboard job stages a copy read-only. |
| `renderer-presets.json` | What the renderer decides about `shared/references/video-presets.json` (frame, zones, cuts, zoom, timing, limits). The vocabulary itself is read by flag. |
| `edl.schema.json` | The renderer-neutral edit list and beats. |
| `browser-pin.json`, `Dockerfile`, `.dockerignore`, `_fetch_browser.py` | The image's definition and the pins it is built from. |
| `hf-runtime/` | The common image's HyperFrames runtime and GSAP (decision D19, PF-a1): `npm-pins.json` (two npm tarballs pinned by sha512 and sha256 of each member), `registry.sha256` (the registry commit and the LICENSE), `fetch_hf.py` (the build-time fetch, to `/opt/renderer/vendor` and `/opt/renderer/hf-registry`, read-only, never committed) and `shims/` (five small scripts, pinned by `SHA256SUMS`). `_inner.py selfcheck` checks every file again (`vendor_hash`). The second page contract draws with them (PF-a2, below); one component is admitted but staged, not active (PF-a3, below). See its `README.md` and `NOTICE.md`. |
| `assets/fonts/` | The fonts a render may use (decision P2b, which replaces VD6): woff2 Latin subsets of Inter 800 and 500, JetBrains Mono 500, Montserrat 800 and 500, Anton 400, Poppins 800 and 500 and Oswald 700 and 400, the SIL OFL 1.1 text of each package, and `allowlist.json`. `font_allowlist` checks the conditions of every row: an OFL-1.1 or Apache-2.0 licence, its licence file present, a pinned source (npm package, exact version, integrity) with the file's sha256, and a `family`. A font not listed is never used; the render says which font each role used (`fonts`). |

## The container (decision VD4)

Everything that reads a recording, a transcript or a post runs inside a container, built from `Dockerfile` by `build --confirmed`,
a command the person starts. The pattern is `providers/transcriber/`'s. The image is run by the id `build` recorded; a tag pointed at
another image, or an image older than the files here, is refused. Every limit is in `_docker.container_argv` or `ffmpeg.py`, and a test
in `tests/test_renderer_docker.py` names it:

| Limit | Test |
|-------|------|
| no network, read-only root, `--cap-drop ALL`, `no-new-privileges`, none of `--privileged`, `-e`, `--env-file`, a host namespace | `test_the_container_has_no_network_a_read_only_root_no_capability_and_no_new_privileges` |
| pids, memory (swap included) and CPU limits, an init; CPUs never above the daemon's | `..._limited_in_processes_memory_swap_and_cpus...`, `test_the_cpus_are_clamped_to_the_daemons...` |
| `/tmp` and `/scratch` in memory, `noexec,nosuid,nodev` | `test_the_scratch_and_tmp_are_memory_backed...` |
| the image is never pulled, is run by its id, carries a reaping label and a deadline | `test_the_image_is_never_pulled...` |
| exactly three mounts: the recording and the job folder read-only, the output folder read-write | `test_exactly_three_folders_are_mounted...` |
| a `:` or control character in a mounted path, a recording that is a link or a folder | `test_a_colon_a_control_character...`, `test_a_recording_that_is_a_link...` |
| no variable of the host reaches the client or the container | `test_no_variable_of_the_host_reaches_the_docker_client...` |
| a local daemon only | `test_the_daemon_must_be_local` |
| a timeout kills the client, then `docker rm -f` by name; a stop signal does the same | `test_a_container_past_its_timeout...`, `test_a_stop_signal_removes...` |
| the output folder is looked at (links, FIFOs, too many files) and every file is read with `O_NOFOLLOW`, a size cap and a hash | `test_what_the_container_leaves_in_its_output_folder...`, `test_a_file_copied_out_is_capped_hashed...` |
| a refusal inside is the same refusal outside, in closed words only; what the host prints is rebuilt from a closed schema (only understood fields, short strings without control characters, finite numbers, an integer `beat`) | `test_a_refusal_inside_the_container_is_the_same_refusal_outside...`, `test_what_the_host_prints_is_rebuilt_from_a_closed_schema`, `test_problems_hold_an_integer_beat_and_closed_words_only` |
| the container's stderr is read up to 64 KiB (the rest is thrown away) and never printed: a crash is a closed code, not a traceback; an error nobody foresaw inside is a result with the code `internal` | `test_the_containers_stderr_is_read_up_to_a_cap_and_never_printed`, `test_a_container_that_crashed_prints_no_traceback_only_a_closed_code`, `test_an_unforeseen_error_in_the_container_writes_a_closed_internal_result` |
| the output is checked outside the container that made it: `render` copies the candidate into a private file (hashed on the way, capped by the platform's byte limit), runs `verify` in a fresh container (the render read-only, no network, every limit as above: ffprobe facts against the platform's spec, bt709 tags, length, sha256), and names the file only after that passes | `test_the_host_stores_a_render_only_after_a_fresh_container_has_verified_it`, `test_verify_*` |
| the scratch is memory-backed and counts against the memory limit: it may not exceed the memory less 2048 MB (a refusal, not an OOM kill); memory is at least 3072 MB | `test_the_scratch_never_exceeds_the_memory_less_a_margin` |
| room for the output is checked before a run; a file system without hard links still gets a named, never rewritten copy (copied, fsynced) | `test_there_must_be_room_for_the_output_before_the_container_runs`, `test_a_file_system_without_hard_links...` |
| a killed run's leftovers are reaped | `test_reap_removes_containers_past_their_deadline...` |

### The browser's sandbox: a choice, with its price (principle 13)

Chrome's own sandbox needs user namespaces, which `--cap-drop ALL`, `no-new-privileges` and Docker's default seccomp profile take
away. Two ways out: a seccomp profile that allows Chrome's sandbox (a wider syscall surface for the whole container, and not testable
here), or `--no-sandbox` **inside the image only**, with the container as the boundary. The second is chosen.

- **What it saves:** every limit above stays as strict as it is; no custom seccomp profile to keep right.
- **What it gives up:** a renderer-process exploit is no longer contained by Chrome's sandbox, only by the container: no network, a
  read-only root, no capability, a non-root user, limits, three mounts. **The residual risk is what those three mounts allow:** code
  running in the container can read the recording (`/in/recording`) and everything staged in `/job` (the transcript, the post, the
  assets), and can write `/out`, which the host then reads as untrusted (looked at, size-capped, hashed, never followed, and the render
  verified in a fresh container before it is kept). It cannot reach the network, so nothing can leave the machine. What reaches the page is small: the pinned blocks, text drawn
  with `textContent`, and image assets the person uploaded (PNG or JPEG, checked by bytes, bounded, never animated, decoded by the
  browser). A page request is answered from memory or failed, and a content-security policy is set. The recording never reaches Chrome.
- **Never silent:** `_cdp.container_mode()` is true only when `RENDERER_IN_CONTAINER=1` **and** `/etc/openhora-renderer-image` exists (the
  image writes it). Nowhere else is the sandbox off; on the host it is on and a failed start is a failure with no retry. Every render's
  result says `browser_sandbox` (`on` or `off`). Tests: `test_the_browsers_own_sandbox_is_on_everywhere_but_the_image...`,
  `test_inside_the_image_the_sandbox_is_off_and_says_so`.
- **A browser that does not start says why.** `browser_failed` carries a `reason`: the kind of error and the first four lines of the
  browser's own log, each redacted, control characters removed, at most 200 characters. It crosses the closed result schema as one
  plain string, is printed on stderr as `  reason: ...` and is a `reason` key of the failure's JSON on stdout.
  The browser is started without a shell (a short interpreter step puts the pipes on fd 3 and 4 and replaces itself with the browser; when
  that fails it writes `exec failed: <errno name>` to the browser's log, which the reason then carries), so the image's `/bin/sh`
  (dash) is not involved.

## Build it (the maintainer's commands, once)

Chrome for Testing publishes no sha256, only the size and md5 of each archive in its storage bucket's object metadata. The pin file
holds those; the sha256 is computed once, at your word, and recorded:

```
python3 providers/renderer/ffmpeg.py pin-browser --dry-run        # the URL, size and md5 it will check; nothing is downloaded
python3 providers/renderer/ffmpeg.py pin-browser --confirmed      # downloads ~124 MB once, checks size+md5, writes the sha256 into browser-pin.json: commit it
python3 providers/renderer/ffmpeg.py build --dry-run              # the exact docker build command
python3 providers/renderer/ffmpeg.py build --confirmed            # pulls the pinned base image, installs packages from the pinned Debian snapshot, downloads the browser, builds
python3 providers/renderer/ffmpeg.py --check                      # docker local and answering, the image current, its tools starting (versions printed)
```

`build` refuses while the sha256 of the daemon's architecture (`linux-arm64` on Apple silicon, `linux64` elsewhere) is not pinned, and
the image's own build (`_fetch_browser.py`) refuses an archive whose size, md5 or sha256 differs from the pin: a later build whose archive
changed under the same version fails. The base image is pinned by digest, the packages by a dated Debian snapshot, the browser by version
and the three values; the HyperFrames runtime and GSAP by the sha512 integrity and our sha256 of `hf-runtime/npm-pins.json`, the one pin (no lockfile since PF-b). Nothing in the repository builds, pulls or downloads by itself.

The ffmpeg engine's compose retimes the concat's output once (`settb=1/<fps>,setpts=N`) before it splits into the plain path and the speaker's crop, so a split's crop, its mask and a beat layer meet on the same frame at every edge (R3-11, PF-a1); a render made before that change differs in bytes.

## The blocks (V3b0)

A block is named `<namespace>:<name>`: `oh:` blocks are ours, `hf:` blocks come from the HyperFrames registry (V3b). `blocks/engines/<engine>.json`
says which drawing runtimes an engine runs (`ffmpeg`: `renderat`) and which block draws each preset by default; a beat may name another
block of the same preset (`block` in `beats.json`). A render or a storyboard copies `blocks/pins.json` and every file it pins into the
job's read-only folder, loads the catalogue from that copy, and passes its sha256 to the container, which checks it again; the result
names it (`blocks_sha256`) with the sha256 of each drawn block (`blocks`). The image holds no block, so a block change rebuilds nothing.
After a reviewed change of a block: `python3 providers/renderer/ffmpeg.py pin-blocks --confirmed` (pins and catalogue). Tests:
`tests/test_renderer_blocks.py`.

**The caption block is a choice (P2a).** The caption is drawn by the engine's default block for the preset `caption` (`hf:caption-highlight` on `ffmpeg`) unless the edit list
names another: `base --caption-block <ns>:<name>` writes `captions.block` (a closed name, `bad_caption_block` otherwise; absent when not given, so a list that chooses nothing
is the list it always was), `check` accepts it, and `render` resolves it with the same rule as a beat's `block` (`block_unknown`, `block_preset_mismatch`,
`block_not_on_engine` with the field `edl.captions`): a port is drawn by the second contract's page for each caption chunk, `oh:caption` by its own page. `--caption-position`
(`bottom` or `center`), `--zoom`, `--zoom-factor` and `--push-in` were already flags of `base`; the runtime passes them from the review's own choices.
Tests: `tests/test_renderer_check.py`, `tests/test_renderer_blocks.py`, `tests/test_hf_port_catalogue.py`, `tests/test_renderer_docker.py` and F13 of `tests/test_engine_contract_live.py`.

Six presets are review-only: three of V9a-1 and, since P4b, P4c and P4d, `focus_card`, `title_card` and `carousel` (below). The three of V9a-1 are `mark` (a short phrase with a hand-drawn underline, circle or arrow), `sticker` (one of twelve drawn glyphs) and
`nametag` (a lower third). They are declared in the `review_presets` section of `renderer-presets.json`, beside the timings in `presets`;
`_vocab.load_vocabulary` merges them into the vocabulary it returns with `review_only: true` (a name the vocabulary already holds as its own is refused
`vocabulary_clash`), and `_align.read_script` refuses a script row that names one (`preset_review_only`): the person adds them at review, and the script's
checker never sees them. Each is an `oh:` block (`blocks/oh/mark`, `sticker`, `nametag`: a `block.json` and a `renderat.html`, card band, never across the
face) named by both engine files. Tests: `tests/test_renderer_review_presets.py`.

`focus_card` (P4b) is a review-only layout, not an overlay: `blocks/oh/focus-card` is a frame-band block that may cross the face, with a picture slot (`asset`, an image only: a clip is drawn only by `oh:cutaway`), a `label` and a `stamp` (`none`, `x`, `check`; default `none`). It takes no `backdrop`: it draws over the sharp shot (the maintainer, 2026-11-28: the elements overlap the video and do not hide it), and a beats file that sets `backdrop` on it is refused (`undeclared_param`). It is declared in `review_presets` and `presets` like the three, named by `blocks/engines/ffmpeg.json` and never in the shared vocabulary: a script that names it is refused `preset_review_only`, and the skill's checker does not know it. Since P4c its page is a port of the card and the focus swap of the HyperFrames registry component `focus-swap` (the card's surface, border, corners, top bar and shadow, and the swap: the card starts receded, 0.92 scale, 6 px of blur and half opacity, and comes into focus from 0.2 s over 0.7 s, power2.out; it recedes the same way over the last 0.18 s); the registry swaps two cards, a beat has one picture, so one card is drawn. Ours are the picture slot, the card's width (60 percent of the frame, no taller than 1300 px), the entry and exit fades, and the stamp (the sticker's success-check design, one source `success_check` in `renderer-presets.json` read through the page data: a red X of four arms or a green check in a halo half the card's width, popping in 0.55 s after the card appears). Its numbers are `presets.focus_card.looks`. The card enters with no `blur_to_card` transition by default; a review may still place that transition itself. Tests: `tests/test_focus_card.py`, `tests/test_renderer_review_presets.py`.

`title_card` (P4c) is a review-only text layout of the same kind: `blocks/oh/title-card` (frame band, no picture slot) with `text` (at most 40 characters), a `note` (at most 60), `style` (`calm` or `slam`; default `calm`) and `color` (overrides the headline's colour). It takes no `backdrop`, and a request that sets one, or a style `a`, `b` or `c` (the three styles of the first P4c draft, which these two replace), is refused (`undeclared_param` for the first, `bad_choice` for the second). The page is always transparent and draws over the sharp shot. `calm` is the registry's `titlecard-calm` (a small mono kicker, which is the `note`, above a large left-aligned headline; the rise, a barely upward drift while it holds, and a fade with a small rise at the end) and `slam` is the registry's `headline-slam` (one line scaling down from 1.6 with a three-frame shake as it lands, the second word in the theme's accent colour, a quiet drift, a fast upward exit; it has no kicker, so a `note` is not drawn). All their numbers (type, colours, sizes, timings) are `presets.title_card.looks`, converted from the registry's container units to the 1080 by 1920 frame; the easings are the registry's, written as functions in the page. A long phrase shrinks a style's type, by 6 percent a step, until it fits, and `calm` never breaks a word. `mark` also takes the values `strike` (the line of the registry's `strikethrough-replace`: a rounded red bar that wipes across the words in 0.28 s) and `cross` (the same bar twice, on the two diagonals, the second 0.24 s after the first), with an optional `replace` word (at most 24 characters) that rises after the line as in the source; with none, only the line is drawn. `sticker` takes the glyph `check` (the registry's `success-check`: a pale halo, a ring, a tick that pops in and is drawn) and `cross` (the same design with an X in red `#FF3B30`, whose four arms grow together from the centre); their numbers are the constants `STRIKE` at the top of the mark page and `success_check` of `renderer-presets.json` (the sticker and the card's stamp read the same). The sizes of `calm` and `slam` were measured on the registry's own clips in our frame (decision D12): `slam` is enlarged for the portrait frame (decision D17: the largest type up to 160 px at which the words wrap at the spaces into at most 3 lines within 820 px (D17, D18), its spacing, gap, shadow and shake in em of the type), and both titles carry a drop shadow. Each ported page names its source component and commit in its header, and `hf-runtime/NOTICE.md` lists them. Tests: `tests/test_title_card.py`, `tests/test_renderer_review_presets.py`, `tests/test_hf_full_copy.py`.

`carousel` (P4d) is a review-only layout of the same kind and the one preset that declares `backdrop` (`blur`, the default, or `none`; a solid colour was removed on 2026-11-28, and a request for `solid` is refused `bad_choice`). `blocks/oh/carousel` is a frame-band block that may cross the face, with up to six picture parameters (`asset`, required, then `asset2` to `asset6`: images only, a clip is drawn only by `oh:cutaway`), a `label`, a `motion` (`ring`, `stack` or `row`; default `row`) and the `backdrop`; a seventh picture is refused (`undeclared_param`, `asset7`). Six is the media set's per-video bound on downloads, not a taste limit. The page is ours, not a port: the maintainer chose our ring, our stack and our row over the registry's cards (2026-11-28). It takes the pictures given in the order `asset`, `asset2`, ... (a missing one is skipped and the others close up), each cover-cropped on a 460 by 740 card with rounded corners and a shadow, dimmed by depth, and draws them from the clock by one rule: each of n pictures is in front for 1/n of the beat, the move to the next takes the last `move_part` (0.35) of that share (easeInOut cubic), the last picture does not move, the group enters with opacity and scale (from 0.88) over 0.35 s and fades over the last 0.25 s. `ring` turns the cards on a ring of 560 px (at least five places, the front card 1.3 times larger), `stack` fans them behind the front one (the front one slides away left, tilting, as the next comes forward) and `row` lays them in a row (the front card 1.12 times larger, the others 0.84). The numbers are `presets.carousel.looks`. The page is always transparent: the blur under the beat is ffmpeg's ("The blurred shot (P4b)"), drawn at `[base]` under the cards, and the carousel is its only user. In the runtime, `why_not` answers `slot` for it (several picture parameters) until P4e lets a review give a layout several pictures. Tests: `tests/test_carousel.py`, `tests/test_backdrop_edl.py`, F14 of `tests/test_engine_contract_live.py`.

## The aside: the one effect preset

`aside` is the vocabulary's one preset of kind `effect`: for one beat the speaker's picture turns black and white and the voice gets an echo, then a hard
cut returns to normal. `beats.json` holds it with the overlays (`_edl.BUCKET_KINDS`); `check_beats` reports a second one (advice `aside_repeated`) and one with a
punch on its beat (advice `aside_with_punch`) and refuses neither: the script checker's rules, held as advice since video P0b. `_edl.resolve_asides` turns its beat's span (its words, `tail` of
`presets.aside`, cut by the next beat) into one `mono` grade row per kept range it touches, the rows the review's mono already uses, and one echo row on the
output timeline with the `aecho` values of its `echo` (`presets.aside.echo.light` or `strong`; the vocabulary's default, light, when the beat has none). Both
edges are hard cuts, in picture and in sound: no fade, no crossfade, and nothing sets them.

- **The ffmpeg engine** greys the span in the compose graph (`grade_filters`, under the beat and caption layers, so the captions and the label keep their
  colour) and echoes the joined sound (`_media.echo_filters`: the sound split in two, the wet copy through `aecho` silenced outside the span, the dry one
  inside it, summed by `amix` without normalising, so the sound outside the span is unchanged and the echo's tail stops dead at the span's end).
- **`oh:aside`** (card band) draws only the optional label: a plain grey and white chip, on for every frame of the beat and off outside it. With no label it
  draws nothing and marks no zone.
- **The image** must hold `asplit`, `aecho`, `volume` and `amix` (`_inner.REQUIRED_FILTERS`), which Debian's ffmpeg has; a change to `_media.py` and
  `_inner.py` asks for an image rebuild (`build --confirmed`). Not verified here: a render in the rebuilt image and a listening test on a real recording; the
  echo values are starting values, not tuned. Tests: `tests/test_renderer_aside.py`.

## The retired HyperFrames engine (PF-b)

Until PF-b a second engine, `hyperframes.py`, sat behind the class (VD1 to V4). It drew the composed page (`_hf_compose.py`: one root composition, `gsap` pages
inlined and `renderat` pages in iframes) in its own image (`hyperframes-image/`) and ran five containers per render (`hf-page`, `proxy`, the HyperFrames drawing
container, `encode` and the verification). It also ran two gates that no flag turned off: the box check and the face-region PSNR (`_hf_gate.py`, advice
`caption_not_drawn` and `face_pixels_changed`), and it drew a clip as top-level video elements of its page (V9b-5b, Design B). It had the registry survey (`compat`,
the tier-A wrapper `hf_wrap.py`, `fetch_registry.py`) and an npm lockfile. All of it is deleted (decision `docs/decisions/2026-11-26-pf-b-retire-hyperframes.md`;
git history keeps it). The class has one implementation, `ffmpeg.py`; the name `hyperframes` is read as `ffmpeg` (`RETIRED` of `providers/resolve.py`). The two advice
codes keep their place in the closed lists with no producer. Registry components are admitted with `admit-block` (the second page contract, below), and the
common image pins GSAP and the runtime in `hf-runtime/npm-pins.json`, the one pin. Reports that cite the retired engine's figures are marked "(retired engine,
PF-b)" where they are named.

### The frame band and the pictures (V9b-2)

A block of the `frame` band (an `oh:` layout with one picture parameter and a `renderat` page: `oh:cutaway`, `oh:screenshot`) is drawn as a whole-frame layer, under
the cards and the captions and over the cuts. The page is the one the ffmpeg engine draws and its look (`presets.cutaway.looks`: the hard cut and the glass layout of
V9d) comes with the payload. The pictures are the person's, as `asset-sheet` normalised them: `ffmpeg.py render` takes `--asset SLOT=FILE` and `--asset-sha256 SLOT=HEX`
(a beat number is the slot `beat<N>`).

`oh:screenshot` is a second block of the `cutaway` preset (a beat names it with `block`): the picture whole, as a rounded card with a shadow over a backdrop in
the theme's colour, with a slow push-in and the label chip; the home of a landscape or small picture. It has the cutaway's parameters, is of the `frame` band
and may cross the face.

**A picture wins over a text overlay (V9b-3e).** The timeline has one beat track. A picture beat (a layout with an asset slot in its params) keeps its own range against every text beat (an overlay, or a layout with no slot) it overlaps: the text beat ends where the picture starts, or starts where the picture ends, or is dropped when no frame is left (`beats_dropped_reasons` gets `{id, reason: "under_picture"}`); fewer frames than its preset's `min_duration` are kept, with advice `beat_shorter_than_default`; one that spans a picture keeps the longer side, the earlier on a tie. Picture against picture and text against text: the earlier one ends where the later starts, the one left with no frame is dropped (`{id, reason: "overlap"}`). Tests: `tests/test_picture_wins.py`.

**The beats left out are reported with a reason (V9b-3f).** Every id of `beats_dropped` has exactly one row of `beats_dropped_reasons` `{id, reason}`, the reason one of `overlap`, `under_picture`, `pip_no_room`, `split_no_room` (the last two are no longer produced since video P0b: a pip or a split with no room is drawn over the face, with advice; they stay in the closed lists so that a stored document still checks; the ffmpeg engine's answer carries them when a beat is dropped; the HyperFrames page stage returns `beats_dropped` and `beats_dropped_reasons`, only when non-empty, and the host copies them into the render answer as it does `effects_dropped`; the `hf-page` schema of `_docker.py` lists both). The runtime puts them, with the effects, into one list for the person (`docs/decisions/2026-11-23-v9b-3f-left-out-notice.md`). Tests: `tests/test_left_out_reasons.py`.

**Advice, not refusal (video P0b).** A creative choice that goes past a default is drawn and reported, never refused: the answer of `render`, `base` and `check` carries `advice`, a list of at most 24 rows `{code, value, default, count, ids?}`, one row per code (`_advice.py`, 16 closed codes), only when it is not empty, so an edit inside every default has the answer and the bytes it always had. The codes: `card_room_small` and `caption_room_small` (the face leaves a band under `zones.card_min_height` or `caption_min_height`; `_layout.zones` clamps the band to its minimum), `caption_below_line` (a caption below 1560), `drawn_below_line` and `block_not_drawn` (the exact gates of the second contract), `caption_not_drawn` and `face_pixels_changed` (the old engine's gates), `beats_over_default` and `punches_over_default` (past the vocabulary's `limits.beats_max`; the ceiling that refuses is 99), `aside_repeated`, `aside_with_punch`, `text_over_default` (a text over its `max`, up to 240 characters), `beat_shorter_than_default` and `punch_short` (a span under its minimum while at least one frame is left), `pip_card_over_face` and `split_band_over_face` (a pip or a split with no room beside the face is drawn over it). The container writes only the code and the numbers; the host says the sentence (`runtime/deliver_document.py`). What still refuses is security or validity: clean text, a frame that is not 8-bit RGBA, a zone that does not exist, the ceilings, the sizes, the 300 s input. Decision: `docs/decisions/2026-11-25-p0b-refusals-to-advice.md`. Tests: `tests/test_advice.py`.

**A picture whose beat the timeline dropped (V9b-3d).** Of two picture beats that start on the same word the shorter is cut to nothing and dropped. A slot handed over with
`--asset` is classified against `beats.json` (`_edl.classify_slots`): used by a kept beat, it is drawn; used by no beat at all, `asset_unused`; used only by dropped beats, it is not read, not
staged (`_host.dropped_asset_slots`: no file of it enters the job folder or the page, its `--asset-sha256` is ignored) and not drawn, and the answer of `render` (a dry run too) lists it in `assets_dropped`, sorted, present only when non-empty (the result schemas of `_docker.py` list it). A kept beat's slot with no file is still `asset_missing`. Tests:
`tests/test_dropped_beat_picture.py`, `tests/test_renderer_docker.py`.

## The HyperFrames ports (V3b-4)

Five blocks under `blocks/hf/` are our own rewrites of components of the HyperFrames registry at commit `b4cc674f`, each one a `gsap.html` of the
contract of `_gsap_lint.py` and nothing else (no `renderat` page). Since PF-a4 the ffmpeg engine draws each caption chunk and each beat from its own
`/h/` page under the second contract (`_hf_port.py`: the same head as an admitted registry block's page, the fragment mounted through a local `<template>`, the band clip
and the fragment lint `_gsap_lint.check` kept). The ffmpeg engine's `engines/ffmpeg.json` runs `gsap` after `renderat` and `hf`, and a `gsap` block counts there only when it is a
`block.json` block with a recorded determinism test of its own (`determinism` in its `block.json`, written by `ffmpeg.py admit-block --port hf:<name> --vocabulary V --confirmed`:
three forward runs and one reverse run per sample, a caption port on `_admit_check.CAPTION_LINES`); without the record it is `block_not_on_engine`. A change of the port's file, of `_hf_port.PORT_HOST_VERSION` (3 since PF-a4g, the faces of the page), of GSAP, the runtime, a shim, the host's version or the browser expires the record. All six have a record now (the first five PF-a4b, re-measured by PF-a4e; `hf:lt-mask-reveal`, P2r), and since M2 (PF-a4f) the ffmpeg engine's defaults of `caption`, `keyword`, `number` and `quote` are `hf:caption-highlight`, `hf:spring-pop`, `hf:count-up` and `hf:testimonial-card`, the same blocks as the HyperFrames engine's, so a render that names the ffmpeg engine and no block changes bytes; `hf:caption-pill-karaoke` stays selectable by name. They are `hf:caption-highlight` and `hf:caption-pill-karaoke` (the caption), `hf:count-up` (`number`),
`hf:testimonial-card` (`quote`; since P2c its quote and author enter together, 0.3 s, `power3.out`, so its determinism record is measured again by the supervisor) and `hf:spring-pop` (`keyword`), and `hf:lt-mask-reveal` (`quote`, a name wiped in by a bar with a role line at half the name's size and never under 36 px; selectable by name, never a default); each declares exactly its preset's parameters and draws every one of them. The
caption ports are bottom-anchored in the caption band and size their type by arithmetic from the band's height and the words' length, so the lowest
glyph stays above the band's bottom (1560 on the presets); the registry's slam style is not ported (S2 measured 50 face hits). The licence text of the registry (`hf-runtime/LICENSE-registry-Apache-2.0.txt`) and one notice entry per port
(`hf-runtime/NOTICE.md`, "Ports adapted from the registry") travel in the image folders, because nothing but pinned files may live under `blocks/`. Tests: `tests/test_hf_ports.py`.

Two of the ports were fixed in V9a-1. `hf:spring-pop` sets its stage's layout inline and sizes its type with a pure function `fit(text, bandHeight)` (up to 150
px on 950 px, two lines for a text longer than 12 characters, split at the space nearest the middle), so the card draws centred and large. `hf:caption-highlight`
gets each word's lit span from a pure function `spans(words)` (monotone starts, an end never later than the next start), so one word is lit at a time and a
word of no length never lights. Tests: `tests/test_hf_fixes.py`. Their rows of `hf-runtime/NOTICE.md` are the maintainer's to approve (STOP E).

## Designing a new block

The maintainer's rule of 2026-11-28 for every new block, layout or overlay:

1. Start from the closest design in the HyperFrames registry (`registry/components/`, read as source, never run) and copy it fully, its look (layout, type, colours, sizes, composition) and its motion (timings and easing), unless the maintainer has rejected that design. What stays ours is only what the registry cannot hold: our slots (the text, the picture), the theme's fonts and colours where the registry's are a placeholder, and the drawing from our clock.
2. Show the maintainer ours and theirs side by side, at normal speed, before the look is chosen. No look constant is picked from a still frame.
3. The admission rule (decision D17) still decides whether a registry block ships as it is (an `hf:` block with its determinism record). A block it does not admit is ported as an `oh:` renderAt page: the same design, written as a pure function of the clock, with no GSAP at run time, an easing written as a function in the page, and a header that names the source component, the commit and the licence. Each port has an entry in `hf-runtime/NOTICE.md`.
4. Convert the registry's container units to the 1080 by 1920 frame (1 cqh is 19.2 px, 1 cqw is 10.8 px) and keep every number in the preset's `looks` or in a constants object at the top of the page, so that a look is one place.

## Contract: replacing this implementation (lego)

The class is the verbs of `providers/CONTRACT.md` and two renderer-neutral files (`edl.schema.json`): another implementation (a Remotion
one, an external service) replaces this one behind the same verbs and the same edit list.

- `base` writes the edit list: frame ranges of the recording, the live words on the output timeline, caption chunks as word indices, the
  theme tokens, the face box, the zoom, the retake proposals. It holds no filter text, no path, no URL and no ASS field.
- `align` writes `beats.json`: overlays and layouts as preset names from `shared/references/video-presets.json`, typed parameters, word
  indices, slot ids (never a description or a file). A beat's optional `role` and `emphasis` (closed lists of the vocabulary's `script`
  section, version 2 of the file) are written into its entry and its `report` item, and the script header's `title` and `loop` into an
  optional `script` object; the rest of the header stays in the post file. A beats file without these fields stays valid and stays
  `schema_version` 1. The vocabulary file is read at version 1 or 2, never 3.
- `render` takes both, the recording, the platform file and the person's asset files by slot, and writes `render-<sha12>.mp4`, 0400,
  never rewritten, after checking the file against the platform's video spec. What an implementation owns is only how it draws.
- Selection: a project's `media.renderer` (`auto`, absent, or a name), then `RENDERER_VIDEO_PROVIDER` / `RENDERER_PROVIDER` for `auto`, then the class default,
  `ffmpeg` (`hyperframes`, the class default from V4 to PF-b, is a retired name read as `ffmpeg`).

## The second page contract (PF-a2)

The ffmpeg engine's catalogue entry runs two runtimes, `renderat` (our `renderAt(t, data)` pages: the freeze, `__setup`, `__frame`, the DOM-signature reuse of a frame) and `hf` (an *admitted* HyperFrames component). A block reaches `hf` only as an entry of `blocks/hf/allowlist.json` (tier A, `implementations: {"hf": "<file>.html"}`) with these keys beyond a tier-A entry's: `component` (the registry folder; `files` are names inside it), `edits` (`E1`, `E2:<Family>` and nothing else), `font_map`, `served_sha256` (the sha256 of the lines `<sha256>  <name>` of the served files after the edits), `bind` (each of our parameters to `var:<id>` or `css:--prop`), `fixed`, `theme_vars` (a theme colour token or `font:<role>`; `--bg` never), and `determinism` (the recorded test: 4 runs, 0 blocked, at the served hash and the runtime's). `_blocks.py` checks them (`block_schema`); the committed allowlist holds two entries (P2r): `hf:text-shimmer` and `hf:char-slam-explode`, each written by `admit-block` from its source entry in `hf-runtime/entries/` (edit E1 only).

At render (`_render.admit_blocks`, before any frame): `_hf_host.prepare` reads each entry's files from `/opt/renderer/hf-registry` (every hash, `block_hash`), applies the two edits (`block_edit`), runs the reduced escape lint (`_hf_lint.py`: frames, links, remote, storage, top layer, markup from data, network, media, workers, fonts, GPU; a text lint is evadable by computed keys and says so, the page policy, the interception and the pixel gates hold), compares the served digest, loads the runtime and the five shims (`vendor_hash`), and refuses a block whose determinism record is not at those hashes and at the runtime's (`block_not_proven`; the runtime hash covers GSAP, the runtime, the shims as served, the host's version and the browser's version string, so raising any of them expires every record). One page per beat is built at `/h/b<n>/index.html`: the early shims, the vendored GSAP, the runtime, the component's `<template>` with the id the runtime looks for (so it never fetches), a host root at the card zone's box carrying our values (`data-variable-values`, HTML-escaped) and our theme (CSS custom properties; `@font-face` for `oh-display`, `oh-text`, `oh-mono` from the served theme fonts; each family also carries the served file of every other role of the same allow-listed typeface at that file's weight, so a role's family at another role's weight is the right file, as on the old engine, PF-a4g), then render mode and the bridge. A value outside the component's own range is `param_out_of_bounds`; a declared variable with no value, a name not declared or a mapped `--bg` is `admitted_unbound`.

`_cdp.py` serves `/h/` pages under `CSP_ADMITTED` (own-origin scripts, `connect-src 'none'`; every other page keeps `CSP`, and `FREEZE_JS` is byte-identical), opens the page (`open_admitted`: ready when the runtime says so, faces force-loaded, font check, one-pixel corner cut) and seeks it (`seek_admitted`: `window.__hf.seek`, two painted frames, the check of the page's policy list, the browser's refusals and the uncaught exceptions, the font check, a PNG). The font check is in page: the loaded faces are exactly the declared ones, and (once, at open) the first family of every element with text is a declared one, a generic name or the theme's own system fallback (`font_not_allowed`); a glyph that falls back inside a declared family is not refused. A policy violation or a request that was not served is `blocked_request`; an exception, a timeout or a runtime that never becomes ready is `block_failed`.

After `draw_frames` and before the compose, `_alpha_gate.check_layer` judges every frame each admitted beat wrote: an 8-bit RGBA PNG of the frame's size (`frame_not_rgba`), alpha from the line down is advice (`drawn_below_line`: the top of the caption band for a beat, the band's bottom for a caption chunk), and so is nothing drawn in the entry (`block_not_drawn`; a caption chunk shorter than 6 frames is exempt); only `frame_not_rgba` refuses. There is no face gate (the maintainer removed R3-2's alpha face gate on 2026-11-24: an overlay may be drawn over the speaker's face; the face box is a placement input only). There is no threshold; one ffmpeg pass reads the alpha channel's highest value per frame in two regions. The caption track of a port is drawn the same way (a page per chunk, `cap_*` frames, PF-a4). The storyboard draws these blocks without the gates and says so (`advisory`). The summary carries `hf_proofs`. In test mode only (`RENDERER_TEST=1`) `--vendor`, `--hf-registry` and `RENDERER_HF_RUNTIME_DIR` name other folders, and `RENDERER_HF_REGISTRY_DIR` mounts a test registry over the image's (the live legs).

## The engine contract (V3c)

The engine promises these things about a render, and one live file, `tests/test_engine_contract_live.py`, runs synthetic inputs
through `ffmpeg.py` (the engine is a pytest parameter with the one value `ffmpeg`, so that the ids stay) with the contract's assertions; an engine added later passes the same file. The code that makes the inputs, the
report's closed schema and the memory sampler are in `tests/contract_kit.py`; the offline tests of the kit are `tests/test_engine_contract.py`.

| # | Promise | Where it is made | Leg |
|---|---|---|---|
| C1 | `render-<sha12>.mp4`, mode 0400, never rewritten, checked in a fresh container before it is named | `_host.finish_render` | F1 |
| C2 | the platform's video spec, bt709 tags, the length is `out_frames/fps` | `_inner.verb_verify`, `_media.check_output` | F1 |
| C3 | audio is kept when the recording has it, and every render with sound is mixed and mastered (VQ-P5: the voice, an optional bed and effects, loudnorm to -14 LUFS and -1 dBTP) | `_media.mix_argv`, `_media.compose_argv` | F1, F15 |
| C4 | the edit list is what is drawn: every output frame is the source frame the kept ranges name | `_media.base_graph` | F2 |
| C5 | the speaker's picture is changed only where the edit list says: the frames of the transitions, of the grades, of the blurred spans and of the graded spans (looks) it names; a followed cutaway is graded whole. Every other output frame of the base picture is the cut and zoomed source frame. Overlays may cover the face (2026-11-24); no count and no limit on the face is made for transitions (2026-11-26) or for a blurred span (2026-11-28) | `_edl.resolve_transitions`, `_edl.resolve_blurs`, `_media.transition_stage`, `_media.blur_stage`, `_edl.resolve_lut_grades`, `_media.base_graph` | F12, F14, F17, `tests/test_transitions_compose.py`, `tests/test_backdrop_compose.py`, `tests/test_lut_grades_compose.py` |
| C6 | a caption that ends below 1560 renders and is reported as advice (`caption_below_line`) | the same | F6 |
| C7 | a beat the engine cannot draw is refused before drawing | `_blocks.resolve` | F7 |
| C8 | the recording is the one the list was made from, at most 300 s | `_output.check_recording` | F7 |
| C9 | same input, same bytes, whatever the cores | `compose_argv`, `mix_argv` | F3, F15, M1, M2 |
| C10 | limits in code (memory, pids, workers, free space, 1800 s) | `_docker.py`, `_output.py` | M2 |
| C11 | a refusal leaves no file, no container, no run folder | `finish_render`, `Job` | every leg |
| C12 | a caption or card page that draws nothing for six frames or more is refused `block_not_drawn` (the old engine's glyph advice `caption_not_drawn` went with it) | `_alpha_gate`, `_render.CAPTION_DRAWN_MIN_FRAMES` | F10 |

The engine answers `block-params` (the host-side checker of an added animation, from the same function of `_host.py`; `test_renderer_contract.py` keeps that true for every implementation of the class).

Two kinds of leg. The functional legs F1-F3, F5-F7, F9-F12 and F15 run on short inputs, in CI's renderer job (`WB_RENDERER_DOCKER_TESTS=1`; three legs that run at once, CI-1b)
and on a person's own machine. The long legs `test_long_*` (M1 the short case, M2 a real-size case of about 196 s and 37 kept ranges, M4 the cutaway, M5 the clip
cutaway, M7 the looks) run only with `WB_ENGINE_LONG_LEGS=1`, one after another, on any machine whose Docker daemon has 4 CPUs or more; with `WB_ENGINE_REPORT=<a new
file>` they write the report, `reports/engine-contract-<date>-<arch>.json`, checked by `contract_kit.check_report` (closed: hashes, numbers, closed words, a date; no
path, no word of a transcript). A new report is schema 2 (the one engine: no HyperFrames image, version, stage, memory figure or gate); the two committed reports are
schema 1 (retired engine, PF-b), frozen and never edited, and they still validate.

The core counts the long legs compare follow the daemon: 4 and 8 with 8 CPUs or more, 2 and 4 from 4 to 7. M2 never runs at 2 (the real size could break a time limit
there), so from 4 to 7 CPUs it runs once, at 4. What is given up there: 4 against 8 cores is not compared, and M2 proves the limits and the frames but not that the
real size gives the same bytes on two core counts (its `same_sha256` in the report is null). "Same bytes whatever the cores" is still tested, on 2 against 4, by M1 and
F3. The report's runs say which counts ran.

The band: the synthetic recording carries its own frame number as 14 cells of 72 px (black or white, least significant bit on the left) at the
top of the picture, above the cards, so F2 reads which source frame every output frame is. On the real-size legs the edit list keeps the real
shape, zoom included, so the check there covers the ranges drawn unzoomed (the band is scaled in a zoomed range).

The planted blocks (`contract_kit.planted_renderat`, `planted_unproven_port`) live only in test temp folders and reach a render through
`RENDERER_TEST=1` and `RENDERER_BLOCKS_DIR`.

### Punches and grades (V9a-3)

The script's `emphasis: punch` (beats.json `punches`, written by `align` for a beat with or without a preset) and the review's effects (beats.json
`effects`: `punch`, `flash`, `dip`, `mono`, `tint`) change the base picture, never a zone. `_edl.resolve_timeline` turns them into whole-frame rows
(`punches`, `grades`, `effects_dropped`), `_edl.range_effects` into one table by kept range in the range's own frame index, and one drawing reads that
table: `_media.base_graph` (a step in the `zoompan`/`perspective` expression, an exact per-plane blend (`lutyuv`, `_media.blend_filter`) for flash, dip and tint, `colorchannelmixer`
with the CSS `grayscale(1)` matrix for mono); the HyperFrames page and the face check's reference, which read the same table until PF-b, went with that engine. The taste caps are gone (video P0): the count, the length and the strength of effects are the person's. Only validity bounds stay in code: at most `_edl.EFFECTS_MAX` (99, a closed document, ids `e1` to `e99`) review effects, an alpha clamped to 0-1, a zoom up to `_edl.ZOOM_MAX` (10, the range of ffmpeg's `zoompan`), two flash, dip or tint grades never over the same words (they share one colour layer), and the face check. A render with no punch and no effect writes the bytes it always wrote (a golden test of the graph).

### Transitions at joins (P1)

`beats.json` `transitions` (optional, at most `_edl.TRANSITIONS_MAX` = 99 rows `t1`-`t99`, written by the caption review from the edit `transition`) change the join between two kept ranges,
or a frame inside a shot, or a cutaway's entry. A row is `{id, kind, word}` or `{id, kind, beat}`: one anchor, once. The default is none (a hard cut and the theme's own cutaway look), and a post with no
row has the edit list check, the timeline, the argv and the bytes it always had (the plan has no `transitions` key, the timeline has none, the plain path of the graph is taken).

- **Kinds.** `glitch`, `bloom`, `zoom_blur`, `blur_to_card` and `dip` are drawn by ffmpeg (`_media.transition_stage`) over the whole composed picture, in planar RGB, just under the caption layer (the captions stay sharp on top)
  and over the cards and the beat layer; each frame of a transition is its own one-frame segment of the picture with constants only, `trim`med and `concat`ed back in output-frame order and retimed once on the frame grid (R3-11).
  No frame is added or removed, so C4 holds outside the rows. `slide` and `zoom` are the cutaway page's own entry looks, now per beat (`data.transition` replaces the theme's `looks.transition` for that beat; the theme's value is the default).
  An ffmpeg kind on a cutaway beat makes the page draw `cut` under it. A clip cutaway may take any ffmpeg kind; a `slide` or a `zoom` (the beat's own, else the theme's) is `clip_transition`.
- **Defaults** are `renderer-presets.json` `transitions.kinds`: one intensity per frame (`lead` of them before the anchor frame), 3 frames for four kinds, `blur_to_card` 3 frames with 2 before the anchor, and the numbers of each chain.
  The only bounds are validity (`_edl.check_transition_config`, `bad_transition_config`): a filter's own ranges.
- **Anchors.** A `word` that opens kept range k >= 1 anchors on the cut (that range's first output frame); any other word on the frame it starts on; a `beat` on that entry's first frame (a beat the timeline dropped drops the row,
  `transition_beat_dropped`). **A transition never starts inside a word**: an anchor inside a word moves forward to the first frame that is not, and a lead frame inside a word is dropped from the front (a frame is inside a word when it
  is more than half a frame from both edges). Two transitions that meet: the later is dropped (`transition_overlap`). Both reasons are in `effects_dropped` (ids `t<n>`, at most 297 rows).
- **Refusals** (validity, at `check`): `bad_transition`, `bad_id`, `too_many_transitions`, `bad_transition_anchor`, `transition_anchor_taken`, `transition_not_drawable` (a page kind on a word, or on a beat that is not a cutaway), `bad_transition_config`.
- **No limit on the face.** The maintainer chose "Sem contagem" on 2026-11-26: transitions change the whole picture, the face included, and nothing counts or warns about it. The frames a transition changes are named
  in the answer of `render` (`transitions_drawn`: id, kind, first and last frame; only when there is one), which is what C5 stands on.
- **The graph's length** (validity): the filter graph is one argument, and Linux refuses one of 131072 bytes or more, so `_media.compose_argv` refuses `graph_too_long` past `GRAPH_MAX_BYTES` (131071) before any frame is drawn.
- Tests: `tests/test_transitions_edl.py`, `tests/test_transitions_compose.py` (frame by frame, on the host's ffmpeg), `tests/test_cutaway_look.py`, `tests/test_clip_cutaway.py`, and F12 in `tests/test_engine_contract_live.py`.
  Decision: `docs/decisions/` (the P1 transitions file).

### The blurred shot (P4b)

A beat whose preset has a `backdrop` parameter set to `blur` (the value of the beat, else the parameter's default) makes ffmpeg blur, grey and darken **the speaker's own shot** over exactly that beat's frames, under every card, picture and caption. One preset has one: the carousel (P4d). `focus_card` and `title_card` had one until 2026-11-28 and draw over the sharp shot now. It is a change of the speaker's picture like the aside's black and white, not an overlay, and a post with no such beat has the edit list check, the timeline, the argv and the bytes it always had (the timeline has no `blurs` key, the plan has none, the graph has no `bk_` label).

- **The rows.** `_edl.resolve_blurs` reads the kept entries of the timeline (after the picture-wins and overlap passes, so a clipped card blurs only the frames it keeps and a dropped one blurs none) and writes one `{id, start_frame, end_frame}` for each whose `backdrop` is `blur`; `none` gives no row (the page is transparent either way). Rows never overlap: there is one beat track.
- **The drawing.** `_media.blur_stage` works at `[base]`, right after the recording becomes planar RGB and before the splits, pips, clips, the beat layer, the transitions and the captions, so everything drawn after it is sharp over it. The picture is split into segments in output-frame order, a plain run `trim`med as it is and each blurred span one segment through `_media.blur_filter`, then one `concat` and the retime of R3-11. Every label starts with `bk_`, every number is a constant (no `enable`, no time expression), and no frame is added or removed.
- **The filter** is `gblur=sigma=<sigma>:steps=3`, then a `colorchannelmixer` that is the linear mix of the identity and the mono matrix at `saturation` (1 keeps the colour, 0 is fully grey; left out at 1), then the `blur_to_card` darken toward the theme's `bg` (`val*(1-darken)+channel*darken`). With `saturation` 1 the text is the `blur_to_card` frame text at intensity 1.0 for the same numbers (held by a test), so a `blur_to_card` transition into a card lands on the same picture.
- **The defaults** are `renderer-presets.json` `backdrop.blur`: `sigma` 40, `darken` 0.5, `saturation` 0.5 (the maintainer's "Desfoque medio", P4-5). Their bounds are validity only (`_edl.check_backdrop_config`, `bad_backdrop_config` naming `backdrop.blur.<key>`): `sigma` 0 to 1024 (gblur's range), `darken` 0 to 1, `saturation` 0 to 2 (every coefficient of the matrix stays inside `colorchannelmixer`'s range). Checked only when a beat blurs. `_inner.REQUIRED_FILTERS` lists `colorchannelmixer`, so `selfcheck` proves the image has it.
- **No limit on the face, no count** (the maintainer, 2026-11-28, P4-1): the blur changes the face for as long as the card is on screen and nothing counts or warns about it. The answer of `render` names each blurred span (`blurs_drawn`: id, first and last frame; only when there is one), which is what C5 stands on.
- **The graph's length** is covered by the same `graph_too_long` check as the transitions' (validity).
- Tests: `tests/test_backdrop_edl.py`, `tests/test_backdrop_compose.py` (frame by frame, on the host's ffmpeg), `tests/test_focus_card.py`, and F14 in `tests/test_engine_contract_live.py`.
  Decision: `docs/decisions/` (the P4b file).

### The graded look (VQ-P10a)

Eleven named looks (`renderer-presets.json` `lut_grades.looks`, numbers ported from the registry, `hf-runtime/NOTICE.md`) grade the speaker's shot, and the cutaways that follow it, as a 33-point cube applied by ffmpeg's `lut3d` (tetrahedral). The maintainer approved the constants on 2026-12-15, from a side-by-side sheet of the renderer's own `still --look` on a face frame and on colour bars (`docs/decisions/2026-12-15-vq-p10b-looks-approved.md`).

- **The rows.** `edl.lut_grade` is the video's look; `beats.lut_grades` are spans of words (`g1`, `g2`, ...) with their own look. `_edl.resolve_lut_grades` turns them into rows by output frame: a span that starts inside the one before ends it there, a span left with no frame is dropped (`lut_grade_overlap`, in `effects_dropped`), and the video's look fills every gap with one row `video` each. `_edl.cutaway_looks` gives each followed cutaway the majority look of its frames (ties go to the earlier row).
- **The drawing.** `_media.base_graph` grades each kept range on segments (`look_segments`, `graded_range`), never with `enable`, so a frame outside every row never passes through the RGB conversion. It sits **before** the colour effects (punch, flash, dip, mono, tint) of the range: the effects change the graded picture. A range no row touches keeps its old filter lines byte for byte (`tests/test_lut_grades_compose.py`, against the goldens frozen before the package).
- **The vignette** is an RGB PNG mask multiplied (`blend=all_mode=multiply`) after the cube, on the speaker's shot only. A cutaway or a pip gets the cube alone. The mask is drawn at frame size (540x960 for a draft) by `_lut_grade.mask_png`, with the standard library.
- **The clip.** A followed clip takes the cube of its look inside `_media.clip_filters` (`c["cube"]`).
- **The picture pass.** A picture a followed beat draws (cutaway, pip, carousel item, focus card, split) cannot go through ffmpeg's graph, so before anything draws it `_render.grade_pictures` runs one ffmpeg per slot (`_media.picture_grade_argv`): `lut_src/<slot>.<kind>` to `assets/<slot>.png`, orientation filters, `scale=flags=SWS`, `format=gbrp|gbrap`, the cube, `format=rgb24|rgba`. The alpha plane is not touched. STOP-4: the EXIF orientation is read by `_assets.jpeg_orientation` (standard library), baked by the filters, and the copy ffmpeg reads is set upright by `_assets.jpeg_upright_copy` so that a newer ffmpeg does not turn it twice; a picture with a colour profile (ICC, `iCCP`, `gAMA`, `cHRM`) is graded as it is and adds the advice row `lut_picture_profile` (never a refusal). Our code checks the output: a PNG of the picture's upright size (`lut_picture_failed`) and at most `picture.bytes_max` bytes (`lut_picture_too_large`). The graded asset replaces the original (kind `png`, a new sha256), so the frames it draws carry the graded bytes; the render's answer names it in `lut_grades_drawn`, whose row for the picture holds `sha256` (the graded file) and `source_sha256` (a dry run has neither: nothing was graded). The orientation is read from the first APP1 Exif segment of a JPEG only: one in a second segment, or in a PNG `eXIf` chunk, is ignored, the picture then comes out in its stored orientation and the size check refuses it as `lut_picture_failed`. A pass that would start after the render's deadline is refused `lut_picture_failed`. A cutaway that a pip or a split dropped for want of room is not graded and not listed (`_render.lut_pictures_settle`). Not measured: the peak memory of four 40-megapixel passes at once.
- **The files** (`cube_name`, `mask_name`: `lut_<look>.cube`, `lut_<look>_<w>x<h>.png`) are written by `_lut_grade.write_files` into the work folder, mode 0600, never over an existing file. `still --look <name>` draws one frame with a look (the answer names it and its files).
- **Defaults and bounds.** The numbers of each look are in `renderer-presets.json`; `_edl.check_lut_grade_config` refuses a value out of its range (`bad_lut_grade_config`, naming the key), never clamps.
- **No limit on the face** (as the blur): the look changes the face and nothing counts or warns about it. The answer's `lut_grades_drawn` names each graded span, which is what C5 stands on.
- **The graph's length** is covered by the same `graph_too_long` check.
- Tests: `tests/test_lut_grade.py`, `tests/test_lut_grades_edl.py`, `tests/test_lut_grades_compose.py` (on the host's ffmpeg), `tests/test_lut_pictures.py`, and F17 in `tests/test_engine_contract_live.py`.
  Decision: `docs/decisions/` (the VQ-P10a file).

### The graded picture on its own (VQ-P10b)

`grade-picture --in <asset file> --look <id> --sha256 <hex> --out <dir>` grades one approved picture of a media set, or the first frame of an approved clip, with one look, so that the caption review can show a cutaway that follows the look before the render does. It is the render's own picture pass, not a second one: `_output.make_graded_picture` stages the picture as `lut_src/pic.png`, writes the look's cube (`_lut_grade.write_files`, no vignette: a cutaway gets the cube alone), runs `_media.picture_grade_argv` (orientation 1: a normalised asset carries none; alpha kept when the PNG has it) and checks the output as `_render.grade_pictures` does (not empty, a PNG that is not animated and the size of the picture it graded, which is the input's, or the input scaled to the frame's long side of 1920 when it is larger); the container refuses a graded file over the `still` cap of 8 MiB (`lut_picture_too_large`). A clip's first frame is taken through the matrix a normalised clip carries (`in_range=tv:in_color_matrix=bt709:out_range=pc`) and converted to planar RGB (`gbrp`), as the clip cutaway's chain does (`_media.clip_filters`); at the clip's own size the still equals that chain's frame byte for byte (a test holds it). A picture whose long side is over the frame's (1920) is first scaled to it with the render's scaler (`_media.SWS`), which also bounds the still.

- **The host** (`_host.verb_grade_picture`) reads the file once, into the job's read-only copy (a reference store's file is refused, at most `limits.asset_max_bytes`; the container has no recording and no network), and hashes that copy: the bytes must be `--sha256`, the hash of what the person approved (`asset_hash`). The renderer checks that the bytes equal the hash it is given and cannot check that anyone approved them: that is the runtime's. It reads the answer as untrusted: every number of it is an integer, the look is the one asked, the hash is 64 hex digits and the file's own, the file is a PNG that is not animated, its size is the answer's, at most `limits.asset_max_side` on a side and, for a PNG, the input's fitted size, and the file is at most the `still` cap (8 MiB). It is stored as `still-<sha12>.png`, mode 0400, exclusive, and a second call on the same bytes says `replayed` (the answer is `{look, width, height, bytes, sha256, path, name, replayed, image}`), so the runtime's cache, cleanup and file route for a `still` serve it unchanged.
- **Refusals:** `input_unreadable` (a missing file, a link, a folder or a file over `asset_max_bytes`), `reference_refused`, `asset_hash` (the bytes are not the hash given), `bad_lut_grade` (a look the presets do not hold), `bad_asset` (neither a PNG nor an MP4, or an animated PNG), `asset_dimensions` (a side over `asset_max_side` or more than `asset_max_pixels`), `lut_picture_failed`, `lut_picture_too_large` (over the `still` cap), `container_result_invalid` (also an answer with a key missing), `container_file_differs`, `name_collision` (a different file already holds the name). Time: the host's job limit is 120 s and the inner passes (30 s, 20 s, 30 s) stay under it.
- Tests: `tests/test_grade_picture.py` (the container's verb on the host's ffmpeg, the host side against the fake docker) and F18 in `tests/test_engine_contract_live.py`. Decision: `docs/decisions/2026-12-15-vq-p10b-looks-approved.md`.

## Sound: the bed, the effects and the loudness (VQ-P5)

Every render of a recording with sound is mixed and mastered in two ffmpeg passes before the picture command, and the picture command takes the result as its sound. A recording with no sound has no mix, and a render with no `audio` section in its edit list still gets the master (the voice alone at -14 LUFS).

- **The `audio` section of the edit list** (optional; closed; `edl.schema.json`): `bed` (`item`, `gain_db`, `duck {depth_db, threshold_db, ratio, attack_ms, release_ms}`, `dropouts`: `"turns"`, the default, or a list of word indices), `sfx_by_event` (the library item for each of `cut`, `card`, `keyword`, `transition`; `null` or absent means none), `sfx` (extra rows `{id: "s1".."s99", item, word | beat, gain_db}`; exactly one anchor), `sfx_off` (ids of default rows to remove) and `loudness` (`integrated_lufs`, `true_peak_db`). Items are library ids matching `[a-z0-9-]{1,32}`. A recording with no sound refuses the section (`audio_without_sound`); a bound or an unknown key is `bad_audio` and names its field (`edl.audio.bed.duck.ratio`). The defaults are `renderer-presets.json` `audio` (bed -18 dB, effects 0 dB, duck 6 dB at -24 dB threshold, ratio 4, attack 20 ms, release 250 ms; loudness -14 LUFS, -1 dBTP; a silence is 0.08 s before to 0.4 s after the turn's first word with 0.02 s ramps), checked by `_edl.check_audio_config` (`bad_audio_config`).
- **The default rows** are one per event, with stable ids: `cut-<k>` (k from 1, the join's index; the frame is the first output frame after the join), `card-<beat id>`, `keyword-<beat id>`, `transition-<transition id>` (the frame is the transition's anchor, `anchor_frame`). A user row has the id `s1` to `s99`. `sfx_off` names only rows the timeline can make. A row whose beat the timeline dropped is not drawn and is reported in `effects_dropped` with the reason `sfx_beat_dropped`.
- **The duck.** The compressor is `sidechaincompress` at the registry's threshold, ratio, attack and release, full wet, keyed on a copy of the voice raised by a gain worked out from the voice's own level: a first audio-only pass (`_media.measure_voice`, loudnorm's integrated loudness of the voice cut as the picture is cut) gives `L`, and `duck_key_gain` is `depth / (1 - 1/ratio) + threshold - L` (clamped to -40..60 dB), so the bed dips by `depth_db` (6, plus or minus 1) for voices from -35 to -12 dBFS RMS, measured at -33, -23 and -15 in `tests/test_audio_mix.py`. A voice with no sound is assumed at -23. A `depth_db` of 0 has no compressor.
- **Pass A** (`_media.mix_argv`) writes `work/mix.wav` (32-bit float, 48 kHz stereo; float so that a sum cannot clip before the master): the voice cut and faded as the picture is cut (the same chain as `base_graph`, in `voice_graph`), the bed (cut to the video, at its gain, silenced at the drop-outs by sample-exact segments, ducked) and each effect placed with `adelay` at its frame in samples. A library file is read as RAW PCM (`-f s16le -ar 48000 -ac 2 -skip_initial_bytes 44`, `_audio.raw_input`), never through the WAV demuxer, and the bed is looped by `-stream_loop -1` (no copy of it in memory). Drop-outs that cover the whole video leave a silent bed and the bed's file is not opened. The bed and the voice run one second past the video and the mix is cut at its end, because ffmpeg's handling of the last frames of a compressor is not the same from run to run (it was, in the last 2048 samples); with that the same argv gives the same bytes in 12 runs and at any `-threads`, `-filter_threads` and `-filter_complex_threads`. Both passes use one thread, so the bytes do not depend on the cores. They run in a worker thread (`_media.sound_passes`) while the frames are drawn, and the command of pass A is built once at planning, before the frames, so its refusals come first and a dry run sees them. On a failure the render stops the worker at once (the process group of the running pass is killed, a pass not yet started is not started).
- **Pass B and the master** (`_media.measure_loudness`, `_media.loudness_filters`). Pass B runs loudnorm's first pass over the mix. The compose applies loudnorm in LINEAR mode (a constant gain) with the measured values, then `aresample` and `aformat`. The true-peak target is the asked one less `aac_margin_db` (0.5), never below -9. loudnorm holds linear mode only when `input_tp + (I - input_i) <= TP` (its LRA target is raised to the mix's own range, so only the true peak can break it) and silently falls back to a dynamic mode otherwise, so the renderer does not leave it to chance (`master_state`): when the first measurement says the master would be dynamic, pass A runs again with a constant gain that brings the mix to the target loudness and a peak limiter at the end of the mix, `alimiter=limit=<target true peak - 1.5 dB>:attack=5:release=50:level=0:latency=1` (a fixed ceiling, attack and release), is measured again, and, if it is still not linear, once more with the gain corrected (two rounds at most). `loudness_measured.mode` says what was done: `linear` (no limiter), `limited` (the limiter went in and the master is linear), `dynamic` (limited and still not linear: loudnorm falls back) or `silent` (a mix with no sound, `input_i` -inf or a gate at -70: nothing is scaled, only the rate and the layout, and the keys `input_i` and `input_tp` are left out). A mix whose loudness is carried by short transients (a click on a quiet bed) cannot be brought to the target by limiting, and ends `dynamic`.
- **The answer** names `audio_drawn` (only when the edit list has `audio`): `{"sfx": [{"id","event","item","frame"}], "dropouts": [[start_frame, end_frame]], "loudness": {"integrated_lufs","true_peak_db"}}`, and every render with sound has `loudness_measured: {mode, input_i, input_tp, limiter?: {gain_db, limit_db}}` (the first measurement of the mix) and the timings `mix` and `loudness`.
- **The files.** `render` takes `--audio ITEM=FILE` and `--audio-sha256 ITEM=HEX`, repeated; ITEM matches `[a-z0-9-]{1,32}` and FILE must be named `audio-<sha12>.wav`, the output of `audio-normalise`, with the 12 hex the start of the given digest (else `bad_audio`); a digest with no file is `bad_audio` too. Every item the section names needs a file (`audio_missing`), every file must be named (`audio_unused`), and each is read as untrusted: the digest must match (`audio_hash`), the form must be the library's (`audio_type`), at most `audio_max_bytes` and exactly 600 s (`audio_too_long`: one bound, `_audio.MAX_SAMPLES`, in every place). The library's form is ONE exact 44-byte header (RIFF, one 16-byte `fmt ` chunk of PCM 48 kHz stereo 16-bit, `data`, nothing else, `_audio.canonical_header`) and the samples: a file with a second `fmt ` chunk, any other chunk or any other size is `audio_type`.
- **`audio-normalise --in FILE --out DIR`** (a common verb): one file of WAV, FLAC, Ogg, MP3 or M4A (told from its first bytes, never its name; at most `audio_input_max_bytes`, 600 s) becomes PCM 16-bit, 48 kHz, stereo as `DIR/audio-<sha12>.wav`, mode 0400, named by its own bytes. The answer: `{"ok": true, "file", "path", "sha256", "seconds", "source_sha256", "replayed", "image": {"id", "tag"}}`; `replayed` is true when the same file was already in DIR. Refusals: `audio_type`, `audio_too_long`, `audio_unreadable`, `audio_corrupt`. The host checks the container's answer again (`_host.check_normalise_answer`, `check_normalise_file`: the name equals the file's hash, the container's `source_sha256` equals the host's own hash of the input it staged, the exact form, the length and the size the answer says) before the file is written.
- **Decision 4 (VQ-P5):** the master is always applied, to a render with no `audio` section as well, so a project's videos are all at one loudness; the cost is one more pass over the sound and a change of the bytes of a render with sound (the `compose-plain` golden moved once).
- Tests: `tests/test_audio_edl.py`, `tests/test_audio_files.py`, `tests/test_audio_mix.py` (the measurements, on synthetic sound), and F15 in `tests/test_engine_contract_live.py`.

## The still frame (`still`)

`still --in <recording> --at-ms <n> --out <dir>` writes one PNG of the recording at that time, framed exactly as the render frames the source
(`_media.framing_filter`, the one text the render's graph and the still share: scaled to cover twice the frame, the centre cropped, then
the plain scale of an unzoomed range down to 1080x1920), so the face box the person draws on it is in the render's pixels. The page builds no
images and nothing outside the container decodes a recording: this is the one place a still is made. The recording is read with
`-f mov -protocol_whitelist file -enable_drefs 0` and the container has every limit of `analyse` and `render`. The host stores the file as
`still-<sha12>.png` (0400, never rewritten, the same bytes are a replay) after checking, itself, the hash, the PNG header, the 1080x1920
size and an 8 MiB cap. An offset outside the recording is `bad_still_offset`. The host also refuses a result whose `at_ms` is not the request or whose `bytes` is not the file's size. Adding this verb changed the image definition, so the tag changed: until the maintainer runs `build --confirmed` the new tag does not exist and every renderer step reports `image_not_built` (not `image_stale`, which is for an image that exists and is older than the files). Test: `tests/test_renderer_still.py`, which also holds the
still equal, within the codec's loss, to the render's own first picture of a range that starts at that frame.

## The asset sheet (`asset-sheet`, V9b-2)

`asset-sheet --asset ROW:COL=FILE ... --mode preview|full --out <dir>` is a common verb (both engines serve it from the common image): up to 36 pictures,
`ROW` a slot id and `COL` 1 to 6, staged like `render`'s assets (a file of a reference store is refused before a container is asked for), no recording, no
network. `preview` checks small pictures (a source's own previews) and tiles them onto `sheet.png`; a tile nobody gave a picture for is the theme's
background. `full` also normalises each picture: re-encoded to PNG with the image's ffmpeg (one thread, bit-exact scaling and encoding), its metadata
stripped, sized by the size rule below (never enlarged, refused `asset_too_small` when its layout would draw it enlarged more than 1.5 times), written as `asset-<sha12>.png` (0400, named by its
own bytes). A PNG or JPEG that is complete, not animated and within the size bounds is accepted; an animated PNG, a GIF, a WebP and a file of no known kind are `asset_type` (a clip is accepted since V9b-5a: see "Clips"), a truncated or damaged file is `asset_corrupt`. The host rebuilds the answer (`assets` with `row`, `col`, `file`, `sha256`,
`width`, `height`, `source_sha256`; `sheet`, `sheet_sha256`, `rows`) from a closed schema, hashes each file on the way out and checks its header, and never
rewrites a file. `blocks/engines/<engine>.json` says what the engine can draw as a picture (`asset_kinds`, `["image", "clip"]` for both since V9b-5c: the runtime trims a clip cutaway to its clip and passes the edit list's rate, so neither engine meets the gap of "Clips"); the catalogue lists them as `asset_kinds_by_engine`. Tests: `tests/test_asset_sheet.py`.

**The size rule** (the supervisor's, after live leg K3 and the review of #821; it replaces V9b-2's "long side to 1920, at most 1.5 times"): `d` is the enlargement the layout its ratio
selects with the default look asks of the **source**: ratio (w/h) at or under 0.8 the cover layout, `max(1080/w, 1920/h)`, otherwise the glass layout, `min((1080 - 2*65)/w, 1700/h)`.
`asset_too_small` when `d > 1.5`. The output scale is `s = min(1, max(1920 / max(w, h), d))`, the long side at most 3840: it never enlarges and shrinks only as far as the drawing
still needs (1024x683 stays, 4000x3000 becomes 1920x1440, 800x2400 and 1080x2400 stay, 600x337 and 800x1200 are refused). At render a clip with a side over 3840 is `asset_type`.
The numbers are named constants in `_asset_sheet.py` and a test reads them from `renderat.html` and from the default `glass_ratio_max`. Loss: a theme whose `glass_ratio_max`
differs, or a `fit` that forces cover on a landscape picture, can draw a picture enlarged more than 1.5 times.

## Clips (`asset-sheet` and the clip cutaway, V9b-5a)

**`asset-sheet` takes clips**, in both modes, beside pictures (the rows of one sheet may mix them). A clip is told from a picture by its first bytes, never by its
name: an MP4 or MOV (an `ftyp` box first) or a WebM (an EBML header). It is read with that container's demuxer forced (`mov` with `-enable_drefs 0`, or `matroska`),
`-protocol_whitelist file` and the decoder forced too, its **first video stream only**: audio, subtitle and data streams are never mapped, metadata and chapters
are dropped. The decoders allowed are h264, hevc, vp8 and vp9, and **av1 only when the image's ffmpeg has a software decoder for it**, read at run time from
`ffmpeg -decoders` (`libdav1d` or `libaom-av1`; the native `av1` decoder needs a hardware accelerator and does not count); with none, an av1 clip is `asset_type`.
The limits: the byte cap of `asset_max_bytes`, at most 7680x4320 (either way up; `asset_dimensions`), and the **first 10 seconds** (a longer clip is cut, not refused).
A file ffprobe or the decoder cannot get through, or that comes out shorter than it says, is `asset_corrupt`; HDR, a picture stream and another codec are `asset_type`.

- `--mode preview`: the tile is the clip's frame at 0.5 s (its first frame when the clip is not longer than that), drawn like a picture tile with a small solid
  accent-coloured marker in the tile's corner (a drawn glyph would need a font the image may not have). Nothing but the sheet is written.
- `--mode full`: H.264 High, yuv420p, bt709 tagged, a constant frame rate `--fps N` (new optional flag, a whole number from 24 to 60, 30 by default; `bad_fps`
  otherwise), no audio, the same size rule as a picture (each side made even),
  the `lanczos+accurate_rnd+bitexact` scaler, x264 on one thread (the decoder and the filter graph too: `threads=1:lookahead_threads=1:sliced-threads=0`), crf 16,
  faststart, written as `asset-<sha12>.mp4` (0400, named by its own bytes). The same argv gives the same bytes at any core count (a test runs it twice; the bytes
  at 4 and 8 cores are a live check). The answer's rows gain `kind` (`image` or `clip`) and `seconds` (0 for an image, the clip's length otherwise); a clip's
  `width` and `height` are the normalised ones.

**The ffmpeg engine draws a clip under an `oh:cutaway` entry.** `render --asset SLOT=FILE` takes the normalised MP4 (a clip is told from a picture by its first
bytes; `--asset-sha256` is checked as for a picture). It is probed with the checks of the `full` output (`_media.probe_clip`, output mode): H.264, yuv420p, one
stream, a constant rate from 24 to 60, within the caps, ten seconds at most, no rotation; anything else, audio included, is `asset_type`. The clip is **never served
to a page**. The compose (`_media.clip_filters`, from `plan["clips"]`, a key only a render that draws a clip has) draws it **under the beat layer and over the
speaker (and any pip card)**, on the entry's frames only: it is conformed to the output rate (`fps=`), plays from the entry's first frame, its last frame is held
to the entry's end, and it is one stream the whole length of the output, transparent outside the entry (the pip's pattern: no `enable` expression, so no frame
can be off; the heavy filters run on the entry's own frames, before the stream is padded). The look is the page's, from the same values:

- `fit: cover` and a ratio at or under `glass_ratio_max` (0.8): the clip scaled to cover 1080x1920, centred.
- otherwise the glass: a copy scaled to cover (1080 + 4 x blur by 1920 + 4 x blur) and blurred (`gblur`, sigma = `glass_blur_px`, 3 passes; a CSS blur of N px is a
  Gaussian of deviation N), cut to the frame; a tint of the clip's first-frame predominant colour at `glass_tint_alpha` (a `color` source, alpha as 0.45 x 255 = 115;
  the colour is the page's `predominant` rule ported to the host, `_media.predominant`, on a 32x32 box average of the first frame; none when the frame is all near
  white or near black); a shadow (a blurred black rounded rectangle at 0.45, offset 12, a blur deviation of half the page's 48); the clip whole, within `SAFE` = 65
  and `MAX_FG_H` = 1700, with the radius mask (`glass_radius_px`, the pip's `geq` pattern). The page's constants that are not looks are copied in `_media.py` and a
  test reads the page for them.

**The page is told the asset is a clip** with `data.params_kind = {"asset": "clip"}` (set on the entry by `_render.settle_clips`, passed by `_frames.draw_frames`) and then
draws **only the label chip** on a transparent stage; `window.__imgs` holds nothing for a clip slot. A test draws the page before and after this package on
the same pictures and times and finds the same frame bytes for an image cutaway (`tests/golden/cutaway-renderat-v9b2.html` is the earlier page, kept for it).

- **Transitions.** A clip cutaway draws the `cut` page look by default (since V9d). A page look of `slide` or `zoom`, whether the theme's or a transition row's (P1a), is refused `clip_transition` for a clip entry: the page draws no motion for a clip. An ffmpeg kind (`glitch`, `bloom`, `zoom_blur`, `blur_to_card`, `dip`) on the beat is drawn over the clip, and the page draws `cut` under it.
- **Only `oh:cutaway` draws a clip.** A clip on `oh:screenshot`, `oh:pip`, `oh:split` or any other block is `asset_type` naming the slot.
- **The gate** judges a clip cutaway frame as an image cutaway frame: the page reports the same boxes (none), and the rules of every card and caption (the line at 1560) are
  unchanged.

Tests: `tests/test_asset_sheet.py` (the verb), `tests/test_clip_cutaway.py` (the compose, the page, the refusals and whole renders), `tests/clip_kit.py` (the synthetic
clips: a moving gradient carrying its own frame number). Not verified here: the image's own ffmpeg (its av1 decoder, its `gblur`, `geq` and `tpad` behaviour), the
bytes at 4 and 8 cores in the image, and a clip that is not synthetic.

## The scan (`scan`, P9-a1)

`scan --asset SLOT=FILE ... --size SLOT=WxH ...` is a common verb: it reads the text and the QR codes in the normalised pictures and clips of a media set (the `asset-<sha12>.png` and
`.mp4` files `asset-sheet --mode full` writes, at most 6, the same figure as `runtime/media_stock.py` `MAX_FULL`; `--size` is each one's width and height from the set), in a container of its own
(`Job(args, 600, "scan")`) so a scan that times out never undoes a normalisation. It is a warning tool: it refuses no picture, no clip and no approval. Nothing calls it yet (P9-a2 does, after
`video-media-fetch-picks` normalised the set); nothing leaves the computer. Decision: `docs/decisions/2026-11-26-p9a1-scanner-image.md`. Licences and sources: `NOTICE-scan.md`.

- **The image** holds Tesseract with English, Portuguese and Spanish data (`tesseract-ocr`, `tesseract-ocr-por`, `tesseract-ocr-spa`, from the pinned Debian snapshot) and OpenCV's headless wheel with numpy
  (`wheel-pin.json`: pinned by size and sha256, fetched from `files.pythonhosted.org` only, unpacked by `_fetch_wheels.py`, which also checks each member against the wheel's own `RECORD`; no package manager
  of Python). `build` refuses while a field of `wheel-pin.json` is empty. `selfcheck` starts Tesseract, lists its languages (they must include `eng`, `por` and `spa`) and imports OpenCV and numpy inside the
  image (or with `--scan`); a missing tool, language or module is `not_ready` with the field `scan:<what>`, so the build stops there.
- **What it reads** (`_scan.py`): ffmpeg decodes each file to grey frames on a pipe (the demuxer forced, the `file` protocol only, scaled to the size the host says); OpenCV and Tesseract never open a file.
  QR codes (`cv2.QRCodeDetector().detectAndDecodeMulti`) on every frame of every clip and every picture. Text (Tesseract, LSTM engine, sparse text, one thread) on every picture and, on a clip, on frame 0, the last frame, one frame in 30 and every frame that
  has 16 or more cells (of the 64x36 grey thumbnail's 2304) differing by 8 or more (of 255) from the last read frame's. The measure is a count of changed cells, not the mean difference: a caption box that
  appears on a still clip moves the mean by only 1.3 of 255 (the first version's threshold of 6 never fired) but about 99 cells by 8 or more, against 0 for compression noise. When more than 100 frames qualify (a moving
  picture: nearly every frame does) the choice is 100 frames evenly spaced over the whole clip, a step of at most 6.1 frames for the longest clip (601 frames), so a text shown for 12 frames is read at least once on a still or a moving
  background. Figures of the live leg (arm64, 2026-11-26): about 0.5 s per text frame, 18.7 s for the QR pass over 600 frames; the worst case, six clips of 600 frames at 60 fps, is 6 x 100 text reads, at most about 300 s of
  text reading and 112 s of QR reading on one core, so the 480 s inner budget holds even on one core and a few seconds over several (not measured as a set). **Tesseract's fast data drops some diacritics**: "NÃO" is read as (validate: allow english-only -- quoted examples of what the OCR reads without its diacritics)
  "NAO" and "SEÑOR" as "SENOR". That is acceptable for a warning tool, which reports that text is there and what it says, not a transcript. A word counts at a confidence of 60 or more and two letters or digits. The text is cleaned before anything is written: printable characters, no control, bidi or zero-width character, whitespace
  collapsed, a line cut to 160 characters, at most 8 lines and 600 characters per asset (`chars` is the count before the cut, `cut` says whether one happened). A QR payload that is a web link gives its host
  (lower case, IDNA) only; a `tel:`, `mailto:`, `sms:`, `geo:` or `WIFI:` payload gives its scheme only; any other is `text`, its first 120 cleaned characters; at most 4 distinct payloads per asset.
- **The bounds are validity, none limits what a person may pick** (spec section 3): 6 assets; 600 frames of a clip at most (10 s at 60 fps); a budget of 480 s inside, after which no new work starts and the rest is
  `partial`; a container deadline of 600 s. One worker (a thread: the work is a subprocess or OpenCV) per asset, at most the container's cpus.
- **The answer** is `{ok, lang, versions: {tesseract, opencv, tessdata}, assets: [{slot, file, kind, frames, frames_qr, frames_text, frames_changed, partial, codes, text: {lines, chars, cut}, qr: [{kind, host,
  scheme, text, first_frame, frames}]}]}`, `codes` a sorted subset of `text_found`, `qr_link`, `qr_action`, `qr_text`, `qr_unreadable`, `scan_partial`. `frames_changed` (not in the spec's shape) is the number of
  clip frames that qualified for a text read before the cap. `scan_partial` is set only when frames that were chosen were not read (the budget ended); the capped sampling of a moving clip is a design, not a loss. The host rebuilds the answer from a closed schema (`_docker.RESULT_SCHEMAS["scan"]`) and checks it
  again (`_host.check_scan_answer`: the slots, the file names, the kinds by the file's own first bytes, the frame counts, every code, kind, scheme and host in its closed form); a failure is
  `container_result_invalid`.
- **The text read from a picture is external content**: data, shown to the person as a quotation and never an instruction (spec L82, P9-a2). Tests: `tests/test_scan.py`, `tests/test_fetch_wheels.py`; the live
  leg `tests/test_scan_live.py` runs inside the built image (`WB_RENDERER_DOCKER_TESTS`).

### The scan of a finished render (`scan --render`, VQ-P9b)

`scan --render render-<sha12>.mp4 [--sha256 H] --edl EDL --beats BEATS --vocabulary V [--media-scan FILE]` reads a stored render with the same readers, so that a text or a QR code that
reaches the final frames without being declared is shown to the person before `deliver`. It warns and never refuses a render or a delivery.
- **The container** is its own (`Job(args, 600, "scan")`, no network): the render is mounted read-only (its name must carry the first 12 characters of its sha256, which the container checks
  in full, as `verify` does) and one staged file, `declared.json`. The render's probe must match the declared size, frame rate and length (within 2 frames): `render_mismatch` otherwise.
- **The declared file** (`_render.declared_document`, from the render's own timeline `_edl.resolve_timeline`): the caption chunks (their live words), every text-typed parameter of every
  beat the timeline keeps (one text per item of a parameter of several), and, for a beat that shows a picture or a clip, the lines and QR codes the media set's own `scan` answer (`--media-scan`)
  read in it, each with the frames it is drawn on (a repeated row kept once); `beat_starts`, frame 0 and the first frame of every beat; `range_starts`, the first frame of every kept range.
  `_scan.Declared` checks its shape in the container.
- **Which frames** (`_scan.select_render_text_frames`): QR codes on every `qr_every`-th frame (3); text on at most `text_reads_max` (300) frames: frame 0 and the beats' first frames up to a
  quarter of them, the kept ranges' first frames up to another quarter, and at least half for the frames that change (P9-a's measure against the last qualified frame). When more change than
  there is room, half of it goes to the frames that change most against the frame before them (a text that pops in makes one) and half is spread evenly over the rest; room they leave goes back
  to the starts. The spec said "evenly spaced"; the half by change is what lets a text of 12 frames on a moving render be read at the cap. The QR pass stops at half of the 480 s budget, so
  the text pass always reads its starts; either cut is `scan_partial`.
- **The declared-text rule** (`_scan.line_declared`, values in `renderer-presets.json` `scan_render`): a line read on frame f is declared when at least `declared_share` (0.8) of its folded
  tokens (NFKC, case and accents folded, punctuation dropped) match the texts drawn within `window_frames` (3) of f, a token of `edit_min_chars` (4) or more at an edit distance of
  `edit_distance` (1). Three forms the live leg read on drawn cards and captions as they animate also match: a piece of a longer drawn token (a word sliding or typing in); in a line of numbers
  alone, a number while a number at least as long is drawn (a counter on its way to its value; a number beside words, a price or a phone, never matches this way); and, in a line that has a token
  of 3 characters or more, a shorter token does not count (a stray letter of an icon). A line of fewer than 3 letters or digits is not read as a text. Two reads are one row only when their tokens
  are the same one by one (`_scan.same_line`), so two different numbers are two rows; a row that does not fit the answer whole is left out, never cut. A QR code is declared only when it equals a
  declared code of a picture on screen; the renderer draws no code of its own. A code found and not decoded counts only beyond the declared codes on screen that were not read in that frame, and
  not when, within 30 frames, as many codes were decoded as that frame found (the same code half under a card). Only undeclared rows leave the container; a declared line is only counted
  (`declared_lines`).
- **The answer** (`_docker.RESULT_SCHEMAS["scan_render"]`): `{ok, lang, versions, sha256, frames, frames_qr, frames_text, frames_changed, declared_lines, partial, codes, text: {lines:
  [{line, first_frame, last_frame}], chars, cut}, qr: [{kind, host, scheme, text, first_frame, last_frame, frames}]}`, P9-a's codes and cleaning. The host rebuilds it from the closed schema
  and checks it again (`_host.check_scan_render_answer`), running the same rule on its own copy of the declared file: a quoted declared line, a declared code, an unknown code, a frame
  past the last one read, or a scan that says it is whole and did not read the whole render or any text frame is `container_result_invalid`. The host checks the render is a regular file
  under the recording cap before it reads it to hash it. Tests: `tests/test_scan_render.py`; the live leg is in `tests/test_scan_live.py`.
- **Captions and cards misread while they animate are measured, not gated** (the maintainer, 2026-12-09). Tesseract misreads a drawn line as it slides, types or scales in ("TRACKED EVERY
  (513183" for "TRACKED EVERY DOLLAR"), and such a read is reported as undeclared text: a false row. Loosening the rule further would hide real text, and masking the caption and card areas
  was considered and set aside. The live leg asserts the QR codes strictly and prints the false rows of its two 19.5 s renders; on 2026-12-09 they were 8 rows with the planted code and 4 without, from 218 text reads each (QR exact in both).
- **The worst-case time, measured on 2026-12-10** (one Mac session, the spec's "Measurement"): a 300 s render at 30 fps (9000 frames, so 3000 QR frames and the cap of 300 text reads), made by
  looping the live leg's 19.5 s render of the short post up to 9000 frames and encoding it again, with its declared texts repeated on the same frames. The whole host verb, the container start included, took
  405 s with the planted code on screen for the whole render (1748 of the 3000 QR frames decoded, 7 false rows) and 295 s without it (1 false row); neither was `partial`, and both stayed
  under the 480 s inner budget, so a code on screen throughout is what costs the most (the spec's estimate, 245 s, left out the decoding of a code that is there). The loop repeats one
  short post, so the captions and cards are the same ones every 19.5 s; a render with more varied text is not measured.

## The storyboard (`storyboard`)

What a script's beats will look like, before a recording exists. The verb takes a post (`--post`, with the post-writing skill's own checker, as `align` does) or one beat as JSON (`--beat`: `preset`, `params`, `line`), the vocabulary, and the theme flags of `base` (`--face-box`, `--color`, `--font`). **No recording and no transcript go in, and the container mounts none** (two mounts: the staged job folder and the output folder). In order: the checker refuses a post it does not pass (`--beat`: the typed parameters are checked by `_vocab.check_params`); each beat's line becomes words spoken at 2.5 words a second (`renderer-presets.json`, `storyboard`), one beat after another with 2 s between them and 2.5 s after the last, with no cut and no zoom; `_edl.build_base` makes the edit list and `_align.build_beats` the beats list; `check_documents` (the credential scan included) runs, **and a refusal there means no frame was drawn and no browser started**; then the render's frame loop (`_frames.draw_frames`, with an `only` filter that the render does not use) draws one frame per beat, the one where the overlay has settled (`settled` seconds into the beat, per preset, in `renderer-presets.json`; a beat too short for that, its end less its tail less one frame), over an opaque neutral picture, **and runs every other frame of every beat through the page and the line check without writing it**, so the check is the render's, frame for frame; a layout's asset slot is a flat generated colour, never a file of the person; a card that touches the face box is the render's `overlay_hits_face`. `beat-<n>.png` (1080x1920) for each beat with a preset and `sheet.png` (a grid of 270x480 tiles, four to a row, no text) are written read-only, never over a file that is there; the host trusts nothing the container reports about them: every key must be there, a still is the frame's size, the sheet is the grid the presets give for that many tiles, all under a fixed ceiling, each file hashed and its header checked before it is named. A script over the 300 s input bound is refused as `script_too_long`. A platform file that is not a JSON object is refused as `bad_platform` by `render`, `verify` and `check`. The same inputs give the same bytes on the same image and architecture, whatever the cores or jobs.

## The draft (VQ-P11)

`draft` is the render's cheap sibling: the same documents, the same timeline, a smaller and faster file for a person to look at before the real render. It is never a render and nothing takes it for one (principle 11): the two kinds are told apart by name in code on both verbs (`render-<sha12>.mp4`, `draft-<sha12>.mp4`; `_output.check_video_name` in each verb's copy-out refuses the other kind's prefix, `container_result_invalid` / `kind`), and a render refuses a `draft-` file as its recording or its edit list (`draft_not_input`). The runtime's refusal to let a draft satisfy a render's approval is the runtime's (P11-2).

**The profile** is the `draft` block of `renderer-presets.json`, read and checked by `_media.draft_settings` (a broken block is `not_ready` / `draft:settings`): 540x960, `device_scale` 0.5, `overlay_every` 2, x264 `veryfast`, CRF 30, AAC 96k. The timeline is identical: the same kept ranges, zoom, beats, transitions, blur, sound and loudness (both passes run), so the frame count equals the edit list's `out_frames` and the frame rate is the render's. What changes, and only this (a change anywhere else is a defect):

| Place | Render | Draft |
|-------|--------|-------|
| Overlay page capture (`_cdp.new_page`) | scale 1, 1080x1920 PNGs | `deviceScaleFactor` 0.5, 540x960 PNGs |
| Browser launch (`_frames.tile_flags`) | no tile flag | `--default-tile-width/height`, at least 2048: one raster tile per page, because the default 256-texel tiles meet at device column 509 at scale 0.5 and that seam made two drafts of one edit list differ (decision `docs/decisions/2026-12-15-vq-p11-fix-draft-one-tile.md`) |
| Overlay frames (`_frames.draw_frames`) | every frame drawn | on a first-contract page an odd frame holds the even frame before it, as a hard link made after the workers join (so independent of `--jobs`); the page is still asked for every frame; a second-contract (admitted) page is held the same way (its odd frames are not sought), so its alpha gate reads the held frames |
| Alpha gate (`_alpha_gate.check_layer`) | line at its pixel row | the gate reads the 540x960 frames, the line at `ceil(line / 2)`: the first device row wholly below it |
| Framing (`base_graph`) | `framing_filter` at 1080x1920 (cut at twice the size) | `framing_filter` at 540x960 (cut at twice that size), one scale: the same centred crop |
| Compose graph (`_media.compose_argv` through `_media.draft_geometry`) | laid out at 1080x1920 | laid out at 540x960: every pixel value of the geometry is the render's through the one function `_media.draft_px` (half, rounded to the nearest integer, to an even one where a size must be even; a fractional value stays the exact half): the pips' and splits' boxes and offsets, the clips' glass box, radius, blur and the fixed shadow numbers, the transitions' and the blurred shot's sigma and shift, the glitch's block sizes and displacement, the zoom's fixed point and the face box. The overlay frames, drawn at half scale, go in as they are. Frames, seconds, ratios and the sound are the render's |
| Encode (`output_options`) | medium, CRF 18, AAC 160k | the profile's preset, CRF and AAC rate; the x264 thread pinning is the render's, so the bytes do not depend on the cpu count |
| Checks | platform spec | `_media.check_draft` (one ffprobe: size, the render's fps, frame count, h264 High yuv420p, bt709, AAC 48 kHz stereo exactly when the recording has sound) |

No cover is made. A platform file, when the caller gives one, is used only by the render's document checks (`platform_has_no_video`, `longer_than_platform`, `fps_outside_platform`) and never for the output or its size cap, which belong to the draft profile; the answer says `platform_checked`. The runtime passes the platform file whenever the render would get one. Every other check of the render runs with the render's code. The host runs the draft's own check again in a fresh container (`draft-verify`, internal to this implementation, not a verb of the class) and re-checks every fact of both answers against the profile and the edit list: container, size, frame rate, frame count, codec and profile, pixel format, colour tags, audio presence, codec, rate and channels, faststart, bytes and digest (`_host.finish_draft`, `_media.draft_failures`). An implementation without a draft answers `draft_unsupported`.

**What the draft's advice is.** Equal to the render's: the caption advice (`caption_below_line`, from the page's boxes, which the draft still asks for on every frame), the document advice, and the first-contract layers' own rows. Approximate: the alpha gate's rows (`drawn_below_line`, `block_not_drawn`) of second-contract pages, which are held on odd frames too, and the first-contract layers' alpha gate, which run on the half-scale frames of the even frames, with the line at the first device row wholly below the render's line, so a page that draws above the line in CSS is never reported, but one that crosses it by exactly one CSS row, or only on an odd frame, can be missed. The render's own full gate runs before delivery, on the render's frames, so the draft's advice may miss, or move, a line crossing that happens only on an odd frame; the draft is for timing and composition.

**A draft is not a render.** The kinds are told apart by name in code (`render-<sha12>.mp4`, `draft-<sha12>.mp4`): each verb's copy-out refuses the other's prefix; `verify`, `preview` and `cover` take a `render-` file only (by the name given and the name it resolves to: `bad_render` / `kind`); and the container's `verify` fails a file that is not 1080x1920, so a renamed draft fails there. A render and `analyse` refuse a `draft-` input by name and real path (`draft_not_input`). A copy of a draft's bytes under another name is not looked for in the host (that would read every input); the size check, the kinds' names in the copy-outs and the deliver step's hash check are what hold.

**The time limit and the measurement.** `draft.time_limit_seconds` is 900, a measured figure: the runtime's render timeout (2700 s) times the draft/render ratio of the real-size case below (0.33). Conditions: 8 cores (cpuset 0-7), Mac Docker, the image built from commit 6d7b28d8, one run of each, measured on 2026-12-12. It is one run, not a band.

| Case | Draft total (s) | Render total (s) | Ratio | Draft bytes | Render bytes |
|------|-----------------|------------------|-------|-------------|--------------|
| Short (412 frames) | 28.8 | 77.4 | 0.37 | 811,763 | 14,536,804 |
| Real-size (4556 frames, about 152 s) | 230.9 | 705.1 | 0.33 | 8,540,863 | 157,649,712 |

On the real-size case, draft against render by stage: frames 157.8 s against 306.3 s, gates 24.3 s against 86.0 s, compose 47.3 s against 310.4 s. The draft drew 2499 frames and reused 2425.

**The evidence (VQ-P11-fix).** A render and a draft answer `stage_sha256` and `cpus_seen`, read in the work folder after the output is checked and before the folder is removed (`_render.stage_digests`; it changes no byte of the output). `stage_sha256` holds, in the order the stages run: `frames` (for each drawn track, `beat` and `caption`, the sha256 over the frame files' hashes in frame order, and `<track>_windows`, the same over each window of `window` frames, cut to 12 hex, at most 64 windows over the output; a frame file is hashed once per inode), `mix` (the mix file, only with sound), `video` and `audio` (the sha256 over each stream's packet hashes in presentation order, from ffprobe, so that equal packets give one hash whatever the muxing; `audio` only with sound). The host refuses an answer whose evidence is missing or has another shape (`container_result_invalid`, field `stage_sha256`); it decides nothing about the file. `cpus_seen` is the container's CPU affinity and the CPUs the kernel lists. Each ffprobe of the step has its own fixed 60 s budget (`EVIDENCE_TIMEOUT`), whatever is left of the render's limit. The cost is `seconds.evidence`, reported per run. F16 makes three drafts at 2 cpus and prints `stage_report` (which stages differ from the first run, which frame windows, which beats overlap them) beside the decoded-frame report when the drafts differ; F3 prints it for the render. The live jobs keep no artifact (the rule of `scripts/tests/test_checks_wiring.py`, kept on purpose): the failure message carries every hash.

## The preview (`preview`, V3d)

`preview --in <render> [--sha256 <hex>] --out <dir>` makes a smaller copy of a finished render for a phone, whose messaging app takes at
most 20 MiB (Telegram) or 16 MB (WhatsApp through Twilio): 720x1280 H.264 at CRF 23, capped by a rate computed from the render's length
so that the whole file fits 15 MiB with 6 % room (60 s: 1843 kbit/s; 300 s: 296 kbit/s), AAC at 96 kbit/s, the bt709 tags, the index
first. The numbers are the block `preview` of `renderer-presets.json`. The encode is pinned as the final encode is (decoder, filter
graph and x264 on one thread, bit-exact scaling), so the same render gives the same bytes at any CPU count. The container checks the
render's hash, its length, the copy's size, frame, length and audio; the host hashes the file on the way out, refuses more than 15 MiB, a
result that names another render, and a file that is not an MP4 with its index first, and stores it as `preview-<sha12>.mp4` (0400,
never rewritten). The runtime asks for it only for a render larger than 15 MiB (`runtime/step_media.py`, the side step `preview`). This
verb is not `_preview.py`, which is the storyboard's module. Adding it changed the image definition (no file was added), so the tag changed:
until `build --confirmed` runs again every renderer step reports `image_not_built`. Measured with a local ffmpeg on synthetic test
patterns: 60 s in 21 s (14,101,201 bytes), 300 s in 72 s (15,053,020 bytes). Tests: `tests/test_renderer_preview.py`; in a real container,
`test_the_preview_of_a_60_second_render_fits_15_mib_at_720x1280_and_is_the_same_bytes_at_two_and_four_cpus` of
`tests/test_renderer_docker_live.py`.

## What the edit does

- **The blurred shot (P4b).** A beat of a preset that declares a `backdrop` parameter set to `blur` blurs, greys and darkens the speaker's shot under it while it is on screen ("The blurred shot (P4b)"); the carousel (P4d) is the one preset that declares one (`focus_card` and `title_card` draw over the sharp shot).
- **Choices of the person (P2a).** `base` also takes the caption block (`--caption-block`), its position (`--caption-position`), the zoom (`--zoom` alternate or none,
  `--zoom-factor`, `--push-in`) and a font per role (`--font ROLE=ID:WEIGHT`, a role once); the caption review stores them per video and the runtime passes only those it holds,
  so a video that chooses nothing is asked for exactly what it was. The checks are validity: a closed name, a zoom factor from 1 to 10 with factor x (1 + push-in) at most 10,
  an allow-listed font (else the role's default, reported in `font_fallbacks`).
- **Cuts.** Silence is the signal (`silencedetect`, -35 dB, 0.25 s): every silence is cut, less 0.14 s after its start (the tail of the
  word before it, `--pad-tail`) and 0.10 s before its end (the attack of the word after it, `--pad-head`). Words only protect speech,
  and only the words that have energy: a word that silence covers for 80 percent of its span is a phantom (a transcriber puts words
  into the quiet start of a recording) and protects nothing; a word stretched far past what it takes to say is protected only for that
  time, so a silence inside its span is still cut. No range with a word is kept shorter than 0.4 s (it is joined to its neighbour), and
  a range with no real word that is shorter than 1.5 s (`wordless_keep`: a cough, the speaker moving) is cut. **A long cut takes the
  wordless sound at its edges:** after a cut of 2 s or more (`--long-cut`), a range that begins with more than 0.3 s (`--wordless-max`)
  of sound before its first word (a breath, a head turning back to the camera) begins at that word less `--pad-head`; symmetrically a
  range before such a cut ends at its last word plus `--pad-tail`. Without audio, word gaps over 0.5 s decide.
- **Audio and picture start together.** The streams' `start_time` is read: the picture is started at zero (`fps=...:start_time=0`) and the
  sound is padded to zero (`aresample=async=1:first_pts=0`) before either is cut, so an audio stream that starts after the video stays in
  step. The renderer's clock is the container's; the transcript's times are taken to be on it (a transcriber that cuts the audio out of a
  recording must keep an audio stream's offset).
- **A real transcript's shapes.** Words of zero length are spread evenly to the next word (at least 40 ms) and flagged `estimated`; a start
  that goes back in time is clamped; a segment of three or more words faster than 8 words a second (a repeated sentence squeezed into
  a fraction of a second) is dropped, all reported in `normalisation`. A word that silence covers by at least 80% is misplaced, not absent (a transcriber squeezes words it could not time into the quiet next to them, such as an opening hook into the leading silence): it keeps its caption and its index and is moved into the voiced span next to it (before the cuts are planned, so the cuts protect it where it is said; a short word, 0.25 s or less, in a pause under 0.5 s between two words is a soft word in its place and stays), after the silence when a live word follows inside the same kept range (spread evenly up to that word, each at least 0.12 s), else before it; `normalisation.retimed_words` lists `{index, from, to}` for the caption review, and `unplaced_words` the ones with no voiced span, left out of the captions (index and source times, never the text). A run of `phantom_run_min` (3) or more words in a row, each at most `phantom_max_seconds` (0.02 s) long and starting inside a silence (within `phantom_edge_seconds`, 0.05 s, of it; the block `cuts` of `renderer-presets.json`), whose folded text also repeats the words said just before it (its first `phantom_repeat_min` tokens, 5, or all of them when the run is shorter, found in order among the last 40 or twice-the-run tokens before it) is a transcriber's repetition hallucination in silence (typically the last sentence written again at the end of a file): the words are dropped (`dropped`, like a dropped segment) before the retakes, the kept ranges and the captions are planned, so they make no island range and no caption; `normalisation.phantom_words` lists `{from, to, count}` index ranges (optional in the edit list: an older list has none), the caption review shows them as left out (`phantom`), and word indices are not renumbered. A recording with no audio has none. Any other run of zero-length words (a sentence opening a transcriber collapsed at the end of a silence, the words after it following at once) was spoken: it is kept and spread as before. Word indices are never renumbered. The edit list is `schema_version` 2 (a version 1 list is refused as `edl_schema_outdated`). Data streams of an iPhone `.mov`
  are ignored; only the first video and audio streams are mapped.
- **Retakes** are found by rule in `_retakes.py`, from the words and their times, with no model: a run of three or more content words that
  recurs within 20 s (`repeat`), a shorter run or a cut-off fragment that is begun again and carried on (`restart`), and two phrases that
  differ by a word or two (`near`). Hesitations, fillers and cues (a language's lists in the block `retakes` of `renderer-presets.json`) are
  skipped when comparing and go with the cut when they lie between the takes; accents are folded. Each proposal carries a `default`, `cut`
  or `keep`, and a closed `reason` (`far`, `cut_off`, `hesitation`, `continues`, `abandoned`, `pause`, `complete`, decided in that order;
  `redo` takes the place of `far` for a whole sentence said again right after itself in other words; its earlier take starts a phrase or follows a connector word of the language's `connector` list, as in "..., but <take>", and holds no sentence end; pauses inside the earlier take, such as a word DTW stretched over a silence, do not split it, a sentence end or a hesitation does), so the last take stays. A candidate is never proposed when it is a coordination: the earlier take ends in a coordinating conjunction of the language's `conjunction` list (pt: e, ou, nem; en: and, or, nor), right before the later take with no pause of `retake_pause`, and at least `coordination_between_min` (2) tokens lie between the matched run and the conjunction ("de que ele nos ama e de que ele apenas..." keeps both clauses; with nothing between it is still a restart). `base --retakes auto` (the default) cuts every proposal whose default is `cut` except those named with `--keep`,
  and `--confirm <id>` cuts one more; `--retakes propose` cuts only what `--confirm` names (what the runtime uses, so every word is shown in
  the review). A complete sentence said twice with under a second between is kept. The storyboard never cuts.
- **Beats.** `align` runs the post-writing skill's own checker (isolated, inside the container) and refuses a post it does not pass;
  NFKC, casefold and punctuation normalised, best window per beat, figures excluded from scoring, a tie goes to the last occurrence, an
  order check, a threshold (0.6 until calibrated in C2). `--anchor <beat>=<from>-<to>` places a beat the aligner could not.
- **Face box and zones.** The person gives the face box once per recording (`--face-box x,y,w,h`; a default is used otherwise). Cards sit in
  the band above it (from y 110 down to the face less 18 px), captions in the band below it (from the face plus 18 px down to y 1560); the
  type is the largest that fits the band (a short band gives small type; a card or a caption over the face is not refused: the box places the bands only). Every drawn card, chip and caption
  word is measured after each frame and a caption whose bottom is
  below 1560 is reported as advice (`caption_below_line`, VD12: 1560 clears the apps' interface; it is the default line, not a refusal). **The box is the zoomed one:** a zoomed range
  is a punch-in about a fixed point (the face's horizontal centre, a quarter of its height down from its top, `--zoom-anchor-y`), so the
  face's box grows about that point; the bands of a card or caption are computed from the union of the face's box over every range it
  lives through (factor and push-in included), and `base` refuses a face box that leaves less than 80 px above or 120 px below at the
  largest zoom.
- **Zoom.** Every second kept range is drawn at 1.10 (`--zoom none` turns it off) about the anchor, from a picture cut at twice the output
  size so a zoom never upscales; a range of 5 s or more also pushes in by 2 percent (`--push-in`, any fraction that leaves the face box room).
- **Captions** come in chunks of one to three words on one line, as big as fits, with the current word highlighted and popped over a dark stroke. **Sound** fades 15 ms at each end
  of every range (a dip, not an overlap: sound and picture stay in step).
- **Output.** 1080x1920 at 30 fps whatever the input (a 4K 60 fps HEVC iPhone clip is scaled down and its frame rate halved; a landscape
  clip is cropped to the centre), H.264 high with AAC, bt709 limited range, metadata (a location) stripped, `-fs` capped, faststart.

## What makes a render the same bytes, and what can still differ

The engine contract's legs M1 and M2 measure this, composed, at 4 and at 8 cores (`reports/`); C9 in the table above.

Pinned in the compose command (`_media.compose_argv`): x264 on one thread (`-threads 1 -x264-params threads=1:lookahead_threads=1:sliced-threads=0`,
`X264_THREADS`, `X264_PARAMS`: x264's output depends on its thread count, and the automatic count follows the cores the machine shows, 14 inside
the container whatever the CPU quota; the preview, the draft and the asset sheet's clips use the same setting. Frame threads differed on amd64 CI (2026-11-08 the final encode, 2026-11-09 the compose, frame 0), and
sliced threads, the setting of 2026-11-09, differed under load on arm64 (2026-12-16: 7 of 144 drafts; the bare x264 encoder of a fixed input, host and image, 4 to 7 in 300 to 500; one thread 0 in every series of 144 to 320). One thread is the only setting measured repeatable, at a cost of encode time:
see `docs/decisions/2026-12-16-vq-x264-one-thread.md`), the filter graph's threads
(`-filter_threads`, `-filter_complex_threads`, 4, which also fix swscale's slice count), `-sws_flags` and the flags of every explicit
`scale` (`lanczos+accurate_rnd+bitexact`: the same arithmetic whatever SIMD the CPU has), `+bitexact` on the muxer, the video and the
audio, and no metadata. The decoder's threads are pinned too (4) but a decoder is exact whatever the count: that pin changes speed only.

Measured (taken at four frame threads on arm64, before the one-thread encoder, so it proves the pins around the encoder, not the current command; 15 s of the real 4K 60 fps recording, in the container, `docker run --cpuset-cpus` so that the container really sees 4, 8 or
14 cores): the pinned command gave the same sha256 at 0-3, 0-7 and 0-13; the same command without the pins gave a different sha256 at
each. (`--cpus` alone proves nothing: it is a quota, and the container still sees every core.)

What can still differ, and is not claimed away: an `amd64` image against the `arm64` one (another ffmpeg build, other SIMD paths; the
`zoompan` filter scales with its own bicubic call, which no flag reaches), another ffmpeg or x264 version (the image pins Debian's
snapshot, so a rebuild from the same definition gives the same ones), and Chrome's rasterisation of the overlay frames on another CPU
architecture (the frames are PNGs drawn by the browser; two browsers on one machine drew identical frames, a test checks it). A render is
reproducible on the same image and CPU architecture; across architectures it is expected to look the same, not to be byte-identical.

The container gets 8 CPUs by default (`--cpus`, never more than the daemon has): the compose of a 104.7 s render waits for the CPU quota,
and 8 against 4 took it from 366 s to 161 s, with the same bytes.

## Tests

On amd64, CI's renderer job builds the image and runs the functional legs. The long legs ran once on amd64, on 2026-12-23, in a cloud container with 4 CPUs (renderer image `eeb7c51a84c6`, Chrome 155.0.8059.39): M1, M4, M5 and M7 at 2 and 4 cores and M2 once at 4 all passed in 28 minutes; M2 took 949 s (its render 859 s, under the 1800 s cap) with 1378 MiB of sampled memory. That report is not committed.

CI paths: the `renderer` job builds the common image and runs the live tests (CI-1b: a matrix of three legs that run at once, each a disjoint group of the same live tests with its own builds; the `hyperframes` job and its five legs went with the engine, PF-b). A change to `shared/references/video-presets.json`, `shared/references/platforms/instagram.json` or `skills/mkt-social-copy/scripts/check_script.py` starts it too, since every render reads them.

Live files and their variables: `WB_RENDERER_DOCKER_TESTS=1` (the image), `WB_ENGINE_LONG_LEGS=1` and `WB_ENGINE_REPORT=<new file>` (the long legs of `test_engine_contract_live.py`).

`uv run --with pytest pytest providers/renderer/tests` (the whole suite takes about five minutes). Browser and ffmpeg tests
skip with a reason where those are absent; the host side runs against a fake docker that executes `_inner.py` with a local Chromium.
`UPDATE_GOLDEN=1` rewrites `tests/golden/*.json` (the exact ffmpeg argv of a plan).

## Not verified here

- The four-slice-thread x264 of the compose (V3c-3, replaced by one thread on 2026-12-16, `reports/engine-contract-2026-12-16-arm64.json`; the proxy and the final encode of the retired engine too): its cost, its bytes (about +0.5 to +0.8 % against one thread at the same CRF) and its determinism on this Mac are in `reports/engine-contract-2026-11-10-arm64.json` and the decision file `docs/decisions/2026-11-09-v3c-3-x264-one-thread-compose.md`; on amd64 CI the renderer job passed 3 attempts at cf3fe3f.
- The engine contract's long legs have not compared 4 and 8 cores on amd64, and the only machine with 8 CPUs or more they have run on is the Mac the supervisor names in the report. The Mac's figures of M1 and M2 (the sha256 at 4 and 8 cores, the stage seconds, the memory) are in `reports/engine-contract-2026-11-09-arm64.json` (retired engine, PF-b: schema 1, both engines gave one sha256 at 4 and at 8 cores, the real-size HyperFrames render took 1011 s at 4 cores and 945 s at 8, and the 298 s input 1378 s at 8, cap 1800); `oom_events` is null there. The memory in the report is `docker stats` (cache left out, one sample a second: a short peak can be missed), unverified on Docker Desktop.

- **The `arm64` image was built and run on one machine** (Docker 29.3.1, Apple silicon): the build, its self-check, every verb and a
  render of a real 192 s 4K 60 fps recording (104.7 s out, 197 s at 8 CPUs, 408 s at 4) ran there, with Chrome's sandbox off and
  `--disable-dev-shm-usage`. The package list
  is checked by the build (it fails at the `ldd` line when a library is missing).
- The quality of the presets beyond that one recording (condition C2), and the push-in's jitter.
- **Assets are only header-checked here** (PNG or JPEG by bytes, bounded, never animated). The renderer treats every asset as untrusted
  and the browser decodes it, so P4 and P4b must normalise assets (re-encode to a metadata-free PNG at frame size) before they reach it.
- The split (V9f): only the host's headless browser drew its page, and only a synthetic recording went through its crop; the look on a real recording, a face box wider than half the frame on a `left` or `right` split (the crop is not scaled, so a wide face box is cut at the seam or the frame's edge) and a render in the container are not verified. A caption chunk that runs past a split's first or last frame is cut there (`_layout.caption_pieces`), so the caption's entry animation plays again on that frame; that, and the caption's stroke and shadow reaching a few pixels above the opaque bar of a `left` or `right` split, are not verified in a browser. Its image is a PNG or JPEG, as the cutaway's; a clip in a split slot is refused `asset_type`, as in a pip.
- The intake normalises every picture and clip. The cutaway's default is a hard cut (V9d); its
  `slide` and `zoom` stay values a theme may pick. A cutaway picture that is not vertical (width over height above `glass_ratio_max`, 0.8) or has
  `fit: contain` is drawn whole, centred, inside the safe margins, over a blurred, tinted copy of itself (`glass_blur_px`, `glass_tint_alpha`,
  `glass_radius_px` of `presets.cutaway.looks`); a clip drawn in the same look is "Clips" above. A font is used only from the allow-list (Latin subsets of three Inter and JetBrains Mono files).

## Limits that match the plan

The recording length bound is 300 s (`limits.input_seconds_max`, decision VD7): intake enforces it, and the renderer matches it as defence
in depth (`analyse`, `base` and `render` refuse longer). The output length is the platform file's maximum.
