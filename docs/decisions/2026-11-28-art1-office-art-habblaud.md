## 2026-11-28: The office's figures are Habblaud's procedural characters, and the office's modules are type-checked through JSDoc (ART1; R23, 10c, AC10)

**Decision.** The maintainer chose the office's art, as the decision `2026-11-28-office1-office-from-parts.md` ("The maintainer is asked again before any art is chosen") required. This entry records the choice; that file is not edited. The relevant issues are R23 (chrissgon/openhora#884) and AC10 (chrissgon/openhora#999); this package closes neither.

**The art: option A, Habblaud's procedural pixel art.** Four options were put to him (2026-11-28, in chat, in Portuguese): A, Habblaud's procedural pixel art; B, Cubicle's procedural art; C, the CC0 Metro City characters with furniture of our own; D, our own art drawn from scratch. He was told what A is: MIT, drawn by code, rich (20 poses, 14 hair styles, a look for each agent), the costliest port (about 300 KB of TypeScript to plain JavaScript, every comment translated), and that Habblaud's AI-generated paintings, posters, logo and illustrations stay out. He chose A.

**The language: JavaScript with JSDoc types, checked by the TypeScript compiler, not TypeScript.** Asked whether the project should move to TypeScript, he was advised against it: the rule of `interface/` is "no build step, no package" (a file there is the file the browser gets), and TypeScript would add a build. He was offered JSDoc types checked by the compiler in CI only (`--checkJs --noEmit`), starting with the office's modules. His answer, quoted: "Sim, com JSDoc" (yes, with JSDoc; verbatim: `Sim, com JSDoc` validate: allow english-only -- the maintainer's verbatim words).

What that means in the repository:

- `scripts/typecheck/tsconfig.json` (outside `interface/`, so there is still no manifest in it) and `scripts/typecheck_interface.py`, which runs the compiler at one exact pinned version (7.0.2, the `latest` of the npm registry on 2026-11-28, published 2026-07-08) through `npx` in a temporary cache. A download is acceptable here because it is a first-party tool at an exact version, run only as a check and never served, bundled or committed. `scripts/tests/test_typecheck_interface.py` runs it; where node, npx or the registry is missing the test is skipped, and the CI runners have node and the network.
- `include` is `interface/js/office/**/*.js` only; later slices widen it. The config sets `strict` and `checkJs: false` on purpose: with `checkJs: true` the compiler also reports every untyped file the office imports (the router, the models), which this slice does not own. Each office file opts in with `// @ts-check`, so exactly the office's files are checked, and a file imported by them keeps being read for its types without being judged.
- No `package.json`, no lock file, no `node_modules`.

**What was ported, from commit `faa1a01` of the Habblaud repository (MIT, copyright 2026 Márcio Junior).**

| Habblaud file | Here | What was kept |
|---|---|---|
| `client/src/art/api.ts` | `interface/js/office/art/api.js` | the tile size, `Dir`, `Pose`, `HeldItem`, `HairStyle`, the look and the frame request as JSDoc typedefs, and the art direction notes, translated |
| `client/src/art/core/color.ts`, `pixbuf.ts`, `sprite.ts` | `art/core/color.js`, `pixbuf.js`, `sprite.js` | the colour utilities and the pixel buffer whole; of `sprite.ts` only the buffer sprite type the characters use |
| `client/src/art/character/render.ts`, `hair.ts` | `art/character/render.js`, `hair.js` | whole: every pose of `POSE_FRAMES`, every hair style; the same pixels for the same request (the right view is the left one flipped, as in the source) |
| `shared/appearance.ts`, `client/src/art/character/appearance.ts` | `art/character/appearance.js` | only the style lists and `appearanceKey` |

Types moved into JSDoc, every comment translated to English, no logic changed. Each file carries the source, the commit and the full licence notice.

**What was left out, and why.**

- The AI-generated files (`client/public/assets/`, `brand/`, `illustrations/`, `og-image.png`, `scripts/assets/`): their licence is unstated, and he excluded them.
- The character editor (`editorOptions`, `editorConflict`, `fitToOptions`, the translations): a look is built by `lookFor(name)` here (our own code and our own palettes, seeded by the name's hash); the person editing a look is a later slice.
- The world code (`server/`, `shared/world/`, the World service, including Habblaud's own seeded look): not part of this office.
- Furniture, floors, walls, screens and icons of the art module: the room is still slice 1's plain room.

**How the figures are wired.** A figure is 24 by 34 art pixels with the anchor at the centre of its feet (the painter's numbers), placed by the anchor at the foot of its tile at the office's integer zoom. The cache is keyed by the look, the pose, the frame and the direction; nothing is mirrored when drawn, because the painter draws the left view and the right one is that view flipped (one source of truth). Each agent's look is built from its name, and the agent's hue stays its accent as the colour of its top. The pose of each agent state is in `interface/README.md` ("The office"): `type` facing up at the seat for a working agent, `raise_hand` at the board for one that waits for the person, `walk` on the way, `stand` for an idle one away from its seat, `sit` for an idle or off one at its seat and `wait` for a queued one. Only `walk`, `type` and `raise_hand` run their frames; under reduced motion every figure holds frame 0. `placeholder.js` is gone.

**Not decided here, carried by later slices.** Furniture, floors, walls and rooms; the look editor (the person choosing an agent's look); the Portuguese words of the office (the dictionary of slice 7); widening the type check beyond the office's modules.
