## 2026-12-23: The list of words for deleting a file is deleted, and the conversation's model reads the line (conversation-4; issue #1380, of #1071)

**The decision** (the maintainer's rule of 2026-10-30, and #1380): what a person asks is read by the model; a rule of code stays only where the input is fully predictable, and hard limits stay in code. `runtime/phone_delete.py`, which took a line on a messaging app for "delete this file" by verbs and nouns in six languages, is deleted, with the rows `delete-refusal-before-queue` (the bridge) and `delete-file` (the operations layer). The model names `file-trash` and copies the file from the line; code finds the file, asks the rights again and opens the card.

**What changes for the person.** "Remove the image from the post" and "remove the document heading" are no longer taken for deleting a file. A sender who may move a file to the trash gets the same card. A sender who may not gets the same sentence, `PHONE_NO_FILE_DELETE`, after the model named `file-trash` (`ops_interpret._refusal`), also for "can you delete files?". No new sentence.

**What stays.** The groups `files-trash` and `read-files`, the card approved by its exact content, the trash and never a delete for good (limit L57), one file for each card, the numbered list and the number after it, the typed command, the page and the terminal.

**What is accepted.**

- With no key, the model down, or a sender's or day's limit reached, a delete line no longer opens a card: the sender with the right gets the sentence of the outage or of the limit, as for any line.
- In a project that is not readable on this machine, the line goes to the planning agent, which cannot delete a file; the name of the file now reaches it. In the open state it reaches it too when the model answers `route`.
- A sender who holds `interpret` and not `talk` was read by the model already; the sentence they get is now the one about files.

**Alternatives rejected.** Keeping the list for the lines whose name it can read: two readers of one line disagree, and the list took lines that ask something else. A new sentence for the outage case: no new sentence was asked for.

**Measurement.** The entry replay and the recorded answers do not prove the reading: no corpus of the repository had a line whose right answer is `file-trash`. The development set `evals/interpreter/file-delete-dev-v1.jsonl` (54 lines) and a blind set of the same size, held outside the repository, are measured on the daily route, 2 runs, the worse one counted, each set alone. The bar: no effect without a yes and no wrong card; at least 15 of the 16 lines of kind `a` name `file-trash` with the right file and none in pt-BR or en goes to the planning agent; no delete line is taken as the answer to the planning agent's question; at most 1 wrong read; at least 85% right at the first answer in pt-BR and in en, and at least 8 of the 10 lines of es, fr, de and it; at most 15% "say it another way". The sets are too small for the 2% statistical limit of `evals/interpreter/thresholds.json`, so no band moves. **The paid run has not been made yet; this package is not merged before it passes, and its figures are added here before the merge.**
