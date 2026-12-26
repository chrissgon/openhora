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

**The tests.**

| Full test of 3.0.0 (2026-12-26) | Result | Changed after it |
|---|---|---|
| First, commit 44c8e44f, a trial (no evidence) | failed: a guard of case 8 on one model, 3 of 3 runs; the reason of the change lost in case 6 on all four | no question when nothing has to be committed; the script prints the commit's body |
| Second, commit 2d9a0bcf | failed by one run: a guard of case 2 on one model | a missing reason is never a stop; the missing-remote note left out under the platform's paragraph; a copied line shown beside a wrong summary |
| Third, commit 69e7b1d1 | passed on the four models: the six old cases 1.0 on each, no guard failure, one miss (case 9, one run) | nothing |

1.51 USD on OpenRouter for the three.

Limits: three texts were tried, so part of the last points may be luck; three runs a case is little for a rare slip; no case covers a request that names a document in a project that recorded nothing.
