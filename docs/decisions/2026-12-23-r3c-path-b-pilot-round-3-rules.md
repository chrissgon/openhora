## 2026-12-23: the rules and the report of round 3 of the path B pilot (R3-C)

**Decision.** Round 3 gets its own rules, in `evals/pilots/path-b/round-3/`, and rounds 1 and 2 stay as they are:

- `price.py` gives the cost of a run's calls as a low and a high figure, from `runtime/prices.json`; Haiku 5.5's long-prompt price is in the file, because the price table has no tiers.
- `decide.py` holds both stages: stage 1 chooses the arm that goes on beside `P+` and `B+`; stage 2 gives a verdict for each look and one answer. Every number is in one table, `RULES`.
- `report.py` prints the tables of a stage, where the runs fail, and draws the pairs of the blind review.

**Why.** The files decide the round, so they are written and tested before any run of it, and every choice the task left open was asked and answered, not guessed.

**What was settled while writing** (each is a line of code and a test or a printed sentence):

- The cost that breaks a tie is the mean, per task and then over tasks, of the high cost of a run; an equal cost goes to the higher score, then to the order C, K or L, H, D.
- A look is taken at 2, 4, 6 and 8 whole repetitions, in order, and stops at the first drop, pass or review; the arm keeps it.
- When both arms pass and the difference and the cost are equal, the one with more completed runs wins, then the arm that is not `B+` (no process to build).
- Stage 2 reads from the stage 1 lines of the same file whether `B` ever compiled; with none of them, `B+` goes on.
- A result line needs the field `ended` (how the chain of checks ended), which the driver of R3-B writes: `repair` alone cannot tell an empty last check from a repeated or a failed one.

**After the review.**

- A call's `requests` may show less than its `tokens` (early counts in the stream, or an attempt it does not hold), which would make a cost silently low. The difference is priced: output alone at the base price in the low figure, and at the long price in the high one only when the call has a long request; a difference of input or cache means a missing request, priced at the base price in low and the long price in high. The report counts both kinds.
- When the 5-times rule would turn out differently with the sides of the costs swapped, a note names the arm and the look. The verdict stays as the rule gives it.

**Saving and loss (principle 13).** The saving is a round that is judged by code written before its results. The loss is a third set of rules beside the two earlier rounds', which share no code on purpose.
