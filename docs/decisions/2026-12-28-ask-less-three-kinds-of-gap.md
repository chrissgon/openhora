## 2026-12-28: a gap that would stop a skill is one of three kinds (ASK-LESS)

**Decision.** The maintainer approved a new rule in `AGENTS.md`, "Writing standard", the bullet "Explicit stop-and-ask gates". Before a rule stops the work, its author puts the gap in one of three kinds, and the rule says which: the person's (ask, with a recommendation), already answered (take it, say where it was found) or a safe default (take it, say it in one line). In doubt between the first and the third, it is the person's. It replaces the sentence that gave every decision of the user a gate and made a skill ask instead of picking the most likely option.

**Why.** Skills stopped to ask what the request, the project's files or its git history already answer. The old sentence also left no place for a safe default that can be undone.

**No skill changes by it.** Each follows the rule at its own next change. So no skill needs a bump or a test, and no band moves. `shared/references/asking.md` and the templates are not changed here.

**Why it is safe.** Hard limits live in code (principle 11). A default stays in the project's own files and states no fact, so nothing is sent, paid, deleted or invented by it.

**Rejected.** Rewriting the sentence in every skill at once: it would ask for a test of each.
