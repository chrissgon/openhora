# 0015: What the feature costs

- **Status:** Accepted
- **Date:** 3 February 2026
- **Decided by:** Hollis Wren, after asking Signe Aldous and Rafe Ambrose

## Decision

- On **Chamber** and **Full**, Home Rehearsal is part of the plan. No extra cost, and the price of the plan does not change.
- On **Small**, it is an add-on for **€4 per month**, tax included. A choir switches it on and off by itself. Whoever pays yearly pays it yearly too, by the rule of decision 0008.
- During the trial, every choir has it.

## Why

Sound files take about forty times the space of scores. Signe worked it through with the figures of the pilot: a Small choir that uses it in earnest costs us about €2.90 a month. With €9 for the plan we would lose money on exactly the choirs that like it most. On Chamber and Full the plan carries it.

We wanted it to be part of every plan, and the specification still says so. With these figures we cannot do it.

Rafe argued for €6. The difference is not worth the argument that a treasurer of a choir of 14 has to have. At €4 a choir on Small pays €13, which is still well below Chamber, so nobody moves up only for this.

## What it changes

- `ADD_ON_PRICE` in `stavewell/plans.py`, done on 4 February.
- The pricing page needs a line for it.
- The number of songs that can carry tracks depends on the plan and stands in the code, in the package of the feature.

## What we looked at and left

- **One price per singer who uses it.** See 0003.
- **An add-on on all plans.** Fair, but then every choir has to decide something, and most would decide not to decide.
