## 2026-12-29: a pull request's text needs no `Repository:` line, and a refusal names the line it lacks (REAL-JOB-2-REPAIRS-5)

A text was refused because its file began at the line `Base`. The missing line was `Repository:`, whose value nothing reads: the repository comes from the project's configuration. The person read only that the text was "not in the expected form", and one more run was paid.

**Decision.** The line may be there or not. The other lines stay obligatory. When one of them is missing, the card names it, and so does the text the next run reads. The base and the head of the text are compared with the configuration as before.
