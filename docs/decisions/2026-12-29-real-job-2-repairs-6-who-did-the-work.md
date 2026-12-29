## 2026-12-29: a reviewer that only reviewed did not do the work (REAL-JOB-2-REPAIRS-6)

The card of a pull request said "We have not tested the model that did this work". A tested model had done it. The model the person added had only written the review, whose file goes into the pull request where the project keeps `docs/`.

**Decision.** A review that changed nothing but its declared output does not count. One that changed anything else does, a document that waits for the yes included, and so does one whose change cannot be read. The plan and the review's own card still say that the reviewer was not tested.

It corrects the choice of ANY-MODEL to count every file that is sent.
