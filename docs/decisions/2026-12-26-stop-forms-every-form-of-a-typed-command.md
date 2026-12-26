## 2026-12-26: every form of a typed command is read, and a command not understood is answered at once (STOP-FORMS; #1435)

It completes the entry of 2026-12-24 (`2026-12-24-brake-typed-commands-run-at-once.md`), which made the brakes run at once in their exact form only.

**The forms.** Every typed command is read in capitals, after any blank before its arguments (a line break and a no-break space included) and, on a messaging app, with `@name` on the command word, alone or together. `runtime/typed_command.py` is the one reading. The arguments are read as before: digits only, nothing left over. A blank is what the page calls one: U+0085 and U+001C to U+001F are not, so that a line the page sends as a sentence is never run as a decision. The operations layer turns a control character into a space before it reads a line, and takes U+0085 off the ends; the messaging bridge reads a line before that layer does, so `typed_command.unaddressed` does the same first, and both read one command.

**Any name, and only on a messaging app.** The bridge acts on nothing but a private chat of a listed sender with its own bot, so a command meant for another bot in a group reaches no parser. The bot's own name is kept nowhere. `operations.parse_chat` reads no `@name`, so the page, the terminal and the MCP mode answer `/cancel@x 5` with the help, as before.

**Not understood.** A line that starts with `/` and is no command with its arguments (an unknown word, a missing or wrong number, `/new` or `/ask` with no text, a path) calls no model and is never kept. On a messaging app it is answered at once, also while the planning agent works, by "I did not understand that command, so nothing was done." and the phone's help in the sender's language. It still runs `say`, so the right asked and the record are those of before. A path is treated so too: telling a mistyped command from a sentence would be a guess that could send `/cancle 5` to the planning agent. When the line ends a plan that waited for its OK, the same message says that the earlier question no longer waits, as it does for a line the model could not read: without it a later "sim" would meet silence about why. The other shells keep their list.

**The phone's help** names `/cancel`, `/stop-task` and `/retry`: without them the answer to a mistyped brake would hide the command the person meant.

**A retry with nothing to retry.** A task that is ready says it is already ready. Any other state that is neither failed nor blocked, a request's number, and a task whose stop is still ending the run, are told that the number cannot run again, and why in one rule: only a task that failed or was stopped can. A first wording said the task "did not fail and is not stuck", which is false for a request's number and for a stop still ending. Both in either language; every other error keeps its text on an English phone.

**Rights.** No form has a check of its own: after the reading, the same name and arguments reach the same policy check and the same function.

**Rejected:** reading only the bot's own name (it needs a new network call and an answer for "not known", and would be stricter for a stop than `/approve` has been); answering a command not understood from the bridge without `say` (a second road with other rights); a usage line per brake.

**Limits.** `/cancel@other_bot 5` copied into the private chat acts here: if groups are ever served, the bot's own name becomes a condition of that work. `/cancel #5`, `/cancel 5.` and a command over an e-mail signature are not read: they get the help. `/status` and the other commands that take the slot still wait for the agent. `/stop-task` and `/retry` of a task that does not exist, and a retry of a task of a request being cancelled, keep their sentences of before.
