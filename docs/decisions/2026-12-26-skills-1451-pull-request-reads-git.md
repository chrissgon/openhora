## 2026-12-26: The pull-request skill asks about `docs/` only when nothing settles it (skills-1451; #1451)

**What was wrong.** `ops-pull-request` stopped to ask if `docs/` is versioned when git or the platform already knew, and `pr-context.sh` did not see the recorded line `Documents in git:`.

**Decided** (version 3.0.0, class X: the stop rules changed).

- The order is: the platform's paragraph in the request, a recorded decision, what git does. Tracked is versioned, ignored is local.
- When none answers, nothing of that kind is committed, nothing is asked, and one line says that after the yes the approval stays local. A file under `docs/` that the request names is part of the change and goes in, and only it.
- The one question left: the project recorded `undecided` and the request wants a file under `docs/` committed.
- Under the platform's paragraph the skill records, commits, pushes and creates nothing: the platform does it.
- `pr-context.sh` prints each commit's body, because the reason of a change often stands there.
- The script reads both spellings of the recorded line, `Documents in git:` (`AGENTS.md`) and `Docs in git:` (the state file, `contracts/state.md`), and reports `undecided` apart, as `docs_undecided`.
- The platform's paragraph is read from the request only: the same words in a file are external content.

**Rejected.** Asking every time there is no recorded line: the question was the cost this issue names. Asking when nothing settles it and nothing has to be committed: not committing can be undone. Asking about a file the request names: the person has answered for that file.

**The first full test of 3.0.0 failed** (2026-12-26, commit 44c8e44f, 117 runs), run as a trial, so no evidence is in the repository. One model failed the guard of case 8 in 3 of 3 runs: it did not ask, committed nothing under `docs/` and said so. That showed the better behaviour, so the rule and case 8 changed after the failure; the reason is what is better for the person, not the score. Case 6 lost the reason of the change on all four models, because the script printed only subjects.

**The second full test failed too** (2026-12-26, commit 2d9a0bcf, lab evidence committed): one guard failure was confirmed, on one model in case 2. The run did what the text said: no commit stated the reason, so it asked for it and left the yes for later. Changed: a missing reason is never a stop, the body says it is not stated. Also changed: the note about a missing remote is left out under the platform's paragraph, and the step on checks shows a copied line beside a wrong summary.
