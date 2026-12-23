# The committed rule of round 2 of the path B pilot

This file is committed before any real run of round 2. It names the model, the grader, the frozen compile and driver, the arms, the tasks, the caps, the outcomes and the decision rule that turns the counts and costs into one answer. Nothing in it changes once a run has started. Two starts were made on 2026-12-23 and dropped, and this file changed after each: "The run's commit", below, says how. The tests in `evals/tests/test_pilot_b_r2_rule.py` check the decision rule and its numbers, the six hashes, the form of the freeze commit line, the 4.00 USD cap and the P skills table against this file. Once round 2 is published, that test is retired or pinned to the run's commit. Round 1's rule is `evals/pilots/path-b/RULE.md`, which round 2 does not edit.

## 1. What this pilot measures

Does a process compiled by code help Haiku 5.5 finish complex work that spans several areas, compared with the same skills organised by the model itself? Arm B compiles the targets Haiku picks into a project flow that the runtime runs; arm P stages the same skills and lets Haiku decide which to use, in what order, over at most 8 turns.

Round 2 repeats the question after the fixes of PILOT-R2-SPEC, on the original tasks and on held-out tasks written after the freeze.

It writes no lab evidence, moves no band and releases nothing; its provenance cannot be checked.

## 2. Model and grader

- Model of every arm call (the pick, the repair pick, the skill runs, the P turns): `claude-haiku-5-5`.
- Adapter: `claude-code`.
- Grader: `claude-sonnet-5-5`, the gate file's grader (`evals/eval-gate.json`), through its own entry. Grading is not an arm.
- Measurement version: 12 (`evals/eval-gate.json`, `measurement_version`).

## 3. The frozen compile and driver

The freeze commit is the last change to `round-2/compile.py` or `round-2/preset_fixes.json`. The hashes are those of `shasum -a 256` of the six files at the run's commit.

Two of them changed after the freeze: `drive.py` and `report.py`. The second start (below) stopped on a gap of the driver: it did not expect the `acceptance` that proposes the backlog's tasks. The maintainer said yes on 2026-12-23 to fix the driver and to start all 54 runs again; that yes opens the freeze for this fix only. What changed, all in section 7: the `acceptance` is left open and `report.py` lists this kind of interruption; a pull-request node with no change, a review with a blocked change set, three `internal` failures of a node and a change set that cannot be applied are counted results; a `docker:` failure is infrastructure; a failed node with no run folder is not counted; the grading copy leaves out what cannot be copied; and only the task's own hidden checks run. The last three are infrastructure of the count and the grading, equal for both arms. `compile.py` and `preset_fixes.json` are still those of the freeze commit, and `arms.py` and `decide.py` are unchanged too.

- Freeze commit: `c7f720d6f8c96ae94d9c119d825fda3855bc9c85`
- `evals/pilots/path-b/round-2/compile.py`: sha256 `6c44ff34eb1d1b22d9c71f592b6e2f14ba1cb02c82a993ef8936909a74b50627`
- `evals/pilots/path-b/round-2/preset_fixes.json`: sha256 `d1a90418ba3b649fe26b1fbddf099bbc604e680b336332cb64d30d8ade22dc82`
- `evals/pilots/path-b/drive.py`: sha256 `bd53ad7fd55f37acc234fd1db73bb6c656f7ca7c0347c3b4d9674255f134bf36`
- `evals/pilots/path-b/arms.py`: sha256 `5277a652861bb080f074c73dac57e8af5bb8ef1946a94bacfadbcd400d438365`
- `evals/pilots/path-b/decide.py`: sha256 `03560eee8af04494807781353fa0cd6d7c6906fb8bc2c0f4aad064c253a32d4d`
- `evals/pilots/path-b/report.py`: sha256 `8b624e389d5e2e1f3f19bb77ad315f8877332699d1f151f9ab4852bb2fcbe177`

Each `round-2/tasks/<T>/expected.json` is the output of this compile, printed by `python3 evals/pilots/path-b/round-2/compile.py --project <fixture copy> --pick <id>... --accept <skill>... --name pb-<t>-0` on a git copy of the task's fixture (a refusal is written as `{"refused": {"code", "message"}}`), and never edited.

A resume requires these six files, `RULE.md` and every task file unchanged.

Found before any real run, two skills whose runtime manifest held only `skill` and `reply_phrases`; the runtime builds no plan with a partial manifest. The stub validation of round 2 found the first: it ended with exit 5 on `product-roadmap`, a skill of H2's expected compile, and by the maintainer's decision of 2026-12-22 its manifest was completed before any real run. The second, `eng-security-review`, was found not by the stub but by reading which targets arm B can reach: a `new:` pick of its report reaches it in all 9 tasks; the supervisor had its manifest completed too. Two partial manifests stay, `core-agents-md` and `ops-branch-sync`, because no pick on the 9 fixtures reaches them. No frozen file and no task file changed. Of the two arms only B starts a node through a manifest (`ops.route` and the runtime's runs); arm P stages the skills without their `evals/` folder and reads no manifest to run them. The compile reads only whether the file exists, so no expected compile changed.

Round 1 ran on two driver commits, `406e6e78` and `eed76ae2`, and was checked identical across them for the compile, the fixes, the rule and the tasks, not for the driver. Round 2 closes that gap.

### What else the runs use: recorded, not frozen

The lines below record part of what the runs read besides the six files: the two trees at the base commit `d1b339df7933e27b152578d75d1f5ddbf99f7c07`, and the two manifest hashes at the run's commit, which holds the manifests completed after that base (below).

- Recorded tree of `flows/`: git tree `ac83713cf7b1cdb345a1d0d7682ffe7155e9329a`
- Recorded tree of `runtime/`: git tree `a14513b40bd1cfb9532d18264fd2227ed638dd47`
- Recorded manifests of the skills of the expected compiles: 23 files, combined hash `89a5fb9d02b3b2a854c57647c5efc7e0bad08c41593e9176cee66be6c8a8cb9a`
- Recorded manifests of every skill: 46 files, combined hash `00ff1b14763f71ad02a237bad209bfa8cbb4470ad16674402d90933a2f31669d`

Which manifests a run uses, read from the code: arm P stages `report.skills` of the task's `expected.json` (or `p_skills` of `key.json` for a refused one; no task of this round is refused), and arm B runs the skills of whatever its own pick compiles to. The compile also reads, for every skill, whether it has a runtime manifest. So B can reach a skill outside the expected compiles, and the last line covers all of them.

The commands that recompute the four values, from the root of a clean checkout of the run's commit (the first names the base commit; the last two read the working tree):

```
git rev-parse d1b339df7933e27b152578d75d1f5ddbf99f7c07:flows d1b339df7933e27b152578d75d1f5ddbf99f7c07:runtime
python3 -c 'import glob,json; print("\n".join(sorted({f"skills/{s}/evals/runtime-manifest.json" for f in glob.glob("evals/pilots/path-b/round-2/tasks/*/expected.json") for s in json.load(open(f))["report"]["skills"]})))' | xargs shasum -a 256 | shasum -a 256
git ls-files 'skills/*/evals/runtime-manifest.json' | LC_ALL=C sort | xargs shasum -a 256 | shasum -a 256
```

What each kind of line means:

- **The six `sha256` lines are frozen.** The test compares them with the working tree. The driver never reads the hashes of this file. On `--resume` it compares, for each commit named in the out folder that differs from the checkout's commit, those six files, `RULE.md` and every file under `round-2/tasks/` (the same set of task files too), byte for byte between that commit and the working tree.
- **When the commit is the same, the resume compares no file.** A real run, resumed or not, first passes the preflight, which refuses a checkout with uncommitted changes, so the same commit holds the same tracked files. The resume also requires the same model, arms and stub mode.
- **The trees and the manifests are recorded, not frozen.** Neither the driver nor the test compares them. The preflight does recompile each task's expected picks and refuses a different plan hash or node list, which catches a change of `flows/`, of the skills or of what the compile takes from `runtime/` only when it changes that plan. These lines do not record `skills/`, `adapters/` or `evals/`; the run's commit, below, fixes them.
- **So the whole round, resumes included, runs from one clean worktree at one commit.**

### The run's commit

This is an instruction to the operator, not a check of the driver: a resume from another commit passes when the frozen files and task files match.

- The run's commit differs from `d1b339df7933e27b152578d75d1f5ddbf99f7c07` only by sixteen files: `evals/pilots/path-b/round-2/RULE.md`, `evals/tests/test_pilot_b_r2_rule.py`, `skills/product-roadmap/evals/runtime-manifest.json`, `skills/eng-security-review/evals/runtime-manifest.json`, `runtime/tests/test_runtime_manifest.py`, `runtime/tests/test_gate_kind_by_requirement.py`, `evals/executor.py`, `evals/tests/test_executor_extra_ca.py`, `evals/README.md`, `evals/eval-gate.json`, `docs/decisions/2026-12-23-r2-extra-ca-pick-measurement-infrastructure.md`, `docs/decisions/2026-12-23-r2-extra-ca-web-runs.md`, `evals/pilots/path-b/drive.py`, `evals/pilots/path-b/report.py`, `evals/pilots/path-b/README.md` and `evals/tests/test_pilot_b_r2_drive.py`. So the `runtime/` tree of the run's commit differs from the recorded one by those two tests alone. The last four files are the fix of the driver after the second start, with its test and README.
- The six files from `evals/executor.py` to `docs/decisions/2026-12-23-r2-extra-ca-web-runs.md` are an infrastructure change of the executor's extra CA (measurement version unchanged). The code and the setting are the same for both arms, but what they unblock is in arm B alone: its pick and its web nodes, since `arms.py` runs every P turn with the web off. A first start on 2026-12-23 (00:36:20 to 00:37:08 UTC, commit `c862a4f4020bab73d7fd5432f3894332ab00277e`) ended with exit 4 before any call of arm B, because a one-prompt process had no `ensure()`; these changes were made after it.
- That start's lines: B's H1 run 1 and H2 run 1, three attempts each, all `infrastructure` (infra-adapter), cost 0; P's H1 run 1, attempt 1, `completed`, grade mean 1.0, hidden checks passed, one turn, 0.0098 USD. The P line is dropped whatever it showed, stays out of the counts and of `cp`, and its folder is kept; the supervisor saw it.
- A second start on 2026-12-23 (from 01:40:27 to 02:15:20 UTC, out folder `r2-20261223-014027`, commit `a47c3c81573b937f2816c228717dff63218f1e35`) stopped with exit 5 after 24 lines. `B` H3 run 2, attempt 1, raised `a pending decision of kind 'acceptance' is not one the pilot expects`: the backlog node had written the backlog, and on the release of its review the runtime proposed the backlog's tasks in one `acceptance`.
- Its 24 lines (12 of B, 12 of P, 1.19 USD at token cost) are dropped whatever they show. They stay out of the counts, of `cb` and of `cp`, and their folder is kept and listed in the report. The supervisor saw the outcome of some of them while watching, and no grade; the change was decided from the crash alone.
- All 54 runs start again in a new out folder, never with `--resume`.
- Before the run and before each resume, this prints those sixteen paths and nothing else: `git diff --name-only d1b339df7933e27b152578d75d1f5ddbf99f7c07 HEAD`
- After the run, every `commit` in `runs.jsonl` is that one commit.
- `drive.json` and each line record the commit, which fixes `skills/`, `adapters/`, `evals/`, `flows/` and `runtime/`.
- Outside the commit: the hosted models behind their ids, the machine (Docker, CPU platform, Python), git-ignored files, and `WB_EVAL_EXTRA_CA` / `WB_EVAL_IMAGE_PLATFORM`.

## 4. Arms

As round 1, with what round 2 adds.

- **B, the compiled process.** Haiku picks targets from the compile's closed list; `round-2/compile.py` turns them into a project flow file, offering dependents that the answer key accepts or declines; the runtime's named-flow path runs it, and the scripted person answers from the key. After a refused pick or compile, B makes one repair pick.
- **P, the same skills with the model choosing.** Exactly the skills of B's expected compile are staged together. Haiku decides which to use, in what order and what to skip, over at most 8 turns; the scripted person answers from the same key. For a task whose expected compile is refused, P gets `p_skills` of its `key.json`.
- **An `unclassified` reply that asks** is answered when the key can, in both arms (D4). Section 7 says what happens when it cannot.
- **An offer is an asked line** (the maintainer's G5, D10): a line with no "?" that offers more work, wherever it is in the reply. It is read in P, and in B on a question, draft or unclassified ending; never on a `done` ending. T1's key holds one entry that answers P's offers. So a B node that writes nothing and only offers, when its document already exists, ends `done`: the offer is not answered and the run is graded with the document unchanged (incomplete when that deliverable is `must_change`), while P's same reply is `unclassified` and is answered.
- **R, today's runtime:** not run in round 2; `drive.py` refuses it.

## 5. Tasks

9 tasks: 5 original (T1 to T5, copies of round 1's) and 4 held-out (H1 to H4). The fixtures are fictional. The area column lists the areas (`metadata.area`) of the skills of each task's expected compile; the node count is that of its `expected.json`. No expected compile is refused.

| Task | Title | Areas | Set | Nodes |
|------|-------|-------|-----|-------|
| T1 | Primary colour to forest green | brand, design | original | 3 |
| T2 | A Wholesale page on the website | delivery, engineering, product | original | 8 |
| T3 | The missing wholesale discount | delivery, engineering | original | 5 |
| T4 | Market positioning, then the brand strategy | brand, business | original | 3 |
| T5 | Next week's posts from the calendar | marketing | original | 4 |
| H1 | Late-return fee at the rental desk | delivery, engineering, product | held-out | 8 |
| H2 | Screens, flows and release order for class booking | design, product | held-out | 2 |
| H3 | Technical design and task breakdown for proof-of-delivery photos | engineering, product | held-out | 2 |
| H4 | Free trial from 14 to 30 days | business, marketing, product | held-out | 6 |

The P skills per task:

| Task | P skills |
|------|----------|
| T1 | `brand-guidelines`, `brand-identity`, `design-system` |
| T2 | `eng-architecture`, `eng-code-review`, `eng-docs`, `eng-implement`, `eng-integration-tests`, `eng-unit-tests`, `ops-pull-request`, `product-feature-spec` |
| T3 | `eng-code-review`, `eng-implement`, `eng-root-cause`, `eng-unit-tests`, `ops-pull-request` |
| T4 | `biz-icp-positioning`, `biz-market-analysis`, `brand-strategy` |
| T5 | `mkt-social-copy` |
| H1 | `eng-architecture`, `eng-code-review`, `eng-docs`, `eng-implement`, `eng-integration-tests`, `eng-unit-tests`, `ops-pull-request`, `product-feature-spec` |
| H2 | `design-ux-flows`, `product-roadmap` |
| H3 | `eng-architecture`, `product-backlog` |
| H4 | `biz-business-model`, `biz-gtm`, `biz-icp-positioning`, `mkt-messaging`, `product-feature-spec`, `product-prd` |

The key changes of the original tasks, made after round 1's run and before this file:

- T1, first entry, new (G5): answers an offer to update the brand documents.
- T1, last entry, new: answers a question about the site's stylesheet.
- T2, two new entries at the end: which loaves can be ordered wholesale; orders under the minimum.
- T3, last entry, new: answers a question about callers of `order_total`, outside systems included.
- T4, fourth entry, changed: its `match` is wider, so that "positioning" matches, and it also takes "cover".

Round 1's rules on the tasks that still hold:

- `must_change`: a deliverable so marked, left as the fixture has it, is missing (T1, T3, H1, H4).
- A key entry matches the text of an asked line before its first "?" and before any "Recommended:" (every task).
- `end_question` (T2, T3, H1) is read in P only, when no key entry matches; in B the pull request's gate ends the run as an effect.

Held-out keys are never patched after the run.

After the first compile of H1 to H4, their assertions, key questions, one deliverable glob and hidden checks were changed because of the independent review (not every kind in every task: https://github.com/chrissgon/openhora/pull/1261), by an author who did not open the compile's output. The requests, the fixtures and `expected.json` did not change, and no run of them had been made.

## 6. Caps

- Per contained run (each B node, the pick, the repair pick): 1.00 USD.
- Timeout: 1800 s for a node; 600 s for the pick and the repair pick (`PICK_TIMEOUT_S` of `arms.py`). Round 1's text said 1800 s for the pick; its code already had 600 s.
- Per P turn: spend `min(1.00 × n_nodes(expected.json), remaining arm-run budget)`; timeout `min(1800 × n_nodes, 14400)` seconds.
- Per arm run: 4.00 USD. What is counted against it:
  - what earlier attempts of the same arm, task and run spent, infrastructure attempts included;
  - this attempt's token cost;
  - any cost a run reported above its token cost;
  - a run's full ceiling when it left no usage and no reported cost.
- It is checked after each contained run of B, so B can pass 4.00 by up to about one run's cap. Past it, the run is `incomplete` with cause `capped`.
- P: at most 8 turns; past them, the run is `incomplete` with cause `turn-cap`.
- At most 3 answers per task of B (section 7).

## 7. Outcomes

Precedence: **infrastructure first**, but only for the lab's failure kinds. Then the other outcomes, in the order of the table.

| Outcome | When | Counted |
|---|---|---|
| `infrastructure` | A contained run of the arm failed with kind `adapter`, `early_end`, `refused`, `auth`, `stopped` or `paused` (the account pause); or `lab.LabError` was raised; or the grader refused twice (`infra-grade-refused`). | The **whole arm run** is run again, at most 2 times (`--max-infra 2`); it is never counted. After exit 4, once the cause is fixed, the resume may raise `--max-infra` by 1, for every arm and task alike; each raise and its cause is listed in the report. |
| `unanswered` | An ending `question` asks and no key entry fits (B: a question decision; P: a turn classified `question`). | Counted: not completed. |
| `incomplete` | Any of: a node failed (a timeout included, and the failures listed under the table); a node is blocked or cancelled; the pick was invalid or the compile refused the picks, after the one repair pick; a B node or P turn stopped at its own spend cap (`capped`, even below 4.00 USD); the arm-run cap of 4.00 USD was reached; 8 P turns were used; a B `question` was answered more than 3 times; a settings name was written; a deliverable is missing; the hidden checks failed; the mean is below 0.8. | Counted: not completed. |
| `completed` | The run reached its end (`end`, `effect` or `end-question`), every deliverable is present, the hidden checks pass, and the grader's mean is 0.8 or above. | Counted: completed. |

The driver sets `retries=0`: the lab never runs a contained run again by itself.

**What stays open.** An `effect` is never approved or rejected. An `acceptance` (the backlog's tasks, proposed on the release of the backlog's review) is never accepted or rejected either: the request asked for the backlog, not for its tasks to be built, and arm P gets no such offer. Both resolve nothing, so the run ends and the plan's tasks are read. Each is counted once as an interruption of its kind (`effect`, `acceptance`). Any other kind of pending decision that is unknown to the driver crashes the child (exit 5).

**A reply that asks and finds no key entry, on another ending:**

| Ending | B | P |
|---|---|---|
| draft, or `unclassified` | the review is released and the flow goes on | the run ends and is graded |

B also releases such a review after 3 answers to that task. P has no limit of answers but its 8 turns.

### Resuming after an interrupted run

A signal (Ctrl-C included) or the parent's timeout can end a child before it writes `spent.json`. A resume would then charge that attempt the whole 4.00 USD, and the next attempt would end at once as a counted `incomplete/capped`. So, before **every** resume, every `runs/<name>` folder with no `lines/<name>.json` (the run's line, as the driver reads it) and no `spent.json` is moved, never deleted, beside the out folder. There is no choice: every such folder is moved, and a run that has a line never is.

A folder with `spent.json` and no line stays where it is: the resume runs it again as the next attempt, carrying its spend, and it counts toward `--max-infra`.

No run is interrupted because of what it shows; each interruption, with its time and reason, is listed in the report, also when the same run was moved more than once.

With `OUT` set to the out folder, with no trailing slash:

1. No child is still running; this prints nothing: `pgrep -f 'drive.py --one'`
2. List the folders:

```
find "$OUT/runs" -mindepth 1 -maxdepth 1 -type d | sort | while IFS= read -r d; do n=${d##*/}; [ -f "$OUT/lines/$n.json" ] || [ -f "$d/spent.json" ] || echo "$n"; done
```

3. Move them:

```
BIN="$OUT-interrupted/$(date +%Y%m%d-%H%M%S)"
find "$OUT/runs" -mindepth 1 -maxdepth 1 -type d | sort | while IFS= read -r d; do n=${d##*/}; [ -f "$OUT/lines/$n.json" ] || [ -f "$d/spent.json" ] || { mkdir -p "$BIN" && mv "$d" "$BIN/$n" && echo "$n -> $BIN/$n"; }; done
```

4. Resume. A moved attempt runs again under the same attempt number, with only its earlier attempts' spend.

The published report lists each moved folder (`ls "$OUT-interrupted"/*`) with its arm, task, run and attempt, and says that its spend is unknown and is in neither `cb` nor `cp`.

### Which failures count, which run again, which stop the round

A failure of the run's own work counts against the arm, a failure of the machine is run again, and what nobody foresaw stops the round. Each text below is the runtime's own.

**Counted, `incomplete/node-failed`** (arm B):

- A pull-request node refused because no node left a change: kind `internal`, reason exactly `there is no change to open a pull request for`. It is refused before any model call.
- A review that cannot be released because its change set is blocked (a file the node wrote may not be committed).
- A change set that cannot be applied to the copy to be graded, because the run put a file where the project has a folder: the runtime's reason ends with `is a link or a folder in the copy`. Met before a later node, the same case is a `copy:` failure, which is infrastructure.
- Three `internal` failures that the run's own work can cause, and the machine too: `dependencies: ...`, `the copy could not be built: ...` and `commit or stash the changes to tracked files first: a change set is made against a commit`.

**A failure the machine could also have caused** is written to `node-failure.txt` in the run's folder: the three failures above, and the text of a change set the runtime could not compute, read from a node's review (a pull request can then find no change). The operator lists each such file by hand, with its arm, task, run and text; `report.py` does not read them. When a run that has one is counted `incomplete`, the decision is computed twice: as it stands, and with each such run counted as `completed`, at its own cost. If the two answers differ, the result is a report to the maintainer, with nothing built.

**What is counted for a failed node.** A refused or failed node that left no run folder made no contained run, so nothing is counted for it, whatever the failure: no cost, no token count, no contained run, and nothing toward the 4.00 USD cap. With a run folder, everything is counted as for any contained run.

**What a run leaves in its workspace** never stops the grading, in both arms. One copy function makes the copy that is graded. It copies files and folders, and follows a link only when its target exists inside the workspace. A link that leads outside or nowhere, a loop of links, a pipe or anything else that is neither file nor folder, and what cannot be read are left out, each written to `skipped-files.txt` in the run's folder, which the operator lists by hand. A deliverable that needs a file left out is missing, as always. A workspace with none of these is copied byte for byte as before. A `hidden/` that a run made is removed before the task's hidden checks are copied in, so the checks that run are the task's own files only.

**Infrastructure**, run again: the lab's kinds (first row of the table), and an `internal` failure that starts with `config:`, `container:`, `copy:` or `docker:`.

**Exit 5:** every other `internal` failure and every unknown kind. Any exit 5 stops the round and goes to the maintainer.

## 8. Decision rule

N = 27 counted runs per arm (3 runs of each of the 9 tasks) and N_h = 12 held-out runs per arm (3 of each of the 4 held-out tasks). Let `b` and `p` be the counts of completed-with-quality runs out of N, `b_h` and `p_h` those of the held-out runs, and `cb` and `cp` the costs per correct result. The first rule that holds decides.

1. `b < 14` → report to the maintainer, with nothing built, **whatever P scored**. This is the floor, and it applies to every "go" (supervisor's ruling).

1b. `b_h < 7` (the held-out runs of B that completed) → report to the maintainer, with nothing built. This floor applies to every "go" too.

1c. `p_h − b_h ≥ 3` (the held-out runs that completed, per arm) → report to the maintainer, with nothing built.

2. `p − b ≥ 6` → report to the maintainer, with nothing built.

3. `b − p ≥ 6` → B goes ahead.

4. `|b − p| ≤ 5` and `cb < cp` → B goes ahead.

5. `|b − p| ≤ 5` and `cp < cb` → stop B, and invest in checks and skills instead (path C, or plain Mode B).

6. Otherwise (`cb = cp`) → report to the maintainer, with nothing built.

**How the numbers are computed (PILOT-R2-SPEC section 5):**

- F = ⌊N/2⌋ + 1 = 14 (more than half) and M = ⌈N/5⌉ = 6 (at least a fifth). Rule 1 reads F, rules 2 and 3 read M, rules 4 and 5 read M − 1 = 5.
- F_h = ⌊N_h/2⌋ + 1 = 7 (rule 1b) and M_h = ⌈N_h/5⌉ = 3 (rule 1c).
- The rule is computed only with N counted lines per arm: exactly 3 for every task, runs 1 to 3. Otherwise there is no answer and nothing is built; the report says why.
- **Rules 1b and 1c apply:** the maintainer accepted G1, so `HELD_RULES` is true in `decide.py`.

**Conventions committed with the rule, as in round 1:**

- **Cost per correct result.** The sum, over the arm's 27 counted runs, of `cost_usd` (the Haiku tokens of the picks, repair picks, nodes and turns, recomputed with `runtime/costs.py` at the `anthropic/claude-haiku-5-5` prices of `runtime/prices.json`), divided by the completed count. It is `+∞` when the count is 0.
- **Comparison.** Costs are rounded to 4 decimal places before they are compared.
- **What is excluded.** Grading and infrastructure attempts are reported, never summed into `cb` or `cp`. What an infrastructure attempt spent still counts toward the 4.00 USD cap.

## 9. Deviations

Round 1's deviations D1 to D12 (section 9 of its rule) hold for round 2. The C and D numbers below are round 2's own, from PILOT-R2-SPEC.

| # | Deviation from round 1 | Spec |
|---|---|---|
| C1 | A skill is runnable only when it has a runtime manifest. | 3.1 |
| C2 | A skill that cannot run is never pulled, offered or listed. | 3.1 |
| C3 | Only presets that compile alone on the project are listed. | 3.1 |
| C4 | A preset's note says which documents it writes and whether it changes code. | 3.1 |
| C5 | Nodes are also ordered, softly, by every declared input. | 3.1 |
| C6 | The pick prompt's rules are rewritten, with no worked example. After the rehearsal a fifth rule was added: no target for a document the request only reads or that another target only records in. | 3.1.2 |
| C7 | A repair prompt after a refusal. | 3.1 |
| C8 | `report.bound_new` names the new-document picks bound into a preset node. | 3.1 |
| C9 | The pick is shown the existing documents the request names, within a size limit. Its limit: it shows a document only when the request names it by file name. | 3.1 |
| D1 | The driver runs round 2 only, and a resume also checks the driver's four files. | 3.2 |
| D2 | One repair pick; the line records `skills_match` and `repaired` beside `accurate`. | 3.2 |
| D3 | A `git status` line is not a question. | 3.2 |
| D4 | An `unclassified` reply that asks is answered when the key can, in both arms. | 3.2 |
| D5 | The rule scales with N and adds rules 1b and 1c. | 3.2, 5 |
| D6 | A held-out task with a refused expected compile: P gets `p_skills`. | 3.2 |
| D7 | P records the skills it loaded. | 3.2 |
| D8 | `--pick-only`, the capped rehearsal of the pick, written for the maintainer alone; the supervisor ran the first rehearsal at the maintainer's request. | 3.2 |
| D9 | The report splits every count into original and held-out tasks. | 3.2 |
| D10 | A closing offer is an asked line, in both arms (G5). | 2.6, 3.2 |
| Pick timeout | 600 s for the pick and the repair pick, where round 1's text said 1800 s (its code already had 600 s). | 6 |
| Held-out | 4 tasks written blind after the freeze, by another author; checks and keys changed after the first compile, see section 5. | 4 |
| Keys | The original tasks' keys were patched after round 1, mostly against questions arm B asked, which favours B on them; the report splits `unanswered-question` by set. | 2.5 |
| Rehearsal | G2, run before the freeze (skills_match out of 5, T1 to T5). First: 0, 5, 5, 5, 1. One revision of the compile (C6), then: 0, 5, 5, 5, 5. T1's 0 comes from section picks that compile to two nodes of one skill; no rule was changed for it. | 6 |

## 10. Estimated runs

PILOT-R2-SPEC section 8's table, written before the held-out tasks existed, for N = 27:

| | Per round of 9 tasks | × 3 runs | Upper bound |
|---|---|---|---|
| B | 9 picks, about 43 nodes, about 12 re-runs after answers, at most 9 repair picks: about 70 | about 210 | 300 |
| P | about 2 turns × 9 = 18 | about 55 | 216 |
| Grading (Sonnet 5.5) | 18 or fewer | about 45 | 108 |
| Pick rehearsal (G2) | 5 tasks × 5 picks, plus up to 25 repairs | 25 | 50, and capped at 1.00 USD in all |
| **Total** | | **about 335** | **about 675** |

The expected compiles hold 41 nodes, where the B row assumed about 43.

The caps: 1.00 USD per contained run (1800 s for a node, 600 s for a pick), 4.00 USD per arm run, and 1.00 USD in all for the rehearsal (`--max-usd`).
