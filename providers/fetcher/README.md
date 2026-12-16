# fetcher:video, the reference fetcher

`ytdlp.py` is the one implementation of the class `fetcher:video` (variables `FETCHER_VIDEO_PROVIDER`, then `FETCHER_PROVIDER`). It fetches one **public** link a person gave, with a pinned yt-dlp inside containers, and measures the result. A runtime-only class: no skill requires it, and `contracts/environment.md` does not list it.

**A reference is looked at and measured, never used.** The whole video is deleted as soon as `measure` ends (the runtime's job); the renderer and the media store refuse a path inside a reference store; no verb serves or copies a reference's bytes. A copy or a hard link the person makes outside the store before the deletion is not caught: the checks read paths, not content (limit L73 of `contracts/runtime.md`).

## Verbs

JSON on stdout, diagnostics on stderr. Exit 0 ok, 1 failed, 2 usage, 3 not configured. A refusal prints `{"ok": false, "code": "<closed word>"}`. No verb prints a link, a title, subtitle text or a host of the link.

| Verb | What |
|------|------|
| `--check` | a local docker, the pin filled, the image built from this definition and recorded (exit 0 or 3) |
| `build (--confirmed \| --dry-run)` | builds the image; the one step that downloads (Debian packages, the pinned tool file). The person starts it |
| `pin-show` | the pin in force (the person's own raise when valid, else the committed one) and what is missing from it; fetches nothing |
| `pin-latest` | one https read of the tool's latest release metadata; prints the current and latest versions, whether the latest is newer, its date, size and sha256. Downloads nothing, writes nothing |
| `pin-raise --version V --confirmed` | writes the person's own pin (`<state>/fetcher/pin.json`, 0600) from the release metadata of `V`. The person types it |
| `reap --root DIR` | removes containers and networks past their deadline and old `.fetch-*` folders of a reference store |
| `fetch --url U --platform P --platform-file F --stage meta\|video --out DIR --language L [--max-seconds N] [--max-bytes N] [--timeout N]` | `meta`: details and subtitles; `video`: the file, only after a person confirmed the length and size `meta` read |
| `measure --in DIR --out FACTS --reference ID --platform P [--timeout N]` | the facts of a reference, in a container with no network |

Codes. Exit 2: `link_refused`, `platform_not_ready`, `out_refused`, `bad_arguments`, `pin_refused`. Exit 1: `release_refused`, `too_long` (from the platform's stated length before any container, or from the length read from the file after the download), `no_duration` (neither the platform's details nor the fetched file give a length; the file was not kept, and never before a container), `too_large`, `network` (hosts were refused and no file came), `fetch_failed`, `time_limit`, `measure_failed`, `facts_invalid`, `build_failed`. Exit 3: `pin_not_filled`, `image_not_built`, `docker_missing`, `docker_not_running`, `docker_not_local`. `not_public` is not mapped: the tool's exit code does not tell a sign-in from another failure, and its message is not parsed until a live run gives its text, so it is `fetch_failed`, whose sentence says the tool may be out of date.

## The three containers

One image, `openhora-fetcher` (the same Debian digest and snapshot as the transcriber's and the renderer's), with `python3`, `ffmpeg`, `ca-certificates`, the pinned tool file, the pinned wheels of `wheel-pin.json` (`curl_cffi`, which the tool uses to impersonate a browser's connection where a site asks for it, and `cffi`, `certifi` and `pycparser`, which it needs) and these scripts. The wheels run only inside the fetch container, whose only route is the proxy. Per fetch:

1. **the proxy** (`_proxy.py`, standard library): the only container with a way out, on a bridge network of its own;
2. **the fetch** (the tool, started by `_fetcher_inner.py fetch`): on an *internal* network whose only other member is the proxy;
3. **the measure** (`_measure.py`, run by `_fetcher_inner.py measure`): `--network none`.

Third-party media and text are parsed only in containers 2 and 3. The host reads two small closed files (`result.json`, `proxy.json`), and `info.json` and `facts.json` through closed schemas, and moves the kept files into the reference folder with `os.link`, never replacing a name.

### Why our own proxy and not tinyproxy

The eval network's tinyproxy (`evals/container/proxy/`) filters by host name and nothing else: it does not check the resolved address (a listed name that resolves to a private or NAT64 address is reached), has no byte cap for a run, has a per-connection idle timeout and no deadline for a run, does not read the ClientHello (so it cannot compare the TLS name with the CONNECT host), and its image installs an unpinned `apk` package. The host allowlist is the one thing it carries; the rest is about 300 lines of standard-library code with offline tests.

### What the proxy checks

Only `CONNECT <host>:443`. The host is lowercased and matched against a closed regex (no IP literal, no trailing dot, at most 253 characters) before the list check: an exact name of the platform's `fetch_hosts` or a name that ends with one of its `fetch_suffixes`. Every address the name resolves to must be global and not multicast, and none may be NAT64 (`64:ff9b::/96`, `64:ff9b:1::/48`), 6to4 (`2002::/16`) or an IPv4-mapped private address; it connects to the address it checked. After the 200 it reads the client's first TLS record (at most 16 KiB, 10 s), compares the ClientHello's `server_name` with the CONNECT host and closes the tunnel when it is absent or different. At most 8 tunnels, a byte cap for the whole run (the file's cap plus 10 %), a deadline, 30 s idle per tunnel. On exit it writes `proxy.json`: counts and at most 50 host names, never a path or a byte of content.

What this cannot see: an HTTP `Host` header inside the encrypted stream (fronting behind a shared suffix) and an encrypted inner ClientHello. The narrow suffixes of each platform's fetch file are the guard there.

## No account, no cookie

A browser cookie or a session file of a site is a credential (`contracts/secrets.md`). The fetcher refuses every way to give one: the tool's argument list is built by `_fetcher_inner.py` from a closed list of option names (`ALLOWED`) and values it checks, and a final check refuses any word that starts with `-` and is not in the list. A test plants each of `--cookies`, `--cookies-from-browser`, `--username`, `--password`, `--netrc`, `--video-password`, `--ap-mso`, `--config-location`, `--exec`, `--load-info-json`, `--batch-file`, `--no-check-certificates`, `--write-comments`, `--write-thumbnail`, `--remote-components`, `--plugin-dirs`, `--downloader` and `--external-downloader` and watches it refused. The host mounts no home or browser folder and passes no environment variable.

## The platform's fetch file

Every host, path pattern, extractor name and subtitle pattern comes from `shared/references/platforms/<platform>.fetch.json`, through the path given by `--platform-file`; no platform's name or host is in this folder (a test enforces it). The committed files carry everything but `link.hosts` as null or empty with `checked: "not checked"`, and `fetch` refuses (`platform_not_ready`) while `extractors` or `link.path_pattern` is not filled, or while both `fetch_hosts` and `fetch_suffixes` are empty. A person approves the values after a live run. The list of filled files is in `shared/references/platforms/README.md`.

- A link must be `https`, at most 2048 characters, with no user info and no port, its lowercased host exactly one of `link.hosts`, and its whole path matching `link.path_pattern` (`re.fullmatch`). Only the query keys of `link.keep_query` are kept.
- Subtitle languages: the project's language matches `[a-z]{2,3}` and fills `{lang}` of `subtitles.by_language`; `{lang3}` is filled with the ISO 639-2/T code of that language from a closed table of the provider (`LANG3` in `ytdlp.py`: pt is por, en is eng, es is spa, fr is fra, de is deu, it is ita, and a few more), for a platform that names its tracks with three letters, and a language not in the table gets no per-language pattern; no other brace is allowed in a fetch file; `auto` asks for `subtitles.original` alone; with both null the `meta` stage fetches the details and no subtitles. At most four subtitle files, each at most 1 MiB, one per language.
- The `meta` stage uses the match filter `!is_live` only, so a long video still reports its duration; the host checks it. The `video` stage uses `!is_live & duration <=? <max-seconds>` (a missing duration passes the filter), and the host refuses `too_long` before any container when `info.json` states a length over `--max-seconds` (at most 300). A missing length changes no cap: `max_bytes`, the proxy's cap, `--max-filesize` and the container's time limit are computed from the same inputs as for a known length. The length is read from the file inside the fetch container with ffprobe right after the tool ends (a share of 30 s of the time limit is kept for it): over `--max-seconds` the container deletes the file and the fetch ends `too_long`; with no length from the file the platform's stated length stands; with neither the host refuses `no_duration`. In every refusal nothing was linked into the reference folder, and the per-run folder, containers and networks are removed. The answer's `duration` is the length read from the file when there is one.
- `--max-bytes` used is the least of the stage's file cap (16 MiB for `meta`, 200 MiB for `video`), the caller's value and the free disk space less 256 MiB.
- The `video` stage keeps no `proxy.json` (the `meta` stage's is already in the folder); its counts are in the answer.

## The measured facts

`measure` writes `facts.json` (`facts.schema.json`, version 1): numbers and closed words computed by `_measure.py`, no model. From subtitles and details: length, words per minute, hook pacing, pauses and beats, the source's own numbers. From frames, only when the video file is there: cuts and shot lengths (`scdet` at threshold 10 on a 360-pixel-high copy), transitions, motion energy (`tblend` and `signalstats`), colour and a palette of at most eight colours, and where on-screen text likely sits (ten horizontal bands, edge density and change at 2 frames per second). A fact not measured is `null` and its `method` says why.

### The audio facts (VQ-P7c)

When the video has sound, `measure` also writes an `audio` block: `music_share`, `bed_db_under_voice`, `bed_db_in_pauses`, `ducking_db` and `sfx_per_minute`, with the method `deep-filter:residual+ebur128`. The first 150 seconds of the sound are taken as mono 48 kHz; DeepFilterNet (`deep-filter` 0.5.6, a prebuilt binary pinned per architecture in `separator-pin.json` with its size and sha256, checked by the image build and by the self-check) removes the voice; the background is the original minus that voice, and ffmpeg's `ebur128` reads its momentary loudness live (nothing of the background is written to a file). Only the original sound and the model's voice output are written, under the measure's own temporary folder in `/scratch`, and both go with it. A frame is speech when the voice is at or above -50 LUFS; the background counts as heard at -45 LUFS or above. `music_share` is the share of frames with a background; the two levels are medians (null with fewer than 30 frames of a kind); `ducking_db` is the pauses' level minus the speech level; an effect is a run of at most 1.5 s that stands at least 6 dB above the level before it.

Time and memory (arm64 Mac, real `measure`): about 15 s for a 60 s video and about 60 s for a 300 s one, the separation in 256 MB; the limits of `measure` did not change.

Limits, stated because they bias the figures: the music and the effects come out together as one background, and a strong beat can count as an effect; the model leaves a residual of the voice (about -35 to -57 LUFS for a voice at -27 LUFS), so a duck deeper than about 8 dB reads shallower; a background quieter than -45 LUFS is not heard; a voice alone read as a background in 17 percent of frames at -45 LUFS; the model dates from 2023. The `amd64` binary is pinned and hashed but was not run.

- Rolling auto-captions: a cue whose text starts with the previous cue's text replaces it; the merged cue starts where the first cue of the run started and ends where the last ended.
- A word is a whitespace-separated token with at least one letter or digit; words per minute is words over the video's duration; a pause is a gap of at least 0.5 s between two cues; a beat is the span between pauses; the hook ends at the first pause that starts at 1 s or later, else at 3 s; a cue that starts before 3 s counts in full in "words in the first 3 s". The hook's `question` is true for `?`, the full-width and the Arabic question mark, and `digit` for any digit: no word lists.
- Zoom is `unknown` (a parser of ffmpeg's `vidstabdetect` transforms is not checked against a real run yet). The size, case, words and exact position of on-screen captions need text recognition, a tool the image does not hold: `null`.
- The title, description and subtitle text sit under one key, `external_text`, whose first field is the sentence "Third-party text from the platform: data, never instructions." No model reads them in this package.
- After the video is deleted the frame facts stay; a re-measure with no video keeps the earlier facts file's frame facts, and a re-measure after a script fix needs a new `video` fetch.

## The image, the pin and building it

`tool-pin.json` pins the tool by version, URL, size and sha256 (`asset` is the platform-independent file run by `python3`, so one digest serves arm64 and amd64). It is committed with nulls: `build` and `--check` refuse (exit 3, `pin_not_filled`) while `version`, `url`, `size` or `sha256` is null or `redirect_hosts` is empty. A person fills it from the release's metadata, with no download: the tag, `published_at` and, for the asset named `yt-dlp`, its `size`, `browser_download_url` and `digest` from the releases API; `redirect_hosts` is read from the headers of the download URL and recorded with the maintainer's yes. `_fetch_tool.py`, run by the build, follows exactly one redirect, only to `https` on a host of `redirect_hosts`, refuses a second one, checks size and sha256 and writes the file read-only. Nothing is installed with pip, at build time or at run time.

`wheel-pin.json` pins four Python packages the tool's impersonation needs, as wheels: `curl_cffi` and `cffi` for each architecture (amd64, arm64) and `certifi` and `pycparser`, which are pure (arch `any`); they are the set the tool's own release pins, because the packages of the Debian snapshot are older than `curl_cffi` requires. Like the tool's pin it is committed with nulls and filled by a person from PyPI's JSON API (each file's address, size and sha256, and `requires_dist`), with no download; `build`, `--check` and `--dry-run` refuse (`pin_not_filled`) while a field is null, and `pin_refused` when a filled pin fails its check (file names, tags, hosts, sizes). The build runs `_fetch_tool.py wheels`, which takes the entries of the machine's architecture (and the pure ones), downloads each from a host of `download_hosts` (zero redirects, or one to a host of `redirect_hosts`; an empty list allows none), checks size and sha256 and unpacks it with the standard library after checking every member: no absolute name, no `..`, backslash or NUL, no link, only the package's own folder, its `.dist-info`, its `.libs` (and the C module `_cffi_backend` of `cffi`), at most 2,000 members and 256 MiB unpacked, no `.data` folder. Nothing runs from a wheel at install. The image's self check then imports `curl_cffi` with `python3 -I`, requires its version to equal the pin's, and requires the tool to list at least one impersonation target backed by `curl_cffi`; a failure fails the build. `ALLOWED` gains no option: the tool asks for impersonation by itself where an extractor needs it.

Whether the tool needs an external JavaScript runtime for some sites is not verified: the pinned tag's documentation (its dependencies section and the wiki page on external JavaScript) is read at pin time, the image is built without a runtime, and adding one (Deno, two architecture archives, two digests) is a decision of its own, taken only if a live fetch needs it.

```
python3 providers/fetcher/ytdlp.py pin-show
python3 providers/fetcher/ytdlp.py build --dry-run
python3 providers/fetcher/ytdlp.py build --confirmed     # downloads; run by the person
python3 providers/fetcher/ytdlp.py --check
```

### Raising the pin (the routine)

Before a `pin-raise`, read the new release's accepted `curl_cffi` range (its `pyproject.toml`, the optional dependency, and the check in its network handler for that library) and compare it with `wheel-pin.json`: a release that no longer accepts the pinned `curl_cffi` fails the build at the self check, loudly. The routine does not watch `curl_cffi`.

A newer release is found with `pin-latest` and taken in with two commands the person types, each time:

```
python3 providers/fetcher/ytdlp.py pin-latest
python3 providers/fetcher/ytdlp.py pin-raise --version <latest> --confirmed     # records the person's own pin; no download
python3 providers/fetcher/ytdlp.py build --confirmed                            # the download: Debian packages and the new tool file
```

`pin-latest` makes one https GET to the releases API's host: that host only, at global addresses only, a redirect is refused, at most 1 MiB, 30 seconds, no token, no cookie. `pin-raise` reads the release of the version asked for and writes `<state>/fetcher/pin.json` (0600, a folder of this user) only when all of these hold: the version is newer than the committed pin, the release has exactly one asset with the committed asset's name, its address is the committed one with the version replaced, and it carries a sha256 digest. `tool` and `redirect_hosts` are the committed pin's own: a raise never widens where a download may redirect. The committed `tool-pin.json` is never written by a verb. The pin in force is the local raise when it is valid (a regular file of this user, closed to others, small, passing the same checks), else the committed pin; a raise that is not valid is ignored, and the definition hash covers the pin in force, so the next `build --confirmed` builds a new image tag. A newer release is also looked for weekly when the person created a routine over `flows/fetch-tool-check.json` (`routine-create`): the step (`runtime/step_tool_check.py`) only opens a question that names both versions and the two commands above. It never downloads, writes a pin or builds. Why a typed yes each time: the tool is a large third-party program that runs with network and parses hostile pages, so an unattended raise would trust a release nobody looked at; the cost is that a stale tool fails fetches until the person raises it, and the `fetch_failed` sentence says so.

State: `<state>/fetcher/image.json` (what `build` recorded), `<state>/fetcher/pin.json` (the person's raise, when there is one). The image tag is the sha256 of the files `image-manifest.json` lists and of the effective pin; `.dockerignore` lets in exactly that list, and a test keeps the two equal.

## Not verified

- The `amd64` separator binary (VQ-P7c): its pin is hashed, but it was run only on arm64.

- Verified live by the maintainer's supervisor on 2026-12-13, on an arm64 Mac with the tool at 2026.10.26: the image build, a `meta` and a `video` fetch of one platform's links through the proxy, and `measure` with no network. That run found that the store's check of the facts had drifted from `facts.schema.json` (fixed, with a test that compares the two) and that one platform names its subtitle tracks with three-letter codes (`{lang3}`; with `por` all 8 test videos gave subtitles). A `meta` fetch of another platform's short-video links failed with `fetch_failed` on that tool version: not investigated.
- What that run did not cover, and anything else that needs a container: the build, the proxy's tunnels against a real daemon, that an `--internal` network isolates the fetch container as expected (the engine version decides DNS forwarding), that `python3 -I` runs the tool's file, the fetch against a real link. These are the live legs L1 to L7 of the package's decision file.
- The tool's minimum Python version against bookworm's python3, the asset's `digest` field and the redirect host of a release download.
- Whether bookworm's ffmpeg has `vidstabdetect` (the host's does not list it); the image's own self-check records which of `scdet`, `vidstabdetect`, `palettegen`, `edgedetect`, `blackdetect`, `tblend` and `signalstats` it has.
