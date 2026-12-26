## 2026-12-26: The project's ignore rules decide what is versioned (#1479)

**What was wrong.** A run could write an ignore rule, or hide a change from git, and so put a document into the project before the person's yes.

**Decided.**

- Under `docs/`, the project's git decides what is versioned, with its rules as they were before the run.
- When the answer cannot be trusted (rules changed during the run, a repository inside `docs/`, another work tree, a sparse checkout), nothing of the run enters.
- A code run never writes a versioned file outside the change set, and no run brings back a `.gitignore`.
- When a code run's loose files come back, one with a link on the way to it in the project is kept and told, whatever its path: the link is looked for right before the write. The state file, and what the runtime itself writes, are as before. Where `docs` is itself a link, new documents are kept.
- A new file inside a submodule under `docs/` leaves the run unread.

**Not changed.** A code run that changes a document git does not track yet still writes it before the yes: a question of the task document, for its own issue. A new ignored file outside `docs/` stays in the run folder.
