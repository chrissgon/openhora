## 2026-12-28: the pull request step knows what the job checked (REAL-JOB-4)

In the first large job the step that prepares the pull request ran the long tests again: most of its 14 minutes. One run was cut, and its counts went into the text as if whole (120 and 116; the whole run has 168 and 165). It also wrote "Not run" for a check that the job had run.

- The step's prompt has the report of the step that made exactly this change (`earlier_answers.checked`). "Exactly" is the hash of the change set and the commit it was made over: the hash covers the files alone. A report of an earlier form, over another commit, or whose commit is not known, is not given.
- The report is quoted as data. It is a model's word, not a fact, and the text never says that the check ran: it has a long check as `Not run: <command> (not run again; the report of the step before says: ...)`. A short check is run again, and what this step sees counts.
- A check that was cut gives no counts, for the branch or for its base. The step is always told so.

**Not proven.** Tests show what the prompt holds. Whether a model follows it is seen only in a real run.

**Rejected.** Changing the skill `ops-pull-request`: its rule ("the body only claims what ran") is right, and a change asks for paid tests. Taking the checks from the job's transcript: its form belongs to one tool.
