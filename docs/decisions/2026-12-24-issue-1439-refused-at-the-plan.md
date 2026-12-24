## 2026-12-24: A skill that cannot start is refused when the plan is made (#1439)

**Why.** A skill with no runtime manifest got a plan card, was approved, and its task then failed at its start.

**Decided.** `plan.from_skill` and `plan.from_flow` load the whole manifest and raise `plan.NotRunnable` for a skill of the checkout without one. Imported skills are unchanged: their manifest is read when they run. In a request of several deliveries only that delivery is left out. The person reads the sentence below; the skill and the reason are kept as `not_runnable` in the decision's payload.

**The sentence** (approved by the maintainer, 2026-12-24): title "This cannot be done yet", body "I can't do request {request} yet: openhora does not do this kind of work yet.", with its Portuguese pair in `runtime/phrases_parts/issue-1439.pt-BR.json`. The next step follows it: `NOT_NAMED_NEXT` in the conversation, `NOT_NAMED_NEXT_PHONE` on a messaging app, where the request now stays open (not cancelled by code as an unread one is, L62) so that the step it offers can be taken. A plan's stored card holds the sentence and no next step: its own actions are the next step.

**What follows the refusal (after review).**

- The message a person reads names the skill and no path; the manifest's own message stays in the record (`not_runnable`).
- A delivery that reads what a refused delivery writes is left out too, and its record names that delivery (`needs`).
- The words of the planning agent for a refused delivery are never printed (they may say the work starts). The plan's title counts what was asked.
- A routine of a flow with such a skill is not made, changed or approved. One already active keeps firing as before: that task fails at its start and the others run.
- A delivery routed again after its brief records the refusal on its card.
- `flow-save --split` offers no split while the research skill has no manifest.

**Limits.** `ops.request` with a workbench flow creates its tasks without a plan and is not changed (those flows' skills all have a manifest). `plan.mandatory` is unchanged. The dependency between deliveries is the artifact contract's, as for any plan: a file the project already has does not lift it.
