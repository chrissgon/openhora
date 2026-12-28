## 2026-12-28: releasing a blocked review goes on without the refused files (RUNTIME-1456-2B; issue #1456, part B)

This closes the "Not built" of `2026-12-26-runtime-1456-refused-file-keeps-the-rest.md`: leaving a path out with no new run.

**Decided.** The release of a blocked review, where going on cannot lose text, means "go on without the refused files". No new button, operation or screen: it is the form the cards of #883 use for their own files. The person alone does it. The conditions and the order of the writes are in `contracts/runtime.md`, "A refused file costs that file". The list of files left out here and the list of files left out because the project changed (#883) stay two lists with two notes.

**Rejected.** A button "leave out" or `release --leave-out` (two buttons for one act, new code on the page and the phone). Choosing file by file (a refused file can never go, so there is nothing to choose). A second review with a new hash (the list is already on the card, and nothing is sent by this act; the pull request lists the files and is approved by its own hash).

**Refused while a task runs.** A task of the request that is running began from the set as it was; its set, stored later, would be the newest and would lack the released files, with nothing naming them. The release is refused until it ends; if it saves changes, the review is answered, not released. A claim takes the same lock as this check, so none starts between the check and the write. A task whose process died stays running until the next run recovers it.

**Limits.** A run that moved code out of a kept file into the refused one delivers without it, and the list is the only sign. A phone card with `notices: count` shows no note and no list, and can still release; the pull request lists the files later. If the release stops after the set is written and before the decision is resolved (a crash, or a held document that cannot be placed), the person commits a change to a file of the set and then answers, the next run fails because the set was made against another commit: put the project back on that commit, or cancel the request.
