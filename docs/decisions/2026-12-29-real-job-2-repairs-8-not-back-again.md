## 2026-12-29: a file the run took out itself is not said to be back (REAL-JOB-2-REPAIRS-8)

A refused try renamed a file. The next try was told that the old name was back in its copy, and renamed it again. Its card, and the pull request's, still listed the old name as "back again" or "not in this work".

**Decision.** What the run was told is left out of the list when the run itself took it out, also when the file was only in the change set it began with and never in the project. A file of the project that the run put back to the project's own text is still said to be back: there the word is true.
