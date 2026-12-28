## 2026-12-28: the new text of a file opens its card in any wording, after a second look (FILE-REPLACE-1506; issue #1506)

**The decision.** When the conversation's model names `file-replace`, code goes on in this order: the sender's right, the exact text, a second look, the search of the file, the card. The fixed wording ("troca o texto do arquivo <name> por: ...") leaves its old path and takes this one, so no wording reaches a card without the look. The interpreter's prompt, catalog and protocol do not change by one byte.

- **The second look** is a third act of `runtime/act_look.py`, `replace-file`, with the answers `now`, `part`, `no`, `unsure`. Only `now` goes on. `part` sends the line to the planning agent, as a decision `route` does; a private line gets `IX_ASK_AGAIN`.
- **The text** is the person's own, cut from the line as typed, line breaks included. No match, or two places that differ, opens nothing.
- **The file** is searched among the project's registered sources only. This departs from the issue, which speaks of the search of `file-read`: that search would let a message rewrite files that nobody registered, a wider right that this repair does not give.
- **One source that holds only part of the person's words** (in its name or id) is asked, not taken.

**Rejected.** The card first and the look later (a yes could leave only a part of the text in a document); the fixed wording kept beside it (it skips the look); a rule of code for "whole or part" (a list of words, #1071); a clause in the interpreter's prompt (voids its pin, and its rule on this point failed on 1 line of 28); taking the first file found when the words fit it only in part.

**Limits.** A text of more than 300 characters is asked again, so long documents do not fit in a message. Each such line costs one more short call. Code cannot check that the text is the whole of the new content: that is the look's question and what the person sees on the card.

**Not done, and needed before the merge.** The prompt file of the second look changed, and its pin in `runtime/interpreter_enable.json` covers the whole file. No new entry is written here: neither the measurement with a model nor the entry is approved yet. Until the entry exists, the second look is off for all three acts, so no message opens a card to delete a file, finish a task or replace a file's text. The same pull request has to bring: the measurement (two sets of 44 lines, development and blind), the new entry, the shape of that entry in `test_interpreter_enable.py`, and the four rows of the entry replay's golden that move only in their count of model calls (1 to 2).
