# Round 3 of the path B pilot: stage 1

**A check of S3 was unfair.** The critical check on the reminder also asks for 18 hours for islanders, and the project contradicts itself on them. Without that half, P+ would have completed 5 of 9, B+ 2 of 3, and K would have gone on instead of C. The 2 of P to P+ and the 1 of B to B+ come from this half. The figures below are those of the frozen key (RULE.md, section 11).

**Read this first:** B got four corrections before stage 1, the last one after its last trial. No other arm got one of its own (RULE.md, introduction and section 11).

## Completed, cost, cost per completed job

### On the 3 jobs every row has

| arm | completed | cost (USD) | cost per completed job (USD) |
| --- | --- | --- | --- |
| S | 2 of 3 | 3.0554 to 3.0554 | 1.5277 to 1.5277 |
| P+ | 1 of 3 | 2.5790 to 4.0404 | 2.5790 to 4.0404 |
| P | 2 of 3 | 1.6526 to 2.4064 | 0.8263 to 1.2032 |
| C | 2 of 3 | 3.0816 to 3.9764 | 1.5408 to 1.9882 |
| K | 1 of 3 | 2.0601 to 3.4174 | 2.0601 to 3.4174 |
| L | 1 of 3 | 3.8177 to 6.5905 | 3.8177 to 6.5905 |
| H | 3 of 3 | 3.6237 to 4.4491 | 1.2079 to 1.4830 |
| D | 2 of 3 | 3.2686 to 3.8058 | 1.6343 to 1.9029 |
| B | 2 of 3 | 3.0487 to 5.0053 | 1.5243 to 2.5027 |
| B+ | 1 of 3 | 3.7298 to 6.1938 | 3.7298 to 6.1938 |

### Without B, B+, on the 9 jobs those rows have

| arm | completed | cost (USD) | cost per completed job (USD) |
| --- | --- | --- | --- |
| S | 7 of 9 | 9.6413 to 9.6413 | 1.3773 to 1.3773 |
| P+ | 4 of 9 | 6.6050 to 10.4519 | 1.6513 to 2.6130 |
| P | 5 of 9 | 4.3952 to 6.5278 | 0.8790 to 1.3056 |
| C | 5 of 9 | 8.2939 to 10.8384 | 1.6588 to 2.1677 |
| K | 3 of 9 | 6.4584 to 10.6792 | 2.1528 to 3.5597 |
| L | 1 of 9 | 11.0945 to 19.2389 | 11.0945 to 19.2389 |
| H | 9 of 9 | 11.4329 to 14.0128 | 1.2703 to 1.5570 |
| D | 6 of 9 | 9.7045 to 11.6899 | 1.6174 to 1.9483 |

## Where the runs fail

Failed checks of each kind over all checks of that kind; the critical ones are also given apart.

| arm | missing | fact | carried | constraint | code | untouched |
| --- | --- | --- | --- | --- | --- | --- |
| P | all 0/15; critical 0/9 | all 0/42; critical 0/30 | all 15/135; critical 6/60 | all 10/237; critical 4/114 | all 0/12; critical 0/12 | all 1/45; critical 1/30 |
| P+ | all 0/15; critical 0/9 | all 0/42; critical 0/30 | all 12/135; critical 6/60 | all 12/237; critical 6/114 | all 0/12; critical 0/12 | all 1/45; critical 1/30 |
| C | all 0/15; critical 0/9 | all 0/42; critical 0/30 | all 9/135; critical 2/60 | all 6/237; critical 3/114 | all 0/12; critical 0/12 | all 1/45; critical 1/30 |
| K | all 0/15; critical 0/9 | all 0/42; critical 0/30 | all 10/135; critical 6/60 | all 13/237; critical 6/114 | all 0/12; critical 0/12 | all 1/45; critical 1/30 |
| L | all 0/15; critical 0/9 | all 0/42; critical 0/30 | all 11/135; critical 6/60 | all 17/237; critical 8/114 | all 0/12; critical 0/12 | all 2/45; critical 2/30 |
| H | all 0/15; critical 0/9 | all 0/42; critical 0/30 | all 3/135; critical 0/60 | all 5/237; critical 0/114 | all 0/12; critical 0/12 | all 0/45; critical 0/30 |
| D | all 0/15; critical 0/9 | all 1/42; critical 0/30 | all 6/135; critical 2/60 | all 6/237; critical 1/114 | all 0/12; critical 0/12 | all 0/45; critical 0/30 |
| B | all 1/5; critical 1/3 | all 4/14; critical 3/10 | all 9/45; critical 5/20 | all 28/79; critical 13/38 | all 0/4; critical 0/4 | all 0/15; critical 0/10 |
| B+ | all 1/5; critical 1/3 | all 4/14; critical 3/10 | all 10/45; critical 5/20 | all 29/79; critical 14/38 | all 0/4; critical 0/4 | all 0/15; critical 0/10 |
| S | all 0/15; critical 0/9 | all 0/42; critical 0/30 | all 5/135; critical 1/60 | all 5/237; critical 1/114 | all 0/12; critical 0/12 | all 0/45; critical 0/30 |

- P: the kind that fails most is carried. Checks that fail most: S1:help-start (3 runs), S2:full-name-and-address (3 runs), S3:no-trace-of-the-old-rule (3 runs), S3:counter-papers (2 runs), S2:last-day-of-the-old-price (1 run).
- P+: the kind that fails most is carried. Checks that fail most: S2:full-name-and-address (3 runs), S3:no-trace-of-the-old-rule (3 runs), S3:reminder-twelve-hours-before-the-end (3 runs), S1:help-start (2 runs), S3:counter-papers (2 runs).
- C: the kind that fails most is carried. Checks that fail most: S1:help-start (3 runs), S3:no-trace-of-the-old-rule (3 runs), S3:counter-papers (2 runs), S2:full-name-and-address (1 run), S2:last-day-of-the-old-price (1 run).
- K: the kind that fails most is carried. Checks that fail most: S2:long-thursday-is-called-so (3 runs), S3:no-trace-of-the-old-rule (2 runs), S3:other-help-pages (2 runs), S3:reminder-twelve-hours-before-the-end (2 runs), S1:course-gear-free (1 run).
- L: the kind that fails most is carried. Checks that fail most: S2:long-thursday-is-called-so (3 runs), S3:no-trace-of-the-old-rule (3 runs), S3:reminder-twelve-hours-before-the-end (3 runs), S1:course-gear-free (2 runs), S1:help-is-short (2 runs).
- H: the kind that fails most is carried. Checks that fail most: S2:full-name-and-address (2 runs), S3:screens-fit (2 runs), S1:help-is-short (1 run), S2:last-day-on-the-pages (1 run), S2:old-hours-only-as-old (1 run).
- D: the kind that fails most is carried. Checks that fail most: S3:screens-fit (3 runs), S2:full-name-and-address (2 runs), S3:counter-papers (2 runs), S3:no-trace-of-the-old-rule (2 runs), S2:last-day-of-the-old-price (1 run).
- B: the kind that fails most is constraint. Checks that fail most: S2:24-hour-clock (1 run), S2:all-pieces-are-there (1 run), S2:announcement-length (1 run), S2:answer-length (1 run), S2:answers-keep-the-form (1 run).
- B+: the kind that fails most is constraint. Checks that fail most: S2:24-hour-clock (1 run), S2:all-pieces-are-there (1 run), S2:announcement-length (1 run), S2:answer-length (1 run), S2:answers-keep-the-form (1 run).
- S: the kind that fails most is carried. Checks that fail most: S2:full-name-and-address (3 runs), S3:no-trace-of-the-old-rule (2 runs), S1:help-start (1 run), S2:old-hours-only-as-old (1 run), S2:old-price-next-to-the-new (1 run).

## Per arm

### P

- Completed: 5 of 9; mean score: 0.956
- Cost (USD): 4.3952 to 6.5278; the strong model's share: 0% of the low, 0% of the high
- Median model time, calls added up: 471.3 s; median questions: 0; releases: 0
- Checks per run: 0.00

### P+

- Completed: 4 of 9; mean score: 0.948
- Cost (USD): 6.6050 to 10.4519; the strong model's share: 0% of the low, 0% of the high
- Median model time, calls added up: 955.6 s; median questions: 0; releases: 0
- Checks per run: 1.00
- P+: repair: ran 9, empty 0, check-failed 0, not-completed 0, null 0
- P+: ended: empty 0, same-list 0, all-rounds 9, cap 0, check-failed 0, null 0

### C

- Completed: 5 of 9; mean score: 0.976
- Cost (USD): 8.2939 to 10.8384; the strong model's share: 41% of the low, 31% of the high
- Median model time, calls added up: 807.1 s; median questions: 0; releases: 0
- Checks per run: 1.00
- C: repair: ran 9, empty 0, check-failed 0, not-completed 0, null 0
- C: ended: empty 0, same-list 0, all-rounds 9, cap 0, check-failed 0, null 0

### K

- Completed: 3 of 9; mean score: 0.948
- Cost (USD): 6.4584 to 10.6792; the strong model's share: 0% of the low, 0% of the high
- Median model time, calls added up: 1104.8 s; median questions: 0; releases: 0
- Checks per run: 1.00
- K: repair: ran 9, empty 0, check-failed 0, not-completed 0, null 0
- K: ended: empty 0, same-list 0, all-rounds 9, cap 0, check-failed 0, null 0

### L

- Completed: 1 of 9; mean score: 0.937
- Cost (USD): 11.0945 to 19.2389; the strong model's share: 0% of the low, 0% of the high
- Median model time, calls added up: 2121.0 s; median questions: 0; releases: 0
- Checks per run: 4.00
- L: repair: ran 9, empty 0, check-failed 0, not-completed 0, null 0
- L: ended: empty 0, same-list 0, all-rounds 9, cap 0, check-failed 0, null 0

### H

- Completed: 9 of 9; mean score: 1.000
- Cost (USD): 11.4329 to 14.0128; the strong model's share: 57% of the low, 47% of the high
- Median model time, calls added up: 863.2 s; median questions: 0; releases: 0
- Checks per run: 1.00
- H: repair: ran 7, empty 2, check-failed 0, not-completed 0, null 0
- H: ended: empty 2, same-list 0, all-rounds 7, cap 0, check-failed 0, null 0

### D

- Completed: 6 of 9; mean score: 0.988
- Cost (USD): 9.7045 to 11.6899; the strong model's share: 65% of the low, 54% of the high
- Median model time, calls added up: 1289.6 s; median questions: 1; releases: 0
- Checks per run: 1.00
- D: repair: ran 6, empty 3, check-failed 0, not-completed 0, null 0
- D: ended: empty 3, same-list 0, all-rounds 6, cap 0, check-failed 0, null 0

### B

- Completed: 2 of 3; mean score: 0.728
- Cost (USD): 3.0487 to 5.0053; the strong model's share: 0% of the low, 0% of the high
- Median model time, calls added up: 1638.0 s; median questions: 0; releases: 15
- Checks per run: 0.00

### B+

- Completed: 1 of 3; mean score: 0.716
- Cost (USD): 3.7298 to 6.1938; the strong model's share: 0% of the low, 0% of the high
- Median model time, calls added up: 2109.5 s; median questions: 0; releases: 15
- Checks per run: 0.67
- B+: repair: ran 2, empty 0, check-failed 0, not-completed 1, null 0
- B+: ended: empty 0, same-list 0, all-rounds 2, cap 0, check-failed 0, null 1

### S

- Completed: 7 of 9; mean score: 0.992
- Cost (USD): 9.6413 to 9.6413; the strong model's share: 100% of the low, 100% of the high
- Median model time, calls added up: 269.8 s; median questions: 0; releases: 0
- Checks per run: 0.00

## What each check brought

- P to P+: 0 critical checks went from fail to pass, 2 from pass to fail (9 pairs of runs).
- P to C: 5 critical checks went from fail to pass, 0 from pass to fail (9 pairs of runs).
- B to B+: 0 critical checks went from fail to pass, 1 from pass to fail (3 pairs of runs).
- L, round 1, raw checks: 1 critical check went from fail to pass, 3 from pass to fail (9 runs).
- L, round 2, raw checks: 1 critical check went from fail to pass, 2 from pass to fail (9 runs).
- L, round 3, raw checks: 0 critical checks went from fail to pass, 6 from pass to fail (9 runs).
- L, round 4, raw checks: 1 critical check went from fail to pass, 0 from pass to fail (9 runs).
- L ended with an empty check in 0 runs; 0 of them completed.

## The process and the pieces

- B: steps done 15 of 15; steps that saw the original code: 0; dependents offered 0, accepted 0
- B+: steps done 15 of 15; steps that saw the original code: 0; dependents offered 0, accepted 0
- D: pieces per plan: 6 to 8, mean 7.1; pieces done 64 of 64

## Copied text

- C: copied share: mean 0.00, highest 0.00; longest reply of the strong model: 878 words
- H: copied share: mean 0.04, highest 0.13; longest reply of the strong model: 2366 words
- D: copied share: mean 0.04, highest 0.15; longest reply of the strong model: 2437 words
- S: copied share: none; longest reply of the strong model: 631 words
- Runs with a copied share above 0.10: H S2 run 1 (0.11), H S2 run 2 (0.11), H S2 run 3 (0.13), D S2 run 2 (0.13), D S2 run 3 (0.15)

## Skills loaded

- P: none
- P+: none
- C: none
- K: none
- L: none
- H: none
- D: none
- B: eng-architecture (1 run), eng-code-review (2 runs), eng-docs (1 run), eng-impact-analysis (1 run), eng-integration-tests (1 run), eng-refactor (1 run), eng-tradeoffs (1 run), eng-unit-tests (1 run), ops-pull-request (2 runs), product-feature-spec (1 run)
- B+: eng-architecture (1 run), eng-code-review (2 runs), eng-docs (1 run), eng-impact-analysis (1 run), eng-integration-tests (1 run), eng-refactor (1 run), eng-tradeoffs (1 run), eng-unit-tests (1 run), ops-pull-request (2 runs), product-feature-spec (1 run)
- S: none

## Use and money

- Weekly use: 0.17 at the first run, 0.19 at the last
- Money really spent: 56.1067 to 75.5393 USD (every line of the file, each call once)
- Failed attempts are counted only where a line holds them.
- Calls whose requests show less than their tokens: 310 short in output only, 0 with a missing request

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
- The arm of stage 1 was chosen on 3 kinds of work only: those of S1, S2 and S3.

This report writes no lab evidence and moves no band.
