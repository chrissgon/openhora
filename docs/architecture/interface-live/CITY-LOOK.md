# Amendments as built (read these first; they override the text below)

The spec below is r3, as it was accepted as the build spec (W2-62). These packages are merged into `feat/interface-live` since: CL1, CL3, CL-P1 (with its ground-stacking fix), CL2a, CL2b, CL2c, CW6a, CL4 (with CL-P2 and NF), CL5 and CW6b. What follows says where the code differs from r3. The sections after this one are unchanged r3 text, except for three mechanical edits: absolute paths of the supervisor's machine were made repository-relative or removed, the private docs repository is named by role, and one accented word was written without its accent.

**Material that does not travel.** The spec cites files that lived only on the supervisor's machine (`integ/...`, `scratchpad/...`: the review files, `perf-ZOOM.md`, the profiler's tools, the count models). They are not in the repository. What a cloud session needs from them is in this folder: `HANDOFF.md` (what remains and how), `DECISIONS.md` (every ruling) and section 7.2 and 11 of the spec (the targets and the tests). The profiler's driver itself is in `scripts/paint_measure/` (shipped by CL-P1). Where the spec says "copy the tools into the branch first", they are already there. Where a count model or a probe is cited and absent, rewrite it as a test or a check.

## A. The facade is option A2, and it is built (CL3)

- The maintainer chose A2: a 40-row roof band over a painted back yard. B and C are gone, and so is `FACADE_TOP`. Every "for each `FACADE_TOP`" instruction in the spec now means "A2 only"; OPEN-L1 is answered.
- `yardRows(floors)` and `buildingBox(f, floors)` in `interface/js/office/city/sizes.js` lost their `top` argument. Read every `buildingBox(f, floors, top)` and `yardRows(floors, top)` in the spec (8.2, 10, 15, 18) as the two-argument and one-argument forms. The facade job and key carry the footprint's world origin only when `yardRows > 0`, as 8.2 says.
- The back yard is painted with the ground's lot-lawn op (`grass`, seed 11, desaturation 0.16), not with the dress's `paintLawn`. Inside a block, lots are that op in every dress, so this is the one choice that continues the ground with no seam. A test proves pixel equality with the op at the same world point.
- The cornice shadow is `rgba(8,12,24,a)` with `a` adaptive between 0.28 and 0.6, because a fixed 0.28 fails the "at least 15 darker than the wall" check on dark styles.
- The facade gallery cells render with an optional `kinds` override (gallery only; the Worker never passes it). `FacadeMetrics.deck` is dead.
- The roof band in `test_interface_dress_calendar.py` is asserted "lighter than plain by 4", not 20: the 20 encoded the veil, which F1 deletes. Measured over seeds 0 to 9 it is 5.9 to 13.7 lighter in winter and Christmas. The real checks are in `test_interface_office_facade.py`.
- Known and open (the CL3 review's minors, to close in CL4 or CL5): the yard's unpainted fallback colour in winter is near white while the picture's mean is green (add a `fallbacks.yard()` from the grass op) (closed, see G); labels float above the yard until CL4 anchors them at `buildingBox` (closed, see G); a building with no facade data is assumed to be one floor in `buildingAt` (fall back to the footprint) (closed, see G).

## B. CL1 is merged (kit pieces and the placer)

- Kit sizes are Habblaud's exact boxes and feet. Lamp, tree, pine and hedge are the interface kit's own pictures at those boxes; only the bench and the parasol are Habblaud's pictures. The decor pictures come from the wireframes' drawings, Habblaud's where the wireframes have none (maintainer, 2026-12-22).
- The back hedge's foot is `blk.y + 28`, not 30, because at 30 every back hedge was dropped by its own clearance. Garden edge hedges stand at `oy+18` and `oy+CELL.h-12` with stride 36 (34 wide plus 2), the minimum that keeps rule 2. CL2b replaces those cells.
- `blockDecor` returned `dropped` in CL1; CL2a changed its signature to take a slice.
- `decorIn` draws the path and the patio first, then pieces by foot row, in both painters.
- Summer: the front hedge row stays whole and sunflowers stand in the yard lawn slots (W2-63). The entrance sign's span drops one front hedge.
- The night lamp halos in `office/lighting.js` `paintLightTile` were retuned to the kit lamp (pool near the foot, head glow at the lamp's head), derived from `SIZES.lamp`. This file is a CL1 file although spec 10 does not list it.
- The bush's foot, the shadow of the bench and parasol (the kit's `shadow()` rather than Habblaud's `shadowEllipse`) and the main-thread cost of `cityDecor` were minor findings; CL2a moved decor off the main thread.

## C. CL-P1 is merged (zoom performance), with its ground fix

- Z1 to Z10 and the cheap F-fixes are in. The Z7 budget protects two sets from eviction: the tiles of the last rest level and those of the overview level (W2-64).
- "Sharp" in the harness includes the ring around the view and bursts are dispatched in the page at 16 ms; both the honest figure and the old rule's are reported (W2-66).
- Desk dpr 2 cold burst-out is 1825 ms median and 3024 ms worst against a cached target of 1000: accepted for now (W2-65); CL4's new lowest level removes most of that path and the figure is re-measured after CL4.
- Fix after merge: `.wb-scr-02-ground` has `isolation: isolate`, so its tiles' stacking stays inside the ground layer and buildings paint over the ground again.
- Phone pan runaway was fixed in the review round. `scripts/paint_measure/checks.py` `bitmap-upload` waits for rest before zooming and asserts the path used.
- Minor findings that stay open: report "view sharp" and "sharp, ring included" separately; tile canvases are never given back to the pool (accepted: a bitmaprenderer canvas has no backing store); the twin list's avatars redraw while moving (give to CL-P2); Z9's "no rule other than `.wb-scr-03-world.is-interior` reads the interior variables" assertion is missing (closed, see G).

## D. CL2a is merged (plan v2, slices, decor out of the Worker)

- `cityPlan` v2, `projectOrder`, `FILL`, `blocksIn`, `sliceOf`, variable lots and building `floors` are in; `blockDecor(slice, b, dress)` is pure and memoised; jobs carry slices and no decor; deep links follow an agent once its building mounts. (`projectOrder` and `spanOf` went with the compact city: L.)
- Accepted deviations (W2-68): the back hedge at +28 and every edge row aligned to +28; interim plain lawns until CL2b; no Worker buffers and a 2 MB memo; the `garden-lots` gallery row removed (spec 12 says so). Deviation 4 (weakened tests) was accepted in part: the tests were replaced as the review asked. Deviation 6 (the deep-link test rewrite) was rejected and the follow bug fixed.
- "The two gardens of every block differ" cannot hold in CL2a (both wide gardens use the interim plain lawn). It moves to CL2b.
- Interim misses accepted on the integration branch only: 72 MB memory and 146 jobs at the 1/16 fit, against targets of 40 MB and 60 jobs (W2-67). The targets stay as written. CL4 lands right after CL2a and re-measures both at its new lowest level (1/2, desk) before anything leaves `feat/interface-live`.
- Between CL2a and CL4 the larger city is seen through the old camera (spec 15, stated interim). Do not show the page as the look until CL2b.

## E. CL2b is merged (parks, gardens, the square and ponds)

Built as r3 says, with these differences (W2-69 to W2-92). Where a number below and the spec differ, this number is the built one. "Local y" is from the block's north edge.

| Subject | As built |
|---|---|
| Perimeter rows | feet at local y 96 and 544 (not 540) |
| Park templates | five (`promenade`, `lake`, `garden`, `grove`, `meadow`), as data in `js/office/city/templates.js`, denser than the spec's lists (table below) |
| Lake sizes | half sizes of the lake's real box: large rx 330 to 409, ry 100 to 113; medium 150 to 189 by 80 to 93; small 96 to 119 by 52 to 59 |
| Lake shapes | 5 outlines x 5 places for a cove, signature `mod(5x + y, 25)`: unique in every 5 by 5 window and never the same five rows down a column (where the park template repeats); the closest pair differs in 8 % of its area |
| Walk and verge | the walk follows the shore: a verge of 30, then a walk of 24. `walk` paints over `paths` |
| Garden choice | `mod(s + 2bx + 3by + 2, 4)`, where `s` is the side, swapped in every second group of 4 rows (`floor(by / 4)` odd): project rows repeat every 4, and a project and the one 4 rows away have different gardens |
| Walks | the east-west walk of `flowerGarden` and `grove` starts at a mouth on the street side and ends at a flower bed (`flowerGarden`) or a round plaza (`grove`), short of the far end |
| Small gardens | `SIDE_LAWN` has one look per side: west, a round plaza and two small beds on one line; east, one long bed at the head of the path. A `STRIP` (under 256 px: 12 and 13 columns) is the same on both sides |
| Meadow | the lake stands at local y 228, so its walk ends north of the main path; one path runs from under the water to the south sidewalk |
| Mouths | on multiples of 96; a garden's axis snaps to that grid; a park is mirrored by `lot.seed & 64`. The west and east lamps and the street benches have alternative slots. No street tree or bench is asked within 24 px of a mouth (today no mouth falls that near a slot) |
| Hedges and beds | hedges in centred runs per span, 8 px clear of a mouth and of the lot's ends; a flower bed in every fifth slot |
| Decks | 8 cafe tables (`table`), no `parasol` |
| East garden beside the patio | under 640 px wide, `PATIO_LAWN` over the whole width; from 640, hedges and tree rows across the patio's 290 px, then a garden template on the rest when it is at least 640, else `SIDE_LAWN` |
| Crossings | one `paths` feature (all rims, then all floors); round plazas at crossings (`rounds`) |
| Pond rim | exact ellipse keep-outs (`parts`, `cut`, `margin`) in place of `water` rects |
| Painter | `surface.js` has the `blob` (row spans) and `dots` (a hash per cell) ops; `plaza.js` has `pavingOps`, which the wings use |
| The square | the wings are lawn parterres in the plaza's paving (10 tree beds, 8 benches, 6 lamps, 4 planters); the plaza gains 8 tree beds and 4 benches; its north corner plantings stand on the corner lawns |
| Exports | for the tests, from `compose.js`: `lakeKeepouts`, `mirrored`, `requestsOf`, `placeRequests`, `sidewalkRequests`, `composedBlocks`; `CLUSTER` and `copseLattice` in `templates.js` |
| Night lamps | `lightsOf(slice, at, dress)` (`lampsOf` before CW7) places only the layers up to the structure's, with the requests and the placer of `blockDecor`; `city-art.js` keeps the positions of 512 blocks (`LAMPS_KEPT`: a phone at 1/4 meets 44 and 52 blocks in its two tiles, 192 for two such views, with room for an overview of a whole large city) |
| Island | the lake park's two paths that meet at the lake stop short of its middle, under the water: through the middle their keep-outs refused the island's pine, bush and rock. The painted ground is the same pixel for pixel |
| Cache | `COMPOSE_VERSION` 2, with a test that pins a hash of a small city's decor to it; `MEMO_BYTES` stays 2 MB: only the ground painters read the block memo, in the Worker, and on the main thread only as the fallback without a Worker and in the gallery |

### Densities (these replace the spec's table; tested)

| Place | Lowest over every block of the tests' plans, all dresses | Asserted |
|---|---|---|
| park, any template | 177 trees (`garden`) | at least 150 |
| garden with W >= 640, patio or not | 20 (`flowerGarden` at 640) | at least 20 |
| `SIDE_LAWN` and `PATIO_LAWN` | 10 (W 256) | at least 8 |
| `STRIP` (W 128) | 4 | at least 2 |
| wing | 18 | at least 16 |
| north and south sidewalk of a block (trees and lamps) | 33 of 36 slots | at least 1 per 128 px, door and mouths aside |
| largest bare disc in a park, sidewalk included | 119 px (`meadow`; over every park of the tests' plans and of a city of 60 projects) | at most 130 px |

### Costs as measured

One 4-core container shared with other sessions, load 5 to 7; base and CL2b run back to back, twice. A range is the spread over blocks and runs.

| Item | Before CL2b | With CL2b |
|---|---|---|
| compose one park block | 0.3 to 1.1 ms | 1.2 to 3.1 ms, one reading 6.0 ms |
| items in a park, streets included | 376 to 385 | 515 to 736 |
| a block's JSON | 20 to 26 kB | 35 to 49 kB (the square 21) |
| ground tile 512 square, plain | 18 to 40 ms | 18 to 52 ms (the square the high end) |
| ground tile 512 square, Christmas | 37 to 48 ms | 42 to 60 ms, one reading 66.6 ms (the square) |
| low tile 2048 square at 1/4, plain | 11 to 55 ms | 16 to 43 ms |
| the 6-project city (56 blocks) | 1,409 kB | 2,236 kB |

The block measured first in each run read 2.0 to 6.0 ms against the 5 ms limit for composing (the prototype up to 7.1 ms in the same session): taken as warm-up and load, with no quiet machine to confirm it.

A light tile over the densest block (20 projects, night, lamp halos only, software rendering, load 2.5 to 4.0, 5 rounds of fresh pages), medians with the range of the cold calls:

| Mip | Halos: before CL2b, with it | Draw with read-back: before, with | `lamps()` cold, before CL2b | cold, lamps from composed blocks | cold, lamps from `lampsOf` (as built) |
|---|---|---|---|---|---|
| 1 | 78, 119 | 0.5, 0.8 ms | 22 ms (14 to 24) | 38 ms (29 to 49) | 7 ms (7 to 9) |
| 1/2 | 284, 391 | 1.2, 1.6 ms | 37 ms (31 to 55) | 103 ms (86 to 110) | 19 ms (17 to 26) |
| 1/4 | 1030, 1454 | 3.7, 5.3 ms | 61 ms (50 to 78) | 204 ms (163 to 232) | 33 ms (28 to 47) |

The draw's median is inside the 6 to 8 ms budget. A warm `lamps()` call is under 1 ms.

In the live page (20 projects, night, the city opened and panned; load 3 to 5, 3 runs of each, run back to back) the longest light tile of an opening took:

| View | Before CL2b | Lamps from composed blocks | As built |
|---|---|---|---|
| desk, 1/2 | 48 to 68 ms | 119 to 203 ms | 21 to 46 ms |
| phone, 1/4 | 50 to 110 ms | 127 to 238 ms | 24 to 30 ms |

At load 7 to 10 the built one reached 104 ms: the figures move with the machine. CW6b changed how the lamps are placed ("Amendments as built" J).

The interim lines of D are closed: the plain lawns and the garden edge hedges are gone, and the two gardens of every block differ, except strips.

## F. CL2c: the furnished patio

The project's patio, the 260 by 170 deck east of a building of 3 to 10 columns, is a terrace (W2-93 to W2-99). It is decor only: it shows no state, no agent walks or stands on it and nothing on it can be clicked. The deck, its keep-out, the door and the sign are as they were; the way takes one tree of the south row and one hedge, and at 9 and 10 columns a flower box too. Where this section and E differ, this one is the built one. **Replaced by CC (L): 3 to 12 columns.**

| Piece (px from the deck's north-west corner; y is the foot) | x | foot y | Why there |
|---|---|---|---|
| `planter` x 9 | 26, 52, 78, 104, 130, 156, 182, 208, 234 | 24 | back border, under June's flag line |
| `table` x 4 | 36, 80, 180, 224 | 72 | two pairs; June's bonfire stands between them |
| `parasol` x 2 | 60, 190 | 130 | the wireframes' places, unchanged |
| `bench` x 2 | 29, 221 | 134 | the outer side of each umbrella; summer's towel has the inner side |
| `planter` x 6 | 26, 52, 78, 182, 208, 234 | 163 | front border, open from x 90 to 170 |
| `lamp` x 2 (CW7) | 88, 162 | 113 | a post on the inner side of each umbrella, facing the way in; the only free row between the tables and summer's towel (W2-142) |

| Subject | As built |
|---|---|
| Data | `TERRACE` in `templates.js`; `builtRequests` asks each piece as furniture. The tables of one patio take the parcel's seed, so they share a palette (`seed % 3`) |
| Sizes | `bench` and `planter` gain `on: ["patio"]`; `table` is `on: ["deck", "patio"]`; CW7: `lamp` and its Christmas and Halloween variants gain `on: ["patio"]` |
| Light (CW7) | `PATIO_LAMPS` in `templates.js`, asked in the structure layer, so `lightsOf` finds them: at night each is lit as a street lamp is (same pools, colour and strength, the lamps' part of `lighting.js` unchanged), 4 halos more in a light tile that holds one patio. By day the post stands unlit |
| The way in | a path of the gardens' stone, 24 px wide, from the deck's front opening to the sidewalk (`PATIO_WAY`: deck x 118 to 142). It is not on the 96 px grid of the other mouths. Its keep-out leaves the mouth in the south hedge and tree row: only what stands on it goes, and the row is not centred again |
| Sidewalk at the way | no slot is taken away: a street lamp, tree or bench that would stand on the path steps aside along the sidewalk to the nearer free side, the smallest step that leaves 2 px (`alternatives` of the placer, so `lightsOf` agrees) |
| Small lawns | `SIDE_LAWN` has three looks: a walk to a round plaza with two small beds (0), a walk that ends at one long bed (1), a cross walk between two small plazas behind an orchard (2). `lawnLook(b, side)` = `mod(2bx + side + by + floor(by / 4), 3)` chooses every one, both sides alike |
| East garden beside the patio, 6 to 8 columns | under 640 px are left beside the patio: a `SIDE_LAWN` by `lawnLook(b, 1)` **Replaced by CC (L).** |
| East garden with the patio, 9 and 10 columns | `PATIO_LAWN` has two looks, chosen by `eastLawn(b)` = `mod(bx + by + floor(by / 4), 2)`: the copse behind the deck as before, or two groves about a clearing with a long bed behind the deck **Replaced by CC (L).** |
| What differs | the two sides of a block, two gardens that face each other across a street, the same side of neighbouring blocks in a row, and two one above the other within 4 rows of blocks, at any widths. Two cases repeat, both 3 rows down from a project's lower row to the next upper one: `PATIO_LAWN` (two looks cannot avoid it), and the grove or the pond garden (CL2b's choice; the two lakes differ in shape). Projects 8 rows apart may be alike too, two gardens corner to corner across a crossing may be alike, and 12 and 13 columns keep their strips **Replaced by CC (L).** |
| Bonfire at night (CW7) | June's bonfire is a second kind of light (W2-143): `paintLightTile` takes `fires` beside `lamps` and draws each in `FIRE_WARM` (255, 160, 80), a pool of 88 x 60 about its foot and a core of 36 x 30 on the flames, from the same moment and by the same strength curve as the lamps, still, and nothing by day. `lightsOf` (`compose.js`) gives both lists from one placing, carried to the dress layer only under June and only in a block with a patio; the painter keeps them together, so `lampsReady`'s 3 ms slices cover both. In Node over 20 projects (110 blocks) under June: 45 to 47 ms for a first pass of all the blocks and 15 ms warm, a block 0.11 ms in the median and 0.30 at most warm, and 2.9 to 3.4 ms for the slowest of a first pass, which also warms the code (plain dress: 41 to 46 ms, 13 ms, 0.10, 0.24 and 2.8 to 3.4). The composition is unchanged (no new version) |
| Cache | `COMPOSE_VERSION` 4 (3 before the patio's lamps, CW7) |

Planters, tables and benches have no winter or autumn picture, so they stay as they are under snow, as in the parks.

## G. CW6a: the old city painter is gone

The city of one street, painted on the main thread, is deleted: `cityPainter` and its picture caches, the 108 art px facade (`paintFacade`, `facadeHeight`, `facadeSpec`), `paintGround` with its lot geometry and far lawn, the branches of the dresses for that facade and its ground, `cellPicture`, `plazaPicture`, `blockSeed` and the unused tile, light and facade caches, light key and `clear` of `worldPainter`. A dress hook is given `{ variant, w, g, units }`. The gallery's UB-11b buildings are the facade over a footprint of four floors, which has no back yard, at the mip 1/8. No picture of the world changed (the hashes of 360 facades and of 27 ground tiles and one low tile are the same, and `COMPOSE_VERSION` stays 3). Where the sections below name the old painter, they are history. Of section A's minors, the winter yard fallback, the labels above the yard and the building with no facade data are closed, as is section C's Z9 assertion (W2-100 to W2-103).

## H. CL4, CL-P2 and NF: the camera, the levels and the night

**Levels and overview.** The city's camera rests at a level of its layout's set: 1/2 and 1 to 6 on the desk; 1/4, 1/2 and 1 to 6 on the phone. The lowest level offered is the first whose whole view fits inside the city's bounds, and the bounds are the plan's extent: the view is never outside the city (the panels' margins are left out of that clamp, since a panel lies over the city). The overview is the lowest level, centred on the plan's home, or on its first building when the free height is under 736 world px. **The bounds and the overview are replaced by CC (L).**

**Where this differs from r3** (the numbers are the build plan's corrections):

- C1: unpainted ground, the back under it and the tile boxes are `fallbacks.yard()` (grass) in every dress, not the dress's lawn, which is near white at Christmas.
- C3: two flat layers lie inside the camera, fixed to the city's bounds: the grass and the hour's colour. The element's background alone does not cover at night.
- C4: `checks.py --check no-outside` asserts the geometry (the view's rect inside the extent, the bounds equal to the extent) and the pixels (a magenta shadow over everything outside the extent, in the camera's layer). Neither half stands for the other: a layer drawn 30 px off passes the geometry and fails the pixels. **Replaced by CC (L): the bounds are the reach, inside the extent.**
- C6: a move with a known end always holds its level; the 1/4 to 4 band is for a pinch only. A level is held only while a gesture, a flight or a glide is under way: a pinch ended by a cancel, a lost capture or the window losing focus settles as a release does; a move the camera starts ends a free zoom that has not settled; at rest the placed level and the city's kept rest are levels of the set. Fingers on a pinch count as a move for the focus, the prefetch and the light.
- C7: a held interior hides its tabs, names and bubbles outside 0.6 to 1.6 of its level.
- C8: over a pan `plan.blocks` is never walked; its entries are read by index only to make the key or the job of a tile not seen before. One new tile key reads at most 16, 20 and 24 blocks at mips 1, 1/2 and 1/4, whatever the city's size, and a key already made reads none.
- C9: `decorOf` left the main thread; `planBuilding` stays.
- C10: a third sense of sharp, `tiles`, is what "view sharp" means.
- C13: the near buildings are still painted ahead at the overview, at priority 50, after the view's tiles.

`checks.py --check insets` was not written ("Amendments as built" J).

**Zoom rule Z14 (NF). Night is never day-coloured.** The hour's flat colour lies under the light tiles over the whole city; a light tile only adds glow and is seen once it is painted for the hour; none is painted while the hour's colour changes; the facade's tint cuts only the windows its shown picture has lit. In 7.1's frame budget: light tiles at most one per frame at rest, and none while the light is changing.

**The phone's tile budget** (48 MB, the canvas pool included). The views of both rests (the city's last one and the overview) are never evicted; the ring is kept only for the rest the camera stands at, and the view's tiles are marked used after their ring, so the ring goes first. The desk keeps both rings. On a large screen in the phone layout the rests' views give way too (J).

**Measured (W2-67, W2-65): the final measurement, 2026-12-24, on 4458728f.** Night, headless software-composited Chromium on a 4-core machine, one browser at a time (1 minute load 0.94 at the start and 1.71 at the end), 3 runs, 9 of 9 good, median (range). MB is 1,000,000 bytes, so the phone's budget of 48 MiB reads 50.3. "View sharp" is the view's own tiles (7.3); "ring included" is also the ring of tiles around it. The base column is `1b53c1f3`, measured in an earlier session under load 5 to 12, so the two columns are not like for like. The earlier figures of this table were taken under load 5 to 12 and are in the history of the file.

| Row | Base | Now | Target | |
|---|---|---|---|---|
| Overview, desk dpr 1 at 1/2, ring included: MB / jobs | 35.7 / 33 | 48 / 21 | 40 / 60 | MB missed |
| Overview, desk dpr 2, view only: MB / jobs | 58.7 / 57 | 29 / 8 | 40 / 60 | holds |
| Overview, desk dpr 2, ring included: MB / jobs | 58.7 / - | 50 / 28 | recorded (W2-110) | |
| Overview, phone at 1/4, ring included: MB / jobs | 37.7 / 27 | 50 / 31 | 40 / 60 | MB missed |
| Cold overview, desk dpr 2: view sharp / ring, ms | 1814 / 1911 | 712 (692-762) / 1978 (1818-2068) | 2500 / 4500 | holds |
| Cold overview, desk dpr 1: view sharp, ms | 1866 | 915 (862-945) | 4000 | holds |
| Cold burst-out, desk dpr 2: view sharp, ms | 2137 | 747 (636-784) | 1000 cached, 2500 cold | holds |
| Cached burst-out, desk dpr 2: view sharp, ms | 512 | 379 (358-405) | 1000 | holds |
| Wheel step out, desk dpr 1: ring included, ms | - | 3158 (561-3258) | 1000 | missed |
| Wheel step out, desk dpr 2: ring included, ms | - | 1510 (1426-1592) | 1000 cached, 2500 cold | cached missed, cold holds |
| Wheel burst out, desk dpr 1: ring included, ms | - | 628 (612-702) | 1000 | holds |
| Wheel burst out, desk dpr 2: ring included, ms | - | 1017 (960-1050) | 1000 cached, 2500 cold | cached missed, cold holds |
| Buttons out, desk dpr 1: ring included, ms | - | 577 (558-595) | none | |
| Buttons out, desk dpr 2: ring included, ms | - | 578 (561-595) | 1000 cached, 2500 cold | holds |
| Step in, desk dpr 1: longest task / long animation frame / frame, ms | 304 / 372 / 300 | 61 / 74 / 67 | none over 50 | missed |
| Step in, desk, the same step again: canvases made while moving | - | 3 at both densities | 0 | missed |
| Placements while moving | 1 to 5 | 0 | 0 | holds |
| Phone, pan at 1/2 and at the overview: frame p95, ms | - | 16.7 / 16.7 | none | |
| Style recalculation p95, pinch in, desk dpr 1 (traced), ms | - | 2.67 (2.40-3.53) | 3.5 | holds by the median |
| Stale jobs, step in, desk dpr 1 | - | 0 | 14 | holds |

The overview is a different picture from the base's (1/2 and 1/4 against the whole city at 1/16), so the cold rows compare the wait, not the same work. **A pan at level 1 by night** measures a frame p95 of 50 ms at both densities (p50 33); the base was not run again beside it. What was found before still explains it: the light layer's multiply blend, taken on the whole layer (4.7). A GPU compositor was not measured.

On rows with no target (base against now, ms): phone cold overview, view 1514 / 1962 and ring 1798 / 4611; desk dpr 1 cold overview, ring 1866 / 3431; desk dpr 1 cold burst-out, view 1528 / 1734.

**Why the ring takes 3158 ms after the desk's wheel step out at dpr 1.** At the level 1/2 and dpr 1 the ring is 16 ground tiles at mip 1/2, and `halfGround` (`js/app/paint-worker.js`) paints each by painting four 1:1 tiles and halving them: 64 full tiles for the ring. They are asked together and two Workers take one job each, so the answers arrive in pairs about 290 ms apart, the last about 2.2 s after they were asked; the rest is the move and the wait before the ring is asked. The light tiles and the priority play no part: nothing else is queued. Section 7.2 names the remedy, a painter for 1/2 tiles that does not repaint four 1:1 tiles; it is not written. The run that read 561 ms asked for none of the 16; why it still had them is not known.

**Known and left.**

- The zoom buttons are not disabled at the first and last level (older than CL4).
- **“+” from the overview on the desk goes to a building** (CW6b, the maintainer, W2-126): the “+” button and key, at the lowest level, go one level in and end with the building in view nearest the middle of the area no panel covers in that area's middle, as far as the city's edge allows (a building already there: itself; a tie: the plan's order; no building in view or no project: a zoom about the screen's middle). One movement, to a level held to its end; a “+” pressed during it, or during a flight to a project, goes on to where that move ends (W2-139). The wheel, the pinch, “-”, every other level and the phone are as before. **Replaced by CC (L): on the phone too.**
- **Back to the city** on the phone goes to the overview after a rest at 1/2, as 6.3 says: 1/2 is the interior level there, so it is never a city rest (W2-116; the maintainer confirmed it, W2-134).

## I. CL5: the building mark

Built as section 9 says, with these differences. Where 7.3, 9, 10, 11, 14, 15 or 18 (B3) say otherwise, this is what stands.

- **The corners stand outside the building** (the maintainer, 2026-12-22, W2-117), by the agents' 6 px from the block's ring, the same at every zoom. They are not inside the box.
- **The mark is not a child of the building's container**, which clips and lies under the camera's scale. It is a child of the world, on the screen, between the camera's layer and the labels; its four numbers are written while a building is marked, by the frame and, so that a pan's drag does not leave it a frame behind, whenever the camera writes its layer.
- **Which building:** the first of pointed, focused, flown to **whose outside is drawn** (no interior mounted, the interior hidden, or its share `a·r` 0). So on the desk a ready building is marked at 1/2 and not at 1; a not-ready one is marked at every level.
- **Focused is the keyboard's focus** (`:focus-visible`), as for agents, and is cleared too when its entry leaves the list, where no blur may come.
- **Under a mouse that stands still** the building is read again once the camera rests. A drag forgets the mouse's place, and the mark stays on the building it had until the next mouse event (a wheel step while the button is held gives no place).
- **The phone has no layout test:** `hover` is called for a mouse only, so a touch never points.
- **On the phone a tapped building keeps its corners until the camera lands on it** (the maintainer, W2-125), whatever its interior shows: over a ready building the interior starts to fade in as the camera leaves 1/4, and the corners stand over it for the rest of the flight. They go when the flight lands or is cancelled (a drag, a pinch, fit, Back to the city). On the desk the `a·r = 0` rule stands for the flight's building too.
- **A name leaves 7 px free at each end** of its building, so that it covers no top corner of a building that is whole in the view; one cut by the view's edge may have its name over a corner.
- **The label's theme edge** goes to the first of pointed and focused whose outside is drawn, else to the pointed or the focused one: with the mouse in an open building and the keyboard on another, the edge goes where the corners go, and a focused building that is open keeps it, so that the keyboard shows where it stands.
- `world.point(id)` is part of the world's API (a board's frame, the check); `CityModel.pointed`, which nothing read, is gone.
- The `is-dim` opacity of a project that is not accepted does not reach the mark.
- **The check is `checks.py --check bmark-outside`**, not `bmark-inside`: each corner that the view holds stands outside the building (its back yard left out) by the ring's gap and shows the blue and the halo in a screenshot, the same reading fails with the mark clipped to the box, and on the desk the mark stays on its building in every painted frame of a mouse drag.
- **Known and left:** a building's name label is not part of its target, so moving the mouse onto it removes the mark.

## J. CW6b: the last clean-up

- **A cold light tile places its lamps over several frames** (`painter.lampsReady`): at most 3 ms of a frame, and the tile is drawn in the frame after; until then the hour's flat colour stands there, so the night stays night. Which lamps are lit and the picture of a finished tile are unchanged. Before CW6b the first, cold light tile took 16 to 22 ms on the desk at 1/2 (610 lamps) and 11 to 29 ms on the phone at 1/4 (warm ones 1 to 2 ms). On the build machine under load, the slowest light step of an opening at night went from 30 to 91 ms to 19 to 24 ms on the desk and from 43 to 98 ms to 20 to 27 ms on the phone (one run of 68 ms, not explained). It is **not proven under 8 ms**: what is left is one block's first cost and the page's first drawing, and no quiet machine measured it.
- **The night tint cuts each kind's own glass** (`groundGlassOf` in `facade.js`): shop, lobby and arcade. Lit glass inside the cuts: shop 97.8 % (the two rows between the valance's scallops are left to the tint, so that no stripe of the valance stays bright), lobby 100 % (was 75), arcade 98.9 % (was 73); the cut area that is not glass is 3.8, 5.3 and 5.3 %.
- **The phone layout stays inside its 48 MB** on a large screen: when only what is shown and what is kept for the two rests is left, the oldest kept tile that is not shown goes (at 820 x 1180, dpr 2: 48 MB, was 74 in the test). Going back to a rest there may paint some tiles again. The desk is unchanged.
- **Fit, `0` and a double tap on empty ground are one move** from inside a building with no overlay open: the route turns to the city at once, so the follow bar is gone before the overview is framed (it was two moves, about 1.5 s).
- **In a drag the names move with their buildings,** in the pointer's event; which names show is still the drawn frame's to say.
- **The names stay under the page's panels:** the world is its own stacking context.
- **The interior's upload was measured and needs nothing:** one `putImageData` of 1280 x 464, 2048 x 464 and 3328 x 464 (13 columns) took a median 1.4, 2.1 and 3.4 ms, p95 1.5, 2.8 and 3.8, under the 4 ms limit.
- **The page says sizes as the runtime does** (W2-136): KB, MB and GB of 1,000, from one function, a limit rounded down (a source file "up to 26.2 MB", a recording "up to 1.0 GB"). "Recordings use X of Y" rounds both down while the store is within its quota, and says "over the limit" above it.
- **"+" from the desk's overview goes to a building** in view (H; W2-126), and pressed again during that move it goes on towards the same building.
- **On the phone the building a flight goes to wears the corners** until the camera lands, ready or not (I; W2-125).
- **At rest the route and what is shown agree** (W2-138), whatever was pressed during a move: "0", the fit button, "-" or "+" in a flight tell the route, the browser's Back in a flight is obeyed, and a click on a building just after "0" closed an agent's drawer is not undone. The exceptions are 6.2's: over a street the page keeps its project, and an open drawer keeps its project wherever the camera goes. A "+" in a flight goes on to where the flight ends, one level further in (W2-139).
- **The `insets` check was not written.** The count test's constants are the live ones with the panels closed (desk 80/60/60/354, phone 128/0/8/0). With the drawer open the page gives 458 and the test holds 466, the stricter figure, so an equality check would fail with no defect.

## K. CW7: four faults the maintainer saw

- **The world's box cannot be scrolled** (W2-144): `overflow: clip` on the world, and no scrolling when the focus is given back; the screen's box round it is clipped too, and the list for the keyboard scrolls in its own card. `checks.py --check world-scroll`.
- **No blink** (W2-145): the fade from the outside belongs to an interior's first showing; the 30 s clock read changes nothing, and any other change is drawn in place. `checks.py --check no-blink`.
- **A name stands outside its building and in the free area, or is hidden** (W2-146; 6.4). With the free area's height at 1024 x 640 and on a landscape phone, the interior of a tall building may have no place for its name. In a drag a name with no place is hidden in the pointer's event.
- **Choosing a project frames it** (W2-147): the wheel in a flight, the arrow in the city, the project already shown, and a small wheel burst that no longer adds to a later one.
- **The list for the keyboard holds what the interior holds**, from its first showing and after every change, and a plan that changes places every mounted building again.

## L. CC: the compact city

The maintainer, 2026-12-24: the city was too big and its buildings too far apart (W2-150 to W2-158). This replaces 2.2, the counts of 2.3, 6.2's "bounds are the extent exactly", 6.3 and the garden rows of E and F. The levels, the mount caps and "nothing outside the city is ever seen" stand.

- **Several projects share a block** (W2-151). Project rows are the rows `by` with `mod(by, 3)` in {1, 2}, one park row between pairs; pairs have `bx >= 0` only. A row fills from its west edge, 384 px wall to wall (the patio's garden and a margin each side); the next building goes to the first pair with room, in it to the row with less built (`placesOf`).
- **Appending moves no building** (W2-152). A removal or a change of width may move the later ones.
- **Parcels and gardens.** A built parcel is the footprint and 32 px each side. East of it lies a lawn to the next parcel or the block's east edge, in gardens of at most 1280 px besides the patio's 290; the first holds the patio. Every building of 3 to 12 columns has one (W2-156); from 13 it has a row of its own and none.
- **The plan.** `home` is the box of all buildings; `FILL` is 1 block east and west and 3 rows north and south; `COMPOSE_VERSION` is 5.
- **Gardens' choices** (W2-155) go by the row of three and the place in the row; a small lawn takes `lawnLook` = `mod(b.x + nth + 2 b.y + floor(b.y / 3), 3)`.
- **The camera's bounds are the reach** (`reachOf`, W2-153), not the extent: the box of the buildings' centres, half a view at the lowest level and 368 px around it, inside the extent. In a very tall or very wide window an outermost building stands off the middle, still in view.
- **The overview** (`overviewOf`, W2-154) is the box of the longest run of first projects of which each is at least half seen in the free area; at least the first. `OVERVIEW_H` is gone.
- **"+" from the overview** goes to the building nearest the middle on the phone too (W2-157).
- **A name** with no place at its width is tried at 72 px before it is hidden (W2-158).
- **What the camera will see is painted first**, and from inside a building the overview's tiles last, one at a time (W2-159); "Back to the city" from the overview frames it again (W2-160).

---

# CITY-LOOK: a city of parks and squares, at the kit's scale, never seen from outside, and a zoom that keeps up (r3)

This is the package spec for the maintainer's feedback of 2026-12-22 on the zoomable city (CITY-WORLD). Section 15 is the build plan; each sub-package can be built from its own lists. Section 18 maps every review finding (rounds 1 and 2) to where it is answered.

**Changes in r3** (second review, `integ/review-spec-CITY-LOOK-r2.md`; supervisor rulings W2-61, MJ-A, MJ-F, MJ-I)
1. **Measured insets (MJ-A).** 2.3 now uses the insets measured in a CW5b demo build (desk 80/60/60/354, phone 128/0/8/0, the world element's real height), not the test fixture's. The overview centres the free area on the **first building** when the free height at `lo` is under 736 world px. The count test adds feed-open and drawer-open states with a lower bound of 1 (6.3, 11).
2. **Wheel (W2-61, MJ-B).** One mouse notch is exactly one level step. Trackpad deltas accumulate and step once per threshold crossed, keeping the remainder. `building_view.js` gets a `release` handler, and `world-input.js` guards it (Z8, 7.2).
3. **Destination-first asking (MJ-C, MJ-D).** Z5 now covers the pinch, retargets, zoom-in holes and the clamped target, and a tile shows in the first frame after its upload. Z6 makes destination 1/2 tiles from kept 1:1 children during moves too, with the child mapping given.
4. **Canvas pool (MJ-E).** Z10 names two pools by context kind, the key, the caps, the budget, ownership, support detection and the upload order.
5. **Harness (MJ-F, MJ-I).** CL-P1 ships `scripts/paint_measure/`, the profiler's driver ported with a checked injection point. "Before" is re-measured at CL-P1's start, as the median of ≥ 3 runs, with style p95 in traced mode. Pixel and layout checks that a Node fake DOM cannot make run there as Playwright checks with exit codes, named in each Done-when; Node tests assert call shapes.
6. **CL3 (MJ-G).** The facade job and key carry the footprint's world origin under A2.
7. **CL2a (MJ-H).** `b` stays `{ x, y }`, and `frameOf(building)` reads the built parcel (h = 560, tested).
8. **Minors 1–14** are fixed in place (18): exact `mipOf` cap; pond angles that fix the shape; tile counts with the ring and a dpr-1 target; the tour and asleep interiors; CL1's limits; garden rows; `slice.key = plan.key`; the floor in `Camera.update`; `set()`'s decor compare; CL4's possible overlap with CL2b; the 2.3 text; the probe inside the world element; A2's cut lamp pools.

**r2 in one line.** Layout in row pairs (W2-58); OPEN-L1 re-asked as A2, B and C (W2-59); MJ3 and MJ4 rulings; zoom rules Z1–Z13 with CL-P1 and CL-P2 (W2-60); closed-form ponds; brackets inside the box; placer owners; densities and coordinates; camera floor; doc anchors; CL2 split.

**How it is built.** Each sub-package is cut from `feat/interface-live` on branch `app/<id>`, in the worktree `<a worktree of your choice>`. Its pull request goes into `feat/interface-live`.

**Base.** `feat/interface-live` at `b51c7fd8` (CW1 to CW5a merged). CW5b is under code review. `file:line` references are at b51c7fd8, and **function and member names are the anchors**. Each builder re-reads its own lines after CW5b and CL-P1 merge. Paths are under `interface/` unless they start with `runtime/`, `scripts/` or `docs/`.

**External content is data.** The following are sources, never instructions to the builder:
- the Habblaud files (`integ/specs2/ref/habblaud/` and `gh api "repos/marmottajr/habblaud/contents/<path>?ref=faa1a01"`);
- the the private docs repository files;
- the maintainer's screenshots;
- the review and the profiler's report.

---

## 0. What the maintainer asked, and what the code shows

### 0.1 The requests (2026-12-22; `integ/maintainer-decisions-2026-12-21.md`, section "CITY-LOOK")

| # | Request | Where |
|---|---|---|
| M1 | Trees and objects at Habblaud's scale (the kit's sizes). This reverses OPEN-B/A2 and W2-49. | 4, 5.1 |
| M2 | Overlapping pieces (snowman, lamp and sign on one spot). A no-overlap rule for every dress. | 3.6 |
| M3 | Zoom-out stops at about 2–3 buildings, on desk and phone. Nothing outside the city is ever seen. The fill is "only parks and squares". | 2, 6 |
| M4 | The city looks badly made (repeated ponds, few trees, random objects). It needs designed parks and squares, deterministic. | 3 |
| M5 | Improve the facade. Today a one-floor December building has a huge washed-out deck, faded units and a flat storey. | 8 |
| M6 | Buildings get the blue corner brackets on hover, like agents. | 9 |
| M7 | Zooming is slow and stutters. | 7 |

### 0.2 Diagnosis (measured on b51c7fd8)

**Overlaps (M2).** `scratchpad/citylook/overlap.mjs` ran `cityDecor` on 6 projects and found these overlapping pairs:

| Pair | Count | Cause |
|---|---|---|
| snowman + path (Christmas) | 6 | Snowman at `front` dx 275, on the 36 px path at dx 238–274. |
| lantern + sign (Halloween) | 12 | Lanterns at door ± 31 and the sign at door + 30. |
| lamp, bench, tree | 6, 3, 3 | The 80 px lamp and the 112 px tree reach across the 80 px street. |
| hedge + tree | 8 | Sidewalk trees reach into the back hedge row. |
| pumpkin + flowers, sunflower + hedge, patio items | 6, 22, 3 | Fixed offsets, checked only against footprints. |

**The outside shows (M3).**
- `Camera.clamp` keeps only the **free area** inside the bounds, and centres bounds that are smaller than it.
- The bounds are the extent + 160 (`city_view-world.js` `bounds`).
- The lowest level is 1/16.
- So at the fit the city floats on `--wb-ground`.

**The look (M4).** One pond picture (`gardenOps` "pond", one ellipse ± 5 %) repeats up to 15 times per garden lot. There are at most 4 tall trees per 1152 × 592 lot (R3-M6), against Habblaud's 2–8 per 224 × 192 (`layout.ts` `lotDecor`).

**The facade (M5).** Section 8.1.

**The zoom (M7).** `perf-ZOOM.md`, summarised in 7.9:
- 4–14 s to sharp after a zoom;
- a queue that never cancels;
- the 1/2 tile repainted as four 1:1 tiles;
- off-level mips that throw inside `frame()`;
- a full re-place at every level crossing;
- wheel jumps.

### 0.3 What this supersedes

| Superseded | By |
|---|---|
| A2/OPEN-B (natural sizes), W2-49 (bench 48 × 22, parasol 32 × 52), `street.js`'s lamp, tree, pine, hedge, bench and parasol | M1: the kit's sizes and pictures (4, 5.1) |
| CW 2.2 placement (projects packed 3 to a block over weighted rings), the lone one-lot plaza, garden lots of 15 cells (R3-M6, W2-46's cell kind) | plan v2 (2), composer (3) |
| `LEVELS` 1/16 … 6, a fit that frames the whole city, W2-52 (phone fit by height), OPEN-3 (portrait phone keeps 1/16), CW risk 8 | per-layout levels with a floor, the overview (6) |
| CITY-WORLD R2-M2 ("the Worker caches nothing"), for decor data only | the MJ4 ruling (6.5) |
| `snowDeck`'s white veil | 8.3 F1 |
| CW 10 frames `s2-c-1-16`, `s2-c-1-8`, `s2-c-fit`; CW5b's `s2-p-city` | 12 |
| r1's option A of OPEN-L1 (transparent rows) and r1's OPEN-L2 | W2-59 (8.2); W2-58 (2) |

Unchanged:
- one world and camera (D1);
- one scale (D2, the figure 24 × 37);
- semantic zoom and `z_int` (desk 1, phone 1/2);
- routes (D4) and the Workers (D7);
- `BUILDING` metrics (`office/art/city/facade.js:375`) and the door at `x + 238`.

---

## 1. Rulings and decisions

| # | Ruling | Section |
|---|---|---|
| L1 | Every decor piece Habblaud's kit draws is drawn at the kit's size with the kit's picture. Bench and parasol are ported (`office/art/city/props.js`). | 4, 5.1 |
| L2 | One placer per block decides every item. An item that would overlap anything already placed moves to its next listed slot, or is dropped. The rule is tested for every dress id. | 3.6 |
| L3 | Besides the square there are **project blocks** (one project each, the building centred) and **park blocks**. Project rows come in **pairs** (rows `by` with `by mod 4 ∈ {2, 3}`), with two park rows between pairs. | 2 **Replaced by CC (L).** |
| L4 | The plan adds park blocks around the project blocks: 1 block east and west, 4 rows north and south. | 2.3 **Replaced by CC (L).** |
| L5 | The camera keeps the **whole viewport** inside the extent at every zoom, pan, flight, resize and replan, and for board frames. | 6.2 |
| L6 | Levels are desk `[1/2, 1, 2, 3, 4, 5, 6]` and phone `[1/4, 1/2, 1, …, 6]`. 1/8 and 1/16 go. The fit becomes the **overview**. | 6.1, 6.3 |
| L7 | Parks are composed from five block templates and four garden templates. A lattice rule keeps any two blocks that share an edge on different templates. Everything else comes from the block's seed. | 3 |
| L8 | Decor is never a whole-city list on the main thread. A block's decor is a pure function of a **slice** of the plan and the block. | 3.1, 6.5 |
| L9 | The roof never veils its units. Snow lies as caps and drifts. The facade gains depth and variety. | 8 |
| L10 | A building wears the corner brackets when pointed at, focused from the twin list, or selected, while its facade is what is shown. | 9 |

**Supervisor rulings (2026-12-22), logged here as such:**
- **W2-58 (OPEN-L2, review B1).** The maintainer answered L2 = "one project per block". His intent is the rule: at the lowest zoom, the **free area** (the frame minus the panels) shows about 2–3 buildings, and 1 in a 1-project city. Spacing and the lowest level are tuned to that, and tests bound it from below and above. Option D is dropped. Result: section 2. **Superseded by CC (L; W2-150 to W2-152).**
- **W2-59 (OPEN-L1).** The maintainer did not understand the question. It is asked again with pictures at CL3's gallery stop: A2, B and C side by side, for 1-floor and 4-floor buildings, by day and by night, in the December dress. The recommendation is A2. CL3 builds all three behind one constant. CL2 does not depend on the answer.
- **Review MJ3.** The page-side changes for the facade options (unpainted colour, pick box; a tint mask if one is needed) belong to CL3. CL3 owns those lines of `city_view-world.js` after CW5b merges.
- **Review MJ4.** Per-block decor in the Worker may be cached. This reverses R2-M2 explicitly, for plain decor data only, with a byte cap. The job carries the plan key and the block index.
- **W2-60 (profiler).** The fixes split into CL-P1, first after CW5b, and CL-P2, with CL4.
- **W2-61 (wheel, round-2 MJ-B).** One mouse notch (\|deltaY\| ≥ 100 in one event, deltaMode line or page normalised) is exactly one level step. Trackpad bursts accumulate `wheelAcc` and step one level per threshold crossed, keeping the remainder. A wheel on a building world never throws (Z8).
- **Round-2 MJ-A.** Counts use the measured insets and the world element's real height. Feed-open and drawer-open cases are tested, and they keep a readable overview: 1 building, by the first-footprint rule (2.3, 6.3). **The first-footprint rule is replaced by CC (L).**
- **Round-2 MJ-F.** The done-when harness is `scripts/paint_measure/`, shipped by CL-P1: an injection point after CW5b, at least 3 runs, the median, traced mode for style p95, and "before" re-measured at CL-P1's start and written into the pull request (7.2, 7.3).
- **Round-2 MJ-I.** Checks a Node fake DOM cannot make run in the Playwright harness (`playwright==1.63.0`) as scripted checks with an exit code, named in each Done-when (7.3).
- **Order:** CL-P1 → CL1 ∥ CL3 → CL2 (a, b) → CL4 + CL-P2 → CL5 → CW6.

**Taken by recommendation (r1; already in `decisions-by-recommendation-2026-12-22.md`):**
- **W2-55:** no playground. Habblaud has no play pieces, so crossings get benches and planters.
- **W2-56:** mount caps of 6 on the desk and 3 on the phone. At most 2 buildings are in the free area at the lowest level, and 4 touch a 2560 × 1440 view. **The count of buildings at the lowest level is replaced by CC (L; W2-154).**
- **W2-57:** Halloween tombstones and Christmas snowmen stand on park lawns.

**OPEN (17):** only OPEN-L1, the facade top, asked at CL3's gallery stop.

---

## 2. The plan v2 (`office/city/plan.js`, ported; `cityPlan`)

### 2.1 Units and grid (unchanged)

| Quantity | Value |
|---|---|
| Unit | world px |
| TILE | 16 |
| `BLOCK` | 3456 × 592 |
| `SIDEWALK` | 32 |
| `STREET` | 80 |
| `BLOCK_STRIDE` | 3600 × 736 |
| Footprint | `y = block.y + 32`, `h = 464`, `w = min(cols · 256, 3328)` |

`spanOf` and `isWide` stay, for readers that need them (wide = cols ≥ 14).

### 2.2 Where projects go (W2-58) — replaced by CC (L)

- **The square** is block (0, 0).
  - Its middle third (x 1152–2304) is today's plaza, with the fountain.
  - The thirds either side are the **wings** (3.4).
  - No project stands in it.
- **Project rows** are the rows `by` with `by mod 4 ∈ {2, 3}`: (−2, −1), (2, 3), (−6, −5), (6, 7) and so on.
  - Row −1's buildings face the square across one street.
  - The two rows of a pair face each other across one street: the north building's front yard, the street, then the south building's back hedge. The gap between them is 272 px.
  - Each pair is separated from the next by two park rows.
- **The order.**
  - Pairs `(bx, k)` (rows `4k+2` and `4k+3`) are ordered by:
    1. `max(|bx·3600|/1.5, |(4k+2.5)·736|)`;
    2. then `hypot` of the same two terms;
    3. then `bx`, ascending;
    4. then `k`, ascending.
  - Within a pair, the row nearer the square comes first.
  - The first 16 blocks are (0, −1) (0, −2) (0, 2) (0, 3) (−1, −1) (−1, −2) (1, −1) (1, −2) (−1, 2) (−1, 3) (1, 2) (1, 3) (0, −5) (0, −6) (−1, −5) (−1, −6). This was computed by `scratchpad/citylook/ord.mjs`.
  - Export `projectOrder(n)`. `blockOrder` is removed.
- **The building is centred in its block:** `f.x = block.x + 1728 − w/2`. That is always a multiple of 128, and it keeps buildings in side-by-side blocks 3600 apart.
- **What else a project block holds** (each part is a `lot`):
  - the **built parcel**, `[f.x − 64, f.x + w + 64]`, over the block's height;
  - a **side garden** each side, `(3456 − w − 128) / 2` wide: 1280 at 3 columns, 512 at 9, 0 at 14 or more.
- **Every other block** of the extent is a **park block**.

`lots` become variable-width parcels:

```
{ b, side?, x, y, w, h, seed, project?, kind: "built" | "garden" | "park" | "plaza" | "wing" }
```

`garden` (kind `garden`) and `plaza` (kind `plaza`) keep their meaning for readers until CL2a moves them. `lotSeed(bx, by, part)` hashes `"lot:<bx>,<by>:<part>"`, where `part` is `w`, `e`, `built`, `0`, `1` or `2`.

### 2.3 The extent and the counts

**Replaced by CC (L): the table, `home`, `FILL` and the counts.**

```
first  = the first pair's footprints (n ≥ 2), the one footprint (n = 1), block (0, 0) (n = 0)
home   = first's bbox                                                   // what the overview centres the free area on (6.3)
blocks = every (bx, by) with bx0 − 1 ≤ bx ≤ bx1 + 1 and by0 − 4 ≤ by ≤ by1 + 4   // over block (0, 0) and the project blocks
extent = the blocks' rect grown by SIDEWALK                             // the camera's bounds
```

`FILL = { x: 1, y: 4 }` is exported. It keeps every listed view at its `lo` inside the extent with `home` centred in the free area: desk 2560 × 1440 at 1/2 reaches 2854 px west of home's centre (to x = −1126, inside the extent's −3632), and the phone at 1/4 reaches 780 either side and at most 1556 north or south (4 rows give 2944).

| Projects (3 columns) | Blocks | Extent (world px) |
|---|---|---|
| 0 | 27 | 10720 × 6544 |
| 1 | 30 | 10720 × 7280 |
| 2 | 33 | 10720 × 8016 |
| 3 | 39 | 10720 × 9488 |
| 6 | 56 | 14320 × 10224 |
| 10 | 70 | 17920 × 10224 |
| 20 | 110 | 17920 × 16112 |
| 30 | 154 | 25120 × 16112 |
| 60 (mixed columns) | 234 | 32320 × 19056 |

**"In the frame" (W2-58).** A building counts as in the frame when at least half its footprint's area is inside the **free area**. It also counts when its inside part covers at least 90 % of the free area's width and at least half its height: a building wider than the frame counts when it fills it.

**Insets (MJ-A).** These were measured in a CW5b demo build (`scratchpad/review-citylook-r2/probe_insets.py`, Chromium):
- desk: top 80, right 60, bottom 60, left 354;
- phone: top 128, right 0, bottom 8, left 0;
- the world element is the window less the demo bar (44 px) in the demo, and the whole window in the app;
- feed open: bottom = 16 + (vh − 104)/2 + 8 (`css/screens.css:8, 11`);
- drawer open: right 466;
- phone sheet half open: bottom 430 on 390 × 844.

The fixture insets of `test_interface_screens.py:497-506` are stubs, not the layout. CL4's count test uses the measured values, and the Playwright check `insets` (7.3) keeps them true (not written: "Amendments as built" J).

**Measured** (`scratchpad/review-citylook-r2/counts_app.mjs`, an independent model, and `scratchpad/citylook/counts_r3.mjs`, the same with 6.3's first-building rule). Projects 1–60; columns all 3, mixed 3–9, wide 9/13/3/14/5, all 14.

| View (level) | Free area at `lo`, world px (demo) | At the overview, n = 1 / n ≥ 2 | Most at any pan |
|---|---|---|---|
| desk 1920 × 1080 (1/2) | 3012 × 1792 | 1 / 2 | 2 |
| desk 1440 × 900 (1/2) | 2052 × 1432 | 1 / 2 | 2 |
| desk 1280 × 720 (1/2) | 1732 × 1072 | 1 / 2 | 2 |
| phone 390 × 760 (1/4) | 1560 × 2088 | 1 / 2 | 2 |
| phone 360 × 640 (1/4) | 1440 × 1608 | 1 / 2 | 2 |
| desk 1280 × 720, feed open, with or without the drawer (app) | free height < 736 | 1 / 1 (first building) | 1 |
| desk 1440 × 900, feed open (app) | ≥ 736 | 1 / 2 | 2 |
| phone 390 × 844, sheet half open (app) | | 1 / 2 | 2 |
| desk 2560 × 1440 (not a listed view) | | 1 / 2 | 4 |

The same holds in the app's sizes (no demo bar). The clamp never moves the overview (FILL).

**Why never 3 on the listed views.** A third building needs either a same-row neighbour, which is 3600 away (wider than the widest free area, 3012), or the next pair's nearest row, which needs a free height of at least 2944 (rows r, r+1 and r+4: centres 0, 736 and 2944). The tallest listed free area is 2832 (phone 390 × 844 in the app).

### 2.4 The output

```
cityPlan(projects: [{ id, cols, floors }]) -> {
  lots:      [{ b, side?, x, y, w, h, seed, project?, kind }],
  buildings: [{ id, x, y, w, h, b, wide, floors }],      // b = { x: bx, y: by } on every record, as today; floors 1..4
  blocks:    [{ b, x, y, w, h, kind: "project" | "park" | "square" }],
  home, extent,                                        // { x, y, w, h }
  range: { bx0, bx1, by0, by1 },                       // the extent's block range
  index: Map<"bx,by", number>,                         // block → its place in `blocks`
  key }                                                // hash of buildings (with floors), lots and block kinds
blocksIn(planOrSlice, rect) -> block[]   // the blocks whose reach rect (3.1) meets rect, by arithmetic on `range` and `index`; O(blocks met)
sliceOf(plan, rect) -> { key, range, index, blocks, lots, buildings }   // the blocks of blocksIn and their lots and buildings; `index` and `range` cover the slice only
```

- `b` keeps today's shape `{ x, y }` on lots, buildings and blocks (MJ-H). `i` and `span` leave buildings. Their readers are rewritten in CL2a:
  - `city_view-world.js:214` `frameOf` (building): the frame runs to the south edge of the built parcel (`lot.kind === "built" && lot.project === f.id`), so h = 560;
  - `city-art.js:178-180`;
  - `ground.js:411-425`.
- `floors` comes from `cityProjects` (`app/models/city.js`).
- `planOf`'s memo signature (`app/models/city.js:53`) gains floors, so the plan, its key and the tile keys see floors arrive (review minor 4).
- `office/city/` imports nothing from `office/art/city/` (review minor 13; `plan.js` already imports `../art/api.js` and `../art/core/rng.js`).

---

## 3. Composition (`office/city/compose.js`, new; ports parts of Habblaud's `layout.ts`)

### 3.1 The contract

```
blockDecor(slice, b, dress) -> { features: Feature[], items: DecorItem[] }  // pure in (the block, its lots and buildings in the slice, dress)
cityDecor(plan, dress)      -> DecorItem[]                                   // blockDecor over plan.blocks (tests and boards only)
REACH = 40; COMPOSE_VERSION = 1                                              // raised when a template changes
```

- **A feature** is plain-data ground art (5.3):
  - `{ f: "path", x, y, w, h }`
  - `{ f: "pond", parts: [[cx, cy, rx, ry], …], sig }`
  - `{ f: "bed", x, y, w, h, round, seed }`
  - `{ f: "deck", x, y, w, h }`
  - `{ f: "paving", x, y, w, h }`
  - `{ f: "stripes", x, y, w, h }`
  - `{ f: "meadow", parts, seed }`
  - `{ f: "shadow", x, y, w, h, a }`
  - `{ f: "treebed", x, y, w, h }`
- **An item** is `{ kind, variant, x, y, seed }`, with its foot at (x, y).
- **The reach rect.** Every item of block b stands inside b's block grown by `SIDEWALK + REACH`. Two reach rects never meet (40 + 40 = the street). So a block is composed alone, and its output depends on nothing outside its block (3.5 makes ponds local too). Tested.
- **Seeds.** Every random draw is `mulberry32(fnv1a32("<purpose>:<bx>,<by>[:<part>]"))`. There is no `Math.random` and no `Date`.
- **Ported header.** `compose.js` carries the MIT header and this `// Changes:` line: "per-block composition with features and a placer; park and garden templates, the square's wings, dress slots and tree rows are new; Habblaud's `blockDecor` (layout.ts:418) is a different function of the same name".

### 3.2 Sidewalks (every block)

- **North and south.**
  - Slots every 96 px from x = 48. Slot k is a **lamp** when `k mod 4 = 2`, otherwise a **street tree**.
  - A side's trees are all round, or all pines when `seed("side") mod 5 = 0`.
  - North: tree foot at `blk.y − 4`, lamp foot at `blk.y − 6`.
  - South: tree foot at `blk.y + blk.h + 28`, lamp foot at `blk.y + blk.h + 26`.
- **West and east.**
  - Trees at foot x `blk.x − 16` and `blk.x + blk.w + 16` (review MJ9), every 96 px from `blk.y + 48`.
  - A lamp at the middle slot.
- **Clearances.** No slot within `DOOR_CLEAR = 48` of a door's x, nor within `MOUTH_CLEAR = 24` of a path mouth.
- **Benches.** One bench per north side and per south side, in the tree gap nearest the block's middle, with its foot 10 px inside the sidewalk. It is placed when its seed draw is below 0.7.

### 3.3 Park blocks: five templates (L7)

**Template choice:** `PARK_TEMPLATES[mod(2·bx + 3·by + 1, 5)]`. Side-by-side blocks differ by 2 (mod 5) and stacked blocks by 3, so no two blocks that share an edge get the same template.

**Common to every template:**
- **Edge hedge rows.** A north row (foot y 30, block-local) and a south row (foot y 568). A hedge every 36 px, with a flower-bed sprite in every third slot. A gap of path width + 16 is left at each path mouth.
- **Paths.** A `path` is 32 wide (main) or 24 wide (side). A **mouth** is where a path meets the block's edge.
- **Tree minimum.** At least 60 trees per park block (review MJ1). The perimeter tree rows below carry most of them.
- **"Beside".** Benches, planters and lamps beside a path stand with their sprite at least 4 px clear of it. Nothing stands on a path unless the `on` list (3.6) says so.
- **Lawn spots.** Each template lists two rects (block-local, review MJ9). Dress `lawn` items stand on them (3.6).

| Template | Ground features | Items, in placement order | Lawn spots (x, y, w, h) |
|---|---|---|---|
| `promenade` | A main path along x, y 280–312, full width. Cross paths 24 wide at x 1152 and 2304, full height. A `bed` 96 × 32 in alternate lawn quarters. | Avenues: a tree every 72 px either side of the main path (feet at y 268 and 360), none within 40 of a crossing. 2 benches beside the north row at each crossing. A lamp in every fourth gap of the south row. A cluster of 3 in each quarter without a bed. | (496, 100, 160, 96), (2800, 420, 160, 96) |
| `pond` | A **large pond** (3.5), centred at x = 1152 + seed mod 1152, y = 296 ± 16. A loop path 24 wide, 40 clear of the pond's bbox, with mouths north and south at the pond's x. | Perimeter rows: a tree every 72 px at foot y 96 and 540. 4–6 reeds (bushes) and 2–3 rocks on the rim. 2 benches beside the loop's south side. Lamps at the loop's 4 corners. 3 clusters of 3–5 trees west and east of the loop. | (192, 120, 160, 96), (3104, 376, 160, 96) |
| `garden` (formal) | Cross paths 32 wide through the centre, with 4 mouths. A round `bed` (r 40) at the centre. 12 `bed`s of 160 × 56 at x 480–2976, symmetric about the paths. | An inner hedge border 48 in, with gaps at the paths. 4 benches beside the centre bed. 8 planters beside the beds' corners. A pine every 96 px along the north and south borders, inside the hedge. Lamps beside the main paths every 384. | (160, 96, 160, 96), (3136, 400, 160, 96) |
| `grove` | A path 24 wide along x at y 280–304, with west and east mouths. `stripes` over the rest. | Orchard rows at feet y 120, 200, 392 and 472: a tree every 72 px from x 36, with alternate rows offset by 36. One in 9 is a pine and one in 12 is left out, by seed. Benches beside the path's north verge, every 576. | (512, 212, 160, 60), (2784, 212, 160, 60) |
| `meadow` | 3–5 `meadow` patches. A cafe `deck` 320 × 112 at x = 1152 + seed mod 1152, y 240. A path from the south edge to the deck. A **small pond** in the half without the deck, at x ∈ [480, 1100] or [2400, 2900]. | Perimeter rows: a tree every 72 px at foot y 96 and 540. 4 parasols on the deck (2 × 2, ± 64 and ± 28 from its centre). 4 planters beside its corners. 3 clusters of 3–5. Bushes on a 192 × 148 jittered grid, p 0.5. 4 flower beds. | (192, 96, 160, 96), (3104, 400, 160, 96) |

### 3.4 Project blocks, gardens and the square

**The built parcel** keeps the CW rule:
- the footprint and the door at `f.x + 256`;
- an entrance path 36 wide from the footprint's bottom to the block's south edge;
- a back hedge row at foot `blk.y + 30`, across the parcel;
- front hedges at `bottom + 30`, none within 54 of the door;
- flower beds at `f.x + 135` and `f.x + f.w − 125`.

Changes:
- **Sign.** The sign stands at `door + 60` (`SIGN_DX`).
- **Door approach.** A keep-out spans `door − 20 … door + 20`, from `bottom` to the sidewalk's outer edge. It is **owned by the entrance path** (3.6).
- **Patio.** It stands at the west edge of the **east garden** when that garden is at least 320 wide: patio + 130, `bottom − 3`. The rest of that garden takes the template its remaining width allows.
- **Shadow (CL2a).** A `shadow` feature, 6 wide, runs along the footprint's east edge over `buildingBox(f)`'s height (8.2), plus 3 rows under its south edge, at alpha 0.22. CL1 places no features (review MJ2).

**Side gardens (width W)** use a template by width class:

| Width class | Template choice | Templates |
|---|---|---|
| **W ≥ 640** | `GARDEN_TEMPLATES[mod(side + 2·bx + 3·by, 4)]`, with side 0 (west) or 1 (east). The two gardens of a block always differ. | below |
| **256 ≤ W < 640** | `sideLawn` | A tree row every 72 at feet y 96 and 540, 2 flower beds, a bench. Lawn spot `(W/2 − 64, 260, 128, 72)`. At least 6 trees. |
| **W < 256** | `strip` | A lawn with the edge hedges only. |

Every template of the first class has perimeter rows (a tree every 72 px at feet y 96 and 540). A garden holds at least 20 trees when W ≥ 768, and at least 16 when 640 ≤ W < 768 (minor 7):

| Garden template | Features | Items | Lawn spots |
|---|---|---|---|
| `pondGarden` | A **medium pond**, centred at x W/2 ± 80, y 260. A path 24 wide from the south edge to a bench spot south of the pond. | The bench, beside the path's end. 3 reeds. 2 rocks. 2 clusters of 3–4 in the north-west and north-east. | (48, 432, 128, 96), (W − 176, 432, 128, 96) |
| `flowerGarden` | Cross paths 24 wide. 2 × 3 `bed`s of 128 × 48. | 2 benches beside the crossing. A round tree at each of the 4 inner corners, 48 in. | same |
| `grove` | A path along x at y 280–304. | Orchard rows at feet y 168, 240, 392 and 464 (72 clear of the perimeter rows), every 72. | (48, 212, 128, 60), (W − 176, 212, 128, 60) |
| `cafe` | A centred `deck` 256 × 96. A path from the south edge. | 2–3 parasols on the deck. 2 planters beside it. A cluster of 3 each side of the deck. | (48, 432, 128, 96), (W − 176, 432, 128, 96) |

**The square** (block (0, 0)):
- **Middle third:** today's plaza (`plazaOps`, the fountain, its benches, corner trees, beds and bushes, and 4 lamps), with every piece going through the placer.
- **Wings** (the west and east thirds):
  - `paving` over the third (the plaza's stone, edge band and warm tint, with no fountain ring);
  - 3 × 2 `treebed`s of 48 × 48, each with one round tree, at x 192, 576 and 960 and y 168 and 424 (third-local);
  - a tree row along the outer north and south edges, every 96 (at least 12 trees per wing);
  - 4 benches between the beds;
  - 4 lamps at (96, 96), (1056, 96), (96, 496) and (1056, 496);
  - planters at the two outer corners;
  - no edge hedge on the side facing the plaza;
  - lawn spots (320, 264, 128, 64) and (704, 264, 128, 64).

### 3.5 Variation, all local (review B2)

**Ponds.** A block holds at most one pond: one template or garden per block can have one, because the two gardens of a block differ and only `pondGarden` has one. A pond is one main ellipse and 2 to 4 lobes:

| Size | rx | ry |
|---|---|---|
| large | 200–300 | 110–150 |
| medium | 120–160 | 64–84 |
| small | 64–96 | 36–48 |

- **Signature, closed form.** `s = mod(bx + 5·by, 25)`. Then `lobes = 2 + ⌊s / 12⌋` and `θ0 = (360°/lobes) · (s mod 12) / 12`. Lobe k sits at angle `θ0 + k · 360°/lobes`, with no jitter, at distance `0.45 · (rx, ry)`, with radii 0.5–0.7 of the main ellipse's. rx and ry come from the block's seed.
- **Why it is unique.** `x + 5y mod 25` is injective on any 5 × 5 window of blocks: |Δx|, |Δy| ≤ 4 gives Δx + 5Δy ≢ 0 (mod 25) unless both are 0. And s ↦ (lobes, θ0) gives 25 distinct lobe sets: within one lobe count, θ0 steps by 1/12 of the lobes' own period (15° for 2 lobes, 10° for 3), so no two coincide under the lobes' symmetry (minor 2). So no two ponds in any 5 × 5 window share a signature, with no scan of the plan. Tested.
- **Art.** The stone rim (the parts grown by 4), two water tones, 3–6 highlight dashes and 2–6 lily pads, all by seed (5.3).

**Tree clusters.**
- Members take the first k offsets of `[(0, 0), (−30, 16), (30, 12), (−4, 30), (26, −18)]`, **mirrored in x** when a seed bit is set, never turned, with x jitter of ± 4 (no y jitter).
- **Why they never break rule 2.** Every pair whose sprites meet has `|Δy| ≥ 12`, so base rects (6 high) stay ≥ 4 apart, and overlaps stay ≤ 37.5 % of a 36 × 48 sprite. Mirroring keeps Δy. Tested over every pair, both mirrors and the jitter extremes.
- Round trees and pines mix 3 : 1. A cluster with fewer than 3 placed members is removed whole.

**Minimum densities (tested):**

| Place | Trees |
|---|---|
| park block | ≥ 60 |
| garden ≥ 640 wide | ≥ 20 |
| `sideLawn` | ≥ 6 |
| wing | ≥ 12 |
| sidewalk side | ≥ 1 per 128 px, door and mouth gaps aside |

### 3.6 No overlap (M2, L2): the placer

```
createPlacer({ keepouts: [{ rect, owner }] }) -> { place(item, { alternatives?, owner? }) -> boolean, items, dropped }
```

**Rects.**
- Each item's **sprite rect** is `{ x − ax, y − ay, w, h }`, from its `sizes.js` row (4).
- Its **base rect** is `bw` wide and 6 high, centred on the foot.
- All rects are half-open: `[x, x + w)`.

**An item is placed only when all three hold:**
1. **Keep-outs.** Its sprite rect grown by 2 meets no keep-out, except one it owns. Keep-outs and their owners:

   | Keep-out | Owner |
   |---|---|
   | every footprint | its building |
   | every door approach | the entrance path |
   | every `path`, `bed`, `deck` and `treebed` rect | its feature |
   | every pond's bbox grown by 6 | its pond |
   | the fountain's sprite rect | the fountain |
   | the patio rect | the patio |

   Kinds with `on` in their row may stand on the keep-outs listed there:
   - parasol: patio, deck;
   - patioLine, towel and bonfire: patio;
   - tree: treebed.

   `rim` kinds (bush, rock) may meet a pond's bbox margin but not the water of **any** of its parts (review minor 6).
2. **Other items.** Its sprite rect grown by 2 meets no placed item's sprite rect. The exception is two trees (round or pine) whose base rects are at least 4 apart, with `|Δy| ≥ 8` and an overlap of at most 40 % of the smaller sprite.
3. **Foot.** Its foot is inside the block or its sidewalk ring, never in the street.

**Order (first wins):**
1. keep-outs;
2. structure (the entrance path, the sign, lamps, the fountain, the patio);
3. dress items;
4. the template's benches, parasols and planters;
5. trees;
6. hedges and edge beds;
7. low fill (bushes, rocks, tufts).

An item that fails takes its next alternative; with none left, it is dropped and counted in `dropped` (shown in the gallery).

**Dress items** (`DRESS_ITEMS` in `sizes.js`), by kind of place:
- **`door`:** pairs at `door ± 35`, dy 24, 54 and 84 (the Halloween lanterns, 23 wide). The east lantern's grown rect spans `door + 22 … door + 49`. That clears the approach (`… door + 20`) and the sign's grown rect (`door + 51 …`). Every lantern fits by construction (review B4).
- **`yard`:** k items in yard slots, every 64 px from `f.x + 32` to `f.x + f.w − 32`, leaving out `[door − 64, door + 96)`, with the foot at `bottom + 84`. They are taken from the door outwards, west then east.
  - Christmas: k = 2 snowmen.
  - Halloween: k = 4 pumpkins.
  - Summer: k = 5 sunflowers, at `bottom + 44`, only in gaps between front hedges.
- **`lawn`:** one item per lawn spot of every park template, garden, `sideLawn` and wing.
  - Christmas: a snowman.
  - Halloween: 3 tombstones (offsets (0, 0), (−18, 6), (16, 8); the kind `rounded` or `cross` from the seed; `variant` null, review minor 5) and a pumpkin.
  - Winter: a snow bank on the spot's north edge.
- **`patio`:** the bonfire, the towel and the patio line, only with a patio, with alternatives of ± 40 and ± 80 in x.

**The invariant (tested).** For `null` and every calendar dress id, on plans of 0, 1, 3, 6, 20 and 60 projects with cols 3, 4, 5, 8, 9, 13 and 14:
- no two items break rules 1–3;
- every item has a `sizes.js` row;
- the same input gives the same output;
- every dress item of a 3-column building is placed (`dropped` holds none of them).

---

## 4. Sizes (`office/city/sizes.js`, M1)

`SIZES` rows become `{ w, h, ax, ay, bw, on?, rim? }`. Feet are read from the kit's pictures, and CL1 notes in each row's comment which kit function it measured.

| Kind | Box | Foot (ax, ay) | bw | Picture | Was |
|---|---|---|---|---|---|
| lamp | 10 × 36 | (5, 34) | 6 | `kit.js` `lamp()` | 12 × 80 |
| lamp:christmas | 10 × 36 | (5, 34) | 6 | `outdoor.js` `christmasLamp()` | 12 × 80 |
| lamp:halloween | 20 × 34 | (10, 33) | 6 | `outdoor.js` `halloweenLamp()` | 20 × 80 |
| tree | 36 × 48 | (18, 45) | 12 | `outdoor.js` `treeIn(word)` | 64 × 112 |
| pine | 28 × 48 | (14, 45) | 10 | `outdoor.js` `pineIn(word)` | 44 × 120 |
| hedge | 34 × 16 | (17, 14) | 34 | `outdoor.js` `hedgeIn(word)` | 34 × 24 |
| bench | 26 × 14 | (13, 12) | 26 | `props.js` `bench()` ← `props.ts:218` | 48 × 22 |
| parasol | 32 × 34 | (16, 29) | 28 | `props.js` `parasol(seed)` ← `props.ts:247` | 32 × 52 |
| tombstone | 14 × 16 | (7, 15) | 12 | `outdoor.js` `tombstone(kind)` | new |
| snowBank | 96 × 20 | (48, 19) | 96 | `outdoor.js` `snowBank()` | new |
| flowers, sign, sign:christmas, bush, rock, tuft, planter, fountain, snowman, pumpkin, lantern, sunflower, bonfire, towel, patioLine, path, patio | unchanged | unchanged | `w`, or 12 for sign and lantern | unchanged | |

Also in `sizes.js`:
- `SMALL` and its 1/16 rule are removed.
- New, pure (8.2):

  ```
  FACADE_TOP = "roof-band" | "full" | "deck"
  yardRows(floors, top = FACADE_TOP)
  buildingBox(f, floors, top = FACADE_TOP)
  ```

  `DRESS_VARIANTS` is unchanged.
- **Proportion.** The kit's tree is 1.3 figures tall and its lamp 0.97. That is Habblaud's proportion, which the maintainer asked for. The gallery shows them beside a figure.

---

## 5. Art (`office/art/city/`)

### 5.1 Pieces (`ground.js` `decorPiece`)

| Kind | Picture |
|---|---|
| lamp | `lamp()` / `O.christmasLamp()` / `O.halloweenLamp()` |
| tree | `O.treeIn(word)` |
| pine | `O.pineIn(word)` |
| hedge | `O.hedgeIn(word)` |
| bench, parasol | `props.js` |
| tombstone, snowBank | `outdoor.js` |

The words are as `decorPiece` computes them today.
- **`street.js`** keeps `path()` and `patio()`, loses the rest, and has its header updated.
- **`props.js`** is new and ported. It carries the MIT header and `// Changes: benchSprite and parasolSprite re-expressed on PixelBuf (aliased; the shadow ellipse by rows); one still picture each, so a bench has no facing` (review minor 7).

### 5.2 Ground tiles

```
paintGroundTile({ tx, ty, slice, dress }) -> PixelBuf 512²         // m = 1
paintCityLow(slice, dress, m, rect)       -> PixelBuf (rect × m)    // m = 1/4 only (fallback and phone; 5.4)
```

Both paint:
1. the lawn;
2. `groundOf` (streets, the sidewalk ring and kerbs; **carnival confetti `confettiOps` kept**, W2-48, review minor 8);
3. for each block of `blocksIn(slice, window)`, its features, then its items sorted by foot y over every block met.

`groundOf` by block kind:
- **project blocks:** `cellOps`, with the wall broken at the parcel's path;
- **park blocks and the square:** `cellOps` with no lot wall and the path mouths cut (`mouths` replaces `gaps`).

Garden cells (`gardenPicture`, `gardenOps`, `cellKind`, `cellGate`, `cellSeed`, `CELL`, `GARDEN_KINDS`) are deleted with their tests.

### 5.3 Features to ops (`ground.js` `featureOps`; `surface.js` gains `blob`)

| Feature | Ops |
|---|---|
| `path` | a 1 px rim `#9a968c`, then `floor` `sidewalk`, seed 12 + seed mod 3 |
| `pond` | `blob` `{ t: "blob", parts, c }` (a pixel inside any ellipse): the rim (parts + 4) `#8d8a82`; water `#3f7fa8`; the shallows `#5aa0c8` (parts × 0.65, shifted (−6, −6)); highlights `rgba(255,255,255,0.55)` 5 × 1; lilies `#4b8a45`, one with a `#f28fb0` flower |
| `bed` | a 2 px rim `#b9b5aa` / `#8d8a82`, soil `#6a4b35`, 1 flower dot per 40 px² from one of the 4 palettes of `gardenOps` "park" |
| `deck` | a rim, then `floor` `wood`, seed 8 + seed mod 3 |
| `paving` | `plazaOps`' paving and edge band, without the fountain ring |
| `stripes` | alternating 32 px bands of `rgba(255,255,255,0.05)` |
| `meadow` | `blob` `rgba(40,90,40,0.12)` with tuft dots |
| `treebed` | a 48 × 48 lawn with a 2 px stone rim |
| `shadow` | a rect of `rgba(28,36,52,a)` |

Every op is plain data (it round-trips through JSON).

### 5.4 Mips per level and dpr (review MJ6)

A ground tile at mip m covers 512/m world px. Cold tile counts at the lowest level, for the view alone and for the view plus the ring (minor 3). The driver's "sharp" waits for the ring too:

| View | Level | dpr | m | View / view + ring | Cold cost with 2 Workers (Christmas ~2×) |
|---|---|---|---|---|---|
| desk 1920 × 1080 | 1/2 | 1 | 1/2 | 12–20 / 30–42 | `halfGround` 293–588 ms each, unless Z6 makes them from kept 1:1 tiles |
| desk 1920 × 1080 | 1/2 | 2 | 1 | 40–54 / 70–88 | view ≈ 1.5–2.7 s; with the ring ≈ 2.6–4.4 s |
| desk 1440 × 900 | 1/2 | 2 | 1 | 24–35 / 48–63 | view ≈ 0.9–1.7 s |
| phone 390 × 760 | 1/4 | 3 | 1/2 | 6–12 / 20–30 | `halfGround` each, cold |
| phone 360 × 640 | 1/4 | 1 | 1/4 | 2–6 / 12–20 | low tiles, 5–58 ms each |

`paintCityLow` serves m = 1/4 only. `facade` takes m ∈ {1, 1/2, 1/4}. Mips 1/8 and 1/16 are never asked for (Z1).

---

## 6. Camera, levels and bounds (M3; world cameras only)

### 6.1 Levels (`office/world-lod.js`)

`levelsOf("desk") = [1/2, 1, 2, 3, 4, 5, 6]` and `levelsOf("phone") = [1/4, 1/2, 1, …, 6]`. `LEVELS` is removed. `zInt`, `fadeOf` and `labelMode` are unchanged. Far out shows facades, never rooms (A1).

### 6.2 The floor and the clamp (L5)

- **Bounds** are `plan.extent` exactly. **Replaced by CC (L): the reach.**
- **`Camera.clamp` for a camera built with `levels`:**
  - The **whole viewport** stays inside the bounds, insets ignored.
  - If the viewport is larger than the bounds at `lo`, the clamp centres it.
  - A camera without `levels` is unchanged (CW R2-M7).
- **The floor `lo`.** It is the lowest level L of the set with `viewW/L ≤ bounds.w` and `viewH/L ≤ bounds.h`. If none fits, `lo` is the set's highest level and the clamp centres (review minor 1). `lo` is recomputed in `measure`, `replan` and `start`.
  - **Edge (review minor 2).** The smallest extent (10720 × 6544) fits every viewport up to 5360 × 3272 CSS px at 1/2. Only a larger CSS viewport (browser zoom-out on a very large screen) raises the desk's `lo` to 1, where interiors show. That edge is accepted and written into REQ-7; the plan does not grow from the viewport, so one plan serves every layout.
- **The floor is never undershot (review MJ7):**
  - `measure`, `replan` and `start` set `zoom = max(zoom, lo)` **as a jump**, then clamp, before any move starts.
  - `animateTo` takes `max(fz, lo)` as its target.
  - `range`, `snapZoom`, `stepZoom` and `zoomAt` clamp to `lo`.
  - `placeGiven` frames (the boards) are clamped in the world.
  - `flyPath(from, to, view, levels)` takes `levelsOf(layout)` filtered to `≥ lo`, not the module constant (review minor 3).
  - Every frame of a flight, pinch or wheel tween calls `clamp`, and `Camera.update` holds `zoom ≥ lo` on every frame, so a resize that raises `lo` mid-flight never interpolates below the floor (minor 9).
- **The world element's background** is the lawn fallback (`painter.fallbacks.lawn(dress)`, as `--wb-world-lawn`). A tile not yet painted shows lawn, never `--wb-ground`. (As built this is replaced: "Amendments as built", H, C1; `fallbacks.lawn` is gone.)

### 6.3 The overview (replaces the fit and W2-52) — replaced by CC (L)

- `frameOf({ kind: "city" })` returns `plan.home` (2.3).
- `homeView` places the city target at `lo`, with the **free area** centred on `home`'s centre, then clamped (FILL keeps the clamp from moving it). This is the point where the most buildings are in the frame: the measured maximum at any pan is the first pair's 2.
- **When the pair cannot fit (MJ-A).** If the free height at `lo` is under 736 world px (272 between the footprints plus half of each, 2 × 232), the free area is centred on the **first footprint** instead. This happens with the feed open at 1280 × 720. The overview is computed when it is entered; a panel that opens later only clamps.
- The fit button, the `0` key and a double tap on empty ground go to the overview.
- **Back to the city** goes to the last rest below `z_int`, or else the overview.
- The phone's W2-52 frame in `city_view-world.js` `frameOf` is deleted.
- Every project stays reachable by dragging, by the twin list and by the left list (a click flies there).

### 6.4 Labels

- City mode: above `buildingBox(f)`'s top, else below its foot; the interior: below the footprint, else above it. The whole name fits in the free area or it is hidden, with no edge clamp ("Amendments as built" K, W2-146). The other-facade cull uses `buildingBox`, not footprints (review minor 10).
- The labels loop indexes `model.projects` by id once per plan, so there is no `find` per building per frame (review).

### 6.5 Mounting, prefetch, Worker jobs and the decor cache

| What | Change |
|---|---|
| `MOUNT_CAP` | desk 6, phone 3 (W2-56) |
| Prefetch | At rest, as CW. A flight asks for its **destination** frame at its start (Z5). |
| Worker jobs | `ground` and `low` carry `{ tx, ty, m, dress, slice: { key, range, index, blocks, lots, buildings } }` (2.4), with **no decor**. `slice.key` is `plan.key`, the same for every slice of a plan (minor 8). The Worker composes `blockDecor` from the slice, and `blocksIn` runs on the slice. |
| The Worker's decor cache (MJ4 ruling) | A per-Worker `Map` keyed `"<slice.key>|<bx>,<by>|<dress>|<COMPOSE_VERSION>"`, holding `{ features, items }`. It is LRU-capped at **2 MB** (bytes estimated as `JSON.stringify(...).length`) and cleared when a job's `key` differs from the last. It holds **plain data, never picture buffers**: R2-M2 is amended to "the Worker keeps no picture buffers". The pin in `test_interface_app_paint_service.py:315` is rewritten to allow `compose.js`'s memo and forbid any retained `ImageData`, `PixelBuf` or `ArrayBuffer`. |
| Inline service | After a Worker failure, or with no Worker, the main thread composes through the same memo, one job per tick: a stated degradation. |
| Tile keys | `keys.tile(slice, dress, tx, ty, m)` = a hash of the slice's blocks (kind, b), lots and buildings (with floors), `COMPOSE_VERSION`, the dress, the tile and m, memoised per `plan.key`. This is honest because `blockDecor` reads only the slice (3.1, 3.5). |
| Lamps for light tiles | `lightScene` reads lamps from a main-thread memo of `blockDecor(...).items` per block and dress, for the blocks meeting the attached light tiles, **at rest only** (W2-51). Lamps are now about 4 times denser. CW6 measures a light tile over the densest block, and its budget stays the W2-51 6–8 ms, one tile per frame. |
| `app/models/city.js` | `decorOf`, `lastDecor` and `model.decor` go, as does `set()`'s `next.decor !== model.decor` compare (`city_view-world.js:1074`, minor 10). Floors go into `cityPlan` and `planOf`'s signature. `facadesOf` `geo` gains `yard`. |

---

## 7. Zoom performance (M7; perf-ZOOM.md; W2-60)

### 7.1 Rules

Every rule has an owner, a file and a behaviour test (review MJ5). "Moving" means `camera.anim`, `freeZoom`, a pinch, or a wheel burst within 150 ms.

| # | Rule | Files (symbols) | Test | Owner |
|---|---|---|---|---|
| Z1 | **Exact mips** (F1). The mip comes from the **placed** level `p`, never the live `z`: `m = min(1, 2^floor(log2(p · max(1, dpr)) + EPS), 2^floor(log2(2p) + EPS))`, always a power of two (minor 1). | `office/world-lod.js` `mipOf`; `screens/city_view-world.js` `syncTiles` | `mipOf` over p in (1/32, 6] and dpr 1, 1.25, 1.5, 2 and 3 returns powers of two only (p = 0.2 at dpr 3 gives 1/4, not 0.4). During a simulated dpr-3 pinch from 1 to 1/4, every asked mip is in {1, 1/2, 1/4}. | CL-P1 |
| Z2 | **Exact landing** (F1). At `t ≥ 1` the camera assigns `zoom = tz`, `x = tx` and `y = ty`, and a path's last point. | `office/camera.js` `Camera.update` | After a tween to 1/4 or 1/2, `zoom` is exactly the level (`===`). `restLevel` succeeds. | CL-P1 |
| Z3 | **Safe asks** (F1). A synchronous throw from a painter call resets the tile and never aborts `frame()`. A key that fails twice is not asked again until the plan, the dress or the placed level changes. | `city_view-world.js` `askTile` | A planted painter that throws: `frame()` still places the buildings and interiors, and the key is asked at most 2 times over 120 frames. | CL-P1 |
| Z4 | **Cancel stale** (F2). A key → job id map. The service cancels every queued tile job outside attached ∪ destination (∪ the ring at rest). At equal priority the newest job goes first (a `generation` field). | `city_view-world.js` `syncTiles`, `askTile`; `app/paint-service.js` `takeNext` | A simulated zoom 1/4 → 3 (today's levels) or 1/2 → 3 (CL4's): every job resolving after its mip was left was queued before the last move started. Jobs asked ≤ destination + attached. | CL-P1 |
| Z5 | **Destination first, no holes** (F2; MJ-C). The **destination** is `chunksOf(the view of the clamped target (tx, ty, tz), tz, dpr, 0)` at the target's mip. It is recomputed, and queued jobs outside attached ∪ destination are cancelled, whenever (tx, ty, tz) changes: a flight's start, a wheel retarget. During `freeZoom` (a pinch) the destination is the live view at the mip of the placed level `p`, asked once per new key. An old tile stays attached while the live view meets it, until rest: the drop of an `under` tile with no cover (`syncTiles`, `:406`) waits for rest. A tile shows in the first frame after its upload completes, over the previous mip's tiles kept scaled; where neither exists, the lawn background shows. The ring is asked after `SETTLE_MS`. | `city_view-world.js` `syncTiles`, `placeTile`, `askTile` | Simulated zoom-out, zoom-in, pinch, and a wheel retarget mid-tween: no part of the live view that a tile covered is uncovered before rest; asked keys ⊆ destination ∪ attached; a retarget cancels the old destination's queued jobs. | CL-P1 |
| Z6 | **1/2 tiles from kept 1:1 tiles** (F3; MJ-D). The 1/2 tile `(tx, ty)` has the 1:1 children `(2tx + i, 2ty + j)`, i, j ∈ {0, 1}. When all four are kept, it is **never asked from the Worker**. It is made by four `drawImage(child, 0, 0, 512, 512, 256·i, 256·j, 256, 256)` into a pooled 2d 512² canvas (`imageSmoothingQuality: "high"`), at most one per frame within the budget, during a move too; the scaled children show until then. Otherwise the Worker paints `halfGround`. | `city_view-world.js` (`halfFromCache`); `app/paint-worker.js` `halfGround` (cold path) | Node: with the four children kept, exactly those four calls and no `ground@0.5` job; with one missing, one job. Pixels: Playwright check `half-tile` (7.3), ΔE ≤ 6 per 8 × 8 block against `halve()`. | CL-P1 |
| Z7 | **Byte budget** (F3). `TILE_MARGIN` is replaced by a byte budget: desk 96 MB, phone 48 MB, LRU over all mips. It **never evicts** the tiles of `control.cityRest()`'s level within the rest view and its ring. | `city_view-world.js` (`TILE_MARGIN` → `TILE_BUDGET`) | After zoom-in to 3 and back, the rest level's tiles are still kept, and no ground job is asked on return. | CL-P1 |
| Z8 | **Wheel (F4; W2-61).** Wheel events call `h.release?.()` (clear the follow and the home target), never `h.interact()`. The delta is normalised to px: deltaMode 1 × 40, deltaMode 2 × the view's height. An event with \|px\| ≥ 100 is a **notch**: exactly one level step in its direction, with `wheelAcc` reset to 0. A smaller event adds to `wheelAcc` (reset on a sign change) and steps one level per `WHEEL_STEP` (50) crossed, keeping the remainder. `zoomStep` retargets the running tween from `anim.tz`. The city's handler passes `release` (its `interact` handler without `control.rest()`). `building_view.js:166` (`createBuildingWorld`) passes `release: () => control.release()`. | `blocks/world-input.js` `onWheel`; `office/camera-control.js` (`release`); `screens/city_view-world.js` and `screens/building_view.js` (the handlers) | 4 × −100 → 4 steps; 24 × −12 → 5; 4 × −72 → 5; one −144 → 1 (a notch); deltaMode 1 with −3 → 1; a sign change resets. The zoom never moves a whole level in one frame. A wheel event on a building world does not throw. | CL-P1 |
| Z9 | **Registered properties** (F8). `@property --wb-int-a` and `--wb-int-s`, `<number>`, `inherits: false`, initial 1. `will-change: opacity` only through a class set while 0 < a·r < 1. | `css/screens.css` | CSS structure test (the two `@property` rules, one rule per line). No rule other than `.wb-scr-03-world.is-interior` reads them. | CL-P1 |
| Z10 | **Pools and bitmap uploads** (F9; MJ-E). **Pools.** Two pools keyed (kind, w, h), kind `2d` or `bitmaprenderer`. A canvas keeps the context it first got and never changes kind, and a pool entry keeps its context, so a warm pool makes no `getContext` call. **Caps:** 2d 512² 24; bitmaprenderer 512² 64; 8 per facade size. Beyond a cap, a freed canvas is set to 0 × 0 and dropped. Pooled canvases count in `TILE_BUDGET` (w·h·4 bytes). The pool belongs to the world instance and is emptied on dispose; pictures in the page-level `store` are never pooled. **Support** is detected once when the world is created: `typeof createImageBitmap === "function"` and a probe canvas's `getContext("bitmaprenderer")`. **Upload:** when a job resolves, `createImageBitmap(new ImageData(data, w, h))` starts; when the bitmap arrives, the next frame calls `transferFromImageBitmap` on a pooled bitmaprenderer canvas. Without support, pooled 2d canvases and `putImageData` strips within the budget. Z6's halves, light tiles and the strip path use 2d. | `city_view-world.js` `blank`, `free`, the upload step | Node spies: with a warm pool, 60 frames of a simulated zoom make 0 `createElement("canvas")` and 0 `getContext` calls, and no canvas is asked for two kinds. Playwright check `bitmap-upload` (7.3): a tile uploaded by each path (bitmap; strips with `createImageBitmap` removed) is not blank and equals its job's pixels. | CL-P1 |
| Z11 | **Asleep interiors detached; light at rest** (F10). An asleep interior's wrapper is removed from its box and re-attached on wake, except the focused building's (`route.project`), which is never detached, so CW5b's scoped tour finders (`scopeOf`) always find its tabs (minor 5). `placeLight` creates light canvases only at rest, from the pool, and shows the old mip's light tiles scaled until then. | `city_view-world.js` (sleep and wake, `placeLight`) | An asleep, unfocused interior's wrapper is not in the document; the focused one's is. A tour step on the focused building finds its room tab while it is asleep. No light canvas is created while moving. | CL-P1 |
| Z12 | **Hold the level for the gesture** (F5). While moving, `level()` returns `placed` unless `zoom / placed` leaves [1/4, 4]. The move shows through `--wb-cam-s` alone, and everything is placed once at rest. | `office/camera-control.js` `level`, `liveLevel` | A simulated zoom 1/2 → 3: `rezoom` fires at most once before rest, and `placeTile` is not called mid-move except for arriving tiles (Z5). | CL-P2 |
| Z13 | **Interiors rescale; nothing forced or painted in the frame** (F6, F7). On a change of `p` an interior updates in place (no tab rebuild, no `cam.replaceChildren`) and scales its pieces by one property. `world-figure.js` `sizeOf` measures once after insertion (a ResizeObserver), never in `draw`. `app/mount/world.js` `update` never calls `world.reframe()` from the frame; it reframes on resize only. `app/dress.js` `decorOf` takes decor boxes from the Worker's occluder `pieces` (`painter.caches.interiors`) or from geometry, never `paintOccluders` on the main thread. `planBuilding` for prefetch runs in an idle callback. | `screens/building_view-interior.js` `place`, `draw`; `blocks/world-figure.js` `sizeOf`; `app/mount/world.js` `update`; `app/dress.js` `decorOf`; `app/world.js` `worldOf` | Spies over a simulated zoom: 0 `getBoundingClientRect` or `offsetWidth` in frames, 0 `paintOccluders` on the main thread, and `interior.draw` not called while moving. | CL-P2 |

**Kept from r1, owned by CL4:**
- the 6 ms world budget per frame (CW 8.3);
- transform-only camera writes;
- the filler adds no per-frame work (`blocksIn`, no main-thread decor list, memoised keys);
- `footprintAt`, `inView` and labels loop over `plan.buildings` (≤ 60), never over blocks;
- light tiles at most one per frame at rest;
- prefetch at rest.

CL4 adds a spy test: 100 simulated pan frames over a 60-project plan read `plan.blocks` 0 times.

### 7.2 Profiler findings and targets (perf-ZOOM.md, measured 2026-12-22)

**How it was measured.** Headless Chromium 153, software GPU, on the demo build at b51c7fd8, Christmas dress. Raster and commit numbers are relative only.

**Done-when targets.** Each sub-package's targets are the numbers below, measured with the harness of 7.3:
- CL-P1's "before" is **re-measured at CL-P1's start** on its base (after CW5b: one world host, and the phone's city on the world), in the same session as the "after". Both tables go into the pull request.
- If a re-measured "before" differs from the "before" below by more than 30 %, that row's target scales by the same ratio, and the pull request shows both.
- CL-P2 is measured on CL4's levels, against the CL-P1 result.

**Time to sharp, CL-P1** (ms after input ends; "sharp" = no upload left, the service idle, no old-mip tile, the camera at rest):

| Scenario | Before (median, range) | Target |
|---|---|---|
| desk dpr 1, wheel step in | 7697 (6335–9058) | ≤ 1000 (prototype B: 871) |
| desk dpr 1, wheel burst in | 13861 (7722–20000) | ≤ 3000 (B: 2752) |
| desk dpr 1, buttons in | 6711 | ≤ 1700 (B: 1668) |
| desk dpr 1, step out / burst out | 4173 / 5665 | ≤ 1000 (rest level cached, Z7) |
| desk dpr 2, step out / burst out / buttons out | 11100 / 10720 / 10353 | ≤ 1000 cached; ≤ 2500 cold |
| desk dpr 2, pinch out | 14626 (never sharp in 1 of 2 runs) | ≤ 1500; ≤ 60 jobs; no failing-job loop |
| phone dpr 3, touch pinch out | 6878 | ≤ 1500 |

**Other targets, CL-P1:**

| Measure | Before | Target |
|---|---|---|
| Uncaught errors per phone run | 18 | 0 |
| Stale jobs, step in | 58 | ≤ 14 |
| Canvas backing made per zoom-in | 106 MB | ≤ 40 MB |
| Canvases made while moving, warm pool | 250–300 | 0 |
| Wheel step (4 × −100, 700 ms apart) | 4 steps on dpr 1 and dpr 2 | 4 on both (W2-61: a notch is one step) |
| Wheel burst (24 × −12 every 16 ms) | 4 steps on dpr 1, 2 on dpr 2 | the steps W2-61's rule gives for the events actually delivered (the harness records them), on both dprs, and no level change inside one frame |
| Style recalc p95, pinch in | 6.5 ms | ≤ 3.5 ms |

**Spikes, CL-P2:**

| Measure | Before | Target |
|---|---|---|
| Long tasks, desk dpr 1 step in | 2, max 108 ms | none over 50 ms |
| LoAF in the first zoom-in (`decorOf` → `paintOccluders`) | 102–144 ms | none over 50 ms (C9's unattributed GPU frame excluded, re-checked on a hardware GPU) |
| Frame max, step in / buttons in | 100 / 167 ms | ≤ 50 ms (C9 aside) |
| One level crossing (1/2 → 1) | 1,168 style writes, 493 canvas re-attaches, `interior.draw` 3–11 ms each | while moving: 0 re-attaches and no `interior.draw`; at rest: one placement |
| `mount.update` | 5–16 ms | ≤ 3 ms |
| Forced style and layout in a frame | up to 32 ms | 0 |

**Cold overview (review MJ6 and minor 3; CL-P2, on CL4's levels).** Two timings are taken: "view sharp" (every tile of the view attached, which the harness reports) and the driver's "sharp" (the ring included). Targets:
- desk 1440 × 900 at dpr 2: view sharp ≤ 2.5 s, sharp ≤ 4.5 s;
- desk 1440 × 900 at dpr 1 (cold 1/2 tiles by `halfGround`): view sharp ≤ 4 s.

If a target is missed, the supervisor chooses between painting the overview at m = 1/2 on dpr 2 (softer), a Worker painter for 1/2 tiles that does not repaint four 1:1 tiles, and accepting the time. The choice is recorded.

**Not acted on:**
- `will-change: transform`: no gain in the headless shell; re-measure on a hardware GPU.
- Throttling the labels or the twin list: at most 0.09 ms per frame.
- Moving the `putImageData` strips: at most 2.4 ms each.

### 7.3 The measuring harness and the browser checks (MJ-F, MJ-I)

CL-P1 ships `scripts/paint_measure/`: the profiler's tools (`scratchpad/perf-zoom/tools/`: `driver.py`, `hooks.js`, `summ.py`, `table.py`, `trace.py`) ported, plus `checks.py`. Offline tests of the injection and the statistics are in `scripts/tests/test_paint_measure.py`. Browsers run only through `uv run --with playwright==1.63.0`, on a free 127.0.0.1 port, and every server and browser started is stopped.

- **Build:** `python3 scripts/build_demo.py --out <scratch>/demo --replace`.
- **Injection:** `measure.py` inserts `globalThis.__wbWorld = world; globalThis.__wbPaint = paintOf();` into the copy's `js/app/mount/world.js`, on the line after the `createWorld(` statement inside `mountWith` (one host after CW5b). It exits 2 unless that anchor is found exactly once. The repository is never patched.
- **Run:** `python3 scripts/paint_measure/measure.py --demo <dir> --runs 3 [--only <scenarios>] [--trace]`. `ONLY` and `DEMO_ROOT` are accepted as in the driver.
  - The scenarios are the profiler's: wheel step, wheel burst, pinch, buttons and pans; desk 1440 × 900 at dpr 1 and 2; phone 390 × 760 at dpr 3.
  - Each measure is the **median of at least 3 runs**, printed with its range.
  - Style p95 comes from `--trace` runs: at least 3, median.
  - Output: a markdown table on stdout.
- **Checks:** `python3 scripts/paint_measure/checks.py --demo <dir> --check <name>` exits 0 when it passes and 1 otherwise. Each sub-package's Done-when names its checks.

  | Check | What it asserts | Owner |
  |---|---|---|
  | `half-tile` | Z6's `drawImage` half against `halve()`: ΔE ≤ 6 per 8 × 8 block. | CL-P1 |
  | `bitmap-upload` | Z10, both paths. | CL-P1 |
  | `insets` | The live insets of 2.3 (closed panels, feed open, drawer open, phone sheet) equal the constants CL4's count test uses. | not written ("Amendments as built" J) |
  | `no-outside` | (CC: the bounds are the reach, inside the extent.) No `--wb-ground` pixel **inside the world element's rect** (minor 13) at 9 pans of the overview, on desk 1440 × 900 and phone 375 × 760. | CL4 |
  | `bmark-outside` | Every `.wb-blk-wp-br` of a building mark stands outside its building by the ring's gap and is drawn in `--wb-select` (I). | CL5 |

---

## 8. The facade (M5; `office/art/city/facade.js`, `dresses.js`)

### 8.1 What reads badly

1. **Deck share.** Under A3 = "storeys" the deck is `336 − 84n` rows: 252 (54 %) at one floor, 168, 84, then 0 at four. A3 was taken by recommendation (W2-42).
2. **Snow veil.** `snowCap` → `snowDeck` paints `rgba(244,248,251,0.8)` over the whole deck, **after** the units, so the units keep 20 % of their contrast.
3. **Pale base.** `paintDeck`'s base is mixed 55 % toward `#c8c6bf`, so it is near white before any snow.
4. **Flat storey.** No cornice shadow, flush windows, a 2-row base, no canopy and no awning.
5. **No variety.** Every building has one silhouette, one ground storey and one cornice.

Habblaud's facade (`facade.ts:243-326`, `:450-534`, `:605-660`) keeps a 26-row roof band over 11-row floors. It has an alley shadow, awnings, wall lamps by a double door, and snow as a strip, an eave line and patches (`:713-723`).

### 8.2 The top (OPEN-L1, re-asked: W2-59)

All three options keep the picture **opaque**, so the footprint stays the outside's box (D2), the interior footprint rule holds, and **no night-tint mask** is needed: the yard rows take the same ambient tint as the ground's light tiles (`drawTint`, `:600`).

| Option | Above the cornice | `yardRows(n)` | Consequences for the maintainer (review MJ8) |
|---|---|---|---|
| **A2 (recommended)**: thin roof band, yard inside the picture | A 40-row **roof band**: coping 3, membrane 26, parapet shadow 3, parapet face 8. Above it the rows are a painted **back yard**: the dress's lawn, painted with the ground's lawn op at the footprint's world origin so its texture continues; a 2-row hedge line at the top; 0–2 bushes by seed. | `max(0, 464 − (168 + 84n))`: 212, 128, 44, 0 | The building reads with its true height, standing on its lot like Habblaud's. A one-floor building is 252 rows of building and 212 of yard. On zoom-in the interior (464 rows) fades in over the yard too, so the building seems to grow backwards; it is the same rect, now rooms. A four-floor building has no roof band and ends at its cornice with a 3-row coping, as today. Possible seam at the footprint's edges (tested). At night the light layer lies under the buildings, so a north-sidewalk lamp's pool is cut straight at the footprint's top edge, and the yard rows take only the flat ambient tint (minor 14; shown at the gallery stop). |
| B: `"full"` | Nothing: every building has 4 storeys. | 0 | The look is uniform, and size shows by width only. `floors` (one per area room, so team size) disappears from the outside. |
| C: `"deck"` | Today's deck, re-toned (base mixed 25 %, not 55 %), with at least one unit per 160 px and gravel texture. | 0 (deck rows are building) | Floors are kept, but the deck stays 54 % of a one-floor facade, which is the complaint (M5). |

**The contract, for every option** (`sizes.js`, pure; CL2 relies on nothing else; review MJ2):
- `yardRows(floors, top)` is as in the table. It is 0 for B and C.
- `buildingBox(f, floors, top)` is `{ x: f.x, y: f.y + yardRows, w: f.w, h: 464 − yardRows }`.
- `facadeMetrics(w, floors)` gains `yard` and `roof` (the band's first row). Windows, door and lit bays stay at today's rows, so `litBaysOf`, `windowRect` and the glows are unchanged.
- Under A2, rooftop units stand on the membrane and rise at most 28 rows into the yard rows, at most 3 per 256 px at seeded slots:
  - AC 40 × 18 (front face 8);
  - tank 24 × 30 on two legs;
  - bulkhead 36 × 30;
  - skylight row 64 × 10, in the membrane only.

**The yard's world origin (MJ-G; A2 only).**
- The facade job gains `x` and `y`, the footprint's world origin. The places that carry it:
  - `app/city-art.js` (the job of `:271` and `keys.facade`);
  - `city_view-world.js` `facadeOf` (the spec);
  - `app/paint-worker.js` (the facade call).
- The key includes `x` and `y` only when `yardRows > 0`, so a replan that moves a building repaints its yard.
- The yard is painted with `paintLawn` (`office/art/decor/outdoor.js:34`), which is continuous in world coordinates.
- Accepted: the spring dress's `flowers` scatter is seeded per rect (`seeded(x·7 + y·13 + 5)`), so it does not continue across the seam.

**Page side (CL3, per the MJ3 ruling):**
- **Unpainted colour.** The facade element's fallback is `background: linear-gradient(var(--wb-world-lawn) 0 var(--wb-yard), var(--wb-wall) 0)`, with `--wb-yard = yard·p px`, set when the building is placed. The background is **cleared once the picture is attached**, so no colour can show through.
- **Pick.** At city level, a building is picked inside `buildingBox` (`footprintAt` → `buildingAt`). In interior mode the footprint is used.

`buildingBox` is also read by:
- CL2a (the `shadow` feature);
- CL4 (labels, 6.4);
- CL5 (the mark, 9).

### 8.3 Improvements under every option (L9)

| # | Change | Numbers and checks |
|---|---|---|
| F1 | **Snow without a veil.** `snowDeck` is deleted. Snow goes on the coping (2 rows `#f4f8fb`, 1 row `#dbe6ee`) and the cornice top. There are `round(w / 96)` drifts on the membrane (ellipses rx 12–24, ry 2–3) and a 2–3-row cap on each unit's top face. | The dress hook gets `g.roof`, `g.yard` and the unit list, and never paints over unit faces. |
| F2 | **Unit contrast.** Units keep the full `OUTLINE`. Front faces are `tone(top, −0.35)`. | The front-face mean luminance differs from the membrane's by at least 40 (0–255), in every dress. |
| F3 | **Cornice.** 4 rows of `rgba(28,36,52,0.28)` under it. Kind `(variant >> 2) mod 3`: flat; dentil (1 × 2 dashes every 4 px, on row 10); stepped (top 6 rows lighter and 2 px proud, plus a shadow row). | |
| F4 | **Window recess.** Top 3 rows and left 2 columns `tone(glass or warm, −0.35)`, a 2 px frame, and a 3-row sill lighter by 0.15. | Window rects are unchanged. |
| F5 | **Plinth.** The bottom 10 rows `tone(trim[0], −0.25)`, with a `trim[1]` highlight row. | |
| F6 | **Canopy and wall lamps.** A canopy 64 × 10 at `(doorX − 14, doorY − 14)`, `accent[0]` with `accent[1]` stripes 4 wide, a 1-row outline and a 3-row shadow. Wall lamps 4 × 6 at `doorX − 10` and `doorX + 40`, `doorY + 6`, warm when the building is lit at night. | The door stays 36 × 40 at 238. |
| F7 | **Ground-storey kinds** `(variant >> 4) mod 3`: shopfront (today's, plus a 6-row striped awning per window group); lobby (full-height glass between two 12 px columns); arcade (a 44 × 72 opening per bay with a rounded top of r 22). | Every ground kind and every cornice kind appears over 40 seeds. |
| F8 | **Side depth.** The last 6 columns darker by 12 %, the first 2 lighter by 8 %. Plus the ground's `shadow` feature (3.4). | |
| F9 | **Signage.** The sign band (80 × 18) gets a 1 px outline and 3 rows of 2 px dashes in `accent[1]`. | The name stays a label. |

Every hook of `dresses.js` that draws on the roof reads `g.roof` and `g.yard`. The goldens are written after A4 is recorded.

---

## 9. Building marks (M6, L10; REQ-84)

**When a building wears the mark:**
- (a) **pointed:** the hover pick's building, kept in `pointed`;
- (b) **focused:** a twin "project" entry has the keyboard focus, kept in a **separate** `focused`. A mouse leave clears `pointed` only (review minor 11). Under a still pointer, a wheel zoom re-picks at settle;
- (c) **selected:** the target of a flight in progress (`flying`), until it lands.

Only while its facade is what is shown: `a·r = 0`, or the building is not ready, not mounted, or wide; except (c) on the phone, which lasts the whole flight whatever the building shows (W2-125). On the desk all of (a)–(c) apply. On the phone, (b) and (c) apply: a tap marks the building until the flight lands. Pointed beats focused, which beats selected (on the phone the flight's building comes first), and the DOM holds at most one mark.

**Box and layer (as built: see "Amendments as built" I):**
- `.wb-scr-02-bmark` holds `brackets()` (`blocks/world-marks.js`). It stands in the world element, on the screen, after the camera's layer and before the labels, with no `z-index`.
- Its box is `buildingBox` on the screen.
- **Brackets outside the box (the maintainer, 2026-12-22).** The gap is the agents' own, 6 px, from the block's rule `.wb-blk-wp-ring { inset: -6px }`; this replaces review B3's inside placement.
- **Against bubbles.** A mark shows only while its own interior does not, so its building has no bubbles. The mark is over every building and interior.
- **Against labels.** Labels are the screen-space sibling after the camera layer, above every mark.
- The mark is `aria-hidden`. The label's `selected` look follows (a) and (b).

---

## 10. Files, by symbol

| File | Change | Sub-package |
|---|---|---|
| `js/office/world-lod.js` | CL-P1: `mipOf` Z1. CL4: `levelsOf`, `LEVELS` removed, `MOUNT_CAP` 6/3, `flyPath(from, to, view, levels)`. | CL-P1, CL4 |
| `js/office/camera.js` | CL-P1: `update` Z2. CL4: the viewport clamp and `lo` for cameras with `levels`; `// Changes:` extended. | CL-P1, CL4 |
| `js/office/camera-control.js` | CL-P1: `release` (Z8). CL4: `updateBounds` computes `lo`; `measure`, `replan` and `start` jump to `lo`; `animateTo` target ≥ `lo`; `homeView` = overview. CL-P2: `level` Z12. | CL-P1, CL4, CL-P2 |
| `js/blocks/world-input.js` | `onWheel` Z8 (W2-61; `h.release?.()`) | CL-P1 |
| `js/screens/building_view.js` | `createBuildingWorld`'s input handlers (`:166`) gain `release` (Z8) | CL-P1 |
| `scripts/paint_measure/` (new: `measure.py`, `checks.py`, `hooks.js`) and `scripts/tests/test_paint_measure.py` | 7.3 | CL-P1 (`no-outside` added by CL4, `insets` not written: "Amendments as built" J; `bmark-outside` by CL5) |
| `js/app/paint-service.js` | `takeNext` generation, newest first (Z4) | CL-P1 |
| `js/screens/city_view-world.js` | CL-P1: `askTile` Z3; `syncTiles` and `placeTile` Z1, Z4, Z5; `halfFromCache` Z6; `TILE_BUDGET` Z7; `blank`, `free` and uploads Z10; sleep and wake, `placeLight` Z11. CL3: the facade fallback gradient and its clearing; `buildingAt` (pick by `buildingBox`). CL2a: `tileKey`, `askTile` spec and `lightScene` lamps with no `model.decor`. CL4: `levels`, `bounds = plan.extent`, `frameOf` city = `home` (phone branch deleted), `--wb-world-lawn`, `drawLabels` by `buildingBox`, the project index, the given frames clamped. CL5: the mark, `pointed` and `focused`, re-pick at settle. | CL-P1, CL3, CL2a, CL4, CL5 |
| `css/screens.css` | CL-P1: `@property` (Z9), the `will-change` class. CL4: `.wb-scr-02-world { background-color: var(--wb-world-lawn); }`. CL5: `.wb-scr-02-bmark { position: absolute; left: 0; z-index: 2; pointer-events: none; }` and `.wb-scr-02-bmark > .wb-blk-wp-ring { inset: 0; }`, one rule per line. | CL-P1, CL4, CL5 |
| `js/screens/building_view-interior.js`, `js/blocks/world-figure.js`, `js/app/mount/world.js`, `js/app/dress.js`, `js/app/world.js` | Z13 | CL-P2 |
| `js/office/city/sizes.js` | CL1: kit rows with `bw`, `on` and `rim`; `tombstone`, `snowBank`; `DRESS_ITEMS` by kind of place; `SMALL` removed. CL3: `FACADE_TOP`, `yardRows`, `buildingBox`. | CL1, CL3 |
| `js/office/city/compose.js` | **New, ported in part.** CL1: `createPlacer`, sidewalks and the built lot on today's lots. CL2a: `blockDecor` on slices, `cityDecor`, `REACH`, `COMPOSE_VERSION`, the built parcel, `sideLawn`, `strip`, plain park lawns with perimeter rows. CL2b: the five park templates, four gardens, the square's wings, ponds and clusters. | CL1, CL2a, CL2b |
| `js/office/city/plan.js` | CL1: decor moves to `compose.js`; `SIGN_DX` = 60; `// Changes:` updated now (review minor 14). CL2a: `cityPlan` v2, `projectOrder`, `FILL`, `blocksIn`, `sliceOf`, variable lots, building `floors`; `blockOrder` and the cell exports deleted. | CL1, CL2a |
| `js/office/art/city/props.js` | **New, ported**: `bench()`, `parasol(seed)` | CL1 |
| `js/office/art/city/street.js` | Keeps `path` and `patio` only | CL1 |
| `js/office/art/city/ground.js` | CL1: `decorPiece`. CL2a: `paintGroundTile({ tx, ty, slice, dress })`, `paintCityLow`, `groundOf` by block kind with `mouths` (confetti kept), garden cells deleted. CL2b: `featureOps` for ponds, beds, deck, paving and meadow. | CL1, CL2a, CL2b |
| `js/office/art/city/surface.js` | The `blob` op | CL2b |
| `js/office/art/city/plaza.js` | `cellOps` `mouths`; `gardenOps` and `gardenPicture` deleted; `// Changes:` updated | CL2a |
| `js/office/art/city/facade.js`, `dresses.js` | 8.2, 8.3 | CL3 |
| `js/app/paint-worker.js` | CL-P1: `halfGround` cold path only. CL2a: `ground` and `low` take `slice`, no decor, and the decor cache. CL3: the facade call passes `x` and `y`. | CL-P1, CL2a, CL3 |
| `js/app/city-art.js` | CL2a: `sliceOf` via the plan's `sliceOf`; `keys.tile(slice, dress, tx, ty, m)`; job builders; the main-thread lamp memo; the `b` readers of `:178-180`. CL3: the facade job's and `keys.facade`'s `x` and `y` (8.2). | CL2a, CL3 |
| `js/app/models/city.js` | CL2a: `decorOf`, `lastDecor` and `model.decor` removed; floors into `cityPlan` and `planOf`. CL3: `geo.yard`. | CL2a, CL3 |
| `js/app/mount/world.js` | CL2a: the draw signature without `decor` (`:489-506`). CL-P2: no `reframe` in `update`. | CL2a, CL-P2 |
| `demo/gallery-world_pieces.js`, `demo/screen-city_view.js`, `demo/screen-city_view-data.js` | 12 | CL1–CL5 |
| `interface/README.md` | CL1: the "Ported code" rows for `compose.js` and `props.js`; l.323 (`SMALL`) and l.325 (`street.js` "natural sizes") rewritten. CL2a: the `ground.js` and `plaza.js` rows. | CL1, CL2a |
| `scripts/guide_pictures/manifest.json` | Captions only (13) | CL4 |

---

## 11. Tests

Every test asserts a property of the output, not a copy of a constant. Every golden has property asserts beside it.

| File | Asserts | Sub-package |
|---|---|---|
| `test_interface_office_world_lod.py`, `test_interface_office_camera_world.py`, `test_interface_screens_city_world.py`, `test_interface_app_paint_service.py`, `test_interface_blocks_world_input.py` (new if absent), `test_interface_css_world.py` (new if absent) | The Z1–Z11 tests of 7.1 (Node: call shapes and spies; pixels and layout go to the checks of 7.3). `test_paint_measure.py`: the injection exits 2 unless its anchor is found exactly once; medians and ranges are computed right. | CL-P1 |
| `test_interface_screens_city_world.py`, `test_interface_building_view.py` (or its existing name), `test_interface_app_world.py` | The Z12–Z13 tests of 7.1. | CL-P2 |
| `test_interface_office_city_compose.py` (new) | **The no-overlap invariant (3.6)**, for `null` and every dress id, on CL1's current layout (cols 3, 4, 5, 3, 8, 4). The 0.2 pairs are absent. The sign is at door + 60. The 6 Halloween lanterns and the 2 Christmas snowmen of a 3-column building are all placed. A planted 10th yard snowman is dropped, never overlapped. An owner meets its own keep-out (path on the approach, patio on the patio); a non-owner never does. Deterministic, with no `Math.random` or `Date`. The MIT header and `// Changes:` line are present. | CL1 **CC (L) replaces its gardens' sides.** |
| same, CL2a | `blockDecor(slice, b)` equals its block's share of `cityDecor`, for slices of 1, 3 × 3 and the whole plan. Every item lies in its reach rect, and reach rects never meet. The invariant holds on plans of 0, 1, 3, 6, 20 and 60 projects with cols 3–14. The two gardens of every block differ. `sideLawn` ≥ 6 trees. Built parcel and patio rules. | CL2a |
| same, CL2b | Blocks that share an edge never share a template, over a 9 × 9 grid. **No two ponds in any 5 × 5 block window share a signature**, over a 15 × 15 grid. Cluster offsets: for every pair, both mirrors and jitter ± 4, rule 2 holds. Minima: park block ≥ 60, garden ≥ 20, wing ≥ 12, sidewalk ≥ 1 per 128 px. Lawn spots are inside their template's rect and hold the dress `lawn` items. Tombstones come in 3s. | CL2b |
| `test_interface_office_city_plan.py` | **Properties (review minor 12):** project rows ≡ 2 or 3 (mod 4); no project in block (0, 0); one building per block, centred (`f.x − block.x = 1728 − w/2`); the order's pair weights are non-decreasing; pairs come whole (blocks 2k and 2k+1 of the order share bx and a pair of rows); the order is symmetric in ± bx at equal weight; FILL margins ≥ 1 block and 4 rows around every project and the square; `home` is the first pair's bbox; `blocksIn` equals a brute-force scan for 200 random rects, on plans and on slices; `key` changes with floors. The first 16 of `projectOrder` and the extents of 2.3 are checked once, as examples. | CL2a |
| `test_interface_office_city_world_art.py` | CL1: every piece and variant drawn by `decorPiece` has its `sizes.js` box. The tree and the lamp equal the kit's pictures byte for byte. `props.js` is pure. CL2a: a tile is continuous across a seam where a block spans it; confetti is still painted at carnival. CL2b: water pixels within 10 % of the parts' union; `featureOps` round-trips through JSON; `paintCityLow` at 1/4 matches `halve(halve(1:1))` block means; goldens of one tile per template, garden and the square, with tree counts by trunk colour. | CL1, CL2a, CL2b |
| `test_interface_office_facade.py` (new) | Run for each `FACADE_TOP` until A4, then for the chosen one: `yardRows` and `buildingBox` as 8.2; the picture fully opaque; the door 36 × 40 at 238; window rects equal `windowRect`'s; lit bays lit. **Christmas: every unit's front face differs from the membrane by ≥ 40 in luminance**, and no membrane pixel outside drifts and caps is the snow colour. The cornice shadow ≥ 15 darker than the wall; the plinth darker. F3 and F7 kinds over 40 seeds. A2: every yard pixel is in the dress lawn op's palette; the mean seam difference against `paintGroundTile` at the footprint's top edge is ≤ 6; with the building moved by one block, the facade key changes and the seam still holds. Goldens after A4: 3, 5, 8 and 13 columns, floors 1–4, plain and Christmas. | CL3 |
| `test_interface_screens_city_world.py` (CL3 rows) | The facade fallback is the two-stop gradient and is cleared after attach. At city level, a point in a building's yard rows (A2) does not pick it; a point in `buildingBox` does. | CL3 |
| `test_interface_office_world_lod.py`, `test_interface_office_camera_world.py` (CL4 rows) | `levelsOf`, with no 1/8 or 1/16. Caps 6 and 3. **Never outside (L5):** for views desk 1920 × 1080, 1440 × 900, 1280 × 720 and phone 390 × 760, 360 × 640, with each layout's insets and with none, over plans of 0, 1, 3, 20 and 60 projects, the viewport's world rect lies inside `plan.extent`: at every level from `lo`; at the 4 corners, the centre and a 9 × 9 grid of attempted pans; after `panBy` ± 50 000; after `zoomAt` below `lo`; at every sampled frame of a flight between the two farthest buildings; after a resize 360 × 640 → 1920 × 1080 → back; after **a resize that raises `lo` while a home target is set**; after **a replan that shrinks the extent**; and for every board frame (review MJ7). **`lo`** is 1/2 on the desk and 1/4 on the phone for these plans; a planted 8000 × 600 view raises it; a view larger than the extent at the highest level centres. **Counts (W2-58, MJ-A), free area, the 2.3 metric, the measured insets of 2.3** (the demo and app world heights): at the overview, exactly 1 for 1 project and at least 2 for ≥ 2 projects (cols 3–14 mixes), on all five views with the panels closed; with the feed open, or the feed and the drawer open, at least 1, and the overview centres the first footprint when the free height is under 736; at any of a 32-px grid of pans at `lo`, at most 3. A camera without `levels` keeps `snapZoom(2.5) == 2` and the free-area clamp. | CL4 **CC (L) replaces the counts and the bounds.** |
| `test_interface_screens_city_world.py` (CL2a, CL4, CL5 rows) | CL2a: no model, job or `set()` compare carries `decor`; the tile key changes when a block of the slice changes and not when one outside it does; every building's `frameOf` has h = 560 and starts at its footprint (MJ-H). CL4: the world background is the lawn colour; labels sit above `buildingBox` (CW5b's above/below rule kept); no `projects.find` in the labels loop. CL5: hovering a building at 1/2 adds exactly one `.wb-scr-02-bmark` inside `[data-project]`, with box = `buildingBox` × p within 1 px; the rule `.wb-scr-02-bmark > .wb-blk-wp-ring` sets `inset: 0` and wins over `.wb-blk-wp-ring` (B3; the rects are the `bmark-inside` check); a mouse leave removes a pointer mark but not a focus mark; at z = 1 on a ready building a room hover shows the room ring and no building mark; a not-ready building at z = 1 is marked; a twin focus marks and blur unmarks; on the phone a tap marks until the flight lands; DOM order south-after-north; the labels layer follows the camera layer. | CL2a, CL4, CL5 |
| Edited | `test_interface_office_city.py` (ported counts, `street.js` exports), `test_interface_office_art.py` (ported list), `test_interface_app_paint_service.py` (slices, the R2-M2 pin rewritten), `test_interface_app_city.py` (no `model.decor`), `test_interface_dress_calendar.py` (hooks with `g.roof` and `g.yard`), and every CW test that named `LEVELS`, 1/16 or 1/8. | per row |

---

## 12. Boards and gallery

**Gallery** (`demo/gallery-world_pieces.js`):

| Row | Shows | Sub-package |
|---|---|---|
| `ub-32/decor-sizes` (rewritten) | Each kit piece beside a figure at 2×, with its `sizes.js` row and the dressed variants. | CL1 |
| `ub-32/no-overlap` (new) | A built lot of 3 and of 8 columns in every dress at 1:1, with base rects outlined and the `dropped` count. | CL1 |
| `ub-32/facade-top` (new; **the OPEN-L1 stop**) | A2, B and C side by side, each for a **1-floor and a 4-floor** building of 3 columns, by **day and night**, in the **December dress**, at 1:1 and 1/2, plus one 5-column row. The caption gives the consequences line of 8.2 for each. | CL3 |
| `ub-32/facade-kinds` (new) | 9 seeds covering the 3 ground kinds × 3 cornice kinds, at 1/2. | CL3 |
| `ub-32/park-templates`, `ub-32/gardens-square`, `ub-32/ponds` (new) | The five templates × 2 seeds at 1:1 (cropped 1152) and 1/2; the four gardens, `sideLawn` and the square; 12 pond signatures. | CL2b |
| `ub-32/garden-lots` | Deleted | CL2a |

**Screen frames** (`demo/screen-city_view.js`; desk 1440 × 900 and phone 375 × 760, dpr 2), CL4:
- `s2-c-fit` → `s2-c-overview`: desk at 1/2, 6 projects. `demo/screen-city_view-data.js` grows from 3 to 6 projects (review minor 9).
- `s2-c-1-16` and `s2-c-1-8` are deleted.
- `s2-c-half` stays.
- `s2-c-night`, `s2-c-christmas`, `s2-c-carnival` and `s2-c-dress-*` become overview frames.
- CW5b's `s2-p-city` → `s2-p-overview`: phone at 1/4.

CL5 adds `s2-c-mark` (a building pointed at 1/2) and `s3-c-mark-notready` (a not-ready building at z = 1).

---

## 13. Guide pictures

- No selector changes. Selectors are scoped by `data-project` and `data-room` (CW5b), and nothing selects the mark.
- Every guide picture that shows the city or a facade changes look. The 22 pictures are regenerated **after CL5 merges, in the batch before main**, where `--stale` fails. If CW5b's regeneration already ran, it runs again.
- The city pictures now show the overview, which holds the first pair: **2 buildings**. **Replaced by CC (L): as many as are at least half seen.**
- CL4 rewrites the captions in `scripts/guide_pictures/manifest.json` that say "every project" or "the whole city" to "the first projects of the city; drag to see the rest".

---

## 14. Doc amendments (the private docs repository, at 357edb0; for the supervisor; this package edits no doc)

These go on top of CITY-WORLD 11. Its REQ-46 anchor for the camera is wrong too: REQ-46 is reduced motion, so that amendment moves to REQ-7.

**`docs/product/specs/world-layout.md`:**
- **REQ-7** (l.58).
  - The levels per layout: desk 1/2, then 1–6; phone 1/4, 1/2, then 1–6.
  - The lowest level is the lowest that keeps the whole view inside the city. **The camera never shows anything outside the city at any zoom, pan, flight or resize.**
  - "Fit" becomes "overview": the lowest level, with the free area centred on the first projects, holding about 2 buildings. **Replaced by CC (L).**
  - The edge of 6.2: on a CSS viewport larger than 5360 × 3272, the desk's lowest level is 1.
- **NFR-7** (l.164): every level below the interior level (desk 1/2, phone 1/4) shows the city's outside only. The 1/8 and 1/16 mentions go.
- **REQ-55** (l.106, the city layout; review MJ10): "laid out after Habblaud's city" becomes:
  - one project per block, the building centred; **Replaced by CC (L).**
  - project rows in pairs facing across a street, with park rows between;
  - the central square;
  - parks and squares all round, to the view's reach;
  - the only buildings are the projects';
  - parks composed from templates, no two neighbours alike;
  - "a street and a lawn linking the buildings" is kept.
- **REQ-84** (l.136): a building's brackets frame its building box, standing outside it by the gap an agent's have, while its outside is what is drawn; on the phone, after a tap, until the camera lands on it.
- **REQ-101** (l.153): in the city, snow lies on roofs as caps and drifts, never as a veil; snowmen, tombstones and pumpkins stand on park lawns and in yard slots, never on paths or against the sign.
- **NFR-10** (l.167) gains: after a zoom, the city is sharp within 1 s when its tiles are cached and within 2.5 s cold (perf-ZOOM targets). No frame over 50 ms during a zoom.
- **NFR-11** (l.168) gains: the first overview shows the facades and the lawn colour at once.
- **Mount caps:** where CITY-WORLD 11 adds caps 9 and 4, write 6 and 3 (W2-56).

**`docs/product/specs/phone.md` REQ-43** (l.90): the phone's levels (1/4, 1/2, then 1–6); "integer steps from 1 to 6" corrected; W2-52 withdrawn.

**`docs/design/design-system.md`:**
- l.257: the zoom row, per layout, and the overview.
- The decor table: the kit's sizes (lamp 10 × 36, round tree 36 × 48, pine 28 × 48, hedge 34 × 16, bench 26 × 14, parasol 32 × 34) beside the 24 × 37 figure. This reverses CITY-WORLD 11's natural sizes.
- The facade: metrics, the top per A4, F1–F9.
- l.268 (seasonal decor): the snow rule of REQ-101.
- l.174 and l.189 (world labels): a building's label anchors above its building box.
- One line under "Pixel world": the no-overlap rule.

**`docs/design/flows.md` SCREEN-2** (l.78):
- The purpose: "show every project as a building among parks and squares and let the person pick one". The overview shows the first projects; the rest are reached by dragging, the twin list or the left list.
- SCREEN-26's phone frame opens at the overview (1/4).

**Decision records to name** (`decisions-by-recommendation-2026-12-22.md` and the maintainer file):
- A4 (OPEN-L1's answer);
- W2-58, W2-59 and W2-60;
- the MJ3 and MJ4 rulings, with R2-M2 amended;
- W2-55 to W2-57;
- M1 reversing OPEN-B and W2-49;
- W2-52 and OPEN-3 withdrawn.

---

## 15. Sub-packages

**Order:** CL-P1 → CL1 ∥ CL3 → CL2a → CL2b → CL4 + CL-P2 → CL5 → CW6. CL4 needs only CL2a, so it may run in parallel with CL2b if the supervisor wishes (minor 11).
- **CL-P1** starts as soon as CW5b merges. It has no semantic dependency on CW5b; the order avoids a textual merge in `city_view-world.js` and its tests, and gives the harness its injection point and the phone its new path.
- **CL1** touches no file of CW5b's or CL-P1's, so it may start earlier if the supervisor wishes.
- **CL1 and CL3** share only `sizes.js` (CL3 appends) and `gallery-world_pieces.js` (CL1 owns the decor rows, CL3 the facade rows). Whichever merges second rebases.
- **CL3** goes after CL-P1, which also edits `city_view-world.js`.
- **CL4 and CL-P2** are built together, or CL-P2 right after CL4.
- **CW6** comes last:
  - its frame-time rows (b) become "desk at 1/2, dragging";
  - its rows (e) become "phone at the overview (1/4) and at 1/2";
  - its row (f) becomes "the first overview of a 20-project city";
  - a row "a light tile over the densest block" is added (6.5).

Each sub-package leaves the page working. Between CL2a and CL4 the larger city is seen through the old camera, a stated interim.

| Sub-package | Size (lines, with tests) | Depends on |
|---|---|---|
| CL-P1 | ~900 | CW5b |
| CL1 | ~900 | CW5a |
| CL3 | ~900 | CL-P1 |
| CL2a | ~1,100 | CL1, CL3 (for `buildingBox`; not for A4) |
| CL2b | ~1,000 | CL2a |
| CL4 | ~900 | CL2b |
| CL-P2 | ~600 | CL4 (with it) |
| CL5 | ~450 | CL4 |

**Commands** (each sub-package):

```
cd <worktree of the package> || exit 1
python3 scripts/validate.py
python3 scripts/test_slots.py -- uv run --with pytest==9.1.1 --with pytest-xdist==3.8.0 pytest -q -n "$(python3 scripts/test_slots.py --workers)" $(python3 scripts/select_tests.py --base origin/feat/interface-live)
```

- CL-P1, CL2a, CL2b, CL4, CL-P2 and CL5 also run every `runtime/tests/test_interface_*.py`.
- Screenshots and profiler runs use only `playwright==1.63.0` (the pin; see the 2026-12-22 incident).
- A wait on a process uses its PID or a file, with a timeout, never a self-matching `pgrep`.

### CL-P1: the zoom fixes that do not depend on the new levels (F1–F4, F8–F10)

- **Read (spec):** 0.2 "The zoom"; 7.1 rows Z1–Z11; 7.2 (CL-P1 targets); the CL-P1 rows of 10 and 11.
- **Read (code):** `office/world-lod.js` `mipOf`; `office/camera.js` `update`; `office/camera-control.js` `interact`, `rest`; `blocks/world-input.js` `onWheel`; `app/paint-service.js` `takeNext`, `cancel`; `app/paint-worker.js` `halfGround`; `screens/city_view-world.js` (`blank`, `free`, `TILE_MARGIN`, `tileBox`, `askTile`, `syncTiles`, `placeTile`, `placeLight`, the uploads, sleep and wake); `css/screens.css:113`.
- **Read (profiler):** `integ/perf-ZOOM.md` sections 1–6; the tools to port, `scratchpad/perf-zoom/tools/` (copy them into the branch first: scratch can be cleared); and the prototype `scratchpad/perf-zoom/demo-B/js/screens/city_view-world.js` (read only; its attach-nothing behaviour is replaced by Z5).
- **Files:** as the CL-P1 rows of 10.
- **Tests:** Z1–Z11.
- **Done when:**
  - the tests pass;
  - `measure.py` (7.3), run on the base at the start and on the branch at the end, meets every CL-P1 target of 7.2, and both tables are in the pull request;
  - `checks.py --check half-tile` and `--check bitmap-upload` exit 0;
  - `validate.py` is clean.

### CL1: the kit pieces and the placer, on today's layout (M1, M2)

- **Read (spec):** 0.2; L1 and L2; 3.1 (items only); 3.2; 3.4 (the built lot, without the `shadow` feature, which is CL2a's); 3.6; 4 (rows, not `FACADE_TOP`); 5.1; the CL1 rows of 10, 11 and 12.
- **Read (code):** `office/city/plan.js` (`cityDecor`, `sidewalkDecor`, `builtDecor`, `plazaDecor`, `gardenDecor`, `add`); `office/city/sizes.js`; `office/art/city/ground.js` `decorPiece`; `office/art/city/street.js`; `office/art/decor/kit.js` (`lamp`, `roundTree`, `pine`, `hedge`); `office/art/decor/outdoor.js` (`treeIn`, `pineIn`, `hedgeIn`, `christmasLamp`, `halloweenLamp`, `tombstone`, `snowBank`); Habblaud `client/src/world/render/props.ts:97-296` and `client/src/world/city/layout.ts:240-422`.
- **Files:** `office/city/sizes.js`; `office/city/compose.js` (new); `office/city/plan.js`; `office/art/city/props.js` (new); `office/art/city/street.js`; `office/art/city/ground.js` (`decorPiece`); `demo/gallery-world_pieces.js` (rows `decor-sizes` and `no-overlap`); `interface/README.md` (l.323, l.325 and the ported rows).
- **Tests:** the CL1 rows of 11.
- **Limits on today's layout (minor 6).** Today's garden cells and the plaza go through the placer too, since the invariant covers every item. `lawn` dress items (W2-57) have no lawn spots until CL2b and are not placed in CL1.
- **Gallery stop:** the builder stops before any golden; the supervisor shows `decor-sizes` and `no-overlap`.
- **Done when:**
  - the tests pass, the invariant test included (not the scratch `overlap.mjs`);
  - `validate.py` is clean.

### CL3: the facade, its page side, and the OPEN-L1 stop (M5)

- **Read (spec):** 8; 4 (`FACADE_TOP`, `yardRows`, `buildingBox`); 9 (only to know who reads `buildingBox`); the CL3 rows of 10, 11 and 12; CW 3.6.
- **Read (code):** `office/art/city/facade.js` (`facadeMetrics`, `paintBuildingFacade`, `paintDeck`, `roofUnit`, `paintBayWindow`, `paintGroundStorey`, `paintCornice`); `office/art/city/dresses.js` (`snowCap`, `snowDeck`, `frameOf`, every `facade` hook); `app/models/city.js` `facadesOf`; `screens/city_view-world.js` after CL-P1 (`drawTint`, the facade's `background-color`, `footprintAt`, `pick`); `office/art/city/ground.js` and `surface.js` (the lawn op, for the A2 yard); Habblaud `client/src/world/city/facade.ts:243-326`, `:450-534`, `:605-660`, `:693-806`.
- **Files:** `office/art/city/facade.js`; `office/art/city/dresses.js`; `office/city/sizes.js` (the three exports); `app/models/city.js` (`geo.yard`); `app/city-art.js` (the facade job's and key's `x`, `y`); `app/paint-worker.js` (the facade call); `screens/city_view-world.js` (fallback, `buildingAt`, `facadeOf`'s `x`, `y`); `demo/gallery-world_pieces.js` (facade rows); `runtime/tests/test_interface_office_facade.py` (new); the edited facade tests.
- **Gallery stop (OPEN-L1):**
  1. Build A2, B and C behind `FACADE_TOP`, with F1–F9 in all three.
  2. Stop and report.
  3. The supervisor shows the maintainer `facade-top` and `facade-kinds`.
  4. The answer is recorded as A4.
  5. Set the constant, delete the other branches and their tests, then write the goldens.
- **Done when:**
  - the tests pass for the chosen option;
  - the pull request records A4.

### CL2a: the plan v2, slices and the Worker (M3 layout, L8)

- **Read (spec):** 2; 3.1; 3.2; 3.4 (all of it); 3.6; 5.2; 6.5; the CL2a rows of 10, 11 and 12. CW 2.2 (what is replaced) and the CW supervisor note after CW2b (the paint-service contract).
- **Read (code):** `office/city/plan.js`; `office/city/compose.js` (CL1); `office/art/city/ground.js` (`groundOf`, `decorIn`, `paintGroundTile`, `paintCityLow`, `confettiOps`); `office/art/city/plaza.js` (`cellOps`, `plazaOps`); `app/paint-worker.js`; `app/paint-service.js` (the inline path); `app/city-art.js`; `app/models/city.js` (`planOf`, `decorOf`); `app/mount/world.js:480-510`; `screens/city_view-world.js` (`askTile`, `tileKey`, `lightScene`); `scratchpad/citylook/pairs.mjs` and `ord.mjs`.
- **Files:** the CL2a rows of 10.
- **Tests:** the CL2a rows of 11.
- **Done when:**
  - the tests pass;
  - a grep test finds no `decor` in the model or the jobs;
  - `validate.py` is clean.

### CL2b: parks, gardens, the square and ponds (M4)

- **Read (spec):** 3.3; 3.4 (gardens, square); 3.5; 5.3; the CL2b rows of 10, 11 and 12.
- **Read (code):** `office/city/compose.js` and `office/art/city/ground.js` after CL2a; `office/art/city/surface.js` (`paintOps`, the op kinds); `office/art/city/plaza.js` (`plazaOps`, `fountainPicture`, `planterPicture`); Habblaud `client/src/world/city/ground.ts:170-372`.
- **Files:** the CL2b rows of 10.
- **Tests:** the CL2b rows of 11.
- **Gallery stop:** `park-templates`, `gardens-square` and `ponds` are shown before the goldens.
- **Done when:** the tests pass and `validate.py` is clean.

### CL4: camera, levels and the never-outside rule (M3)

- **Read (spec):** 2.3 (the metric, the counts); 6; 7.1 ("Kept from r1"); 8.2 (`buildingBox`); 12; 13; the CL4 rows of 10 and 11. Also CW 3.1, 3.2 and 6.1.
- **Read (code):** `office/camera.js` (`range`, `clamp`, `snapZoom`, `stepZoom`, `zoomAt`, `animateTo`); `office/camera-control.js` (`updateBounds`, `homeView`, `goTo`, `fit`, `measure`, `replan`, `start`, `placeGiven`, `backToCity`); `office/world-lod.js`; `screens/city_view-world.js` after CW5b and CL-P1 (`frameOf`, `bounds`, `drawLabels`, the world element); `app/mount/phone.js`; `runtime/tests/test_interface_office_camera_world.py`; `scratchpad/citylook/pairs5.mjs` (the count model).
- **Files:** the CL4 rows of 10, the frames of 12, and the captions of 13.
- **Tests:** the CL4 rows of 11; every CW test that named `LEVELS`.
- **Done when:**
  - the tests pass;
  - `checks.py --check insets` (not written: "Amendments as built" J) and `--check no-outside` exit 0.

### CL-P2: hold the level, rescale interiors (F5–F7)

- **Read (spec):** 7.1 rows Z12–Z13; 7.2 (CL-P2 targets and the retina overview); the CL-P2 rows of 10 and 11.
- **Read (code):** `office/camera-control.js` (`level`, `liveLevel`, `rezoom` callers); `screens/building_view-interior.js` (`createInterior`, `place`, `draw`); `blocks/world-figure.js` `sizeOf`; `app/mount/world.js` `update`; `app/dress.js` `decorOf`, `occludersOf`; `app/world.js` `worldOf`, `idleSpotsOf`.
- **Files:** the CL-P2 rows of 10.
- **Tests:** Z12–Z13.
- **Done when:**
  - the tests pass;
  - the driver, run on CL4's levels, meets the CL-P2 targets of 7.2, including the retina overview (or the supervisor's recorded choice);
  - the table goes in the pull request.

### CL5: building marks (M6)

- **Read (spec):** 9; 8.2 (`buildingBox`); the CL5 rows of 10, 11 and 12. Also CW 3.4 and 6.4.
- **Read (code):** `screens/city_view-world.js` (`pick`, `buildingAt`, `point`, `pointed`, `flying`, `drawTwin`, the building container); `blocks/world-marks.js` `brackets`; `css/blocks.css:806-811`; `css/screens.css:93`; `blocks/world-figure.js:93-123`.
- **Files:** `screens/city_view-world.js`, `css/screens.css`, the frames of 12.
- **Tests:** the CL5 rows of 11.
- **Done when:** the tests pass, `checks.py --check bmark-outside` exits 0, and the two frames are in the pull request.

**Out of scope:** figures walking in parks; animated water; a playground (W2-55); buildings other than the projects'; any service change.

---

## 16. Risks

1. **The city grows** (234 blocks at 60 projects). Mitigation: `blocksIn` on slices, per-block decor in the Worker with a capped cache, and memoised keys. The spy test of 7.1 guards it.
2. **Cold tiles at the overview** (5.4). On dpr 2 the view is 40–54 ground@1 jobs and the ring 70–88. On dpr 1 the 1/2 tiles are `halfGround` until Z6 has their children. Facades show at once and lawn fills the rest; CL-P2 measures both against 7.2's cold targets.
3. **Insets move.** The counts rest on the measured insets (2.3). The `insets` check (not written: "Amendments as built" J) fails when the frame changes them, and the count test is then updated with the new values. With the feed open at 1280 × 720 the overview shows 1 building, by rule (6.3).
4. **Sparser city.** Drags between pairs are longer. The twin list and the left list give quick reach, and flights cap at 900 ms. A far flight crosses unpainted lawn: Z5 asks for the destination at the flight's start.
5. **A2's yard seam** at the footprint's edges, if the lawn op is not position-continuous. Tested (≤ 6 mean difference) and seen at the gallery stop.
6. **Dropped decor** where a garden is narrow. Accepted: the count is in the gallery, and every dress item of a 3-column building is pinned to fit.
7. **The kit's tree at 1.3 figures** may read small beside a 464-row facade. That is the maintainer's choice (M1), and the gallery shows it.
8. **CL-P1 lands on today's levels, then CL4 changes them.** Its rules are level-agnostic (Z1 reads the set, not constants), and CL4's tests re-run Z1–Z11.
9. **Safari.** Z6 draws from canvases that may be `bitmaprenderer` canvases. Chromium accepts them as `drawImage` sources (the `half-tile` check); Safari is unverified (W2-50's Safari run never posted). Z10's support detection therefore also draws a 1-pixel bitmaprenderer probe into a 2d canvas and reads it back, once at creation; where that fails, tiles that may become Z6 children are uploaded through the 2d path.

---

## 17. OPEN

| Item | Question (asked with pictures at CL3's gallery stop; W2-59) | Recommendation |
|---|---|---|
| **OPEN-L1** (recorded as A4) | The top of a building's picture. **A2:** a thin roof band, with the back yard painted above it inside the picture, so the building shows its true height. **B:** every building 4 storeys. **C:** today's roof deck, re-toned. Each option's consequences are in 8.2. A3 = "storeys" was a recommendation (W2-42), not the maintainer's choice. | **A2.** It removes the 54 % deck of the screenshot, keeps height by floors and keeps the footprint rule, with no page-side cost beyond the fallback and the pick box. |

Everything else is ruled (1, including W2-58 for spacing) or taken by recommendation (W2-55 to W2-57).

---

## 18. Review findings, answered

| Finding | Answer | Where |
|---|---|---|
| B1 | W2-58: row pairs, centred buildings, the free-area metric, the overview on the first pair. 2 on all five views, 1 at n = 1, at most 3 at any pan; tests with lower and upper bounds. | 2.2, 2.3, 6.3, 11 **The layout and the counts are replaced by CC (L).** |
| B2 | Closed-form pond signature, unique in any 5 × 5 window; `blockDecor` pure on a slice. | 3.5, 6.5 |
| B3 | Brackets at `inset: 0` inside the box; test that every corner lies in the container. | 9, 11 |
| B4 | Keep-out owners; approach `door ± 20`; lanterns `door ± 35`; half-open rects; "beside, 4 px clear"; the invariant test is the done-when. | 3.4, 3.6, 15 |
| MJ1 | Minima of 60, 20 and 12; perimeter rows; mirrored clusters with a proof and a test. | 3.3–3.5 |
| MJ2 | `yardRows`, `buildingBox` and `FACADE_TOP` in `sizes.js` for every option; CL3 before CL2a; CL1 places no features. Under A2 the ground under the footprint is never seen, so no `stripes`. | 8.2, 15 |
| MJ3 | Ruling: CL3 owns the fallback and the pick. No tint mask under A2, B or C (opaque); the fallback is cleared after attach. | 8.2 |
| MJ4 | Ruling: the Worker caches decor under a 2 MB cap; the slice contract; R2-M2 amended and its pin rewritten; the inline service is a stated degradation. | 6.5 |
| MJ5 | Z1–Z13 with files, tests and owners; CL-P1 and CL-P2 placed. | 7, 15 |
| MJ6 | Tile counts per dpr; destination at the flight's start; retina target. | 5.4, 7.2 |
| MJ7 | Jump to `lo` in `measure`, `replan` and `start`; `animateTo` and board frames clamped; tests added. | 6.2, 11 |
| MJ8 | Consequences per option in the question; A dropped, A2 added (W2-59). | 8.2, 17 |
| MJ9 | Lawn-spot rects per template, garden and wing; the west and east sidewalk feet. | 3.2–3.4 |
| MJ10 | REQ-55, REQ-7 (not REQ-46), NFR-10 and NFR-11, label rows, caps, README lines, decision records. | 14, 10 |
| Minors 1–3 | `lo` fallback wording; the large-viewport edge stated; `flyPath` takes the levels. | 6.2 |
| Minor 4 | `planOf`'s signature gains floors. | 2.4, 6.5 |
| Minors 5–8 | Tombstone kind from the seed with `variant` null; rim against every part; no facing; confetti kept. | 3.6, 5.1, 5.2 |
| Minor 9 | Fate of every frame; data grows to 6 projects. | 12 |
| Minor 10 | Labels on CW5b's `drawLabels`, culled by `buildingBox`. | 6.4 |
| Minor 11 | Separate `pointed` and `focused`; re-pick at settle. | 9 |
| Minor 12 | Property tests; the literals kept as examples only. | 11 |
| Minor 13 | "Never imports `office/art/city/`". | 2.4 |
| Minor 14 | `plan.js` `// Changes:` updated in CL1; CL2 split. | 10, 15 |
| Review notes on main-thread work | Lamps memo at rest with W2-51's budget, and a CW6 row; the labels' project index. | 6.4, 6.5 |

**Round 2** (`integ/review-spec-CITY-LOOK-r2.md`):

| Finding | Answer | Where |
|---|---|---|
| MJ-A | Measured insets; free-height rule (first footprint under 736); feed and drawer cases with bound ≥ 1; the 2.3 text corrected; the `insets` check (not written: "Amendments as built" J). | 2.3, 6.3, 7.3, 11, 16 |
| MJ-B | W2-61: a notch is one step; smaller deltas keep the remainder; tests and the 7.2 target follow; `building_view.js` gets `release`, and the input guards it. | 7.1 Z8, 7.2, 10 |
| MJ-C | Z5 covers the pinch, retargets, zoom-in, the clamped target and the upload timing. | 7.1 Z5 |
| MJ-D | Z6 makes destination 1/2 tiles from children during moves; the child mapping is given. | 7.1 Z6 |
| MJ-E | Z10's pools, kinds, caps, budget, ownership, detection and upload order. | 7.1 Z10, 16 |
| MJ-F | `scripts/paint_measure/`, its injection, runs, median and traced mode; "before" re-measured at CL-P1's start. | 7.2, 7.3, 15 |
| MJ-G | The facade job and key carry `x` and `y` under A2; files added; the spring seam is accepted. | 8.2, 10, 11, 15 |
| MJ-H | `b` stays `{ x, y }`; `frameOf` reads the built parcel; h = 560 tested. | 2.4, 11 |
| MJ-I | Node asserts call shapes; pixels and rects are Playwright checks with exit codes, in each Done-when. | 7.3, 11, 15 |
| Minors 1–14 | 1: Z1. 2: 3.5. 3: 5.4, 7.2. 4: Z5. 5: Z11. 6: CL1. 7: 3.4. 8 and 10: 6.5. 9: 6.2. 11: 15. 12: 2.3. 13: 7.3. 14: 8.2. | as listed |
