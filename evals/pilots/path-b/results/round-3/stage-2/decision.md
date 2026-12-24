# Round 3 of the path B pilot: the answer of stage 2

Stage 2: 168 runs from 2026-12-23 to 2026-12-24, commit `3bcad261712e9e8f18407aebbac0c4795a882652`, sealed tasks L1 to L6. `report.md` is the report, made by the frozen programs at the last look. `runs.jsonl` holds the raw lines; `runs-adjudicated.jsonl` holds the lines after the blind reading, and these decide (`RULE.md` section 5). Both files also start with the 78 lines of stage 1, as the programs read them; those 78 are the raw ones in both files, and the read lines of stage 1 are in `../stage-1/`.

The cheap model is Haiku 5.5 and the strong one is Sonnet 5.5.

## The answer

| Question | Answer |
| --- | --- |
| The answer by the rule | **The strong model alone is better: use it, build no process.** |
| Without H, the arm added after stage 1 | Drop path B, improve the skills. |
| On the raw checks, before the blind reading | Drop path B, improve the skills. H would not have passed. |

**The result on the raw checks is another one.** The read one decides because the rule said so before any run (`RULE.md` section 5): a check that reads free text can fail a right answer in other words, so a reader who does not know the arm looks at such failures, and the result after the reading decides for every arm alike.

## Each arm at each look

The gain is the completed runs of an arm minus those of P+, over the same repetitions (6 jobs each).

| Look | Runs per arm | P+ completed | C | H | B+ | S |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 12 | 6, goes on | not run | not run | not run | not run |
| 2 | 12 | 6 | 8, goes on | 8, goes on | 1, **dropped** | 11 (its only 12) |
| 3 | 24 | 11 | 13, goes on | 15, goes on | | |
| 4 | 36 | 14 | 18, goes on | 22, goes on | | |
| 5 | 48 | 19 | 23, **dropped** | 29, **passes** | | |

- H passes with a gain of 10, and the bar for H at 48 runs is 10: one job less and it would have been dropped.
- H is ahead of P+ in 4 tasks (L1, L4, L5, L6) and behind in none. Its high cost is under 2 times the low cost of P+.
- P+ did not complete 11 of its first 12, so the round did not stop there.

## The same 12 jobs

| Arm | Completed | Cost per completed job (USD, list prices) |
| --- | --- | --- |
| S, the strong model alone | 11 | 1.92 |
| H, the strong model at both ends | 8 | 2.35 to 2.83 |
| C, a strong check at the end | 8 | 1.76 to 2.26 |
| P+, the cheap model with its own check | 6 | 1.88 to 2.95 |
| B+, path B | 1 | 9.94 to 16.44 |

S completed at least as many jobs as H, and its cost per completed job is not higher. That is why the answer is the strong model alone.

## The blind reading

The controls are mixed into each batch and not named. A batch is void when the reader calls 2 or more of the wrong ones right. No batch was void.

| Look | Wrong controls called right | Right controls called wrong | Checks of real cases read | Of those, called right | Readers, one per case |
| --- | --- | --- | --- | --- | --- |
| 1 | 0 of 12 | 0 of 10 | 22 | 10 | 18 |
| 2 | 0 of 12 | 0 of 10 | 86 | 26 | 34 |
| 3 | 0 of 12 | 1 of 8 | 30 | 14 | 26 |
| 4 | 0 of 12 | 1 of 8 | 47 | 24 | 27 |
| 5 | 0 of 12 | 0 of 8 | 24 | 12 | 23 |

## Checks read and turned

Counted by code from `runs.jsonl`, `runs-adjudicated.jsonl` and the `reads` marks of the tasks' keys, over the 168 lines of stage 2. Equal projects with the same failed checks were read once, so the checks read here, counted run by run (254), are more than the decisions of the table above (209).

| Arm | Runs | Checks read | Checks turned | Completed, raw | Completed, read |
| --- | --- | --- | --- | --- | --- |
| P+ | 48 | 60 | 25 | 11 | 19 |
| C | 48 | 50 | 28 | 12 | 23 |
| H | 48 | 42 | 26 | 18 | 29 |
| B+ | 12 | 96 | 3 | 0 | 1 |
| S | 12 | 6 | 4 | 8 | 11 |
| All | 168 | 254 | 86 | 49 | 83 |

## The blind review of H

18 pairs of H and P+, 3 per task, judged by one fresh Opus agent that had read no batch of the reading: **H preferred in 12, P+ in 6, equal in 0**. A clear loss is P+ preferred in 13 or more, so there is none.

## The limits of this round

- S has 12 jobs, not 48. The answer compares S and H on those 12 only.
- Six kinds of work only.
- One cheap model (Haiku 5.5) and one strong model (Sonnet 5.5).
- A drop means that no gain of about 25 points or more was seen, not that there is no gain.
- Path B with a strong check was not tested. H passing and B+ not passing does not say that the process is worse.
- C was chosen, and H was added after its result was seen, on the 3 kinds of work of stage 1.
- B got four corrections before stage 1, the last one after its last trial. No other arm got one of its own.
- B+ was dropped after 12 runs.
- The blind review did not run the projects' tests: its reviewer got only the files each side changed or added.
- The money of the report leaves out attempts lost before a line was written: the 11 of look 2 cost 74.80 USD.

## What is not published here

Kept privately, with the other working data of the pilot:

- The readers' decisions, cases and instructions, and the blind reviewer's pairs, notes and instructions: they hold free text and quotes of the runs.
- Of each run line, the folder of the graded copy (a path on the machine) and the account's use figures. `report.md` is kept word for word, so its one line on the weekly use stays, as in stage 1. Run again on the published files, `report.py` gives the same report except that line, which then says `unknown`.
- The adjudicated files of the earlier looks and the other working files of stage 2.
