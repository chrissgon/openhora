## 2026-12-19: The weekly social flow, a draft that passes, and the one writer that follows several approvals (PB23; principle 9, principle 11)

**Decision.** `flows/social-week.json` is a flow file, and a routine starts it every Monday at 08:00. It prepares the next week, with today as the planning date; the flow's dates are `{next_week}` and `{next_monday}`, and the topics card offers only the slots of that week.

**`draft_passes`.** A skill task of a flow may carry `"draft_passes": true`. It travels flow file, plan (covered by the hash), `tasks.draft_passes` (migration 23), and rule 2 of `autonomy.review_action`: a run that ended `draft_with_questions` is released like `done`, and only then. Rules 3 to 9 (proof or consent, mode, milestone) are unchanged, so the key cannot release a run that proof, consent or the agent's mode would hold. Rejected: releasing every draft with questions (it would let a model skip its questions), and a per-run flag (the hash would not cover it).

**The `Decision:` writer.** The step kind `design-decision` replaces only the `- Decision: pending` line of the results document, and only in a task the store makes ready after the `week-post` task of every attached image post is done, each on the approval of that post's exact hash. It is the one approval-field writer that follows several approvals, not one; it has no gate of its own because those approvals are its approval. A post attached `text only` has no image and is not waited for.

**The stuck writer.** `plan.derive` leaves out, for an optional input, a writer that is stuck behind a failed or cancelled task, so a failed Friday ask does not hold Monday's plan. A required input still waits.

**The week.** The prepared week is next week on any day; the weekly routine never meets `late` on a Monday. Messaging reaches the routine only with the brakes (pause, cancel) by default, since creating and approving a routine stay in the terminal and on the page.

**Text only.** A calendar row whose Material cell says `text only` is attached with no image and is not marked `blocked`.
