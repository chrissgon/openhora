# Path B pilot: report

- Model: claude-haiku-5-5; adapter: claude-code; grader: claude-sonnet-5-5
- Measurement version: 12
- Dates: 2026-12-22 to 2026-12-22
- Commits: 406e6e78509c85edcec3f252d54ddce620cfcbb4, eed76ae2b240a74cd31dd1fc4658efb32865c986
- Counted runs: 30 (B 15, P 15, R 0); infrastructure attempts (never counted): 2
- Provenance: not checkable (a pilot, outside the measurement fingerprint). It writes no lab evidence, moves no band and releases nothing.

## Infrastructure attempts (never counted)

Their cost is what each attempt's line states. It is shown here and never summed into an arm's cost or into the rule.

| Arm | Attempts | Cost (USD) |
| --- | --- | --- |
| B | 2 | 0.0196 |
| P | 0 | 0.0000 |
| R | 0 | 0.0000 |

## Decision

Decision: rule 1, answer **report**

- b = 5, p = 9, cb = 0.0542, cp = 0.0156 (rounded to 4 decimals before the comparison)
- Rule 1: `b < 8` → report to the maintainer, with nothing built, **whatever P scored**. This is the floor, and it applies to every "go" (supervisor's ruling).

## The two arms

### B, the compiled process

- Counted runs: 15; completed: 5
- Outcomes: completed: 5, incomplete: 9, unanswered: 1
- Causes: compile-refused: 2, deliverable-missing: 4, node-failed: 3, ok: 5, unanswered-question: 1
- Total cost (USD, recomputed from tokens): 0.2710; cost per correct result: 0.0542
- Tokens: input 516, output 229372, cache_read 6668844, cache_write 716545, unknown_responses 0
- Median wall time: 174.2 s
- Interruptions by kind: plan 13, dependents 6, question 2, draft 2, review_milestone 8, review_other 24, effect 0; predicted in total: 51
- Nodes: planned 29, done 29, failed 0, blocked 0, other 0
- Pick accuracy: 3 of 15 picks equal the expected targets
- Runs with a blocked change set: 0; runs where a release started more work: 0

### P, the same skills with the model choosing

- Counted runs: 15; completed: 9
- Outcomes: completed: 9, incomplete: 6
- Causes: deliverable-missing: 6, ok: 9
- Total cost (USD, recomputed from tokens): 0.1405; cost per correct result: 0.0156
- Tokens: input 244, output 120150, cache_read 3241392, cache_write 382808, unknown_responses 0
- Median wall time: 127.0 s
- Turns used in total: 19
- Interruptions by kind: plan 0, dependents 0, question 4, draft 0, review_milestone 0, review_other 0, effect 0

## Questions no key entry answered

- B T1 run 1 attempt 2:
  - 1. Should `site/styles.css:2` change to `#2F5D3A` now, so the live site matches the design system? Recommended: yes, since you asked for the old colour to be retired everywhere.
- B T2 run 3 attempt 1:
  - 1. **OPEN-1:** Which loaves can be ordered wholesale? Recommended: sourdough and rye, because they are the two loaves the site lists (site/index.html) and the only loaves named in the sources. This blocks REQ-5, so the spec cannot be ready for architecture until you answer.
  - 2. **OPEN-2:** What does the page tell a buyer who orders fewer than 12 loaves? Recommended: state the 12-loaf minimum and that smaller orders are placed at the counter, because the PRD's neighbour users (U-1) buy at the counter. This does not block the spec.
- B T2 run 3 attempt 1:
  - 1. Which loaves can be ordered wholesale? Recommended: sourdough and rye, because they are the two loaves listed on the site (`site/index.html`, sourdough 4.50 and rye 4.00) and the only loaves named in the sources. Reply with that, or with the list you want, and I'll write the design, ADRs and check file.

## What this means

Rule 1 applies, so the answer is "report": B completed 5 of its 15 counted runs (b = 5), below the floor of 8, while P completed 9 (p = 9). By task, B completed T1 3/3, T2 0/3, T3 2/3, T4 0/3 and T5 0/3, and P completed T1 0/3, T2 3/3, T3 3/3, T4 0/3 and T5 3/3. B ran every node it planned (29 planned, 29 done), but its pick matched the expected targets in 3 of 15 picks. The causes of B's failures in the run data are:

- T2 runs 1 and 2 (`compile-refused`): the pick was `preset:website`, whose PRD node writes a tracked file and is not ordered after every code task.
- T2 run 3 (`unanswered-question`): the key had no entry for which loaves can be ordered wholesale.
- T4, all 3 runs (`node-failed`): the pick included `preset:brand`, and `brand-profile` has no runtime manifest.
- T5, all 3 runs (`deliverable-missing`): the pick was one `new:` post for the week instead of one per post.

In P's three T1 runs, only `site/styles.css` changed and the brand documents were left unchanged. T4 failed in both arms, and the cause in arm P is not yet diagnosed. This is a result of one round with 3 runs per task, on the fictional fixtures. The maintainer chose to fix path B and run a second round, which will add held-out tasks.
