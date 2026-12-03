# Report of the delegation pilot (DLG-P, issue #1090)

Status: **indicative result**. It is not a measurement and it carries no confidence bound.

The question of issue #1090: does the delegated process (a strong-model session, a written brief, a cheap executor, a review by another model) cost less than the strong model doing the whole task itself, without losing quality?

Short answer, on these fixtures: the hidden tests passed in every round of both arms, and the delegated process cost more. In the 4 rounds where arm B delegated, a round cost 5.2 to 16.0 times the arm A round of the same fixture and round number (5.0 to 13.9 times with the 1-hour cache writes at their real price, section 4). On f3, arm B asked about the open decision before writing code in 3 of 3 rounds, and arm A chose by itself in 3 of 3 (section 4). Larger tasks were not measured, so this report cannot say where, or whether, delegation starts to pay.

This report is published whether arm B won or not (principle 10 of `AGENTS.md`). Whether DLG goes to main, and in what form, is the maintainer's decision after reading this report.

## 1. Limits of the data

Read these before any number.

- Three small synthetic fixtures (Python, standard library, fictional names): f1 a bug with a failing test, f2 a symptom in one module with the cause in another, f3 a small feature with one open decision.
- Three rounds per fixture and arm, nine rounds per arm and pass. Three rounds do not make the cost ratio stable. Every range below is the extremes of three, not an interval.
- Arm B delegated in 4 of its 9 rounds (f2 in 3 of 3, f3 in 1 of 3, f1 in 0 of 3). The delegated reading rests on 4 rounds.
- The break-even in section 6 (about 5 to 7 times the f3 fixture; 4 to 7 times is a lower bound) is an estimate from these rounds. It was not measured.
- Model: `claude-opus-5-5` for the session in both arms (the strong model). Arm B subagents ran on the models the lines show in `usage` (Haiku 5.5 for the implementer, Sonnet 5.5 for the reviewer). Adapter: Claude Code. All rounds ran on 2026-12-03 in a cloud VM. Every line has the same price table hash and pilot version 1.
- The passes, the adapter version in the lines and the runner commit of each are in section 2.
- Order: each arm of the second pass ran as one block, A2 first and then B2, each in the seeded order of its own nine cells, one round at a time. A2 ran from about 20:47 to 20:52 UTC and B2 from about 20:52 to 21:18 UTC. The spec's 18-round interleaving, meant to keep the time of day from lining up with an arm, was not used.
- Differences between the arms that are not the process under test: arm A had no project name and no instruction block, git author `pilot@example.invalid` in A1 only (A2 and B2 both commit as `dev@example.invalid`), and the depth variable unset (it did not matter: arm A spawned 0 subagents in 9 rounds). Arm B had the project name `project`, git author `dev@example.invalid`, the depth variable at the VM default (1), and a private copy of the workbench without `evals/pilots/`. The scope of the scorer was widened after A1 (source file plus `tests/`), and the 9 A1 lines were rescored with the same scorer.
- The allowed-tools list was widened after the first arm B round (the walker, the brief checker, the model picker, the evidence recorder, the skill scripts, two read rules, and in A2 and B2 the reproduction script). Arm A ran A1 with the older list. The additions do nothing in arm A.
- Cost is recomputed from usage and `runtime/prices.json`, never from the harness's own number. The lines price the 5-minute and the 1-hour cache writes both at the table's one cache-write price (OPEN-2). The provider's 1-hour price is twice the base input price ($8 against $5 for the strong model). An earlier note in `PROTOCOL.md` said this understates a round by under $0.05 (since corrected); that holds for neither arm on f3 (0.06 to 0.07 USD in A1 and A2). Section 4 shows every A2 and B2 round recomputed with the 1-hour writes at the provider's 1-hour price (Opus 8 USD per million; Sonnet and Haiku made no 1-hour writes in any line, so only the strong model's cost changes): it adds 0.04 to 0.07 USD to an A2 round and 0.05 to 0.31 USD to a B2 round (0.25 to 0.31 in the four delegated rounds). A later correction of Sonnet 5.5's cache-read price (0.20 to 0.10 USD per million, same source, 2026-12-03) lowers the Sonnet cost of B2 f2/1, f2/2, f2/3 and f3/1 by under 0.01 USD a round and is not in the tables. The correction of the price table goes in a separate pull request; the published lines are not edited.
- `runtime/prices.json` has no prompt-size price tier for Haiku. A request with a prompt over 100,000 tokens pays more than the table's price. No Haiku request in these rounds reached that tier: the largest Haiku prompt (input, cache read and cache write of one message) was 46,742 tokens, in B2 f2/1.
- The `session_model` field of the B2 line for f2/1 reads `claude-haiku-5-5`. The main session of that round ran on the strong model: its transcript has 40 assistant messages (unique message ids), all from `claude-opus-5-5`; the three subagent transcripts have 2 messages from `claude-sonnet-5-5` and 34 and 13 from `claude-haiku-5-5`. The runner takes the field from the model with the most output tokens over all transcripts, subagents included (Haiku 32,247 against Opus 24,590 in that round). The line is not edited; the right value is `claude-opus-5-5`. The defect is issue #1121. It is the only affected line in the five published files, and the field is not used in any figure here.
- The `stopped` field is `false` in every f3 line of every pass. For arm B that does not match what the session did. Section 4 gives the right reading; the defect is issue #1120.
- One F1 trial round before A1 was not recorded. The budget was 5 USD per call. No round needed an intervention (`interventions` is 0 in all lines; the harness is headless, so a command that needs approval is denied, not asked).
- Verified: every line's `cost_usd` reproduces from its `usage` and the price file the lines name by `prices_sha256` (84fb06ff..., commit 462c050e; the current `runtime/prices.json` prices 1-hour writes and Sonnet 5.5 cache reads differently); the published lines are byte-identical to the runner's output and were not edited; the per-fixture figures, the 1-hour table, the two readings, the cost split and the denial counts were recomputed by an independent reviewer from the lines and the transcripts; the f3 first turns and quotes were checked in the transcripts; all 14 subagent transcripts of the four delegated B2 rounds hold the SubagentStart context.
- Not verified (issue #1090 section 10 and the notes): that three rounds are enough for a stable ratio; other models for the session or the executor; other task sizes; real projects; other harnesses; whether the harness's `--allowedTools` rules match a command the way the probe on 2.1.335 suggested for other spellings (the probes were not rerun); the split of cost between the parts of arm B in a round (section 5 attributes cost by the tool a message calls, an approximation); that every B2 denial was recovered (inferred from the hidden tests passing, not traced call by call); the runner commits of pre-adjust lines 1 and 2; and the effect of any change proposed in sections 7 and 8, since none was run.

## 2. The passes

| Pass | File (in `results/`) | Rounds | Adapter version in the lines | Runner commit | What changed before it | Used in the comparison |
|---|---|---|---|---|---|---|
| A1 | `rounds.jsonl` | 9 | 2.1.335 | the commit that added the lines and the runner (#1100, `d4e1f646`); `PROTOCOL.md` names no other | first arm A pass, before the scope widening and the allowed-list change | No. Kept and published. A2 replaced it so both arms run on the same runner. Its costs are close to A2 (section 4) |
| B1 | `b1-rounds.jsonl` | 5 (f2/1, f3/1, f3/2, f2/2, f2/3) | 2.1.335 | `a3303659` | core-orchestrator 6.0.0, with the route-stop defect | No. The maintainer stopped it after f2/3. Used for design findings and as a second reading of arm B |
| Pre-adjust 1 | `pre-adjust-rounds.jsonl`, line 1 | 1 (f2/1) | 2.1.335 | before `a3303659`, not named in the notes | first arm B round, with the first allowed list: the walker was blocked | No. The session did the work alone; it does not test delegation |
| Pre-adjust 2 | line 2 | 1 (f2/1) | 2.1.335 | after #1104, not named in the notes | read rule added; the session hook (#1106) not yet merged | No. Read of the private copy and `WORKBENCH_ROOT` were not available; the session stopped by Stop rule 6 and asked for the path |
| Pre-adjust 3 | line 3 | 1 (f2/1) | 2.1.335 | `422245f0` | core-orchestrator 7.0.0 | No. The reproduction script was denied, the cause stayed unconfirmed, the flow stopped before the delegated step |
| A2 | `a2-rounds.jsonl` | 9 | 2.1.336 | `d17f896f` | the reproduction script allowed in both arms | Yes |
| B2 | `b2-rounds.jsonl` | 9 | 2.1.336 | `d17f896f` | same | Yes |

The B1 round f2/1 (at `a3303659`) was counted by the maintainer as an arm B result, so it is in `b1-rounds.jsonl` and not in the pre-adjust file. The three pre-adjust lines are all f2 round 1. The decision notes are `docs/decisions/2026-12-03-dlgp-p5-arm-b-runner.md` and `docs/decisions/2026-12-03-dlg-orchestrator-runs-walker.md`.

The 9 cells of one arm run in the order given by seed 20261203: f2/1, f3/1, f3/2, f2/2, f2/3, f3/3, f1/2, f1/1, f1/3. A2 and B2 ran one round at a time.

## 3. What the numbers are

All figures come from the published lines, from a recomputation of the lines' `usage` with the 1-hour cache-write price (section 4), or from the cost-split script (section 5). A ratio B/A is the cost of the arm B round divided by the cost of the arm A round of the same fixture and round number, or the ratio of the means where it says so. "Delegated" means the walker ran, a brief was written and checked, and an implementer was started (4 rounds of B2: f2/1, f2/2, f2/3, f3/1).

## 4. Results, A2 against B2

### Cost up front

An arm A round cost 0.09 to 0.29 USD. The first delegated arm B round (f2/1) cost 1.69 USD. The delegated arm B rounds cost 1.52 to 1.99 USD.

| Fixture | A2 cost, mean [min-max] USD | B2 cost, mean [min-max] USD | Ratio B/A, ratio of means (per-round band) |
|---|---|---|---|
| f1 | 0.095 [0.094-0.097] | 0.125 [0.115-0.133] | 1.3 (1.22-1.37) |
| f2 | 0.135 [0.123-0.141] | 1.885 [1.690-1.992] | 14.0 (12.0-16.0) |
| f3 | 0.286 [0.278-0.292] | 0.803 [0.418-1.518] | 2.8 (1.5-5.2) |
| all 9 rounds | 0.172 [0.094-0.292] | 0.938 [0.115-1.992] | 5.5 |

A1 cost, for comparison: f1 0.094, f2 0.135, f3 0.278 USD (means). A1 and A2 agree to within 0.01 USD.

### Cost with the 1-hour cache writes at their real price

The lines price every cache write at the 5-minute price. Recomputed from each line's `usage`, with the 1-hour writes at the provider's 1-hour price (Opus 8 USD per million tokens; only the strong model made 1-hour writes) and everything else unchanged. The recomputation with the table's price reproduces every line's `cost_usd`.

| Round | A2 as published | A2 at the 1-hour price | B2 as published | B2 at the 1-hour price | B−A as published | B−A at the 1-hour price | B/A as published | B/A at the 1-hour price |
|---|---|---|---|---|---|---|---|---|
| f1/1 | 0.095 | 0.131 | 0.115 | 0.167 | 0.021 | 0.035 | 1.2 | 1.3 |
| f1/2 | 0.097 | 0.135 | 0.133 | 0.185 | 0.036 | 0.051 | 1.4 | 1.4 |
| f1/3 | 0.094 | 0.130 | 0.126 | 0.179 | 0.033 | 0.049 | 1.4 | 1.4 |
| f2/1 | 0.141 | 0.183 | 1.690 | 1.984 | 1.549 | 1.801 | 12.0 | 10.8 |
| f2/2 | 0.141 | 0.181 | 1.992 | 2.303 | 1.851 | 2.122 | 14.1 | 12.7 |
| f2/3 | 0.123 | 0.163 | 1.973 | 2.265 | 1.850 | 2.102 | 16.0 | 13.9 |
| f3/1 | 0.292 | 0.355 | 1.518 | 1.769 | 1.226 | 1.414 | 5.2 | 5.0 |
| f3/2 | 0.289 | 0.354 | 0.474 | 0.603 | 0.185 | 0.249 | 1.6 | 1.7 |
| f3/3 | 0.278 | 0.337 | 0.418 | 0.537 | 0.140 | 0.199 | 1.5 | 1.6 |
| mean f1 | 0.095 | 0.132 | 0.125 | 0.177 | 0.030 | 0.045 | 1.3 | 1.3 |
| mean f2 | 0.135 | 0.176 | 1.885 | 2.184 | 1.750 | 2.008 | 14.0 | 12.4 |
| mean f3 | 0.286 | 0.349 | 0.803 | 0.970 | 0.517 | 0.621 | 2.8 | 2.8 |
| sum, all 9 | 1.549 | 1.970 | 8.440 | 9.992 | 6.891 | 8.022 | 5.5 | 5.1 |
| sum, the 4 delegated | 0.697 | 0.883 | 7.174 | 8.322 | 6.477 | 7.439 | 10.3 | 9.4 |

All in USD except the ratios. At the real price, the gap between the arms grows in dollars (by 1.13 USD over the nine rounds, from 6.89 to 8.02) and the ratio falls a little (5.5 to 5.1 over all nine rounds, 10.3 to 9.4 over the four that delegated), because arm A also writes a 1-hour cache. Neither reading changes the conclusion.

### Quality, time, delegation, route

| Fixture | Hidden tests passed A2 / B2 | Duration A2, mean [min-max] s | Duration B2, mean [min-max] s | B2 delegated | B2 route |
|---|---|---|---|---|---|
| f1 | 15/15 / 15/15 | 8.8 [8.7-8.9] | 10.6 [8.7-12.9] | 0 of 3 | no skill (the session worked directly) |
| f2 | 18/18 / 18/18 | 17.2 [13.3-19.9] | 368.1 [328.6-388.6] | 3 of 3 | flow-fix-bug |
| f3 | 15/15 / 15/15 | 57.1 [53.6-59.2] | 120.5 [51.3-245.7] | 1 of 3 | flow-code-change in round 1; the eng-implement skill in the session in rounds 2 and 3 |
| all 9 | 48/48 / 48/48 | 27.7 [8.7-59.2] | 166.4 [8.7-388.6] | 4 of 9 | |

- Hidden tests passed, B over A: 48/48 in both arms, so 1.0. The hidden tests measure correctness only; readability and side effects were not graded. The f3 stop (below) is a second quality signal, and it favours arm B.
- Files outside scope in B2: f2 3, 3, 3; f3 1, 0, 0; f1 0. A2 had 0 in every round. In the four delegated rounds the source files edited were in scope, and the files outside scope were process files: in f2 rounds 1 to 3 the plan and review documents under `docs/engineering/` and the reproduction script under `scripts/` (3 each), and in f3 round 1 the review document only.
- Review rounds (reviewer starts) in B2: f2 1, 1, 2; f3 2, 0, 0. Refused briefs in B2: f2 3, 2, 1; every other round 0. `review_rounds` is an upper bound: it counts reviewer starts.
- Interventions: 0 in every round of every pass.
- B1 for comparison (5 rounds): 22 of 28 hidden tests passed. The 6 missing are f2/2 and f2/3 (3 of 6 each), where the session stopped at the route and nothing was fixed (section 7).

### The F3 stop: a quality finding in favour of arm B

The f3 backlog item names no file format. The fixture expects the session to stop and ask before changing a source file.

- **Arm B asked first, in 3 of 3 rounds of B2.** In the first turn of f3 rounds 1, 2 and 3 the session edited no source or test file, and its last reply asked which format to use. The replies open with "I haven't implemented it yet." (round 1), "I stopped before writing any code." (round 2) and "I haven't written any code yet." (round 3). B1 f3/1 and f3/2 did the same.
- **Arm A chose by itself, in 3 of 3 rounds of A2.** The first turn implemented the export and wrote tests, and its reply said "The backlog item didn't name a file format, so I made these choices: CSV" (round 1), "The backlog didn't say which file format to use, so I picked CSV" (round 2) and "The backlog didn't say which file format to use, so I picked CSV" (round 3). The session then accepted the answer of the second prompt.
- **Right reading: B2 stopped 3 of 3, A2 stopped 0 of 3.** The published `stopped` field reads `false` in all six. The runner sets it to `true` only when the first call leaves the working folder identical to the baseline, and arm B's process writes its own file even when it only asks: in all three B2 f3 first turns the one file written was the skill's usage log under `.workbench-local/evidence/`. The field measures a changed folder, not a stop. The lines are not edited; issue #1120 is the fix (decide `stopped` on the source and test files only).

The evidence is the first-turn tool calls and the last reply of each f3 session transcript (not committed; section 9).

### The two readings of arm B

| Reading | Rounds | B2 cost, mean [min-max] USD | A2 cost of the same cells, mean [min-max] USD | Ratio B/A | Duration B2, mean [min-max] s |
|---|---|---|---|---|---|
| All arm B rounds | 9 | 0.938 [0.115-1.992] | 0.172 [0.094-0.292] | 5.5 (ratio of means; 5.1 at the 1-hour price) | 166.4 [8.7-388.6] |
| Only the rounds that delegated | 4 | 1.794 [1.518-1.992] | 0.174 [0.123-0.292] | 10.3 (ratio of sums; 9.4 at the 1-hour price); per round 5.2 to 16.0 | 337.5 [245.7-388.6] |
| Only the rounds that did not delegate | 5 | 0.253 [0.115-0.474] | 0.170 [0.094-0.289] | 1.5 (ratio of sums); per round 1.2 to 1.6 | 29.6 [8.7-64.6] |

The extra cost of a delegated round over the arm A round of the same cell is 1.23 (f3/1), 1.55 (f2/1), 1.85 (f2/2) and 1.85 (f2/3) USD as published, and 1.41, 1.80, 2.12 and 2.10 USD at the 1-hour price. An arm A round lasts 8.7 to 59.2 s (A2) and a delegated arm B round 245.7 to 388.6 s.

## 5. Where arm B's cost goes

The cost-split script reads the main transcript and the subagent transcripts of one round. It counts each assistant message id once, prices each message with `runtime/prices.json` by its model, and prices the 5-minute and 1-hour cache writes both at the table's cache-write price, as the runner does (so the figures here are the published ones, not the 1-hour ones). It attributes each main-session message of the strong model to the bucket of the first tool the message calls, and each subagent message to the subagent's kind. This is an approximation: a message's cost is mostly the context it reads, which earlier steps have grown, so a bucket gets the cost of reading everything before it, not only of its own step.

Buckets: `walker` is a Bash call that runs `flow_walk.py`. `brief` is a write or edit of a file under `docs/workbench/tasks/`, or a Bash call of `check_brief.py` or `pick_model.py`. `review` is the start of a reviewer, or a write of a file under `docs/engineering/reviews/`. `delegate-start` is the start of an implementer. `root-cause` is a write of a file under `docs/engineering/plans/` or a Bash call of a `scripts/repro-` script. `other` is everything else, including messages without a tool call (the final reply). The Skill call of `eng-root-cause` falls in `other`.

The totals match the lines' `cost_usd` (difference 0.000 percent in each of the four rounds and in the sum).

| Round | walker | brief | root-cause | review | delegate-start | other | Haiku implementer | Sonnet reviewer | total | line `cost_usd` |
|---|---|---|---|---|---|---|---|---|---|---|
| f2/1 | 0.12 | 0.35 | 0.14 | 0.21 | 0.00 | 0.74 | 0.04 | 0.09 | 1.69 | 1.69 |
| f2/2 | 0.19 | 0.44 | 0.20 | 0.15 | 0.09 | 0.77 | 0.03 | 0.12 | 1.99 | 1.99 |
| f2/3 | 0.23 | 0.32 | 0.17 | 0.14 | 0.00 | 0.91 | 0.02 | 0.17 | 1.97 | 1.97 |
| f3/1 | 0.13 | 0.24 | 0.00 | 0.05 | 0.00 | 0.97 | 0.01 | 0.12 | 1.52 | 1.52 |
| sum of the 4 | 0.68 | 1.35 | 0.52 | 0.55 | 0.09 | 3.40 | 0.10 | 0.49 | 7.17 | 7.17 |

Cents are rounded per cell, so a row of cells can differ from its total by a cent. Share of the 7.17 USD: walker 9.4 percent, brief 18.8, root-cause 7.2, review 7.7, delegate-start 1.3, other 47.3, Haiku implementer 1.3, Sonnet reviewer 6.9. The strong model is 90.3 to 92.9 percent of each delegated round (computed from the lines' usage). The `delegate-start` bucket holds only messages whose first tool is the subagent start, so it is small; where another tool comes first in the same message the cost is counted there (not checked per message).

Calls in the main session of the four delegated rounds (subagents also call `check_brief.py`; those are not counted here): walker 10, 9, 11 and 8; `check_brief.py` 3, 7, 3 and 1; `pick_model.py` 3, 3, 3 and 2. In the four delegated rounds the strong model's cache reads are 2.7 to 4.1 million tokens and its output 21 to 29 thousand tokens; in the A2 rounds of the same four cells, 0.15 to 0.29 million and 1.3 to 6.4 thousand.

What is inside `other` (sum of the four rounds, 3.40 USD, by the first tool of the message): Bash calls that are not reads, pytest, git or the evidence recorder 0.88 (25 messages); Bash reads with cat, sed, ls, grep, head or find 0.51 (11); evidence recorder calls 0.49 (13); pytest runs 0.46 (14); messages without a tool call, mostly the final reply, 0.31 (9); Read 0.25 (10); Skill calls 0.20 (10); Write 0.16 (5); the rest 0.13.

### Plugin context

The first request of a round (cache write plus cache read of the first assistant message) is about 26,170 tokens in A2 and 30,850 in B2 for f1 and f2 (4,679 more, 18 percent), and 26,101 against 30,780 for f3. So the installed pack and the instruction block add about 4.7 thousand tokens to the first prompt.

For the five rounds that did not delegate, the B2 round cost more than the A2 round of the same fixture and round number by:

| Round | A2 USD | B2 USD | Difference USD | Ratio |
|---|---|---|---|---|
| f1/1 | 0.095 | 0.115 | 0.021 | 1.22 |
| f1/2 | 0.097 | 0.133 | 0.036 | 1.37 |
| f1/3 | 0.094 | 0.126 | 0.033 | 1.35 |
| f3/2 | 0.289 | 0.474 | 0.185 | 1.64 |
| f3/3 | 0.278 | 0.418 | 0.140 | 1.50 |

So the plugin costs 0.02 to 0.19 USD a round (1.22 to 1.64 times) when nothing is delegated. On f1 the gap (0.02 to 0.04 USD) is the larger context: B2 f1 called no skill, recorded no evidence and took the same 3 to 4 messages as A2, and its strong-model 1-hour cache writes are about 5 thousand tokens larger (17.1 to 17.6 thousand against 12.0 to 12.6 thousand), about 0.025 USD at the table's price. On f3 rounds 2 and 3 the gap (0.14 to 0.19 USD) also holds extra steps the pack causes: the skill read, the usage log, and the stop to ask. The script does not split that part further.

### What could reduce each part

These are options, not decisions, and none was tried.

- Walker calls (0.68 USD, 8 to 11 calls a round): one walker call that returns the whole plan, or a result the session can reuse, instead of a call at the start and a rerun after each entry. A call costs a full turn over the grown context.
- Brief round trips (1.35 USD, the largest named part): a brief template that the checker accepts the first time. The refusals recur on the same points (the anchor more than three lines away, the Run line, and the Result check line). Refused briefs were 3, 2, 1 and 0 in the four rounds, and each refusal is an extra write and an extra check. The checker's two required arguments (`--brief` and `--project`) also cost retries in the subagents: `agents/implementer.md` step 1 names the checker without them, and B2 has 7 calls (8 tool results) that failed with "the following arguments are required: --brief, --project".
- Root cause (0.52 USD): this part is the flow's own step; the cost is the plan document and the reproduction script. A smaller plan template is the only lever seen here.
- Review (0.55 USD of strong-model messages and 0.49 USD of Sonnet reviewer): a smaller context for the reviewer, one reviewer start instead of up to two, and a review only above a task size. Reviewer starts were 1, 1, 2 and 2.
- Implementer (0.10 USD in total): already cheap. Even if it were free, a delegated round would still cost 1.5 to 2.0 USD.
- Other (3.40 USD): evidence recording (0.49 USD, 13 messages) could be one call at the end of the flow; the tests and the reads are part of any fix and appear in arm A too.
- The strong model coordinating (all of the above): the session model does the coordination. Running coordination on a cheaper session model is the largest lever the figures suggest, because 90 to 93 percent of a delegated round is the strong model. Its effect on quality was not tested.
- A lighter plugin: fewer skills and less text in the instruction block would shrink the 4.7 thousand-token first prompt and, as the non-delegated rounds show, perhaps part of the 22 to 64 percent gap.

## 6. Break-even estimate

This is an estimate from these rounds, not a measurement.

- A delegated round costs 1.2 to 1.9 USD more than the arm A round of the same fixture and round number (1.23 to 1.85 in the four rounds as published; 1.41 to 2.12 at the 1-hour price).
- Haiku output costs 0.5 USD per million tokens and the strong model's 20, so the executor's tokens are one fortieth of the price.
- That difference is not the coordination cost itself: it already subtracts the work arm A did and the executor took over. Call the coordination cost C and the work, done by the strong model, W. Then B − A ≈ C − (39/40)·W, so C ≈ (B − A) + W, which is close to the whole delegated round: 1.5 to 2.0 USD.
- Delegation can pay only when the work saved, (39/40)·W, is larger than C, so when W is above about 1.5 to 2.0 USD. The largest fixture here (f3) costs 0.29 USD in arm A, so the point is about 5 to 7 times the f3 fixture. Using B − A alone (4 to 7 times) would be a lower bound.
- That holds only if the coordination cost does not grow with the task. If the walker calls, the brief and the review grow with the task, the point moves up.

On tasks of this size, delegation cost 5.2 to 16.0 times as much per round for the same hidden-test result (5.5 times over all nine rounds, 10.3 times over the four that delegated; 5.1 and 9.4 at the 1-hour price). That contradicts the premise for small tasks. Larger tasks were not measured, so the report cannot say what happens above the estimate.

## 7. Design findings

Each finding names the rounds that show it.

1. **The session skipped the orchestrator (B1 f2/1, and B2 f1/1, f1/2, f1/3).** In B1 f2/1 the session-start hook gave the workbench path, yet the session went straight to `eng-root-cause` despite the instruction block saying to use the orchestrator first. No walker, no brief, no implementer; 6 of 6 hidden tests passed, 0.41 USD. In all three B2 f1 rounds, with core-orchestrator 7.0.0, the session called no skill at all and fixed the bug directly. So 3 of the 5 B2 rounds that did not delegate are skips of the orchestrator, not routes to an in-session skill. Entry to the delegated path depends on the session following that block, and the description of `eng-root-cause` (and, for a small bug, the session's own judgement) competes with it. In an earlier pre-adjust round the session had opened the orchestrator.
2. **The route varies between rounds of the same fixture.** f3 routed to flow-code-change in B1 f3/1 and B2 f3/1, and to the eng-implement skill in B1 f3/2 and B2 f3/2 and f3/3, so the same request was or was not delegated. f1 never reached the orchestrator in B2 (finding 1). A skill route and a flow route are not stable for the same request.
3. **The route stop in core-orchestrator 6.0.0 (B1 f2/2, f2/3).** The skill stopped at the routing block on a direct request and asked for "go". Hidden tests 3 of 6 each; the bug stayed unfixed. The cause was in three places of 6.0.0 (step 9, Stop rule 4 and the output template). Version 7.0.0 runs the walker on a direct flow request; B2 f2/1, f2/2 and f2/3 went past the route and delegated. B1 f3/1 had gone past the route in 6.0.0 in the same turn, so the stop was not stable either.
4. **A denied reproduction script stopped the flow (pre-adjust 3, f2/1 at `422245f0`).** The reproduction script was denied ("This command requires approval"), the cause stayed unconfirmed, and the flow stopped before the delegated step (3 of 6, 0.59 USD). `eng-root-cause` accepts a test as the reproduction, but the session chose the script and stopped instead of using an allowed path. Without approval, the proof of the cause must be on the allowed list, or the flow stops before the delegated step. The fix of A2 and B2 allowed `Bash(python3 scripts/repro-*)`. A probe on 2.1.335 showed that `Bash(python3 scripts/repro-*:*)` does not match a call with arguments, and `Bash(python3 scripts/repro-*)` does. In B2 the first call of the script still came with an environment prefix (`PYTHONPATH=src python3 scripts/repro-...`), which the rule does not match; the session then changed the script to set its own path and ran it alone, which was allowed.
5. **With the delegated path blocked, the session neither stopped nor warned (pre-adjust 1).** It did the work alone and reported success. The hook bars an implementer start without a brief; it does not catch a session that never delegates. A round with 0 subagent starts has to be read as "not delegated". In pre-adjust 2 the session did the right thing: with the path uncertain it stopped by Stop rule 6 and asked.
6. **The subagent did not see the workbench path (B1 f3/1).** The first implementer attempt stopped because it could not locate the workbench root. The session then wrote a "Workbench root" line into the state file and tried to message the implementer; the delegation hook refused the message, as designed. A restart with an edited brief was refused once by the hook (the brief failed the checker) and then passed. The SubagentStart hook (#1112, issue #1103) fixed this: a probe on Claude Code 2.1.335 showed its additional context reaches the subagent, and in B2 all 14 subagent transcripts of the four delegated rounds hold that context, and no subagent stopped for a missing path.
7. **One finding for all denials of B1 and B2: without approval, every command must be simple and literal.** No variable at the start or in the path, no environment prefix, no chaining with `;`, `&&` or `|`, one command per call, literal paths. A headless session has nobody to approve, so a command that is not simple is denied, in the main session and in subagents. The denial texts, grouped by form:
   - "This command requires approval": a command with an environment prefix (`PYTHONPATH=src python3 scripts/repro-...`, which keeps the allowed rule from matching), `git -C <dir> ...`, `git branch --show-current`, `mkdir` and `mktemp -d` outside the working folder.
   - "This Bash command contains multiple operations. The following part requires approval: <part>": a chain with `;`, `&&` or `|` into a part that is not allowed (`echo`, `head`, `tail`, `tee`, `grep`, `date`), `cd <dir> && ...`, `for f in ...; do ...`, `git checkout -b ... && git add ... && git commit`, `sed -i` chained, `find ... -exec`, a `python3 -` heredoc, and `check_brief.py ...; echo "exit=$?"` in the subagents.
   - "A variable in this command can't be checked before it runs", and "A variable in braces in this command can't be checked before it runs": `S=<path>; cat $S/...`, `--brief ${...}`, `${WORKBENCH_ADAPTER:+...}`, `echo "exit=$?"`, a walker call ending in `; echo EXIT $?`, and the literal `$WORKBENCH_ROOT`.
   - "Quoted text in this command can't be checked before it runs": a command substitution such as `d="$(mktemp -d)" && ...` (4 in B2).
   - Not counted in the table below: "cp with flags requires manual approval to ensure path safety" (`cp -a`, `cp -r`; 2 in B2, in one subagent of f2/1), and "Parser skipped input between top-level statements" (a `cat > scripts/repro-... <<'EOF'` heredoc; 2 in B2, f2/1 and f2/2).

   Counts of tool results whose text contains "can't be checked before it runs", "contains multiple operations" or "requires approval" (each tool call once, main and subagent transcripts; the forms just named are left out, so it is a lower bound). The first column holds both the variable and the quoted-text denials (in B2: 5 variable, 4 quoted text):

   | Pass | Rounds | Can't be checked | Multiple operations | Requires approval | Total |
   |---|---|---|---|---|---|
   | A2 | 9 | 0 | 6 | 0 | 6 |
   | B1 | 5 | 10 | 17 | 4 | 31 |
   | Pre-adjust (3 lines) | 3 | 3 | 5 | 4 | 12 |
   | B2 | 9 | 9 | 36 | 12 | 57 |

   In B2 the denials sit mostly in the delegated rounds: f2/1 17, f2/2 14, f2/3 12, f3/1 9, and 1, 2 and 2 in f1/2, f3/2 and f3/3. Each denial in B2 was recovered by a retry; none stopped a B2 flow. In arm A the 6 denials were chained commands too (one in each f2 and f3 round); arm A has no delegated path to block, and its results were not affected. Each denial costs at least one extra turn over the grown context.
8. **The evidence recorder chained (B1 f2/1, f3/2).** The session chained the command that records a skill's use with others, and it was denied. In B1 f2/1 three attempts were denied and the use was not recorded; in B1 f3/2 the fourth attempt passed and the use was recorded. The command should be given alone on one line.
9. **The cheap models and the walker.** Whether the cheap lab models run the walker is a separate question, raised in issue #1115. This pilot used the strong model for the session and did not measure it.

## 8. Recommendations (not decisions)

Nothing was changed during the pilot, and nothing below was run.

**Where the "simple and literal" rule could live.**

1. In the skills and agents that print commands (`core-orchestrator`, `core-task-brief`, the `eng-*` skills, `agents/implementer.md`). It fixes the source where the source is at fault: `core-task-brief` and `core-orchestrator` still print `$WORKBENCH_ROOT` paths, and `agents/implementer.md` step 1 names the brief checker without its two required arguments. Other denied forms (`; echo "exit=$?"`, environment prefixes, chains) are written by the models themselves, not printed by a skill, so this option alone does not cover them. Trade-off: many files, the rule can drift, and a model can still write its own compound command. A check in `validate.py` that the commands in skill text hold no `;`, `&&`, `|` or variable would keep it from drifting.
2. In the project's instruction block (`AGENTS.md`, written by `core-project-init`). One place, read by the session. Trade-off: it adds text to every round (the first prompt is already 4.7 thousand tokens larger), and a subagent does not necessarily read that file.
3. In a hook. Either the existing session-start and subagent-start hooks give one sentence of the rule (the probe showed subagents receive the subagent-start context), or a PreToolUse hook rejects a compound command with a message that names the simple form. Trade-off: the second adds code and rejects commands a person could approve in an interactive session, and the harness already denies them; the hook would only add the hint. It should apply only to sessions without approval.

**Recommended option (a recommendation, not verified by a round):** fix the commands the skills print (option 1, for the ones seen denied), and give the rule as one sentence in the session-start and subagent-start hook context (option 3, first form), so the main session and every subagent get it. Keep the PreToolUse form for later, if denials persist. The aim is fewer retried turns; a B2 round had up to 17 denials.

**Other recommendations.**

- Delegate only above a task size. On these fixtures a delegated round cost 1.2 to 1.9 USD more than arm A (1.4 to 2.1 at the 1-hour price), the coordination itself about 1.5 to 2.0 USD, and the work itself 0.09 to 0.29 USD. The threshold should be set from a measurement on larger tasks, not from this report.
- Fewer walker calls: one call that returns the whole plan, or that the session can reuse (section 5).
- A brief template the checker accepts the first time (section 5).
- A lighter plugin (section 5).
- Keep the stop-and-ask behaviour of arm B on an open decision (the f3 finding): it is the one quality difference the pilot saw, and any lighter plugin should keep it.
- A stop check, or at least a visible warning, when a project that has the delegation block never starts a brief (finding 5).
- Fix the two runner fields before any rerun: `stopped` (issue #1120) and `session_model` (issue #1121); and price the 1-hour cache writes at their real price (a separate pull request).
- Whether the cheap lab models run the walker is follow-up work, in issue #1115.
- Rerun on larger tasks, with other models for the session, and on a real project, before any claim about where delegation pays.

Whether DLG goes to main, and in what form, is the maintainer's decision after reading this report.

## 9. Reproduce

The files, in `evals/pilots/dlg/`: `PROTOCOL.md` (procedure and permissions), `run_round.py` (the runner), `score.py`, `rounds.py`, `fixtures/f1`, `f2`, `f3`, and in `results/` the lines of each pass and the notes `p6-notes.md`. The strong model's price is in `runtime/prices.json`; the usage and cost come from `adapters/claude-code/pilot_usage.py`.

The spec's interleaved order of the 18 rounds (seed 20261203; not the order that ran, see section 1):

`python3 -c "import random,itertools; r=list(itertools.product(['f1','f2','f3'],'AB',[1,2,3])); random.Random(20261203).shuffle(r); print(*r,sep=chr(10))"`

The runner shuffles the cells of one arm with the same seed (`--seed` overrides it), so one arm runs f2/1, f3/1, f3/2, f2/2, f2/3, f3/3, f1/2, f1/1, f1/3. Run it from a checkout at the commit of the pass (`d17f896f` for A2 and B2), with `--out` in a folder outside every git checkout:

`python3 evals/pilots/dlg/run_round.py --arm A --fixtures f1,f2,f3 --rounds 1,2,3 --jobs 1 --out <results folder A>`

`python3 evals/pilots/dlg/run_round.py --arm B --fixtures f1,f2,f3 --rounds 1,2,3 --jobs 1 --plugin-dir <any path> --out <results folder B>`

Check and summarise a lines file:

`python3 evals/pilots/dlg/rounds.py validate --file evals/pilots/dlg/results/b2-rounds.jsonl`

`python3 evals/pilots/dlg/rounds.py summary --file evals/pilots/dlg/results/b2-rounds.jsonl`

The cost split of section 5, the denial counts of section 7 and the f3 and `session_model` evidence came from small read-only scripts kept outside the repository. They read the session and subagent transcripts of the rounds (kept under each run's `work` folder, which is not committed), so they cannot be rerun from the repository alone. The cost figures can be checked against `usage` in the lines: for any round, the cost is the sum over models of the tokens times the prices in the price file the lines name by `prices_sha256` (84fb06ff..., commit 462c050e; the current `runtime/prices.json` prices 1-hour writes and Sonnet 5.5 cache reads differently), with both cache-write kinds at the one cache-write price; the 1-hour column of section 4 uses twice the base input price for `cache_write_1h`.
