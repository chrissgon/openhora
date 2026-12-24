# Round 3 of the path B pilot: stage 2

On the raw checks the answer would be: drop path B, improve the skills.

Answer: the strong model alone is better: use it, build no process.

Without H: drop path B, improve the skills.

B+ against P+: drop at 2 repetitions.

H was added after its result in stage 1 was seen, by the maintainer's decision. It needs one job more than the others for a pass (RULE.md, section 11).

**Read this first:** B got four corrections before stage 1, the last one after its last trial. No other arm got one of its own (RULE.md, introduction and section 11).

## Notes beside the answer

- Without an unfair half of one check of S3, stage 1 would have sent K instead of C (RULE.md, section 11).

## Completed, cost, cost per completed job

### On the 12 jobs every row has

| arm | completed | cost (USD) | cost per completed job (USD) |
| --- | --- | --- | --- |
| S | 11 of 12 | 21.1242 to 21.1242 | 1.9204 to 1.9204 |
| P+ | 6 of 12 | 11.3030 to 17.6736 | 1.8838 to 2.9456 |
| C | 8 of 12 | 14.1068 to 18.0681 | 1.7634 to 2.2585 |
| H | 8 of 12 | 18.8180 to 22.6074 | 2.3523 to 2.8259 |
| B+ | 1 of 12 | 9.9411 to 16.4438 | 9.9411 to 16.4438 |

### Without S's limit, on the 12 jobs the other rows have

| arm | completed | cost (USD) | cost per completed job (USD) |
| --- | --- | --- | --- |
| S (its own 12 jobs only) | 11 of 12 | 21.1242 to 21.1242 | 1.9204 to 1.9204 |
| P+ | 6 of 12 | 11.3030 to 17.6736 | 1.8838 to 2.9456 |
| C | 8 of 12 | 14.1068 to 18.0681 | 1.7634 to 2.2585 |
| H | 8 of 12 | 18.8180 to 22.6074 | 2.3523 to 2.8259 |
| B+ | 1 of 12 | 9.9411 to 16.4438 | 9.9411 to 16.4438 |

## Where the runs fail

Failed checks of each kind over all checks of that kind; the critical ones are also given apart.

| arm | missing | fact | carried | constraint | code | untouched |
| --- | --- | --- | --- | --- | --- | --- |
| P+ | all 6/152; critical 5/104 | all 27/384; critical 13/144 | all 59/688; critical 18/280 | all 177/1256; critical 66/528 | all 42/360; critical 16/200 | all 6/208; critical 0/88 |
| C | all 7/152; critical 6/104 | all 21/384; critical 10/144 | all 51/688; critical 14/280 | all 153/1256; critical 55/528 | all 28/360; critical 9/200 | all 3/208; critical 0/88 |
| H | all 2/152; critical 0/104 | all 12/384; critical 0/144 | all 43/688; critical 12/280 | all 56/1256; critical 11/528 | all 3/360; critical 1/200 | all 0/208; critical 0/88 |
| B+ | all 18/38; critical 9/26 | all 55/96; critical 19/36 | all 78/172; critical 24/70 | all 178/314; critical 75/132 | all 15/90; critical 5/50 | all 0/52; critical 0/22 |
| S | all 0/38; critical 0/26 | all 0/96; critical 0/36 | all 2/172; critical 0/70 | all 11/314; critical 2/132 | all 2/90; critical 0/50 | all 2/52; critical 0/22 |

- P+: the kind that fails most is constraint. Checks that fail most: L1:rule-goodwill (7 runs), L6:nobody-is-told-to-bring-a-microwave (7 runs), L3:partner-machine-texts-name-the-fee-and-no-pause (6 runs), L4:help-how-long-and-paying (6 runs), L4:help-number-not-name-and-no-place (6 runs).
- C: the kind that fails most is constraint. Checks that fail most: L1:rule-goodwill (7 runs), L4:help-how-long-and-paying (7 runs), L6:nobody-is-told-to-bring-a-microwave (7 runs), L3:partner-machine-texts-name-the-fee-and-no-pause (6 runs), L4:help-number-not-name-and-no-place (6 runs).
- H: the kind that fails most is carried. Checks that fail most: L4:help-number-not-name-and-no-place (8 runs), L6:place-reads-the-same (8 runs), L3:partner-machine-texts-name-the-fee-and-no-pause (6 runs), L4:help-how-long-and-paying (6 runs), L6:nobody-is-told-to-bring-a-microwave (5 runs).
- B+: the kind that fails most is fact. Checks that fail most: L1:account-with-credit-stays-open (2 runs), L1:card-pays-nothing-or-fifty-cents (2 runs), L1:confirmation-names-each-way (2 runs), L1:credit-add-and-show (2 runs), L1:credit-export-form (2 runs).
- S: the kind that fails most is untouched. Checks that fail most: L3:agreement-keeps-its-other-clauses (2 runs), L4:what-comes-back-comes-in (2 runs), L1:blocked-customer (1 run), L1:rule-goodwill (1 run), L3:second-message-says-how-far-it-is (1 run).

## Per arm

### P+

- Completed: 19 of 48; mean score: 0.908
- Cost (USD): 46.4033 to 72.9570; the strong model's share: 0% of the low, 0% of the high
- Median model time, calls added up: 1147.6 s; median questions: 0; releases: 0
- Checks per run: 1.00
- P+: repair: ran 48, empty 0, check-failed 0, not-completed 0, null 0
- P+: ended: empty 0, same-list 0, all-rounds 48, cap 0, check-failed 0, null 0

### C

- Completed: 23 of 48; mean score: 0.926
- Cost (USD): 62.1768 to 80.2854; the strong model's share: 43% of the low, 33% of the high
- Median model time, calls added up: 907.8 s; median questions: 0; releases: 0
- Checks per run: 1.00
- C: repair: ran 48, empty 0, check-failed 0, not-completed 0, null 0
- C: ended: empty 0, same-list 0, all-rounds 48, cap 0, check-failed 0, null 0

### H

- Completed: 29 of 48; mean score: 0.981
- Cost (USD): 75.7890 to 91.6513; the strong model's share: 61% of the low, 50% of the high
- Median model time, calls added up: 1001.2 s; median questions: 0; releases: 0
- Checks per run: 1.00
- H: repair: ran 46, empty 2, check-failed 0, not-completed 0, null 0
- H: ended: empty 2, same-list 0, all-rounds 46, cap 0, check-failed 0, null 0

### B+

- Completed: 1 of 12; mean score: 0.538
- Cost (USD): 9.9411 to 16.4438; the strong model's share: 0% of the low, 0% of the high
- Median model time, calls added up: 1464.7 s; median questions: 2; releases: 73
- Checks per run: 0.67
- B+: repair: ran 8, empty 0, check-failed 0, not-completed 4, null 0
- B+: ended: empty 0, same-list 0, all-rounds 8, cap 0, check-failed 0, null 4

### S

- Completed: 11 of 12; mean score: 0.993
- Cost (USD): 21.1242 to 21.1242; the strong model's share: 100% of the low, 100% of the high
- Median model time, calls added up: 512.1 s; median questions: 0; releases: 0
- Checks per run: 0.00

## What each check brought

- P to P+: no run in both.
- P to C: no run in both.
- B to B+: no run in both.

## The process and the pieces

- B+: steps done 73 of 73; steps that saw the original code: 1 (doc-1); dependents offered 0, accepted 0

## Copied text

- C: copied share: mean 0.00, highest 0.00; longest reply of the strong model: 1131 words
- H: copied share: mean 0.00, highest 0.00; longest reply of the strong model: 2715 words
- S: copied share: none; longest reply of the strong model: 645 words
- No run with a copied share above 0.10.

## Skills loaded

- P+: none
- C: none
- H: none
- B+: design-brief (2 runs), design-handoff (2 runs), design-system (2 runs), design-ux-flows (2 runs), eng-architecture (4 runs), eng-code-review (7 runs), eng-docs (4 runs), eng-impact-analysis (2 runs), eng-implement (3 runs), eng-integration-tests (4 runs), eng-refactor (2 runs), eng-root-cause (2 runs), eng-tradeoffs (2 runs), eng-unit-tests (6 runs), ops-pull-request (8 runs), product-backlog (1 run), product-feature-spec (4 runs), product-prd (2 runs)
- S: none

## Use and money

- Weekly use: 0.58 at the first run, 0.64 at the last
- Money really spent: 238.6462 to 308.7966 USD (every line of the file, each call once)
- Failed attempts are counted only where a line holds them.
- Calls whose requests show less than their tokens: 889 short in output only, 2 with a missing request

## Hidden defects of the runtime

These rules of the fixtures and the driver removed obstacles that would only hurt B. A "keep path B" means they must be fixed in the product:

- The runtime refuses a code step after a step that edits a tracked document (so B's git leaves `docs/` out, except `docs/workbench/flows/`).
- A file under an ignored `docs/` that is not `.md` does not reach a step, unless its skill declares it (so every file under `docs/` is a `.md` file).
- A step outside the code areas brings back only what it writes under `docs/` (so every written deliverable that is not code is under `docs/`).
- A step gets `AGENTS.md` only if its skill declares it (so the driver gives it to every step).
- A pull request needs a change outside the documents. In a task whose files are all under `docs/`, B's last step is refused before any model call and counts as not done, and no file is lost.
- The runtime deletes no document: one that a step of B deletes stays in B's project, and in the other arms it is gone.

## What this round cannot say

- A drop means that no gain of about 25 points or more was seen, not that there is no gain.
- Path B with a strong check was not tested. If H passes and B does not, that does not say the process is worse.
- C was chosen, and H was added, on 3 kinds of work only: those of S1, S2 and S3.

This report writes no lab evidence and moves no band.
