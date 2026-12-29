## 2026-12-29: the card of a pull request names the files that changed after the last review (REAL-JOB-3-REPAIRS-1)

A review that is released says that its task is done, not which text it read. A step after it (the documents of a feature) or the review itself can change files, and the approval listed them with the others, with no word.

**Decision.** Code compares the set a pull request sends with the one the last review started from. What differs, but for the review's own documents, is named on the card and is part of the document the approval's hash covers. With no difference, or with no review in the request (its plan already says so), nothing is added.

**Not chosen.** To refuse such a pull request, or to run the review again by itself: the flow that writes the documents after the review would then always stop, or always pay a second review. The person reads the named files and decides.
