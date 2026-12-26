## 2026-12-26: A commit that touches none of the files does not lose the work (#1455)

**What was wrong.** A change set was good only against the exact commit it was made on. Any later commit refused the next task and the approval. The approval also checked the base in the dry run alone: the confirmed call cloned the newest base and never compared, so a base that moved between the two calls was committed on, and another person's version of an approved file was replaced.

**Decided.**

- The pull request is opened from the commit the change was made on. The content is exactly what was approved, and the code host shows whether it still fits.
- That commit stays good while it is in the history of the project (next task) or of the base branch (approval) and no path changed since touches a path of the change, in any case of letters. When git cannot tell, it is refused.
- The provider checks both rules again in the confirmed call, before the push, and code refuses an answer that lacks a key.
- When a `.gitignore` changed since, the next task also wants every path of the set still versioned. Asked every time, it would stop good work: a file the change itself stops ignoring, or one an ignore line of the person's own matches.
- A commit made while a run is being prepared refuses the run: the copy would be listed from one commit and its change set recorded against another.
- The person is told when the project moved, on the next task's review and, only when it applies, on the pull request's card.

**Rejected.** Carrying the change onto the newest commit: what is pushed would sit on code that was not in the work, so the tests of the work would say nothing of it.

**Cost.** A file the work read and did not change may have changed; code cannot know what was read. An approval now clones the base with its history.
