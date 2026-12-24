## 2026-12-24: A skill that cannot start is refused when the plan is made (#1439)

**Why.** A skill with no runtime manifest got a plan card, was approved, and its task then failed at its start.

**Decided.** `plan.from_skill` and `plan.from_flow` load the whole manifest and raise `plan.NotRunnable` for a skill of the checkout without one. Imported skills are unchanged: their manifest is read when they run. In a request of several deliveries only that delivery is left out. The sentence the person reads is the one of a refused route; the skill and the reason are kept as `not_runnable` in the decision's payload, so a better sentence changes only the text and its branch.

**Limits.** `ops.request` with a workbench flow creates its tasks without a plan and is not changed (those flows' skills all have a manifest). `plan.mandatory` is unchanged.
