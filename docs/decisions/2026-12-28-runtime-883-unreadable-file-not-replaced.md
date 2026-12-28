## 2026-12-28: a file that cannot be read is never replaced, and a text that waited is never lost in silence (runtime-883; part of #883)

**Decision.** When a finished run ends its return, each text it had for the project is in the project, in the change set, or waiting for the yes in a place where it can still go in; any other is listed in `not_placed` and the work waits for the person. This part covers three cases: a project file that cannot be read (limit L12 now takes only "nothing is there" for absence), a document that waited for the yes from an earlier try and can no longer be placed, and a release by a mode whose waiting document cannot be placed (nothing is placed and nothing is released).

**Why.** A file without the read permission was replaced by the run's text, because "cannot be read" and "nothing is there" gave the same value. A waiting document that changed was dropped, or released and not placed, with the task `done`.

**Rejected.** Failing the run when a file cannot be placed: the paid work and the files that did go in are lost. Holding for documents the skill does not declare and that never waited: they hold nothing, as before.

**Left for later.** A declared file left out for another reason (a link, a folder, a credential, its size, `AGENTS.md`, a folder that cannot be written) needs a new sentence and is a part of its own. A skill with a gate keeps its waiting documents as before: one that changed between two tries is dropped silently, and when such a run ends `done`, a mode releases it with the text dropped and nothing said. It goes to the next part.

**A limit.** A folder that cannot be written is not among the reasons a mode checks first: with two waiting texts the first may be placed before the second fails, and the card stays open.

**A text no card could say** (a run that ended in a question, ended blocked, or whose change set could not be read) is kept in the run folder, marked as not waiting, so that the next try finds it and names it.
