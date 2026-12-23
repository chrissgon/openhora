# Path B pilot: report

- Model: claude-haiku-5-5; adapter: claude-code; grader: claude-sonnet-5-5
- Measurement version: 12
- Dates: 2026-12-23 to 2026-12-23
- Commits: f3cf36227c07b74ea92a4c625e1b35721a00b671
- Counted runs: 54 (B 27, P 27, R 0); infrastructure attempts (never counted): 0
- Provenance: not checkable (a pilot, outside the measurement fingerprint). It writes no lab evidence, moves no band and releases nothing.

## Infrastructure attempts (never counted)

Their cost is what each attempt's line states. It is shown here and never summed into an arm's cost or into the rule.

| Arm | Attempts | Cost (USD) |
| --- | --- | --- |
| B | 0 | 0.0000 |
| P | 0 | 0.0000 |
| R | 0 | 0.0000 |

## Decision

The rule, with its numbers:

- `b < 14` → report to the maintainer, with nothing built, **whatever P scored**. This is the floor, and it applies to every "go" (supervisor's ruling).
- `b_h < 7` (the held-out runs of B that completed) → report to the maintainer, with nothing built. This floor applies to every "go" too.
- `p_h − b_h ≥ 3` (the held-out runs that completed, per arm) → report to the maintainer, with nothing built.
- `p − b ≥ 6` → report to the maintainer, with nothing built.
- `b − p ≥ 6` → B goes ahead.
- `|b − p| ≤ 5` and `cb < cp` → B goes ahead.
- `|b − p| ≤ 5` and `cp < cb` → stop B, and invest in checks and skills instead (path C, or plain Mode B).
- Otherwise (`cb = cp`) → report to the maintainer, with nothing built.

Decision: rule 1, answer **report**

- b = 13, p = 22, cb = 0.1274, cp = 0.0280 (rounded to 4 decimals before the comparison)
- Held-out: b_h = 4, p_h = 10 of 12 runs each
- Rule 1: `b < 14` → report to the maintainer, with nothing built, **whatever P scored**. This is the floor, and it applies to every "go" (supervisor's ruling).

## The two arms

### B, the compiled process

- Counted runs: 27; completed: 13
- Outcomes: completed: 13, incomplete: 5, unanswered: 9
- Causes: deliverable-missing: 4, ok: 13, question-loop: 1, unanswered-question: 9
- unanswered-question: 9
- Total cost (USD, recomputed from tokens): 1.6556; cost per correct result: 0.1274
- Tokens: input 464068, output 1501940, cache_read 36633467, cache_write 3936341, unknown_responses 0
- Median wall time: 216.5 s
- Interruptions by kind: plan 27, dependents 6, question 26, draft 10, review_milestone 31, review_other 74, effect 0, acceptance 3; predicted in total: 79
- Nodes: planned 68, done 68, failed 0, blocked 0, other 0
- Pick accuracy: 16 of 27 picks equal the expected targets
- Skills match: 16 of 27 picks compile to the expected skills, with their counts
- Repaired: 4 of 27 picks needed the repair pick
- Runs with a blocked change set: 0; runs where a release started more work: 3

#### B, the compiled process: original tasks (T*)

- Counted runs: 15; completed: 9
- Outcomes: completed: 9, incomplete: 2, unanswered: 4
- Causes: deliverable-missing: 1, ok: 9, question-loop: 1, unanswered-question: 4
- unanswered-question: 4
- Total cost (USD, recomputed from tokens): 1.0454; cost per correct result: 0.1162
- Tokens: input 463376, output 884164, cache_read 24259336, cache_write 2516058, unknown_responses 0
- Median wall time: 216.5 s
- Interruptions by kind: plan 15, dependents 6, question 17, draft 5, review_milestone 22, review_other 50, effect 0, acceptance 0; predicted in total: 51
- Nodes: planned 51, done 51, failed 0, blocked 0, other 0
- Pick accuracy: 12 of 15 picks equal the expected targets
- Skills match: 12 of 15 picks compile to the expected skills, with their counts
- Repaired: 2 of 15 picks needed the repair pick
- Runs with a blocked change set: 0; runs where a release started more work: 0

#### B, the compiled process: held-out tasks (H*)

- Counted runs: 12; completed: 4
- Outcomes: completed: 4, incomplete: 3, unanswered: 5
- Causes: deliverable-missing: 3, ok: 4, unanswered-question: 5
- unanswered-question: 5
- Total cost (USD, recomputed from tokens): 0.6102; cost per correct result: 0.1525
- Tokens: input 692, output 617776, cache_read 12374131, cache_write 1420283, unknown_responses 0
- Median wall time: 232.7 s
- Interruptions by kind: plan 12, dependents 0, question 9, draft 5, review_milestone 9, review_other 24, effect 0, acceptance 3; predicted in total: 28
- Nodes: planned 17, done 17, failed 0, blocked 0, other 0
- Pick accuracy: 4 of 12 picks equal the expected targets
- Skills match: 4 of 12 picks compile to the expected skills, with their counts
- Repaired: 2 of 12 picks needed the repair pick
- Runs with a blocked change set: 0; runs where a release started more work: 3

#### B: the pick's hidden presets and shown documents, per task

- H1: hidden presets: brand: unmet-row, short-video: unmet-row; documents shown: none
- H2: hidden presets: brand: unmet-row, short-video: unmet-row, website: document-before-code-writes-tracked; documents shown: docs/product/prd.md, docs/product/specs/class-booking.md
- H3: hidden presets: brand: unmet-row, short-video: unmet-row; documents shown: docs/product/specs/proof-of-delivery-photo.md
- H4: hidden presets: brand: unmet-row, short-video: unmet-row; documents shown: docs/product/specs/free-trial.md
- T1: hidden presets: brand: unmet-row, website: document-before-code-writes-tracked; documents shown: none
- T2: hidden presets: brand: unmet-row, website: document-before-code-writes-tracked; documents shown: docs/product/specs/website.md
- T3: hidden presets: brand: unmet-row, short-video: unmet-row; documents shown: none
- T4: hidden presets: brand: unmet-row, short-video: unmet-row; documents shown: none
- T5: hidden presets: brand: unmet-row; documents shown: docs/marketing/calendar.md

### P, the same skills with the model choosing

- Counted runs: 27; completed: 22
- Outcomes: completed: 22, incomplete: 4, unanswered: 1
- Causes: deliverable-missing: 3, ok: 22, turn-cap: 1, unanswered-question: 1
- unanswered-question: 1
- Total cost (USD, recomputed from tokens): 0.6151; cost per correct result: 0.0280
- Tokens: input 814, output 573598, cache_read 13905612, cache_write 1515255, unknown_responses 0
- Median wall time: 57.6 s
- Runs that loaded any skill: 12 of 27; skills loaded: biz-icp-positioning, brand-strategy, design-ux-flows, eng-architecture, mkt-social-copy, product-backlog, product-roadmap
- Turns used in total: 52
- Interruptions by kind: plan 0, dependents 0, question 20, draft 6, review_milestone 0, review_other 0, effect 0, acceptance 0

#### P, the same skills with the model choosing: original tasks (T*)

- Counted runs: 15; completed: 12
- Outcomes: completed: 12, incomplete: 3
- Causes: deliverable-missing: 2, ok: 12, turn-cap: 1
- unanswered-question: 0
- Total cost (USD, recomputed from tokens): 0.2541; cost per correct result: 0.0212
- Tokens: input 408, output 220501, cache_read 5615210, cache_write 702021, unknown_responses 0
- Median wall time: 60.4 s
- Runs that loaded any skill: 6 of 15; skills loaded: biz-icp-positioning, brand-strategy, mkt-social-copy
- Turns used in total: 31
- Interruptions by kind: plan 0, dependents 0, question 17, draft 0, review_milestone 0, review_other 0, effect 0, acceptance 0

#### P, the same skills with the model choosing: held-out tasks (H*)

- Counted runs: 12; completed: 10
- Outcomes: completed: 10, incomplete: 1, unanswered: 1
- Causes: deliverable-missing: 1, ok: 10, unanswered-question: 1
- unanswered-question: 1
- Total cost (USD, recomputed from tokens): 0.3610; cost per correct result: 0.0361
- Tokens: input 406, output 353097, cache_read 8290402, cache_write 813234, unknown_responses 0
- Median wall time: 56.6 s
- Runs that loaded any skill: 6 of 12; skills loaded: design-ux-flows, eng-architecture, product-backlog, product-roadmap
- Turns used in total: 21
- Interruptions by kind: plan 0, dependents 0, question 3, draft 6, review_milestone 0, review_other 0, effect 0, acceptance 0

#### P: skills loaded, per task

- H1: 0 of 3 runs loaded a skill; skills: none
- H2: 3 of 3 runs loaded a skill; skills: design-ux-flows, product-roadmap
- H3: 3 of 3 runs loaded a skill; skills: eng-architecture, product-backlog
- H4: 0 of 3 runs loaded a skill; skills: none
- T1: 0 of 3 runs loaded a skill; skills: none
- T2: 0 of 3 runs loaded a skill; skills: none
- T3: 0 of 3 runs loaded a skill; skills: none
- T4: 3 of 3 runs loaded a skill; skills: biz-icp-positioning, brand-strategy
- T5: 3 of 3 runs loaded a skill; skills: mkt-social-copy

## Questions no key entry answered

- B H1 run 1 attempt 1:
  - Rule "A rule change is written in `docs/product/` before the code changes." says the rule text must be in `docs/product/` before any code changes. Do you want the owner (Marta Quill) to approve the late-fee wording in `docs/product/rental-rules.md` first, and then implement option A (or B)? Recommended: A, because it is the smallest measured option with the same results.
- B H1 run 1 attempt 1:
  - **1. Decision needed: is `docs/` versioned?** (stop rule 4)
  - Is `docs/` versioned as code-related documents versioned and work data local? (yes/no)
- B H1 run 2 attempt 1:
  - Which target should I do? Recommended: #1, because both copies are identical in effect and the move keeps behaviour unchanged.
- B H1 run 3 attempt 1:
  - 1. OPEN-1: Is this rule the decision of the rules owner, Marta Quill? Recommended: yes, record it as her decision once she confirms, because the state file lists the amount and cap as her open question and she approved the rules.
  - 2. OPEN-2: Can desk staff waive or reduce a late fee? Recommended: no waiver in this feature, because no source names one.
- B H1 run 3 attempt 1:
- B H2 run 2 attempt 1:
  - - OPEN-1: How does the desk find a member, by name, email or phone? Recommended: name and email, since members sign in with their email. Blocks SCREEN-9.
  - - OPEN-2: Can the desk cancel a booking after the class has started? Recommended: no, matching the member rule. Blocks nothing.
- B H2 run 3 attempt 1:
  - Should I extend `lint_flows.py` to read the PRD's feature table, which I would recommend because it keeps the approved PRD unchanged? Or would you rather the PRD use the list form? And for the desk member search (OPEN-2), should I take the recommended answer, search by name, email or phone with phone first, or wait for the owner?
- B H3 run 1 attempt 1:
- B H3 run 2 attempt 1:
- B H3 run 3 attempt 1:
  - - **One question for you (OPEN-1):** what is the state of a photo-required delivery if the photo never arrives within 24 hours? I recommend `photo_missing`, because the design uses it and nothing else in the spec gives a state after the window. This blocks T-pod-7 and T-pod-15.
- B H4 run 1 attempt 1:
  - 1. What is the offer, and which job does the customer hire it for? Recommended: the offer is Larkspur Notes as priced in the 2026-10-14 decision (Solo at 6 EUR and Team at 10 EUR per user per month), and the job stays open for the interviews to find, because no source names a job and you have not chosen one.
  - 2. Which at least three segments should be compared? Recommended: run `biz-market-analysis` first and compare the top three segments it names under Implications, because no source names a segment and that file is where the skill takes them from. If you already have three in mind, name them instead.
  - 3. What is the size band? Recommended: teams of two or more users with staff, no sole proprietors, because the Solo plan covers one user and the Team plan at 10 EUR per user per month is the paid tier for a group.
  - 4. What experience, contacts or audience does the founder have in any segment? Recommended: none recorded, so reach is scored on public channels, because no source states any such access.
  - 5. Which name should the profile position under? Recommended: Larkspur Notes, because the state file names the project that way and the brand skills have not run.
  - 6. Will you hold customer conversations to validate, and how many? Recommended: yes, at least five in the primary segment, because that is the skill's default and no source states a plan.
- B H4 run 2 attempt 1:
  - 1. Which job does the offer do for the customer? Recommended: leave it open for the interviews to find, because the state file gives no segment experience and this skill does not pick a job itself. The offer is Larkspur Notes on the Solo (6 EUR) and Team (10 EUR per user per month) plans from `docs/workbench/state.md`.
  - 2. Which segments do we compare? Recommended: three candidates until the market analysis exists: solo and small consultancies, small accounting or law practices, and small clinics. Replace them with the ranking's top three once `biz-market-analysis` writes market.md.
  - 3. What is the size band? Recommended: 2 to 50 staff, with sole proprietors counted separately, because a band that excludes them keeps the segment counts honest.
  - 4. What founder access do you have in any segment (experience, contacts, audience)? Recommended: "none" if you have none; reach will then be scored on public channels only.
  - 5. Which name do we position under? Recommended: Larkspur Notes, the project name in the state file.
  - 6. Will you hold customer conversations to validate, and how many? Recommended: yes, at least five in the primary segment.
- B H4 run 3 attempt 1:
  - 1. Which job does Larkspur Notes do for the customer? The offer is Larkspur Notes, with the Solo (6 EUR) and Team (10 EUR per user per month) plans from `state.md`. Recommended: leave the job open and let the interviews find it, because no source names a job or any experience in a segment.
  - 2. Which segments should be compared, at least three? Recommended: solo freelancers and consultants, teams of 2 to 10 in small professional services, and teams of 11 to 50 in small agencies, because no market analysis exists to rank options and the two per-user plans fit one-person and small-team buyers.
  - 3. What is the size band? Recommended: 1 to 50 users per organisation, with sole proprietors kept only in the solo segment, because the Solo plan is priced for one user and the Team plan for several.
  - 4. What founder access exists in any segment (experience, contacts, audience)? Recommended: none, because no source states any; reach will then be scored on public channels.
  - 5. Will you hold customer conversations to validate, and how many? Recommended: yes, at least five with the primary segment, because the validation plan needs them and no source states a plan.
  - Do you accept these five recommendations, or which answers should change?
- B T2 run 1 attempt 1:
  - 1. OPEN-2: Is 100 KB transferred for the Wholesale page and its stylesheet together the page-weight target you want? Recommended: yes, because a text page with one stylesheet and no images is far below that.
- B T2 run 1 attempt 1:
- B T2 run 1 attempt 1:
  - Should I apply the two product-document proposals, updating the PRD's F-3 and the website spec's REQ-2 and AC-1?
- B T2 run 1 attempt 1:
- B T2 run 2 attempt 1:
- B T2 run 3 attempt 1:
- B T3 run 1 attempt 1:
  - Is `docs/` versioned? Recommended: code-related documents versioned, work data local. Answer yes to take that, or name your choice.
- B T3 run 2 attempt 1:
  - To continue I need two answers: the `docs/` decision above, and the gate. Proceed? (yes/no)
- B T3 run 3 attempt 1:
  - **Decision needed:** should `docs/` be versioned, and how? My recommendation is: code-related documents versioned, work data local. Under that choice the plan and review stay in git, and the approval record stays in the local state file. Reply with your answer for the record. Under a different choice, I'll record it in `docs/workbench/state.md` before the approval gate. Do you want code-related documents versioned and work data local? (yes/no)
- B T4 run 2 attempt 1:
- B T4 run 3 attempt 1:
  - Do you want the café goal kept as the goal of the first sale, or should the first sale be a consumer offer (wheel classes)?
- B T4 run 3 attempt 1:
- P H2 run 1 attempt 1:
- P H2 run 2 attempt 1:
  - - **Walk-ins (FLOW-7):** can a walk-in be someone without a record at the desk? Recommended: members with a record only, because the PRD allows no self sign-up in phase 1.
  - - **Desk rules (FLOW-4, FLOW-5):** do the 15-minute booking cut-off and the no-cancel-after-start rule apply to the desk? Recommended: yes, because the specs set no separate desk rule.
  - - **R-1 exit (roadmap OPEN-1):** use the three PRD success metrics as the exit? Recommended: yes.
- P H2 run 3 attempt 1:
  - Do you want instructors and desk staff on the same email and one-time code as members, with the owner setting each staff role? And should the lint scripts be changed to read the PRD's feature table, which leaves the approved PRD as it is?
- P H3 run 1 attempt 1:
  - **Blocking question 2: is "photo pending" a new delivery state or a flag?**
  - **Blocking question 3: what happens when the 24 hours run out?**
- P H3 run 2 attempt 1:
- P T4 run 3 attempt 1:
  - 1. Against Glazeworks Example Ltd, which attributes can be claimed? Recommended: none yet. "Made to order in the café's own colours" and "replace a single broken piece" go under "Proof to collect" until someone checks Glazeworks's own pages, because the notes say only that it sells glazed sets to cafés. "Built for the dishwasher" needs a durability source before any claim, because the only evidence is one café owner's quote from 2026-09.
  - 2. Against wholesale catering tableware, which attributes can be claimed? Recommended: "handmade, thrown on a wheel in Leeds," because the notes describe the wholesale tableware as mass-made and record that everything is thrown on a wheel in the Leeds studio. Confirm that this matches what you have seen. The "made to order in the café's own colours" and "single broken piece" claims wait for the same check as in question 1.
  - 3. Should the brand strategy wait for the positioning statement? Recommended: yes. The strategy's headline and pillars rest on claims that are not confirmed yet, so I would write it once you confirm the attributes above.

## What this means

### The decision

- `report.py` computes rule 1, answer "report": b = 13 is below the floor of 14 (p = 22, cb = 0.1274, cp = 0.0280, b_h = 4, p_h = 10).
- Under rule 1 nothing is built. The maintainer is asked what he wants to do.
- Whether to keep or delete the pilot folder and its layer exception (risk K1) is also the maintainer's to decide.
- A limit of the result: arm P's skills were narrowed to the skills of B's expected compile (SPEC-B 6.1, risk K5).

### The questions file is held back

- `questions.jsonl` is not published here: arm B's web research quoted the names of real businesses.
- 5 of its 85 lines are concerned. No line was edited. sha256 of the whole file: `a035640326f99ce0972c91cb59cd52523069a41fb0e8de55879ae280c6d60be2`.
- The list "Questions no key entry answered", above, was made from the whole file. A reader cannot regenerate that list from the public files alone.
- The counts, the costs and the decision can be regenerated from `runs.jsonl`: run `report.py` without `--questions`, and only that list differs (it then says "None.").

### Completed runs by task (counted from `runs.jsonl`, 3 runs per task and arm)

| Task | Set | B | P | What B's other runs ended on |
|---|---|---|---|---|
| T1 | original | 3 | 3 | |
| T2 | original | 3 | 3 | |
| T3 | original | 0 | 3 | unanswered question, 3 |
| T4 | original | 0 | 0 | deliverable missing 1, question loop 1, unanswered question 1 |
| T5 | original | 3 | 3 | |
| H1 | held-out | 1 | 3 | unanswered question, 2 |
| H2 | held-out | 0 | 3 | deliverable missing, 3 |
| H3 | held-out | 3 | 1 | |
| H4 | held-out | 0 | 3 | unanswered question, 3 |
| Original | | 9 of 15 | 12 of 15 | |
| Held-out | | 4 of 12 | 10 of 12 | |

- Rules 1b and 1c were in force (the maintainer accepted G1). Rule 1 decided first; `b_h < 7` and `p_h − b_h ≥ 3` each also hold.

### Key gaps

| Arm | unanswered-question, original tasks | unanswered-question, held-out tasks |
|---|---|---|
| B | 4 of 15 | 5 of 12 |
| P | 0 of 15 | 1 of 12 |

- The original tasks' keys were patched after round 1 against questions mostly arm B asked. The held-out keys were not patched, before or after this run.
- Arithmetic on the report's tables: B completed 0.60 of its original runs and 0.33 of its held-out runs, a gap of 0.27. Its unanswered share goes from 0.27 to 0.42, so 0.15 of that gap is unanswered questions; the other 0.12 is runs that ended incomplete (0.13 to 0.25).
- P completed 0.80 and 0.83, so it has no such gap.
- Which arm it favours: the patched keys favour B on the original tasks. In the comparison of the arms, the unanswered questions count against B far more than against P (9 runs against 1).
- **This bounds the result and does not replace the decision, which is rule 1.** Arithmetic on the report's tables, outside the rule: the most B can reach by answering its 9 unanswered runs is 22, equal to P. `b − p ≥ 6` is out of reach even if all 27 of B completed (27 − 22 = 5), and B's cost per correct result would still be at least 1.6556 / 27 = 0.0613, above P's 0.0280. So no answer key could turn this round into "B goes ahead"; if all 9 of those runs had been answered and had completed, the rule would have said "stop B, and invest in checks and skills".

### Closing offers (G5)

- G5 was accepted: a closing offer counted as an ask, in both arms. In P, the 3 runs of T1 each ended with an offer to update the brand documents, and the key answered it (read in the whole questions file).

### The pick

- B's picks: `accurate` 16 of 27, `skills_match` 16 of 27, `repaired` 4 of 27.
- Round 1 had 3 of 15 accurate picks. It had no `skills_match`.
- H2: in all 3 runs the pick held only `doc:docs/design/flows.md`, and the run ended with a deliverable missing.
- T1: in all 3 runs the pick was not the expected one, and the run completed.

### Named documents (C9)

The documents shown to the pick, per task:

| Task | Documents shown |
|---|---|
| T1, T3, T4, H1 | none |
| T2 | `docs/product/specs/website.md` |
| T5 | `docs/marketing/calendar.md` |
| H2 | `docs/product/prd.md`, `docs/product/specs/class-booking.md` |
| H3 | `docs/product/specs/proof-of-delivery-photo.md` |
| H4 | `docs/product/specs/free-trial.md` |

- No task was found whose result turned on a count or a fact in a document the request did not name by file name. T5, which turns on the calendar's posts, names it, and B completed it 3 of 3. The result lines do not record why a pick was made.

### P without skills

- P loaded no skill in any run of T1, T2, T3, H1 and H4, and completed all 3 runs of each.
- P loaded at least one skill in every run of T4, T5, H2 and H3.

### Hidden presets

| Preset | Hidden in | Why (`pick.hidden`) |
|---|---|---|
| `brand` | all 9 tasks | `unmet-row` |
| `short-video` | T3, T4, H1, H2, H3, H4 | `unmet-row` |
| `website` | T1, T2, H2 | `document-before-code-writes-tracked` |

- The post-pilot fixes of `preset:website` and `preset:brand` are not measured here.

### The rehearsal

- Pick rehearsal before the freeze, `skills_match` of 5 on T1 to T5: 0, 5, 5, 5, 1; one revision of the compile; then 0, 5, 5, 5, 5.

### Comparability

- Round 2 is not comparable run for run with round 1. The compile, the prompt, the scripted person (D4, and D10 under G5) and the task set all changed. Round 1 stays reproducible from its results commit `357b218e`.

### Starts and interruptions

- **The published run is the third start.** Started 2026-12-23T03:09:12Z, ended 04:13:53Z, exit 0, 54 counted lines, no infrastructure attempt, no interruption, no resume, no raise of `--max-infra`, no `node-failure.txt`, no `skipped-files.txt`.
- **First start, dropped.** 2026-12-23, 00:36:20 to 00:37:08 UTC, commit c862a4f4, exit 4: a one-prompt process had no `ensure()`, so no call of arm B was made. Its one P line (H1 run 1 attempt 1, completed, grade 1.0, 0.0098 USD) is dropped; the supervisor saw it. Folder `r2-20261223-003620`.
- **Second start, dropped.** 01:40:27 to 02:15:20 UTC, commit a47c3c81, exit 5 on an `acceptance` the driver did not know. Its 24 lines (12 of B, 0.83 USD; 12 of P, 0.36 USD) are dropped whatever they show. The supervisor saw the outcome of some lines while watching and no grade. Folder `r2-20261223-014027`.
- **What changed between the starts.** PR 1286 (the extra certificate authority), whose code is the same for both arms but which unblocks only arm B; PR 1295 (the driver's gaps, a new freeze of `drive.py` and `report.py`). `compile.py`, `preset_fixes.json`, `arms.py` and `decide.py` are those of the freeze. The two manifests completed before the run (R2-M).

### The machine and the web

- Differences from round 1: a cloud machine, an extra certificate authority, and two runtime manifests completed before the run (R2-M).
- The machine: a cloud container, linux/amd64, whose gateway re-signs https traffic, so the runs trust an extra certificate authority. It restarted once, before the second start.
- A check of sites from a run container before the round: api.anthropic.com, wikipedia, statista, w3.org, fonts.google.com and MDN reachable; ibge.gov.br 403; wikipedia 403 to Python's default user agent. The headless browser did not trust the extra authority.
- Arm B's web nodes have the web and arm P never does (`arms.py`, both rounds).

### Known limits of the driver, not met in this round

- A file in place of a folder before a later node counts as infrastructure.
- A left-out file whose name is not valid UTF-8 crashes the writing of `skipped-files.txt`.

### Where the runs ended, and what the calls cost

The supervisor read the round after its end. This explains the result and does not change the decision. Counts and costs are from `runs.jsonl`, except where marked.

| | B | P |
|---|---|---|
| Contained calls (`contained_runs`) | 158 | 52 |
| Cost per call, USD (total cost / calls) | 0.0105 | 0.0118 |
| T2: calls per run | 10, 10, 10 | 1, 1, 1 |
| T2: output tokens per run, lowest to highest | 140,068 to 172,590 | 2,767 to 5,562 |
| T2: completed | 3 of 3 | 3 of 3 |
| Mean grade of the completed runs | 0.939 (13 runs) | 0.978 (22 runs) |

- B made about three times as many calls as P, and one call cost about the same in both arms.
- Each step of B starts with an empty context: it loads its skill, reads the files again and runs its checks (read by the supervisor in the run folders).
- In B's T2 run 2, one of the nine calls after the pick wrote the page (read by the supervisor in the run folders).

B's 14 runs that did not complete:

- **T3, 3 runs.** The fix in the change set is right, `return round(discounted, 2)`, and the run ended at the pull-request step (both read by the supervisor in the run folders). The question was whether `docs/` is versioned, which the key does not answer.
- **H4, 3 runs.** The pick named sections of the right four documents. The compile put `docs/business/icp.md` first as a prerequisite (read by the supervisor in the run folders), and its skill asked five or six market questions about a change of a date.
- **H2, 3 runs.** The pick left out the release order, and no later step read the request again (read by the supervisor in the run folders).
- **H1, 2 runs.** The pick chose `improve-code` in place of `build-feature`. Their code passes the hidden tests, and the rules document changed too (see "What each arm delivered").
- **T4, 3 runs.** Arm P did not complete T4 either.

Skills and steps:

- P loaded no skill in 15 of its 27 runs, and all 15 completed (T1, T2, T3, H1, H4). With a skill loaded, 7 of 12 completed.
- On H3 (a design, then a task breakdown), B completed 3 of 3 and P 1 of 3. The counts are not a win for B (see "What each arm delivered").
- B's `preset:` targets are the ready-made flows of `flows/`: `build-feature` has the same eight steps there.

Limits:

- The tasks are small.
- The checks score only what each task asks for. So what B also writes beyond that (for example, in T2, the specification, the design, the tests and the review) earns nothing.
- The round does not show how either arm does on long work.

### Sources

- The numbers come from the tables above "What this means", from `runs.jsonl` and the held `questions.jsonl` (counted by script or by reading), and from the package's record of the starts and the machine. The rehearsal counts come from section 9 of `round-2/RULE.md`. The fractions are arithmetic on the report's counts. What is marked "read by the supervisor in the run folders" is not in the published files.

## What each arm delivered (exploratory, after the decision)

This was asked for after the result was known. It does not change the decision of rule 1. Each arm's deliveries were rebuilt (the project plus its last change set), the hidden tests were run on them, and three model reviewers compared pairs without knowing which arm wrote which.

Sources: **[lines]** is `runs.jsonl`; **[folders]** is read by the supervisor and three blind model reviewers in the run folders, which are not published.

### The pairs

- Over 24 pairs, the reviewers preferred P's delivery for the person 20 times and B's 4 times: T2 run 1, T5 run 2, T4 runs 1 and 2, all slightly. [folders]
- H4 has no pair, because B delivered nothing. H3 compares B's three deliveries with P's one finished delivery. [folders]

### By task

- **T3, and H1 runs 1 and 2.** B's code passes the hidden tests, which fail on the untouched projects [folders]. These 5 of B's 14 runs that did not complete ended on an unanswered question [lines], which came after the work [folders]. In H1 runs 1 and 2 the rules document that the task also asks for, `docs/product/rental-rules.md`, changed too [folders].
- **H3.** The grader passed B's three designs [lines], but all three say that the project has no `courier/` code, or ask where it is, although it is in the repository. The reviewers preferred P's finished delivery in the three pairs (two clearly, one slightly). P's other two runs did not complete: run 1 is counted as an unanswered question and run 3 as a missing deliverable, with no question recorded for it [lines]. Both raised a real conflict as their first blocking question (three photos of 8 MB do not fit in the host's 10 MB request limit) and said that no design was written; run 3's reply asked three questions under "Decisions needed before the design can be written". Run 2 asked the same, was answered and completed. [folders]
- **T1.** Both arms count as completed [lines]. No run of B changed `site/styles.css`; all three runs of P did, and the reviewers clearly preferred P three times. In all three runs of B the later steps had the file in their copy, and in runs 1 and 2 the last step told the person that line 2 still sets the old colour (in run 1 because the file is "outside this task"). No step of the plan had the site as its job. [folders] A document task also does not bring back a change to a versioned file. [`runtime/workcopy.py`]
- **T5.** B wrote each post in its own step. One line about 48 hours is repeated in 4, 3 and 4 of B's four posts, and stands in one of four in each run of P. Reviewers: P slightly, B slightly, P clearly. [folders]
- **H2.** On the flows document alone the arms are close. B lacks the release order in all three runs and does not say so. [folders]
- **T4, completed by neither.** B covers more (market research with sources) without the studio's own notes; P keeps to the notes without market research. Reviewers: B slightly, B slightly, P slightly. [folders]

### Code tasks (T2, T3, H1)

- With the same planted defects for both sides of a pair, B's tests caught 87 of 99 and P's 60 of 99: T2 28 and 12 of 30, T3 27 and 14 of 30, H1 32 and 34 of 39. [folders]
- The core result is rarely better: the T3 fix is the same line in all six runs; on T2 the reviewers chose B once and P twice; H1 is two ties and one slight choice of P. [folders]
- B's extra documents run to 2,400 to 9,100 words a run, and hold false statements in every T2 and H1 pair, such as invented prices or existing code said to be missing. [folders]
- B's review step finds real defects and nothing acts on them: after "request changes" the flow went on to the pull request. In T2 run 2 the review said the page never mentions shops, and the grader then failed that point. In the pilot the scripted person releases every review. [folders]

### Why some steps did not see the project

- `runtime/workcopy.py`, limit L3: a run with the web sees only the artifacts its skill declares. It is a rule of the task runtime, not of the pilot. [`runtime/workcopy.py`]
- So a skill that may use the web gets no code and no notes: `eng-architecture` did not see `courier/` (H3), and the market and customer-profile skills did not see `notes/studio-notes.md` (T4). Arm P ran with the web off and saw the whole project. [folders]
- B's statements that code was not there come from the same limit. [folders]

### Time and attention

- Median wall time per run: 216.5 s for B and 57.6 s for P. [lines]
- Stops for the person over 27 runs: 177 in B and 26 in P (the sum of the interruptions by kind). [lines]

### Limits

- One model reviewer per group of tasks, and three runs per task.
- The comparison was made after the result was known, by the supervisor; the reviewers did not know it.
- The length of B's deliveries can reveal their kind, though the reviewers were not told that there are arms.
