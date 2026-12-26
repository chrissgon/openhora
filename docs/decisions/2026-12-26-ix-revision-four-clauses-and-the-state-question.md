## 2026-12-26: Four clauses in the interpreter's prompt, and a question about the state is read by the model on a messaging app (IX-REVISION; issues #1465 and #1445)

**The decision.** The interpreter's prompt gets new clauses (and two examples), and the code of conversation package 3 comes back whole, the part taken out after its failed run included.

| Rule | What it says | Why |
|---|---|---|
| 4 | With an open item that needs text, a thing with a day or an hour that asks for no act is its answer; a line that asks for an act is a new request | #1445: an answer with a time opened a card or a reminder question |
| 8 | Changing or taking out a part of a document is `route`; `file-replace` is only for the whole new content | #1445: a card that replaces the whole file |
| 12 | A question about how the work or the project is going is `status`; the same about customers, sales, prices or competitors is `route` | #1465: "how are we doing?" was read as a question about something else |
| 13 | An op that changes something is named only when the line asks for that change now; a thing with a day or an hour that names no act is `clarify` (guide rule L3); saying that an item of the to-do list is done is `todo-done` | #1445: a card from a line that only mentions a thing |
| 3 | Two requests in one line that no single op covers are `clarify` with the two ops (guide rule L9) | A line with two requests lost one of them |

**What changes for the person.** On a messaging app no list of words reads a question about the project's state: the model names `status` and the person gets "Shall I go ahead?" and then the same answer. The page, the terminal, the MCP mode and the conversation's own shell keep code's lists. No new sentence.

**The maintainer's decision (2026-12-26).** The new text enters `main` now, below the go gate. The large proof on new lines (about 1.50 USD) stays for later and #968 stays open. The entry of 2026-12-26 in `runtime/interpreter_enable.json` records it. The text is **not** proven.

**What the measurement says** (run by other packages; no model was called to build this one).

| Set | Result |
|---|---|
| 544 older lines, both texts measured the same day, worse of 2 runs | right 471 to 490; asked again 32 to 24; missed 10 to 7; wrong write card 12 to 7; wrong read 12 to 8; wrong reminder reading 9 to 9 |
| Blind set, run once | every bar of #1465 met; the bar of #1445 failed by 1 wrong card of 28 (bar 0): a change to a price table was read as the whole new content of the file. The phone opens no card for it (#1506) |
| Card sets of the first round | 7 wrong cards per run over 9 lines (the bar was at most 2: not met), 345 of 347 right; no wrong effect |

**Known and accepted.** The bar of #1445 still counts as failed. A few older lines are worse than before (synthetic ids `dev-pt-br-50013`, `dev-pt-br-61007`, `dev-en-00013`, `dev-en-50004`, `dev-pt-br-66009`). The blind set is spent. A line that code calls private and the model reads as `route` gets "say it another way", not the planning agent: "replace the text of clause 4 of the contract with ..." is such a line. No card opens.

**Saving and loss (principle 13).** Saved now: the large proof. Lost: no evidence on new lines before the text serves people; the guards that stay are code's (the check of the answer, the person's OK before an act, the card approved by its own hash).

**Not built here.** The look before a write card (its probe did not support it), and the help line of `say` in `runtime/operations.py`, which other work holds. The second repair, a day inside the line's words, has its own record: `2026-12-26-interpreter-day-in-the-span-a-day-named-in-the-time-is-used.md`.

**Four rows of the entry golden recorded again** (`sample.ix_test.0365`, `.0386`, `.0441`, `.0497`; cause: the engine now believes the day the line names, #1465 repair 2, PR 1505). The hash of the recorded answers in the header moved with them; no other row changed. Compared by the supervisor with the labels, by id, 4 of 4 right. The maintainer allowed the comparison.

**Eight state rows recorded again after the code review.** The stand-in model had no answer for the state lines and fell to `route`. It now answers them with `status`, as the model does, when nothing is open (`runtime/tests/entry_kit.py`, `STATE_LINES`); with a router question open it answers as before. Rows `state-question.take.01` to `.05` and `opscomp.interpreter_sender_without_talk.06`, `.14`, `.15`: each now says what the interpreter understood and asks "Shall I go ahead?". No other row moved.
