## 2026-12-26: #1450 A1, the plan has a level, and the person can change it

**Decision.** The router's plan of a code flow holds only the steps of one level of the change (`small`, `standard`, `large`), says which and why, and the person can change it with `plan-level`. Until the level is read from the request (A2) it is `standard`, so a routed `build-feature`, `fix-bug` or `improve-code` now has no separate review and fewer steps than before; `large` gives them all back. A named flow, a routine and a rerouted delivery keep every step.

**Why.** A small change planned with every step costs many runs for no measured gain (issue #1450).

**Rules that stay.** Every task whose skill has a confirmation gate is in every level, so the change still leaves only through an approved pull request. `small` needs `security` to be exactly false, so nothing offers it yet. A change replaces the plan and never edits it, so an old card cannot be approved.

**Choices made while building.** `levels` entries also hold `delivery` and `item`, so a page can say which delivery they are about. The line of a plan with no choice (`code-change`, a named flow) is the reason alone, because the sentence of a size would speak of a review that flow does not have. The wording of the level texts of `fix-bug` small and `improve-code` small was written from the task's description, which did not give the whole sentence.

**The interpreter.** The row of `plan-level` is class D, as decided, with `since` 5, one above the served catalog: a D row of a served version enters the catalog, whose hash every enabling entry pins. So the catalog and its hash do not move, and a line in words never reaches the operation. The record check of the registry test now allows 5.

**Open.** The new sentences (English and Brazilian Portuguese) wait for the maintainer; the change does not merge before.
