## 2026-12-28: the messaging bridge's loop keeps no words of the content of an error nobody expected (RUN-OUT-3, part 3; #1496)

**The decision.** `docs/decisions/2026-12-27-run-out-3-the-run-loop-keeps-no-words-of-the-content.md` left three lines of `runtime/messaging_bridge.py`: an update that could not be handled, a look at the waiting lines that broke and a chat that could not be told of the stop. Each logged the last line of the traceback, cut at its first colon, as if that were the type. Of a message of several lines it was a line of the message, which can quote what the person wrote. Each now logs the error's trail (`runtime/error_place.py`): its type, the files and lines, and the errors behind it, as the bridge's other logs of an unexpected error do.

**A person on a messaging app** is told what they were told before: none of the three lines is sent to anyone.

**Not changed.** The lines of the messaging modules that name an error's type alone (`could not be read (KeyError)`) carry no message.

**The handlers.** `handler_call` of `runtime/ops.py` reads the standard error of a handler that printed no JSON object with `without_message` of `providers/resolve.py`, before it is cut.

**After the review.** A pass of the upkeep (`runtime/upkeep.py`) and the withdrawal of a scheduled post (`runtime/publish_withdraw.py`) said `Type: message` of an unexpected error. The pass says the type and place; a `SourcesError` and a `LabError` keep their words. The withdrawal's answer can reach a phone, so it names the type alone and the place goes to standard error. `handler_call` reads what is no UTF-8 with `errors="replace"`, so that one handler never ends the round.

**Left**, as far as is known; the review did not read every broad `except` of `runtime/`:

- `runtime/handlers/social_vote_job.py`, in a file other work holds.
- `runtime/lab.py`, when the eval container cannot be made ready: the refusal holds the message of any error. The file is measured.
- `runtime/sources.py` (the converter, a Notion page, a Drive file), `runtime/sources_mail.py` and `runtime/sources_onedrive.py`: the same, for an error that carries no `reason` of its own. Other work holds these files.
