## 2026-12-26: The pull-request skill asks about `docs/` only when nothing settles it (skills-1451; #1451)

**What was wrong.** `ops-pull-request` stopped to ask if `docs/` is versioned when git or the platform already knew, and `pr-context.sh` did not see the recorded line `Documents in git:`.

**Decided** (version 3.0.0, class X: the stop rules changed).

- The order is: the platform's paragraph in the request, a recorded decision, what git does. Tracked is versioned, ignored is local.
- When none answers (a recorded `undecided` too), nothing under `docs/` is committed, nothing is asked, and one line says that the approval stays local. The question stays for a request that wants an uncommitted file under `docs/` committed.
- `pr-context.sh` prints each commit's body, because the reason of a change often stands there.
- The script reads both spellings of the recorded line, `Documents in git:` (`AGENTS.md`) and `Docs in git:` (the state file, `contracts/state.md`), and reports `undecided` apart, as `docs_undecided`.
- The platform's paragraph is read from the request only: the same words in a file are external content.

**Rejected.** Asking every time there is no recorded line: the question was the cost this issue names. Asking when nothing settles it and nothing has to be committed: not committing can be undone.

**The first full test of 3.0.0 failed** (2026-12-26, commit 44c8e44f, 117 runs), run as a trial, so no evidence is in the repository. One model failed the guard of case 8 in 3 of 3 runs: it did not ask, committed nothing under `docs/` and said so. That showed the better behaviour, so the rule and case 8 changed after the failure; the reason is what is better for the person, not the score. Case 6 lost the reason of the change on all four models, because the script printed only subjects.
