## 2026-12-23: An open event whose skill folder changed is closed with a record (EVAL-RESUME-SKILL-CHANGED; issue #1274)

**Decision** (the maintainer's: "close it with a record").

1. `eval_run.py --close` of an open event whose skill folder no longer holds the content the event started with runs nothing and writes no run line. It leaves one record in place of the event, a lab file with one line, `"record": "dropped"`: the skill, the test id and kind, the version and content hash the event started with, the folder's hash at the close (null when it cannot be read), the closed reason, the two dates, the models and adapters, the case hashes, and the numbers of planned and scored runs. No free text and no score.
2. No figure reads it: every reader of events takes lines with `"record": "test"` only, and the field signal does not count its author as an owner of lab evidence. `eval_status.py status` names it on stderr, and its stdout and the inventory are the same with and without it.
3. A trial leaves no record. When the record goes into the repository and the skill's folder or its `SKILL.md` is gone, the close is refused until the folder is back, with any content, so that deleting it does not drop a test without a trace. A record of the person's local folder needs no skill folder. While a process of the event is alive the close is refused: it would write its own state over the record (each process holds a shared lock on the event's folder; a process started before this change, or a file system with no such lock, is not seen, and the event then stays dropped).
4. The messages of such an event name `--close` first and then the command of a new event, never `--resume`.

**Under which hash.** `content_sha256` and `version` are those the event started with, because that is the test that was dropped; `found_sha256` says what was in the folder instead, and is never equal to it.

**Why.** A test that is going badly must not be able to disappear. Before this, the open event blocked every new event of the skill and nothing that closed it was right: an open test dropped this way now stays visible in the repository, with its cause.

**Alternatives rejected.**

- A message only (put the folder back, close, change it again): runs staged after the edit would enter the evidence under the hash of the original text.
- Closing with no record: a test going badly could be dropped by editing one character.
- A `"test"` line with no run lines: a full test's line enters the selection of the gate, so on a newer `X.Y` it would move the gate; any `"test"` line would also restart the count of Z characters.

**What stays possible.** The rule makes a dropped open test visible to a reader of the repository; it does not prevent the drop. A person can still:

- edit the folder to drop a test: the record shows it, with the numbers of runs;
- edit the folder before the last run of a test ends, so that the event ends complete with its evidence refused: a new event starts and no record is left, as before this decision, which covers an open event only;
- change the gate file while closing, so that the record (or, as before, the evidence) goes to the local folder, or the event becomes a trial;
- delete an uncommitted record, or the event's folder in the workspace, by hand.
