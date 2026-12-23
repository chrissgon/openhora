# Handoff: finishing CITY-LOOK without the supervisor

Written 2026-12-22 for a cloud session. The integration branch is `feat/interface-live`; its head when this was written is the merge of CL2a (`3d7e5e31`), followed by the commit that adds this folder. Read in this order: this file, `CITY-LOOK.md` (start with "Amendments as built", then the spec), `DECISIONS.md`.

## Done (merges into `feat/interface-live`, newest first)

| Commit | What |
|---|---|
| the API-B6 merge | API-B6a and B6b: the last 24 writes. 18 go to the service, `remind`, `audioRemove`, `audioRole` and `audioStarter` are not offered, `sync` and `dispatch` left the client; `MOCKS` is empty. Corrected after two reviews (W2-B6-3, -5, -6). Follow-ups for API-B7: the service's `confirm` is not bound to the previewed words; the web search and the explanation do not say their price before the press; only jobs that call a model are refused as `busy`; no read of the stored media set, so a reload of the page loses what a search found; a step whose start answer is lost can be sent, and paid, again, since the service does not recognise it as the same step; `project_config.resolver` registers `providers/resolve.py` before it has run |
| the CW6a merge | CW6a: the old city painter is gone (`cityPainter`, `paintFacade`, `facadeHeight`, `paintGround`, the old branches of the dresses, the unused caches and keys of `worldPainter`); no picture of the world changed |
| the CL2c merge | CL2c: the furnished patio (`TERRACE`), a path from its opening to the sidewalk, three looks of the small lawns chosen by block and side, `COMPOSE_VERSION` 3 |
| the CL2b merge | CL2b: five park templates, four garden templates, lakes of 25 shapes, the square's wings (`js/office/city/templates.js`), `COMPOSE_VERSION` 2; night lamps placed without composing their blocks |
| `3d7e5e31` | CL2a: plan v2 (one project per block in row pairs, park and garden fill all around, bounded extent and home), the Worker paints slices with no decor, deep links follow an agent once its building mounts |
| `831442ef` | merge of the ground-isolation fix into CL2a |
| `4f53d120` | CLP1-fix: `.wb-scr-02-ground` has `isolation: isolate`, so buildings paint over the ground again |
| `f26c6203` | CL-P1: zoom without stutter (exact mips, destination-first tiles with stale jobs cancelled, half tiles from kept 1:1 tiles, a tile budget, pooled canvases and bitmap uploads, the wheel keeps its speed); time to sharp 7.7 s to 0.55 s on a wheel step |
| `ab5f8c83` | CL3: the facade, option A2 (chosen by the maintainer) |
| `799f9c49` | merge of `feat/interface-live` (CL1) into the CL3 branch |
| `e00a023d` | CL1: city pieces at Habblaud's sizes, no-overlap placer with owned keep-outs, lamp light at the lamp's head |
| `e662f652` | CW5b: the phone in the world, tour finders scoped, edge labels, 22 guide pictures regenerated |
| `b51c7fd8` | CW5a: one desk mount for the world, routes and camera in sync, deep links, follow |
| `d149071f` | CW4: one world with semantic zoom |
| `4aeae861` | SUITE-FIX |
| `92714366` | CW2b: paint Worker and paint service, the measure page |
| `55b8a611` | CW3: `createInterior` split out of the building screen |
| `9f095d73` | CW2a: the city's art, roof deck, street, garden lots, plaza |

Earlier work (the API batches, WP packages, ART-CITY, GUIDE-PICS, TOUR-STEPS, CW1) is merged below these; `git log --oneline --merges` lists it.

## What remains, in order

1. **CL4 and CL-P2** (CL4: camera, levels and the never-outside rule, spec 2.3, 6, 7.1, 8.2, 12, 13; CL-P2: hold the level and rescale interiors, F5 to F7, rows Z12 and Z13). CL4 lands right after CL2a's merge in practice, and it must merge before anything leaves `feat/interface-live` (W2-67). CL-P2 is built with CL4 or right after it. Done when `checks.py --check no-outside` exits 0 and, for CL-P2, the driver on CL4's levels meets the CL-P2 targets of spec 7.2, including the retina overview, or the recorded choice.
2. **CL5** (building marks, spec 9): built on branch `app/CL5`, see "CL5" below; this item is done once the branch is merged.
3. **CW6b** (the rest of CW6, CITY-WORLD step 6, last; CW6a, the old city painter, is done): the night tint's cuts in the ground storey (the lobby and the arcade have other glass than the shop), the leftover of the world screen (the unread `interiors` of `facadesOf`), the interior's one-shot upload if a measure says so, a world test that the interiors' cache is bounded (it calls `keep`; W2-103), a frame check, `checks.py --check insets` (owed since CL4: open the city at 1440 x 900, 1280 x 720 and 390 x 844, and fail unless `control.camera.insets` equals the constants of the count test, `COUNTS` in `test_interface_office_camera_world.py`, with the panels closed, the feed open, the drawer open and the phone's sheet half open), and letting go of a pinned view that does not fit the phone's budget (W2-115). Facade bays are not lit from room lights (W2-100); strip uploads are done for the world. Its frame-time rows change as spec 15 says: (b) "desk at 1/2, dragging", (e) "phone at the overview (1/4) and at 1/2", (f) "the first overview of a 20-project city", plus a row "a light tile over the densest block" (CL2b's figures are in "Amendments as built" E: the draw is inside the budget, and a cold `lamps()` no longer composes blocks: 7, 19 and 33 ms at mips 1, 1/2 and 1/4, against 22, 37 and 61 before CL2b). The CITY-WORLD spec is not in the repository.
4. **Doc amendments** in the private docs repository (spec section 14, plus the CITY-WORLD ones): written as local commits for the maintainer to push; never pushed from a session.
5. **Final pull request** from `feat/interface-live` into `main`, last: regenerate the guide pictures last, list every decision of `DECISIONS.md`, list the open items below, and wait for the maintainer's yes before any merge.

## CL4, CL-P2 and NF (branch `app/CL4`)

- Built: the levels, the overview, the never-outside clamp, the held level, the interiors' rescale and the night rule; what differs from r3 is in "Amendments as built" H, the decisions are W2-104 to W2-116. This replaces item 1 of "What remains" once the branch is merged.
- `fallbacks.yard()` already existed (CL3), and labels already stood at the building's box (CL3).
- `checks.py` gained `no-outside` and `night-flash`.
- W2-67 and W2-65: the table is in CL4's merge.
- Left: the cold light tile (CW6b), the zoom buttons at the ends, and the maintainer's look at W2-116.

## CL5 (branch `app/CL5`)

- Built: one building mark, its corners outside the box; what differs from r3 is in "Amendments as built" I, the decisions are W2-117 to W2-124. `checks.py` gained `bmark-outside`.
- Open for the maintainer: on the phone a tap on a ready building shows the mark for one frame only ("Amendments as built" I).
- Left: REQ-84's amendment for the private docs repository (spec 14); the guide pictures (item 5); a name label is not part of its building's target.

## Merge conditions that must not be forgotten

- **W2-67:** CL2a's interim misses (72 MB, 146 jobs at the 1/16 fit; targets 40 MB and 60 jobs) are accepted on the integration branch only. CL4 re-measures both at its new lowest level (1/2, desk) before anything leaves `feat/interface-live`. Report the table in CL4's merge.
- **W2-65:** desk dpr 2 cold burst-out was 1825 ms median, 3024 ms worst, against a cached target of 1000. CL4's new lowest level removes most of that path; re-measure after CL4 and record the figure.
- **W2-62:** a missed cold-overview target is decided when measured; rescaling a target by 30% when the re-measured "before" differs is accepted.
- Targets and the harness: spec 7.2 and 7.3. Report both "view sharp" and "sharp, ring included" (W2-66).

## The pipeline each package follows

1. Read the spec: the package's own section in 15, the sections it names, and the "Amendments as built". The code wins where the amendments say so.
2. Build on a branch `app/<ID>` cut from `feat/interface-live`, in its own worktree (`git worktree add -b app/<ID> <path> feat/interface-live`). Touch only the files the spec gives the package. Declare any deviation in the commit body.
3. An independent code review by a fresh agent against the code (not against your account of it): it runs the tests, the demo and the harness, and returns blockers, majors and minors. A re-reading by the builder is not a review.
4. Fix the findings. Debate a finding with the reviewer when you disagree, and record accepted deviations in `DECISIONS.md` as the next `W2-n`.
5. Merge into `feat/interface-live` with `git merge --no-ff app/<ID>` (a merge commit, message `Merge <ID> (<what>) into feat/interface-live`), after the tests below pass on the merged tree. Update `CITY-LOOK.md`'s "Amendments as built" in the same merge.

## Test commands

Run from the worktree root. Prefix validate, test and commit commands with `WB_BASE_REF=<remote>/main`, where `<remote>` is the name `git remote` gives the clone's GitHub remote (`origin` in a cloud clone, `github` on the maintainer's machine).

```
python3 scripts/typecheck_interface.py
python3 scripts/validate.py
python3 scripts/test_slots.py -- uv run --with pytest==9.1.1 --with pytest-xdist==3.8.0 pytest -q -n "$(python3 scripts/test_slots.py --workers)" runtime/tests scripts/tests -k "interface or office_page or paint_measure"
```

- The shorter form `pytest -q -n auto runtime/tests scripts/tests -k "interface or office_page or paint_measure"` is the whole interface selection; run it before every merge. CI's own selection is `python3 scripts/select_tests.py --base origin/feat/interface-live`.
- A Node-based test that times out at 90 s under load is rerun alone before it is called a failure. Known flaky only under load: `test_router_question_phone.py`, `test_router_question_stale.py`, `test_messaging_typing.py`.
- `scripts/paint_measure/checks.py` checks `half-tile` and `bitmap-upload` must pass; CL4 adds `no-outside` and `night-flash`, CL5 adds `bmark-outside`. `scripts/paint_measure/measure.py` is the performance driver (see `scripts/paint_measure/README.md`); run it for CL4, CL-P2 and CW6 and put the table in the pull request.
- `python3 scripts/architecture_tables.py --write` is never run by a package.

## Screenshots and browsers

Playwright is `playwright==1.63.0` only, with its pinned headless shell, never the system Chrome and never an unpinned `uv run --with playwright` (the incident in `DECISIONS.md`). Start every server and browser from a context manager and stop it. Wait on a process by PID or by file with a timeout, never `until ! pgrep -f <pattern>` (it matches itself and runs forever).

## Rules

- No download from an unpinned source. A package that needs a download stops and asks.
- Never merge into `main`. The final pull request records every decision and needs the maintainer's yes.
- Never push the private docs repository, never stash, never `--no-verify`, never change git config.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; the hook runs in the foreground (allow up to 30 minutes).
- Files are English only; the validator rejects Portuguese diacritics. Use fictional names in fixtures.
- Decide by recommendation only where the maintainer is absent and the decision is reversible; log each as the next `W2-n`. Stop and ask for: migration numbering (Q-14, Q-15), a look the maintainer has not seen that he asked to see first, anything touching `main`.

## Open items to carry into the pull request

- The "decisions open to the maintainer" of W2-20 (the clamp includes the street; wheel, pinch and arrows end a follow; FLOW-3's missing keys) and the ACCORDION gap (a project filter does not pick that project).
- Lamp, tree, pine and hedge are the kit's own pictures at Habblaud's exact boxes; only bench and parasol are Habblaud's pictures (W2-63).
- Unfixed minors named in "Amendments as built": the twin list's avatars redrawn while moving (CL-P2), the cut lamp pool not shown in the gallery (m10, accepted). Since done: the winter yard fallback (`fallbacks.yard()`), labels anchored at `buildingBox`, a building with no facade data found by its box, and Z9's stylesheet assertion.
- Report to the maintainer: the Playwright incident; Safari was not measured by a person (W2-50).

## Later polish (API-B6 review, not done)

- L9: on the phone the selects (about 22 px) and the director's and sound search's fields (about 24 px) are small targets; "Follow the look" sits above its label.
- N1: technical words reach the person: `stock_off`, `no_set` and command names, 64-digit hashes, slot names such as "beat7".
- N2: a preview's words are drawn twice (under the button and as the notice); "1 changes" and "2 candidates for 1 slots" come from the service.
- N3: the sound search field takes 80 characters and the service 60 plain letters, so the limit is learnt by a refusal.
- N4: the credit lines of the sounds' approval, and `already` and `warnings` of a keep's preview, are not drawn.

## What stays with the maintainer

- A real Safari measure at the screen (open Safari on the served measure page), before the main pull request.
- Pushes to the private docs repository.
- The yes on the final pull request, and any decision listed as "open for the maintainer" in `DECISIONS.md`.
