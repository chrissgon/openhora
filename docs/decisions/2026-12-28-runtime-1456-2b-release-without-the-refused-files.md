## 2026-12-28: releasing a blocked review goes on without the refused files (RUNTIME-1456-2B; issue #1456, part B)

This closes the "Not built" of `2026-12-26-runtime-1456-refused-file-keeps-the-rest.md`: leaving a path out with no new run.

**Decided.** The release of a blocked review, where going on cannot lose text, means "go on without the refused files". No new button, operation or screen: it is the form the cards of #883 use for their own files. The person alone does it. The conditions and the order of the writes are in `contracts/runtime.md`, "A refused file costs that file". The list of files left out here and the list of files left out because the project changed (#883) stay two lists with two notes.

**Rejected.** A button "leave out" or `release --leave-out` (two buttons for one act, new code on the page and the phone). Choosing file by file (a refused file can never go, so there is nothing to choose). A second review with a new hash (the list is already on the card, and nothing is sent by this act; the pull request lists the files and is approved by its own hash).

**Limits.** A run that moved code out of a kept file into the refused one delivers without it, and the list is the only sign. A phone card with `notices: count` shows no note and no list, and can still release; the pull request lists the files later. A task of the request that is running while the review is released is not seen by the check for a newer set: its set is stored later, from the start it had before the release.
