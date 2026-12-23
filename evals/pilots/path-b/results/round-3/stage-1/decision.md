# Round 3 of the path B pilot: what stage 1 decided

Stage 1: 78 runs on 2026-12-23, commit `174665e52251f38d8e541592eeb6b5b60f20d9ec`, practice tasks S1, S2 and S3. `report.md` is the report, made with the frozen programs. `runs.jsonl` holds the raw lines; `runs-adjudicated.jsonl` holds the lines after the blind reading, and these decide (`RULE.md` section 5).

## The arms that go on to stage 2

| Arm | Why |
| --- | --- |
| P+ | It always goes on. Score 0.948. |
| C | The "other" arm, score 0.976. H scored higher (1.000), but the two are within 0.05 (0.024 apart) and C is cheaper. |
| B+ | B compiled in 2 of 3 runs of stage 1. |
| H | By the maintainer's decision of 2026-12-23, after seeing these results and before stage 2 began. It completed 9 of 9 jobs. It needs one job more than the others for a pass (`RULE.md` section 11). |
| S | It runs beside them as the reference of the strong model alone. |

The other choices: of K (0.948) and L (0.937), K goes to the next choice, as L would need to be 0.05 above it. Opus is not the reference: S completed 7 of 9 runs, so it is a line of the report only.

## A check of S3 was unfair

As the report says it: the critical check on the reminder also asks for 18 hours for islanders, and the project contradicts itself on them. Without that half, P+ would have completed 5 of 9, B+ 2 of 3, and K would have gone on instead of C. The 2 of P to P+ and the 1 of B to B+ come from this half. The figures of the report are those of the frozen key, and nothing was changed because of it (`RULE.md` section 11).

## The blind reading

106 recorded decisions on failed checks: 49 `right`, 57 `wrong`. Of the controls, 0 of 12 wrong ones were called right and 0 of 6 right ones were called wrong, so the batch counts. 52 check results of single runs changed, and 13 runs changed their outcome.

## What is not published here

Kept privately, with the other working data of the pilot:

- The reader's decisions one by one: they hold the reader's notes and quotes, and round 2 published no such free text.
- Of each run line, the folder of the graded copy (a path on the machine) and the account's use figures. Round 2's lines had neither.
- The prompts of the extra turns and the other working files of stage 1.
