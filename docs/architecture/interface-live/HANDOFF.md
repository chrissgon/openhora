# Handoff: finishing CITY-LOOK without the supervisor

**Now (2026-12-24):** the interface is in `main` by PR 1436 (which replaced PR 1431: five commits of its history are not signed). CW7's patio lamps, June's bonfire and the forwarded line are on `feat/interface-patio-lights`, cut from `main`. What says `feat/interface-live` or "final pull request" below is how it was built.

Written 2026-12-22 for a cloud session and kept up to date by each package. The integration branch is `feat/interface-live`; what is merged into it is the "Done" table below. The interface is built; what is left is under "What remains". Read in this order: this file, `CITY-LOOK.md` (start with "Amendments as built", then the spec), `DECISIONS.md`.

## Done (merges into `feat/interface-live`, newest first)

| Commit | What |
|---|---|
| `interface/live-fixes` (cut from `main`) | LIVE-FIX (#1298): the faults found by a run on the real service: the decision card says when a plan will stop and keeps its place, the spend button says what it does not know, a new project gets a first step, plain words in place of technical ones, times in the person's zone (W2-166 to W2-172) |
| `feat/interface-small-finishes` (cut from `main`) | CW7B: a request's detail shows the language and model chosen for it, a channel says what the app did not deliver, the caption review dialog wears the page's look, a refused line says why in the Team column and the agent chat, a hidden character is marked in pick titles, and a chat answer about a decision opens its card (W2-161 to W2-165) |
| `4458728f` | API-B7: a press that sends, spends or downloads is bound to what was shown, a lost start is asked for by a press id, the stored media set is read back, and the terminal's `video-direct` shows the price before a confirm (W2-B7-1 to W2-B7-6); `main` as of this merge is in |
| `a17a43bb` | CW6c: two closes in one moment no longer ask for two Backs, and a close never leaves the page from its first entry (W2-140) |
| `9924b998` | CW6b: the last clean-up: cold light tiles over several frames, each ground storey's own glass at night, the phone's tile budget, one move to the overview, names that follow a drag and stay under the panels, corners for the whole flight on the phone, "+" from the desk's overview to the nearest building, sizes said as the runtime says them; what differs from r3 is in "Amendments as built" J, the decisions are W2-125 to W2-139 |
| `e0e48c6f` | CL5: one building mark, its corners outside the box (I; W2-117 to W2-124); `checks.py` gained `bmark-outside` |
| `a3eea75b` | CL4, CL-P2 and NF: the levels, the overview, the never-outside clamp, the held level, the interiors' rescale and the night rule (H; W2-104 to W2-116); `checks.py` gained `no-outside` and `night-flash`. The table of W2-65 and W2-67 was first taken then |
| `f24af817` | API-B6a and B6b: the last 24 writes. 18 go to the service, `remind`, `audioRemove`, `audioRole` and `audioStarter` are not offered, `sync` and `dispatch` left the client; `MOCKS` is empty. Corrected after two reviews (W2-B6-3, -5, -6). Its follow-ups are closed by API-B7 and, for the loading of `providers/resolve.py`, by `runtime/load_once.py` |
| `2ed669a0` | CW6a: the old city painter is gone (`cityPainter`, `paintFacade`, `facadeHeight`, `paintGround`, the old branches of the dresses, the unused caches and keys of `worldPainter`); no picture of the world changed |
| `1b53c1f3` | CL2c: the furnished patio (`TERRACE`), a path from its opening to the sidewalk, three looks of the small lawns chosen by block and side, `COMPOSE_VERSION` 3 |
| `8eafc40a` | CL2b: five park templates, four garden templates, lakes of 25 shapes, the square's wings (`js/office/city/templates.js`), `COMPOSE_VERSION` 2; night lamps placed without composing their blocks |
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

## What remains

- **A city that shrinks at the overview** first jumps to the new reach and then flies to the new place: the camera is held to its bounds on every frame of a flight, so a flight from outside them would need that rule loosened.
- **The help text of `pending`** (#1391, point 5), with the commands fixture.
- **Sentences that still name a terminal or the computer**, listed with their reason in `test_no_sentence_of_the_page_sends_a_person_to_a_terminal_but_the_listed_ones`: what only the person who looks after the platform does (#1308), the token (#1303), the video lines of the local network.
- **A request's own text** is not shown: no read gives it (the runtime's).
- **The sound library's two lines** of the caption review dialog (`importLine` and `audio_starter`) still name a terminal command (W2-165).
- **The Safari measurement**, by the maintainer at the screen (open Safari on the served measure page), not recorded here as done; it was due before the interface's pull request (W2-50).
- **The private documents:** the amendments to the private docs repository (spec section 14 with REQ-84, plus the CITY-WORLD ones), written as local commits for the maintainer to push; never pushed from a session.
- **The performance table** of the final measurement is in CITY-LOOK H (on `4458728f`); measure again if the interface's code changes.

## Merge conditions, and how each was met

- **W2-67** (72 MB and 146 jobs at the 1/16 fit, accepted on the integration branch only): measured again at the new lowest levels. Jobs are within 60; kept MB is 48 on the desk at dpr 1 and 50 on the phone against 40, left as it is (W2-141).
- **W2-65** (desk dpr 2 cold burst-out against a cached target of 1000): the view is sharp in 747 ms; the table is in CITY-LOOK H.
- **W2-62:** the cold overview meets its targets.
- The targets still missed are listed in CITY-LOOK H and left by W2-141. Report both "view sharp" and "sharp, ring included" (W2-66).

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
- Two tests of `runtime/tests/test_media_recording.py` fail only when run as root, as in a cloud container: `test_a_folder_that_cannot_be_opened_is_not_reported_clean` and `test_the_net_reports_a_folder_it_could_not_clear`.
- A Node-based test that times out at 90 s under load is rerun alone before it is called a failure. Known flaky only under load: `test_router_question_phone.py`, `test_router_question_stale.py`, `test_messaging_typing.py`.
- The checks of `scripts/paint_measure/checks.py` (`half-tile`, `bitmap-upload`, `no-outside`, `night-flash`, `bmark-outside`) must pass. `scripts/paint_measure/measure.py` is the performance driver (see `scripts/paint_measure/README.md`); run it on the final code and put the table in the pull request.
- `python3 scripts/architecture_tables.py --write` is never run by a package.

## Screenshots and browsers

Playwright is `playwright==1.63.0` only, with its pinned headless shell, never the system Chrome and never an unpinned `uv run --with playwright` (the incident in `DECISIONS.md`). Start every server and browser from a context manager and stop it. Wait on a process by PID or by file with a timeout, never `until ! pgrep -f <pattern>` (it matches itself and runs forever).

## Rules

- No download from an unpinned source. A package that needs a download stops and asks.
- Never merge into `main`. The final pull request records every decision and needs the maintainer's yes.
- Never push the private docs repository, never stash, never `--no-verify`, never change git config.
- Commits end with the trailer the session gives; the hook runs in the foreground (allow up to 30 minutes).
- Files are English only; the validator rejects Portuguese diacritics. Use fictional names in fixtures.
- Decide by recommendation only where the maintainer is absent and the decision is reversible; log each as the next `W2-n`. Stop and ask for: migration numbering (Q-14, Q-15), a look the maintainer has not seen that he asked to see first, anything touching `main`.

## Open items to carry into the pull request

- The "decisions open to the maintainer" of W2-20 (the clamp includes the street; wheel, pinch and arrows end a follow; FLOW-3's missing keys) and the ACCORDION gap (a project filter does not pick that project).
- Lamp, tree, pine and hedge are the kit's own pictures at Habblaud's exact boxes; only bench and parasol are Habblaud's pictures (W2-63).
- Unfixed minors named in "Amendments as built": the twin list's avatars redrawn while moving (CL-P2), the cut lamp pool not shown in the gallery (m10, accepted). Since done: the winter yard fallback (`fallbacks.yard()`), labels anchored at `buildingBox`, a building with no facade data found by its box, and Z9's stylesheet assertion.
- Facade bays are not lit from room lights (W2-100). The two benches beyond the approved tables are open to the maintainer's look (W2-96).
- The night pan at level 1 with no graphics card has a frame p95 of 50 ms (H); a cold light tile is not proven under 8 ms (J).
- Backlog, older than or beside this work: the zoom buttons are not disabled at the first and last level; a building's name is not part of its target, so the mark goes when the mouse moves onto it; the paler lawn behind a building at 1/4.
- The ring of tiles after the desk's wheel step out takes 3158 ms at dpr 1, because each 1/2 ground tile is painted from four 1:1 tiles (CITY-LOOK H; W2-141).
- After a jump of several entries in the browser's history, a close can go Back to another route of the page than the parent (W2-140).
- Report to the maintainer: the unpinned downloads of this work (Playwright, in `DECISIONS.md`).

## Later polish (API-B6 review; all still true in the tree after API-B7, read on 2026-12-24)

- L9: on the phone the selects and the director's and sound search's fields are small targets (no stylesheet rule gives them a minimum height; the review read about 22 and 24 px); "Follow the look" sits above its label.
- N1: technical words reach the person: config keys and command names in refusals, 64-digit hashes, slot names such as "beat7".
- N2: the words of a search preview are drawn twice (under the button and as the section's notice); "1 changes" and "2 candidates for 1 slots" come from the service's sentences.
- N3: the sound search field takes 80 characters and the service 60 plain letters, so the limit is learnt by a refusal.
- N4: the credit lines of the sounds' approval, and `already` and `warnings` of a keep's preview, are not drawn.

## What stays with the maintainer

- The Safari measurement.
- Pushes to the private docs repository.
- Any decision listed as "open for the maintainer" in `DECISIONS.md`.
