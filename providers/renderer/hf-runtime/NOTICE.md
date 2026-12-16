# Notice: what the common image fetches for the second page contract

This folder holds pins and small files, not the software the image installs. `Dockerfile` runs `fetch_hf.py` once at build time; the workbench
distributes none of the fetched files, and none of them is in this repository.

| What | Version | Where the build gets it | Licence |
|------|---------|-------------------------|---------|
| GSAP (npm package `gsap`), `dist/gsap.min.js` | 3.14.2 | registry.npmjs.org, pinned by sha512 and sha256 in `npm-pins.json` | GSAP's "Standard 'no charge' license" (https://gsap.com/standard-license), not an open-source licence; accepted by the maintainer on 2026-11-07 for the HyperFrames image and extended to the common image by decision D19 (2026-11-24). Never redistributed in this repository: fetched at build |
| HyperFrames runtime (npm package `hyperframes`), `dist/hyperframe.runtime.iife.js` and `dist/hyperframe.manifest.json` | 0.9.19 | registry.npmjs.org, pinned the same way | Apache License 2.0, "Copyright 2026 HeyGen, Inc." (the one place the vendor's name stays, as in decision 2026-11-07 section 8) |
| The registry repository's `LICENSE` | commit `b4cc674f7f312e77ded32e0b53006cc0bad6723b` | raw-file URL at that commit, pinned by sha256 in `registry.sha256` | Apache License 2.0 |
| The five shims in `shims/` | derived at `b4cc674f` | committed here | Apache License 2.0; derived from `packages/producer/src/services/fileServer.ts` and `generated/hf-early-stub-inline.ts` of the registry repository at that commit; one change: the fps literal of `render_mode.js` (`var __renderFps = 30;`) is the placeholder `__OH_FPS__` |

The vendor files are written to `/opt/renderer/vendor` and the registry files to `/opt/renderer/hf-registry`, mode 0444, and `selfcheck` reads them again.

<!-- admitted: hf:spring-pop -->
## Admitted component `hf:spring-pop`

`registry/components/spring-pop/spring-pop.html` of the registry repository at commit `b4cc674f7f312e77ded32e0b53006cc0bad6723b` (Apache License 2.0, notices in the repository's own LICENSE, which the image carries). Fetched at image build from the raw-file URL at that commit, pinned by sha256 in `registry.sha256`; not committed here. Served with the edits `E1`, `E2:Inter` (the CDN GSAP line becomes the vendored one; a font family name becomes the host's) and no other. Determinism test recorded 2026-11-24: 3 samples, 162 frames, 4 runs.

## Ports adapted from the registry

Six blocks under `providers/renderer/blocks/hf/` are derivative works of components of the HyperFrames registry, rewritten as our own `gsap.html` fragments (the
contract of `_gsap_lint.py`). The ffmpeg engine draws them under the second page contract (`_hf_port.py`). The
registry's repository is licensed under the Apache License, Version 2.0. Its LICENSE file at commit `b4cc674f7f312e77ded32e0b53006cc0bad6723b` (tag v0.9.19), sha256
`4259155fb06f127687ee7b0a8a3682d45132db0f2da26cbc0b7a2d1e796436b8`, is the one the common image fetches (`registry.sha256`, the row `LICENSE`). A byte-identical copy of it is `LICENSE-registry-Apache-2.0.txt` in this folder. It ends with the line
"Copyright 2026 HeyGen, Inc.", the only copyright line the registry's repository carries (spike finding C9). The registry components have no per-file licence header and
that repository has no NOTICE file, so there is no other notice to carry. Each block's own file starts with a comment that names its source component, file, commit,
licence and the changes, and each `block.json` points here in its `notice` field.

| Block | Source component and file at the commit | Source file sha256 | Licence | Copyright line as found | Changes | Our file |
|-------|-----------------------------------------|--------------------|---------|-------------------------|---------|----------|
| `hf:caption-highlight` | `caption-highlight` / `caption-highlight.html` | `769a0c2012088525b75401079bfae45e774fa39decdc37194d7f7e607c5c908e` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | Rewritten as one fragment of our contract; words and times read from the payload; bottom-anchored in the caption band with type sized by arithmetic; theme tokens and the allow-listed fonts; no sample text; monotone word spans with no overlap by openhora, 2026-11-10 | `blocks/hf/caption-highlight/gsap.html` |
| `hf:caption-pill-karaoke` | `caption-pill-karaoke` / `caption-pill-karaoke.html` | `cdbbc72af7fbac440c0bf5750cf9e3d4ded20f26588b00ac79399342ca60b3e3` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | Rewritten as one fragment of our contract; words and times read from the payload; bottom-anchored with the pill sized by arithmetic; colour fade by opacity cross-fade; theme tokens and the allow-listed font; no sample text | `blocks/hf/caption-pill-karaoke/gsap.html` |
| `hf:count-up` | `count-up` / `count-up.html` | `6b34b9873a243fedb060d23f4eb5cef1b61a5b169ec1ae064030b70b48beea66` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | Rewritten as one fragment of our contract; the figure is the written value counted from zero; label and colour parameters; pixel sizes by arithmetic; theme tokens and the allow-listed fonts | `blocks/hf/count-up/gsap.html` |
| `hf:testimonial-card` | `testimonial-card` / `testimonial-card.html` | `7edb7eaa573f8331a3f5c76c689d47989ccccbfb6027b7ac072de22df52f0510` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | Rewritten as one fragment of our contract; sentence, author and colour read from the payload; star rating and handle left out; initials avatar; pixel sizes by arithmetic; theme tokens and the allow-listed fonts | `blocks/hf/testimonial-card/gsap.html` |
| `hf:spring-pop` | `spring-pop` / `spring-pop.html` | `542423b2d98bb48400280b621e7421b16ae026c2abc1ee8f64d5cca18fd8f51d` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | Rewritten as one fragment of our contract; phrase, icon of our closed list and colour read from the payload; pixel sizes by arithmetic; a short fade at the end; theme tokens and the allow-listed font; fit and two-line layout by openhora, 2026-11-10 | `blocks/hf/spring-pop/gsap.html` |
| `hf:lt-mask-reveal` | `lt-mask-reveal` / `lt-mask-reveal.html` | `7f348ec3124e211f7ec8e7241f21220134504ab713143e3f9dc10e016892e2e3` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | Rewritten as one fragment of our contract; name and role line read from the payload; pixel sizes by arithmetic; the role line at half the name's size and never under 36 px; theme tokens and the allow-listed fonts; openhora, 2026-11-27 | `blocks/hf/lt-mask-reveal/gsap.html` |

The source files are not in this repository: the hashes name the files the ports were written from, and a port quotes no sample text of its source. Our own blocks
(`blocks/oh/*`, MIT, the repository's licence) are not derivative and carry no entry here, except the pages listed under "Pages adapted from the registry as `oh:` blocks" below. The licence review of these six entries is the maintainer's (decision
`docs/decisions/2026-11-08-v3b-4-hf-ports.md`); this notice is the text it reviews.

<!-- admitted: hf:text-shimmer -->
## Admitted component `hf:text-shimmer`

`registry/components/text-shimmer/text-shimmer.html` of the registry repository at commit `b4cc674f7f312e77ded32e0b53006cc0bad6723b` (Apache License 2.0, notices in the repository's own LICENSE, which the image carries). Fetched at image build from the raw-file URL at that commit, pinned by sha256 in `registry.sha256`; not committed here. Served with the edits `E1` (the CDN GSAP line becomes the vendored one; a font family name becomes the host's) and no other. Determinism test recorded 2026-11-27: 2 samples, 108 frames, 4 runs.

<!-- admitted: hf:char-slam-explode -->
## Admitted component `hf:char-slam-explode`

`registry/components/char-slam-explode/char-slam-explode.html` of the registry repository at commit `b4cc674f7f312e77ded32e0b53006cc0bad6723b` (Apache License 2.0, notices in the repository's own LICENSE, which the image carries). Fetched at image build from the raw-file URL at that commit, pinned by sha256 in `registry.sha256`; not committed here. Served with the edits `E1` (the CDN GSAP line becomes the vendored one; a font family name becomes the host's) and no other. Determinism test recorded 2026-11-27: 2 samples, 108 frames, 4 runs.

## Pages adapted from the registry as `oh:` blocks (P4c)

Four of our own pages under `providers/renderer/blocks/oh/` take the design of a registry component whole (its look and its motion, the numbers converted to our frame) and draw it
from our clock, as a pure function with no GSAP at run time. They are derivative works of the registry's components (heygen-com/hyperframes at commit `b4cc674f7f312e77ded32e0b53006cc0bad6723b`,
Apache License 2.0; the repository's LICENSE ends "Copyright 2026 HeyGen, Inc.", it carries no NOTICE file and the component files carry no per-file header). The licence text is
`LICENSE-registry-Apache-2.0.txt` in this folder. Each page starts with a comment that names its source component, the commit and the licence. The `license` field of the four `block.json` files
still says `MIT` (the repository's licence for our own part); whether it should also list `Apache-2.0` is the maintainer's licence review.

| Block | Source component and file at the commit | Source file sha256 | Licence | Copyright line as found | Changes | Our file |
|-------|-----------------------------------------|--------------------|---------|-------------------------|---------|----------|
| `oh:focus-card` | `focus-swap` / `focus-swap.html` | `09fe0acc1f5089f44e44c0188487a37c1110ffcae87c24d4c3242cb7abf1f8eb` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | The card's look and the swap's numbers; one card, with our picture, label chip and stamp; drawn from the clock; openhora, 2026-11-28 | `blocks/oh/focus-card/renderat.html` |
| `oh:title-card` (style `calm`) | `titlecard-calm` / `titlecard-calm.html` | `5d6833d8bf512352e67d39a7b1f4133fe1bd84a9d0c76f528c6f40eea9e950ae` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | Kicker and headline read from the `note` and `text` slots; a long phrase shrinks to fit; drawn from the clock; the theme's fonts; openhora, 2026-11-28 | `blocks/oh/title-card/renderat.html` |
| `oh:title-card` (style `slam`) | `headline-slam` / `headline-slam.html` | `b16ac28b01bf7f352d6a3f267838253de85794cd9bedd8065b48d7675e9295cd` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | Headline read from the `text` slot; a measured guard on the width; drawn from the clock; the theme's fonts; openhora, 2026-11-28 | `blocks/oh/title-card/renderat.html` |
| `oh:mark` (marks `strike` and `cross`) | `strikethrough-replace` / `strikethrough-replace.html` | `8ef7447fe6e1f122cec5f601b3388b8cb4c18eb0c7341dd7e5af3dac53e65e10` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | The line and the replacement's rise; the words read from the `text` and `replace` slots; the cross is the same bar on two diagonals; drawn from the clock; openhora, 2026-11-28 | `blocks/oh/mark/renderat.html` |
| `oh:sticker` (glyphs `check` and `cross`) | `success-check` / `success-check.html` | `49f306892b85ecdbe9510593b8dc8d76b2e3c7becfff06726d967407ff01c393` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | Halo, ring, tick and pop as in the source, scaled to our size; the X in red is ours (four arms from the centre); drawn from the clock; openhora, 2026-11-28 | `blocks/oh/sticker/renderat.html` |

The source files are not in this repository: the hashes name the files the pages were written from, and no page quotes a sample text of its source.

## Ported into Python: the looks (VQ-P10a)

`providers/renderer/_lut_grade.py` and the `lut_grades` section of `renderer-presets.json` are derivative works of the registry repository (heygen-com/hyperframes at commit `ca7744fd14c3d2ac246f9ddfa6e3e2c6af0df9ef`,
Apache License 2.0). The repository's LICENSE ends "Copyright 2026 HeyGen, Inc." and is byte for byte `LICENSE-registry-Apache-2.0.txt` in this folder (sha256 `4259155fb06f127687ee7b0a8a3682d45132db0f2da26cbc0b7a2d1e796436b8`,
the same at `b4cc674f` and at `ca7744fd`); there is no NOTICE file at that commit and no per-file header. This port is pinned to `ca7744fd`, while the other ports here are pinned to `b4cc674f`.
`_lut_grade.py` starts with a comment that names its sources, the commit, the licence and the changes.

| What | Source file at the commit | Source file sha256 | Licence | Copyright line as found | Changes | Our file |
|------|---------------------------|--------------------|---------|-------------------------|---------|----------|
| The bake of a look into a cube | `packages/core/src/colorGradingBake.ts` | `55a03b6ec79b11b1882381c432d2e5ed0a5f536d87246d1f23b20f84f95ad0b3` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | Ported to Python; the vignette as a mask PNG multiplied after the cube, on the speaker's shot only; grain left out; ranges refused, not clamped; openhora, 2026-12-14 | `_lut_grade.py` (`primary`, `grade`, `cube_bytes`) |
| The vignette | `packages/core/src/runtime/colorGrading.ts` | `85bf302c4488bdf01900c72d1e1ae2970f05bdecdccdcaabf430ed0687e4c06b` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | As above | `_lut_grade.py` (`mask_rows`, `mask_png`) |
| Eight looks | `packages/core/src/colorGrading.ts` | `a6ded54b59d62c82d9043592b9f3a6de2910008f3dae0301023460126e6ddd58` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | The numbers only, as data | `renderer-presets.json` `lut_grades.looks` (eight looks) |
| Three looks | `registry/components/grade-split-reveal/grade-split-reveal.html` | `e9e5579d199fb18818c179924e5cb9d32aa1c39d6ce247d818c3033a88844e0a` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | The numbers only, as data | `renderer-presets.json` `lut_grades.looks` (three looks) |
| The ranges of a look | `packages/parsers/src/colorGradingContract.ts` | `aa41649a531a257c1f44c3d8c72919998c799b26e747a0f42a77fe6d6b5157df` | Apache-2.0 | Copyright 2026 HeyGen, Inc. | Ranges refused, not clamped | `_edl.check_lut_grade_config` |

The source files are not in this repository: the hashes name the files the port was written from.
