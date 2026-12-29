## 2026-12-29: where the person has a stopped task go on (go-on, package 2; #1590)

**Decision.** On the page, a second button under `Retry` in the task's detail, only when the task left unfinished files, with the sentence that explains both above it. `Retry` stays first and starts from zero. On a phone and in the conversation, `/retry 12 go-on`: the state's answer shows that line with the words of the button, to a person who may retry.

**Why a word of `/retry` and not a command of its own.** It is one more way to do the same operation: the same permission, the same row, the same refusals. A flag of the table takes part in a line only when its row says so (`word`), so "by hand" stays with the terminal and the page.

**Not in plain words.** Someone who writes "try again" gets a start from zero, the first choice. Reading the second one from words would change what the interpreter is measured on.

**A model never makes it.** The MCP mode is refused, also where the project lets it retry.
