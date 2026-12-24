## 2026-12-24: A skill that cannot start is refused when the plan is made (#1439)

**Why.** A skill with no runtime manifest got a plan card, was approved, and its task then failed at its start.

**Decided.** `plan.from_skill` and `plan.from_flow` load the whole manifest and raise `plan.NotRunnable` for a skill of the checkout without one. Imported skills are unchanged: their manifest is read when they run. In a request of several deliveries only that delivery is left out. The person reads the sentence below; the skill and the reason are kept as `not_runnable` in the decision's payload.

**The sentences** (approved by the maintainer, 2026-12-24, and the second review's words made of them), with their Portuguese pairs in `runtime/phrases_parts/issue-1439.pt-BR.json`:

- Nothing of the request can be planned: title "This cannot be done yet", body "I can't do request {request} yet: openhora does not do this kind of work yet.". On the page the request stays, with the choice of a flow (`NOT_NAMED_NEXT` in the conversation). On a messaging app code closes it (`code:not-runnable-phone`) and the person reads the body alone.
- A request planned in part: one line, "Not planned {n}: {item}. This cannot be done yet.", with no next step, so that nothing invites the person to cancel the deliveries that can run.
- A named flow, a routine and a delivery routed again, on the page or a messaging app: "openhora does not do this kind of work yet.". The terminal and the log keep the technical text with the skill's name.

**What follows the refusal.**

- The words of the planning agent for a refused delivery are never printed (they may say the work starts). The plan's title counts what was asked.
- A delivery is left out with a refused one only when it requires what that one writes (the `Required` column of its inputs, as the waits read it) and the project does not have it; its record names that delivery (`needs`).
- A routine of a flow with such a skill is not made, changed or approved. One already active keeps firing as before: that task fails at its start and the others run; a manifest that is not JSON asks and stops the routine, as before.
- `flow-save --split` offers no split while the research skill has no manifest.

**Limits.** `ops.request` with a workbench flow creates its tasks without a plan and is not changed (those flows' skills all have a manifest). `plan.mandatory` is unchanged. `eng-implement` marks `AGENTS.md` as required although it can detect the commands without it, so in a project that has none it is left out beside a refused `core-agents-md`.
