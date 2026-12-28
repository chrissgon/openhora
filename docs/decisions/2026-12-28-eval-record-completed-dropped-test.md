## 2026-12-28: A completed test whose evidence is refused for a changed skill folder leaves a record (EVAL-RECORD-COMPLETED-DROPPED; issue #1316)

This corrects the second item under "What stays possible" of `2026-12-23-eval-resume-skill-changed-close-with-a-record.md`: an edit made before the last run of a test ends no longer leaves nothing.

**Decision.** When a test that may write evidence ends complete and its skill folder changed, the runner writes the existing `"record": "dropped"` line itself, at that moment, with the code `--close` uses. The event is closed. `found_sha256` and `date` are those of that moment, and the folder's hash is read once. When the record cannot be written then (the folder has no `SKILL.md`, the record fails its check, a file has its name, or the write fails), the event stays open, so no new test starts until `--close` leaves the record. Exit codes do not change, except that an event left open this way exits 1. A trial leaves no record.

**A refused event stays refused.** Before the record is tried, `event.json` gets `"refused": {"found_sha256", "scored_runs"}`. From then on `--close` leaves only the record, with those two values, and `--resume` and a new event are refused with `--close` named, also when the folder is put back exactly, and also after a crash between the record and the closing of the event. An event without the mark behaves as before. An incomplete event whose folder changed gets no mark: put back, it is resumed or closed with its run lines, the runs staged after the edit included, as before this decision.

**The measurement does not move.** `evals/eval_run.py` and `evals/evidence_lines.py` are not in the fingerprint, and no key or check of the record changes.

**Alternatives rejected.**

- Leave the event open and ask for `--close` every time: one more step for the person, and a folder put back would let runs of the edited text in as evidence of the original.
- A new kind of record or a new `reason`: the fact is the same (`skill-folder-changed`), and every reader and check would have to learn it.
- Write the runs as a normal `"test"` line marked refused: such a line enters the gate's selection.
- Only a message: that was the fault.

**What stays possible**, and is not built:

- Three other refusals of a complete event leave neither lines nor a record: the event's file fails its own check (for example the gate file was edited during the test), the temporary copy of a skill from outside was damaged, and a local file already has the name.
