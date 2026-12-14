# Transcriber providers

The container's lifecycle and limits are `providers/_container.py`'s, shared with the converter, the exporter and the script runner.

An implementation of the class `transcriber:speech`: speech to text, with a start and an end for every word, on this machine. The first and only implementation, `whispercpp.py`, runs [whisper.cpp](https://github.com/ggml-org/whisper.cpp) (`whisper-cli`) inside a container. The audio never leaves the computer **as long as the docker daemon is local**: the provider refuses a `DOCKER_HOST` or a docker context that is not a unix socket. No model of any provider sees the audio, and no credential is involved.

`transcriber:speech` is a class the runtime uses, not one a skill may require: on purpose it is not in `contracts/environment.md` (decision VD2 of `docs/decisions/2026-11-07-v0-short-video-hyperframes.md`; it goes there the day a skill needs it). The interface of every provider is `providers/CONTRACT.md`; the verbs of this class are in its "Verbs per class" table; `providers/resolve.py` finds the script (`TRANSCRIBER_SPEECH_PROVIDER`, then `TRANSCRIBER_PROVIDER`; with one implementation, none is needed).

| Implementation | Runs | Select with |
|----------------|------|-------------|
| `whispercpp.py` | whisper.cpp `v1.9.5` in a container built from the `Dockerfile` next to it, CPU only | `TRANSCRIBER_SPEECH_PROVIDER=whispercpp` |

The file is `whispercpp.py`, not `whisper_cpp.py`: `providers/resolve.py` takes a name with an underscore for a helper next to the providers (`notion_blocks.py`), not for an implementation.

## Files

| File | What it is |
|------|------------|
| `whispercpp.py` | The provider (standard library only, Python 3.9). Verbs: `--check`, `models`, `build`, `reap`, `transcribe`, `prosody`. |
| `Dockerfile`, `transcribe.sh`, `.dockerignore`, `prosody.sh`, `_prosody.py`, `prosody-thresholds.json`, `wheel-pin.json`, `_fetch_wheels.py`, `NOTICE.md` | The image's definition (`DEFINITION_FILES`). Their hash (`definition_hash`) is the image's tag and a label of it. |
| `prosody.schema.json` | The format of the file the `prosody` verb writes. |
| `models.json` | The pinned models: file, sha256, size, source URL, the DTW preset, the container's memory limit. |
| `transcript.schema.json` | The format of the transcript the `transcribe` verb writes. |
| `tests/` | Offline tests: a fake `docker` on PATH, fictional speech, a synthetic voice. Live tests, skipped unless `OPENHORA_TRANSCRIBER_LIVE=1`. |

## Setup (the person does it, once)

Nothing in the repository downloads, builds or pulls anything by itself. Two things are needed, and each is a command the person starts. Docker (a daemon and the `docker` client) must be installed.

**1. Build the image.** It pulls the pinned base image (`debian` by digest) and clones the pinned whisper.cpp tag from GitHub, compiles `whisper-cli` for a fixed CPU floor of this machine's architecture (below), and installs ffmpeg from a dated Debian snapshot. It takes some minutes and writes `<state>/transcriber/image.json` (the id of the image, which every later run must find unchanged). Before it starts the long build it makes the provider's folders under the state folder (`transcriber/`, `models/`, `work/`) and closes any of them that is open to others (mode 0700, with a note), so a folder problem cannot cost a build.

```
python3 providers/transcriber/whispercpp.py build --confirmed
```

`build --dry-run` prints the exact `docker build` command and runs nothing. Without `--confirmed` the verb refuses. The image is one architecture (arm64 or amd64, the daemon's): build it again on the other kind of machine, or after the `Dockerfile`, `transcribe.sh` or `.dockerignore` change (then `--check` says so). It is not tied to the CPU that built it.

**2. Put a model in the models folder** (`<state>/transcriber/models/`, or the folder `--models-dir` names). `python3 providers/transcriber/whispercpp.py models` prints the folder, and for each pinned model its file, size, source URL and whether the file is there. The files come from `https://huggingface.co/ggerganov/whisper.cpp` at the revision `models.json` pins; for example:

```
mkdir -p ~/.local/state/openhora/transcriber/models
chmod 700 ~/.local/state/openhora ~/.local/state/openhora/transcriber ~/.local/state/openhora/transcriber/models
curl -fL -o ~/.local/state/openhora/transcriber/models/ggml-small.bin \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-small.bin
python3 providers/transcriber/whispercpp.py --check --model small
```

The check hashes the file and compares it with the sha256 pinned in `models.json`; a file that differs is refused, and so is a model whose pin is `null` (none is, today). `OPENHORA_STATE_DIR` moves the state folder (the rule of `providers/messenger/whatsapp.py`).

## Using it

```
python3 providers/transcriber/whispercpp.py transcribe --in recording.mp4 --model small --language pt --out transcript.json
```

`--in` is any audio or video file ffmpeg opens; the container converts it to 16 kHz mono. `--language` is a code (`pt`, `en`) or `auto`. `--out` is written once, mode 0600, through a temporary file and a rename. The verb prints counts (words, segments, duration, wall time), never the text. `--max-seconds` (default 300, at most 3600) is the longest audio accepted: a longer input exits 2 before whisper starts. `--timeout` (default 1800 s) kills the container. `--threads` (default: the CPUs up to 4) also sets the container's CPU limit, and both are lowered to the daemon's CPU count (`docker info --format {{.NCPU}}`, read once per run), because docker refuses a limit above it; `--memory-mb` overrides the model's limit. `reap` removes what a killed run left behind (below).

### Timestamps

`--timestamps` is the way whisper.cpp times a word. The comparison between them is the short-video plan's check C3; the provider takes no side, and the transcript says which one it used (`facts.timestamps`, `facts.flags`). The default stays `word`: the choice is the caller's. The video flow's `media` step passes `dtw` (V3e real check: on one real recording `word` collapsed 7 runs of words to zero length, 68 of 426 words, and shifted sentence openings by up to about 4 s; `dtw` left one zero-length run, a repetition at the end of the audio). Every model of `models.json` has a `dtw_preset`; a model without one is refused (`usage`), never silently timed another way.

| Mode | whisper-cli flags | What a word's times are |
|------|-------------------|-------------------------|
| `word` (default) | `-ojf` | The start of its first token and the end of its last, from whisper's token timestamps. Sentence segments and the gaps between words are kept. |
| `ml1` | `-ojf -ml 1 -sow` | whisper cuts a segment at every word, and a word ends where the next begins: a silence is absorbed by the word before it. Every segment is one word (`facts.segment_unit` is `word`). |
| `dtw` | `-ojf -nfa -dtw <preset>` | The start from dynamic time warping over the attention heads (the model's preset in `models.json`); a word ends where the next in its segment begins. `-nfa` because whisper.cpp switches DTW off while flash attention (on by default) is on. A word with no DTW time fails the run; none is invented. |

Tokens are joined into words by the leading space; punctuation stays with its word; a note such as `[BLANK_AUDIO]`, `[ Silence ]`, `(applause)` or `♪` is not a word (it is counted in `facts.dropped_annotations`, and its segment has `first_word: null`). A word whisper left untimed lies between its neighbours and carries `"estimated": true`.

## Intonation: the `prosody` verb

```
python3 providers/transcriber/whispercpp.py prosody --in recording.mp4 --transcript transcript.json --out prosody.json
```

How each word of a transcript was spoken, measured by code in the same kind of container as `transcribe` (no network, read-only root, no environment, the transcript mounted read-only, `/out` checked by `check_out_folder`). No model of any provider and no whisper model is used; the transcript is the one `transcribe` wrote for the same recording, and the words' `index` ties the two. `--out` is written the way `transcribe` writes its file (once, mode 0600, through a temporary file and a rename). The verb prints counts, never words. The runtime does not call it yet (the media step reads it in a later package).

`prosody.json` (`prosody.schema.json`, closed, `schema_version` 1) is `words` and `facts`. For each word, keyed by `i` (the transcript's index): `pitch` (`rise`, `fall`, `flat`, `none` when the word is unvoiced), `pitch_st` (semitones of the word's median pitch against the speaker's median over the recording; null when `none`), `loud` (`above`, `at`, `below`) and `loud_db` (decibels against the speaker's median word loudness), `rate` (`fast`, `normal`, `slow`), `pause_after_ms` (the gap to the next word's start, 0 for the last) and `emphasis`. No audio sample and no text of a word is in it. `facts` names the image, librosa's version, the sha256 of the thresholds file and the counts.

How it is measured (the code is `_prosody.py`; the arithmetic takes plain lists and is tested without librosa):

| Field | How |
|-------|-----|
| pitch | `librosa.pyin` at 16 kHz, 64 ms frames every 10 ms, 65 to 500 Hz. A word's voiced frames are those whose centre is inside its start and end. `pitch_st` is the median of those against the median of every voiced frame inside any word. `pitch` compares the median of the first third of the word's voiced frames with the median of the last third: a rise or a fall at 1 semitone or more, else `flat`; fewer than 4 voiced frames is `none`. |
| loudness | The mean power of the frames inside the word, in dB full scale, less the median of that over all words. `above` at +3 dB or more, `below` at -3 dB or less. |
| rate | Syllables per second of the word, the syllables counted by code from its text, against the median over the words that last 80 ms or more. `fast` at 1.4 times or more, `slow` at 0.7 times or less. |
| syllables | English (the transcript's language is `en`): groups of vowel letters, less a silent final e and a silent -ed or -es. Any other language, written for Portuguese: a group of vowel letters is one syllable, plus one for each hiatus inside it (two of a, e, o side by side; an accented i or u after a vowel) and one for an unaccented i or u before a, e, o at the end of the word (dia, rua), not after q or g (água); the nasal glides (a, e or o with a tilde before o, e or i) are one. A digit counts one syllable each. A heuristic: it is right for the common words of the tests and wrong for some (the English "being" counts 1, "played" counts 2). |
| pause | From the transcript alone; the provider recomputes it and refuses a file whose rows differ. |
| emphasis | At least two of: `pitch_st` of 2 semitones or more, `loud` is `above`, `rate` is `slow`. |

The thresholds are in `prosody-thresholds.json`, each with its reason (the spec called the file `prosody.json`; the name avoids confusion with the output). They were chosen from the synthetic voice of `tests/prosody_kit.py` and nothing else: no recording of a person was measured in this package.

The provider checks the output before it writes it (`check_prosody`): one row for each word of the transcript in its order, the keys and enums of the schema, `pitch` and `pitch_st` agreeing, the pauses equal to the transcript's, the counts equal to the rows, and the thresholds' sha256 equal to this folder's file.

### What the image holds for it

Python 3.13 (Debian trixie's `python3`, from the snapshot) and 17 wheels, never installed with pip: `wheel-pin.json` names each by name, version, architecture, file, URL, size and sha256 (read from PyPI's JSON API on 2026-12-14), and `_fetch_wheels.py` (a copy of the renderer's with a `top` list per wheel and a `.data` folder that is checked and never written) downloads each from `files.pythonhosted.org` only, compares size and sha256 with the pin and every member with the wheel's own `RECORD`, and unpacks it. The build then compiles the bytecode once (the root is read-only at run time) and runs `_prosody.py --selfcheck`: librosa imports, `pyin` tracks one second of a generated tone, and `feature.rms` gives one finite, positive value for each frame, the two calls made with the values of `prosody-thresholds.json` (fmin, fmax, frame length, hop length) and not with copies of them, or the build stops.

| Wheel | Version | Licence |
|-------|---------|---------|
| librosa | 1.0.1 | ISC |
| numpy, scipy | 2.5.5, 1.18.1 | BSD-3-Clause |
| numba, llvmlite | 0.68.1, 0.50.0 | BSD; BSD-2-Clause with Apache-2.0 and the LLVM exception |
| joblib, pooch, lazy_loader, decorator | 1.5.3, 1.9.0, 0.6, 5.3.2 | BSD-3-Clause; BSD-2-Clause (decorator) |
| msgpack | 1.2.4 | Apache-2.0 |
| soundfile (bundles libsndfile 1.2.2), soxr (bundles libsoxr) | 0.14.0, 1.2.0 | BSD-3-Clause + LGPL-2.1; LGPL-2.1-or-later |
| cffi, pycparser, packaging, platformdirs, typing_extensions | 2.1.1, 3.12, 26.4, 4.15.0, 4.16.0 | MIT-0, BSD-3-Clause, Apache-2.0 OR BSD-2-Clause, MIT, PSF-2.0 |

The base is Debian trixie because librosa 1.0.1 needs Python 3.12 or newer (it uses `type` statements); bookworm's 3.11 cannot run it. Each wheel is the newest release with a CPython 3.13 manylinux wheel (or a pure wheel) for both architectures, except joblib: 1.6.0 needs cloudpickle, which is not an accepted wheel, so 1.5.3 is pinned. scikit-learn, threadpoolctl and audioread are not installed: the import closure of `import librosa`, `pyin` and `feature.rms` does not load them (found by importing in the built image), and the build's self-check would stop if it did. `NOTICE.md` names each LGPL library (libsndfile and its bundled lame and mpg123, libsoxr, and libquadmath inside the scipy x86_64 wheel), its version, its licence and where its source is, and says that they are used unmodified, inside an image built on the person's computer and never published; the image carries it at `/usr/share/doc/openhora/NOTICE.md`.

### Timing and memory

Measured on 2026-12-14 on an Apple Silicon Mac (arm64, Docker with 14 CPUs, the container limited to 2 CPUs), on the Debian trixie image with librosa 1.0.1, with a synthetic voice of 12 words repeated to the length, the transcript to match, with the numba cache the build leaves:

| Audio | Words | Wall time of the container | Peak memory (docker stats, every second) |
|-------|-------|----------------------------|------------------------------------------|
| 60 s | 100 | 3.6 to 4.3 s inside (two runs), 4 to 5 s with the container start | under the sample interval, not caught |
| 300 s | 500 | 8.4 to 11.1 s inside (two runs), 9 to 12 s with the container start | 767 MiB |

About 2.5 s of it is fixed (Python's imports and loading numba's cache) and about 0.03 s for each second of audio. The earlier image (Debian bookworm, Python 3.11, librosa 0.11.0) took 13 s and 40 s for the same inputs; the difference is the library and the interpreter, measured, not explained. The build runs the self-check with `NUMBA_CACHE_DIR=/opt/openhora/numba-cache`, and `prosody.sh` copies that folder into the scratch folder, because the root is read-only at run time; numba compiles pyin's functions at the first call and ignores a cache that does not fit the machine, so a different CPU is slower (about 13 s on the bookworm image), never wrong. The default `--timeout` is 300 s: 27 times the 11 s measured for the longest audio the default `--max-seconds` (300) accepts, for a slower machine, a cold cache or a busy daemon. The default memory is 2048 MiB (2.7 times the 767 MiB measured) or, for a larger `--max-seconds`, 512 MiB + 3 MiB for each second of audio; `--memory-mb` overrides it. A recording of an hour needs `--max-seconds 3600`, about 11 GiB by that rule and, from the same figures, about 2 minutes: raise `--timeout` with it. Timings of other machines are not measured.

### What it does not do well

- pYIN is noisy on a whisper, on a voice under music or noise, on a creaky voice and on two voices at once: the track jumps an octave or loses the voice, and a word's `pitch` is then wrong or `none`. The verb has no way to tell: the voiced frames are pyin's own decision.
- `pitch` is the movement across a word from the medians of its first and last thirds; a word that rises and falls (a stressed vowel) reads `flat` or by the larger half.
- The loudness is the power of the whole word including its unvoiced consonants; a word with a loud fricative reads louder than its vowel is.
- The rate depends on whisper's word times, which are rough at the edges (see the timestamp modes above), and on a syllable count made from the text; a number is counted by its digits.
- `emphasis` is a rule over three measures against the speaker's own median: a speaker who is always loud or always high has no emphasis by it, and a short recording has a thin median.
- Every threshold is an assumption about real speech until a real recording is measured.

## The container

Every limit is in code (`container_argv`) and has a test named after it in `tests/test_whispercpp.py`.

| Limit | How |
|-------|-----|
| No network | `--network none` |
| Nothing writable but one folder | `--read-only`; `/tmp` (64 MiB) and `/scratch` (256 MiB) are memory-backed, `noexec`, gone with the container; one work folder, `<state>/transcriber/work/.transcribe-*` (0700, removed afterwards), is mounted read-write |
| The output is not trusted | after the run the provider refuses a work folder with more than 8 entries, anything that is not a regular file, or more than 80 MiB; each file it reads is opened with `O_NOFOLLOW\|O_NONBLOCK`, checked with `fstat` to be a regular file and read up to a limit, so a link or a FIFO the container left is never followed or waited on (the writable mount cannot be capped while the container runs: see the next row) |
| The disk is checked before the run | before a container starts the provider reads the free space of the disk that holds the work folder and refuses (exit 1, nothing started) when it is under the input's size x 2 plus 256 MiB (`FREE_FACTOR`, `FREE_MARGIN`). The residual risk, stated plainly: `/out` has no size cap **while the container runs**, so a program that writes a lot into it can fill the disk before the post-run size refusal looks. It is bounded by `--timeout` (the container is removed by name when it passes) and by the 80 MiB check and the removal of the work folder afterwards; the free-space check only makes it unlikely to start on a nearly full disk. A disk that fills for another reason during a run is not caught |
| Input and model read-only | `-v <input>:/in/input:ro`, `-v <model>:/models/model.bin:ro`; for `prosody`, `-v <copy of the transcript>:/in/transcript.json:ro` (a copy of the bytes that were checked, in a work folder of its own) and no model |
| The model is the pinned one | its sha256 is computed and compared with `models.json` before any container starts (a model that is a link, missing, unpinned or different is refused) |
| No privileges | `--cap-drop ALL`, `--security-opt no-new-privileges`, a non-root user (`10001`; on Linux, the caller's ids) |
| No environment | no `-e`, no `--env-file`; the docker client itself gets only `PATH`, `HOME`, `DOCKER_*` and a few locale variables |
| A local daemon | `DOCKER_HOST` (or, when it is unset, the current docker context) must be a `unix://` socket, or the provider refuses with exit 3 |
| Safe mount paths | a `:` or a control character in the input, the models folder, the model path or the work folder is refused with exit 2 before docker is called |
| Bounded | `--pids-limit 256`, `--memory` with `--memory-swap` equal, `--cpus`, the audio's length (`--max-seconds`, checked inside by ffprobe and again by ffmpeg's `-t`), and each tool inside by `timeout` a little under `--timeout` (exit 124) |
| Never fetched at run time | `--pull never`; the image is run by the **id** recorded at build time, so an image rebuilt or retagged by hand is refused |
| A timeout kills it | `--timeout`: the docker client is killed first, then the container is removed by name (`docker rm -f`), also when the provider receives SIGTERM or SIGINT |
| Leftovers are found again | every container carries the labels `org.openhora.transcriber=1` and `org.openhora.transcriber.deadline=<epoch>`. A SIGKILL, a crash or a power cut of the provider can leave the container and a `.transcribe-*` work folder (0700); `reap`, and the start of each `transcribe`, remove containers past their deadline and work folders older than the longest timeout (`--check` changes nothing) |
| Nothing of the speech in a log | whisper's stdout goes to `/dev/null`, its logs are off (`-np`), ffmpeg runs at `-loglevel error`, and a failure shows the last 300 characters of stderr |
| The container's stderr is bounded | the provider reads it on a thread and keeps the last 64 KiB; anything over that is read and dropped, so a program that spams stderr can neither grow the provider's memory nor stall on a full pipe. When the stderr went over 64 KiB, or is a traceback (which quotes values and could quote the input's words), a failed run prints a closed code (`stderr-overflow`, `stderr-traceback`) instead of text; an exception the provider did not expect prints `internal-<ExceptionClass>`, never its text or a traceback |
| ffmpeg opens only a file | `-protocol_whitelist file,pipe`, so a playlist inside a video cannot reach another host or file |

What this does not claim: the model hash is compared on the host and the file is then mounted by path, so a process that can rewrite the person's own state folder in between could swap it (that process can already read everything else there; the models folder must be `0700` and this user's, which both `--check --model` and `transcribe` enforce); the image is only as trustworthy as the pinned base image, the Debian snapshot and the whisper.cpp commit, which `Dockerfile` pins and the build checks; and a container shares the host's kernel.

## The CPU floor

`GGML_NATIVE` is off: it makes gcc probe the build machine, which inside a virtual machine can miss a feature the code then needs (the first build failed that way on Apple Silicon, fp16 intrinsics without `+fp16`), and it ties the image to that machine. The `Dockerfile` pins a floor per architecture and picks it with `dpkg --print-architecture`; any other architecture fails the build.

| Architecture | cmake flags | Runs on |
|--------------|-------------|---------|
| arm64 | `-DGGML_CPU_ARM_ARCH=armv8.2-a+dotprod+fp16` (becomes `-march=armv8.2-a+dotprod+fp16`) | Apple M1 and later, Graviton 2 and later, Ampere, Raspberry Pi 5 |
| amd64 | `-DGGML_SSE42=ON -DGGML_AVX=ON -DGGML_AVX2=ON -DGGML_FMA=ON -DGGML_F16C=ON -DGGML_BMI2=ON -DGGML_AVX512=OFF` | Intel Haswell (2013) and later, AMD Zen; the AVX2 / FMA / F16C / BMI2 set of x86-64-v3, no AVX-512 |

Both strings are labels of the image (`org.openhora.whisper-cpp.cpu-flags.arm64` and `.amd64`); `--check` prints the one for the image's architecture, and every transcript's facts carry `cpu_arch` and `cpu_flags`. A CPU below the floor stops with an illegal-instruction error at the first run, not with a wrong answer. A faster floor (AVX-512, `i8mm`) is a change of these two lines and a new definition hash.

## Pinned

- whisper.cpp `v1.9.5`, commit `d1be6fde11ac6e0407606b4e42fe72d34add8037` (the tag points to an annotated tag object, `d2a764c648779feb36d44363f212a29b00aad1af`). The build fails if the tag no longer points to that commit. Read from the GitHub API on 2026-10-13; to move it, change the two `ARG` lines in the `Dockerfile` in both stages.
- Base image `debian@sha256:a29215f6a35e51e22adffa17f89e9d2ef06214e64a2bad10d765c46aea49f11f` (tag `trixie-20261005-slim`, the digest of the multi-architecture index that `docker pull` reported on 2026-12-14, in both stages of the `Dockerfile`; it moved from bookworm on that date, see `docs/decisions/2026-12-14-vq-p8a-prosody.md`; the tag is a comment, the digest is the pin).
- Debian package snapshot `20261006T000000Z` (trixie, trixie-updates and trixie-security were checked to exist on 2026-12-14).
- The Python wheels of the `prosody` verb: `wheel-pin.json` (read from PyPI's JSON API on 2026-12-14), the table above.
- Models: the sha256 and size of `models.json` are the Git LFS object ids the Hugging Face listing gave for revision `5359861c739e955e79d9a303bcbc70fb988958b1` on 2026-10-13; nothing was downloaded to compute them. The `memory_mb` values are estimates, not measurements.

## Not yet measured

The Dockerfile and the container run were written from whisper.cpp's source at the pinned tag and tested against a fake `docker`. The first real build (arm64, Docker 29, gcc 12) failed with `GGML_NATIVE=ON` (fp16 intrinsics without `+fp16` inside the VM), which is why the CPU floors above exist; the build with the floors has not been run when this was written. Still to check on real hardware: that build, the amd64 floor, that a non-root container user can write the bind-mounted work folder on macOS (Docker Desktop), the memory limits (estimates), and the speed of each model on CPU. The live test (`OPENHORA_TRANSCRIBER_LIVE=1`, the `tiny` model) is the quick check.
