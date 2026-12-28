## 2026-12-28: a declared file that stays out for any reason is named, and the work waits (runtime-883; part of #883)

**Decision.** A declared file (`outputs` or `updates`, never the state file) that a finished run left out is listed in `not_placed` for every reason but that the run deleted it, unless the run's text is already in the project. The card says the reason on the file's line. A file that cannot be written while the run's files are brought back is one of these reasons: it is kept, and the others go in with their record. This finishes what `2026-12-28-runtime-883-left-out-file-waits.md` and `2026-12-28-runtime-883-unreadable-file-not-replaced.md` left for later, but for the skill with a gate.

**Why.** A link, a folder, a credential, a file too large or a file that is never brought back left the task `done` with nothing said, and a folder that could not be written failed a paid run with no record of the file already written.

**Rejected.** A sentence for each reason: the next new reason would be silent again. An exception for `AGENTS.md`: it is all that some skills make, so a `done` without it is the same fault; those skills now wait for the person when they write it.

**Left out.** The state file is never listed: holding it would stop every run of a project that has none. An undeclared document that stays out on a first try is only in `kept`. A run whose change set could not be read lists nothing: its card already holds and says so. A skill with a gate keeps its waiting documents as before.
