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

**Not measured.** No model was called to build this. `runtime/interpreter_enable.json` has no entry for this prompt, so the interpreter is off on this branch and every test that needs it on is red. The change is merged only after its measurement passes.

**Not built here.** The look before a write card (it waits for its probe), and the texts in `runtime/operations.py` and `contracts/runtime.md`, which other work holds: the help line of `say` and limits L54 and L63 still say what main does.

**Known and accepted until the measurement.** A line that code calls private and the model reads as `route` gets "say it another way", not the planning agent: "replace the text of clause 4 of the contract with ..." is such a line. No card opens. The development set of the card of a finished task is part of the measurement.
