## 2026-12-29: a message opens no approval that replaces the text of a file (issue-1506; decided by the maintainer)

**Decision.** A line of a conversation no longer opens an approval for `file-replace`, in the fixed wording or in any other. Code decides it from the operation the reading already names (`ops_interpret._carry_out`; `ops_natural_writes.advance` for the closed form and for a question left open), not from the words. The person gets one sentence (`IX_NO_FILE_REPLACE`), in the maintainer's words of 2026-12-29: it says only that the text of a file is not replaced from a message, with no reason and no other way, and no technical term. What is left to replace a file's text is the terminal's command, and the page's route, which no screen uses yet (a messaging app has no typed form of it). `file-create` and `file-save` from a line stay. The interpreter's prompt, catalog, protocol and enabling file are unchanged, so no paid test is asked for.

**Why.** The write puts the line's text in place of the whole file. A line that gives only a part, or says that the rest stays, opened the same approval as one that gives the whole text, and a yes to it would leave only that part in the file.

**What was tried.**
- Opening the approval from the verified spans in any wording, with a second closed question to the model before it: it was measured, and lines that change only a part still opened it.
- The planning agent writing the new text: a plan cannot carry that write, the document providers of the two drives do not write, a private line never reaches the agent, and the write would still end in the same approval.

**Kept from that work.** A new file asked in free words keeps its line breaks.

**What is lost.** The fixed wording worked for a person who gave the whole new text.
