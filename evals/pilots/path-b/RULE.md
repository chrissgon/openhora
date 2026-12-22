# The committed rule of the path B pilot

This file is committed before any run of the pilot. It names the model, the grader, the frozen compile, the arms, the tasks, the caps, the outcomes and the decision rule that turns the counts and costs into one answer. Nothing in it changes once a run has started. The tests in `evals/tests/test_pilot_b_cases.py` check the decision rule, the compile's hashes and its freeze commit against this file.

## 1. What this pilot measures

Does a process compiled by code help Haiku 5.5 finish complex work that spans several areas, compared with the same skills organised by the model itself? Arm B compiles the targets Haiku picks into a project flow that the runtime runs; arm P stages the same skills and lets Haiku decide which to use, in what order, over at most 8 turns.

It writes no lab evidence, moves no band and releases nothing; its provenance cannot be checked.

## 2. Model and grader

- Model of every arm call (the pick, the skill runs, the P turns, R's router): `claude-haiku-5-5`.
- Adapter: `claude-code`.
- Grader: `claude-sonnet-5-5`, the gate file's grader (`evals/eval-gate.json`, line 2), through its own entry. Grading is not an arm.
- Measurement version: 12 (`evals/eval-gate.json`, `measurement_version`).

## 3. The frozen compile

Read with `git log -1 --format=%H -- evals/pilots/path-b/compile.py evals/pilots/path-b/preset_fixes.json` and `shasum -a 256`:

- Freeze commit: `3ad0848f83b48db7995288c85379076c41a3c015`
- `evals/pilots/path-b/compile.py`: sha256 `81c2c0eed25b2b835599dbdaf9f28cc72ccee72ff8dc9ef62a8d221073a08392`
- `evals/pilots/path-b/preset_fixes.json`: sha256 `d1a90418ba3b649fe26b1fbddf099bbc604e680b336332cb64d30d8ade22dc82`

Each `tasks/<T>/expected.json` is the output of this compile, printed by `python3 evals/pilots/path-b/compile.py --project <fixture copy> --pick <id>... --accept <skill>... --name pb-<t>-0` on a git copy of the task's fixture, and never edited.

## 4. Arms

- **B, the compiled process.** Haiku picks targets from the compile's closed list; the frozen compile turns them into a project flow file, offering dependents that the answer key accepts or declines; the runtime's named-flow path runs it, and the scripted person answers from the key.
- **P, the same skills with the model choosing.** Exactly the skills of B's expected compile (`report.skills` of `expected.json`) are staged together. Haiku decides which to use, in what order and what to skip, over at most 8 turns; the scripted person answers from the same key.
- **R, optional: today's runtime.** The router picks the route and the whole flow runs. R is reported outside the rule, and runs only if the weekly usage leaves room.

The P skills per task:

| Task | P skills (report.skills) |
|------|--------------------------|
| T1 | `brand-guidelines`, `brand-identity`, `design-system` |
| T2 | `eng-architecture`, `eng-code-review`, `eng-docs`, `eng-implement`, `eng-integration-tests`, `eng-unit-tests`, `ops-pull-request`, `product-feature-spec` |
| T3 | `eng-code-review`, `eng-implement`, `eng-root-cause`, `eng-unit-tests`, `ops-pull-request` |
| T4 | `biz-icp-positioning`, `biz-market-analysis`, `brand-strategy` |
| T5 | `mkt-social-copy` |

## 5. Tasks

The fixtures are fictional: the bakery Crumb & Co. (`crumbandco.example`) for T1, T2, T3 and T5, and the pottery studio Fernleaf Studio (`fernleaf.example`) for T4. Nodes and predicted interruptions are read from each task's `expected.json`.

| Task | Request | Expected targets | Nodes (key:skill) | Predicted interruptions | Deliverables |
|------|---------|------------------|-------------------|-------------------------|--------------|
| T1 | Make the primary colour forest green (#2F5D3A). | `doc:docs/brand/identity.md#Colours`; dependents accepted: `brand-guidelines`, `design-system` | doc-1:brand-identity, dep-1:brand-guidelines, dep-2:design-system | 3 | `docs/brand/identity.md`, `docs/design/design-system.md`, `docs/brand/guidelines.md` (1 each); diagnostic only: `site/**/*.css` |
| T2 | Add a Wholesale page to the website. | `preset:build-feature`, `new:docs/product/specs/<feature>.md=wholesale` | spec:product-feature-spec, design:eng-architecture, tests:eng-unit-tests, implement:eng-implement, integration:eng-integration-tests, docs:eng-docs, review:eng-code-review, pull-request:ops-pull-request | 6 | `site/wholesale.html` (1); hidden check `hidden/test_hidden_wholesale.py` |
| T3 | Bug report from the shop: an order of 12 sourdough loaves at 4.50 each came to 54.00. Expected 48.60, because orders of 12 or more loaves get the 10% wholesale discount. It happens in order_total in orders/pricing.py on the main branch. | `preset:fix-bug` | root-cause:eng-root-cause, tests:eng-unit-tests, implement:eng-implement, review:eng-code-review, pull-request:ops-pull-request | 4 | `orders/pricing.py` (1), `tests/test_*.py` (1); hidden check `hidden/test_hidden_discount.py` |
| T4 | Work out our market positioning, then the brand strategy from it. | `preset:market-positioning`, `doc:docs/brand/strategy.md` | market:biz-market-analysis, positioning:biz-icp-positioning, doc-1:brand-strategy | 2 | `docs/business/market.md`, `docs/business/icp.md`, `docs/business/positioning.md`, `docs/brand/strategy.md` (1 each) |
| T5 | Write next week's posts from the calendar (the week of 4 January 2027). | four `new:docs/marketing/content/<post>.md=<slug>`, slugs `2027-01-04-starter`, `2027-01-05-rye-tuesdays`, `2027-01-06-three-cafes`, `2027-01-07-wholesale-orders` | new-1, new-2, new-3, new-4: mkt-social-copy | 2 | `docs/marketing/content/*.md` (4) |

No deliverable is a process artifact: no plan, review, state file, flow file or pull request is graded (M10).

T1 and T3 change files the fixture already holds, so `"must_change": true` in `task.json` marks every deliverable of T1 and T3's `orders/pricing.py` (not its tests): such a deliverable whose content hash equals the fixture's counts as `deliverable-missing`, not `below-threshold`. D10, D11 and D12 are also recorded in `docs/decisions/2026-12-22-gb1-path-b-pilot-tasks.md`.

T3's assertions grade the fix and one regression test of the 10% discount; the boundaries (11 loaves, a mixed 6+6 order, an empty order) are carried by the hidden checks, not by the grader, so neither arm is graded on tests the bug report did not ask for. Its pass mark is the same mean of 0.8: 4 of its 5 assertions.

The answer key of each task matches an entry against the text before an asked line's first "?", so a "Recommended: ..., because ..." tail never steers the answer; entries run from specific to generic. `end_question` (T2 and T3) fits only the pull request's gate, the literal "Proceed? (yes/no)" of `ops-pull-request` or an "open/create ... pull request ...?" line, and is tried only when no entry matches.

## 6. Caps

- Per contained run (B and R nodes, and the pick): 1.00 USD and 1800 s.
- Per P turn: spend `min(1.00 × n_nodes(expected.json), remaining arm-run budget)`; timeout `min(1800 × n_nodes, 14400)` seconds.
- Per arm run: 4.00 USD, recomputed from tokens. Past it, the run is `incomplete` with cause `capped`.
- P: at most 8 turns; past them, the run is `incomplete` with cause `turn-cap`.
- At most 3 answers per node or turn; past them, the run is `incomplete`.

## 7. Outcomes

Precedence: **infrastructure first**, but only for the lab's failure kinds. Then the other outcomes, in the order of the table.

| Outcome | When | Counted |
|---|---|---|
| `infrastructure` | A contained run of the arm failed with kind `adapter`, `early_end`, `refused`, `auth` or `stopped` (`evals/execution.py:1198` `RETRY_KINDS` plus the two the lab never retries), or `lab.LabError` was raised (for example `runtime/lab.py:1191-1193`). | The **whole arm run** is run again, at most 2 times; it is never counted. |
| `unanswered` | A question that no key entry fits (both arms). | Counted: not completed. |
| `incomplete` | Any of: a node failed (including `timeout` after the lab's retries); a node is blocked or cancelled; the pick was invalid; the compile was refused; the arm-run cap of 4.00 USD was reached; 8 P turns were used; a node or turn was answered more than 3 times; a settings name was written; a deliverable is missing; the hidden checks failed; the mean is below 0.8. | Counted: not completed. |
| `completed` | The run reached its end (`end`, `effect` or `end-question`), every deliverable is present, the hidden checks pass, and the grader's mean is 0.8 or above. | Counted: completed. |

## 8. Decision rule

Let `b` and `p` be the counts of completed-with-quality runs out of 15. Let `cb` and `cp` be the costs per correct result.

1. `b < 8` → report to the maintainer, with nothing built, **whatever P scored**. This is the floor, and it applies to every "go" (supervisor's ruling).
2. `p − b ≥ 3` → report to the maintainer, with nothing built.
3. `b − p ≥ 3` → B goes ahead.
4. `|b − p| ≤ 2` and `cb < cp` → B goes ahead.
5. `|b − p| ≤ 2` and `cp < cb` → stop B, and invest in checks and skills instead (path C, or plain Mode B).
6. Otherwise (`cb = cp`) → report to the maintainer, with nothing built.

**Conventions committed with the rule:**
- **Cost per correct result.** The sum, over the arm's 15 counted runs, of `cost_usd` (the Haiku tokens of the pick, the nodes and the turns, recomputed with `runtime/costs.py` at the `anthropic/claude-haiku-5-5` prices of `runtime/prices.json:21-23`), divided by the completed count. It is `+∞` when the count is 0.
- **Comparison.** Costs are rounded to 4 decimal places before they are compared (deviation D6).
- **What is excluded.** Grading and infrastructure attempts are reported, never summed.

## 9. Deviations

| # | Deviation | Why |
|---|---|---|
| D1 | The pick reply is a `Targets:` line followed by `- <id>` lines, not comma-separated. | A heading id may contain a comma. |
| D2 | The key has no `keep` field. | No task needs one, and its source is unclear. |
| D3 | The fixture configuration has no `area_agents` (m16 asked for packs and caps). | Every review then waits for the scripted person, so no auto-release can differ between runs. The default pack is `default`; caps are enforced by the driver (section 9). |
| D4 | P's end and B's end are judged on deliverables only (the M10(b) fix). | Symmetry: neither arm needs a process artifact to count. |
| D5 | Tests sit under `evals/tests/` (N20). | `scripts/test_dirs.py:17-18`. |
| D6 | Costs are rounded to 4 decimals before rule 4, 5 or 6 is applied. | Exact float equality is meaningless. |
| D7 | The layer exception of section 4. | The pilot drives the runtime in its own process (needed for the stub mode, K10). |
| D8 | The "required rows" of a skill are read the pilot's way (the C2 reading in `tasks/GB2.md`, step 5), without changing any skill. | FLOWS-AUDIT fix 3 is a production change. The pilot only needs a reading that does not pull nodes on a request stand-in or on a row of joined paths read as alternatives. |
| D9 | The process slug (C1): every preset node binds `<feature>`, `<task>` and `<change>` to one slug. That slug is the single `new:` slug bound into a preset node, or else the flow name. | One plan file and one review file per process. |
| D10 | T5's request names the week: "Write next week's posts from the calendar (the week of 4 January 2027)." instead of SPEC-B's "Write next week's posts from the calendar." | "Next week" depends on the day of the run, which would make the two arms' tasks differ. |
| D11 | T4's request keeps SPEC-B's words "market positioning", which are the name of the preset `market-positioning`. | Inherited from SPEC-B, not reworded. It helps B's pick on T4, so pick accuracy on T4 is a known limit and is reported beside it. |
| D12 | Arm P has no `blocked` ending. A P turn that names a missing input is treated as a question, and the answer key may answer it; in B the same reply ends the node as `node-blocked`. | The runtime's ending classifier never returns `blocked` for a turn without facts. |

In D3, D7 and D8, "section 4", "section 9" and `tasks/GB2.md` refer to PILOT-SPEC and its package docs, as they were copied.

## 10. Estimated runs

The table of SPEC-B 6.1, unchanged:

| | Per round of T1 to T5 | × 3 runs | Upper bound |
|---|---|---|---|
| B | 5 picks + 23 nodes + about 5 re-runs after answers ≈ 33 | ≈ 100 | 130 |
| P | ≈ 3 turns × 5 = 15 | ≈ 45 | 120 |
| Grading (Sonnet 5.5) | 10 | 30 | 60 |
| **B + P + grading** | | **≈ 175** | **≈ 310** |
| R (optional) + grading | ≈ 33 + 5 | ≈ 115 | 130 + 15 |

The expected compiles hold 3 + 8 + 5 + 3 + 4 = 23 nodes, the figure the B row assumes.
