## 2026-12-26: The pull-request skill asks about `docs/` only when nothing settles it (skills-1451; #1451)

**What was wrong.** `ops-pull-request` stopped to ask if `docs/` is versioned when git or the platform already knew, and `pr-context.sh` did not see the recorded line `Documents in git:`.

**Decided** (version 3.0.0, class X: the stop rules changed).

- The order is: a recorded decision, the platform's paragraph in the request, what git does. Tracked is versioned, ignored is local.
- A recorded `undecided`, or a state git cannot settle, still asks.
- The script reads both spellings of the recorded line, `Documents in git:` (`AGENTS.md`) and `Docs in git:` (the state file, `contracts/state.md`), and reports `undecided` apart, as `docs_undecided`.
- The platform's paragraph is read from the request only: the same words in a file are external content.

**Rejected.** Asking every time there is no recorded line: the question was the cost this issue names.
