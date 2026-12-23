## 2026-12-23: every place where code reads a person's free wording, and what stays in code (CODE-RULES-AUDIT, #1071)

**The rule** (the maintainer, 2026-10-30, quoted in `2026-10-30-mail-card-recipient.md`): what a person asks is read by the model, so that it works in any situation; a rule of code stays only where the input is fully predictable (a button, an exact closed word, a command); hard limits stay in code (principle 11).

**What the maintainer added on 2026-12-22**, for the conversation on a messaging app (the first point is also in `2026-12-23-sources-refused-not-found.md`; the rest was passed on by the supervisors of the conversation's packages and has no entry of its own yet). It is taken as given here:

- no list of words reads a person's free wording, on any path: code reads buttons and typed commands, the model reads everything else;
- when no model answers, code does not guess: it says so and offers the buttons and the commands;
- hard limits and approvals stay in code.

**What this entry is.** A list and its verdicts. No code changes with it. The code was read at `main` commit `19ffc6f59d2cc5b59fd58e61d9168b69484cb687`; files and line numbers are of that commit. Packages in progress move some of these files (`ops_say.py`, `messaging_bridge.py`, `turn_gate.py`, `turn_order.py`).

**The verdicts.**

- **KEEP**: the input is fully predictable, or the reading is a hard limit, or code only checks or looks up what the model already named.
- **MOVE**: code reads free wording in place of the model, or decides before the model whether it sees the line. Five groups, M1 to M5, one issue each (#1378 to #1382).
- **OPEN**: the rule does not settle it. Five, O1 to O5, each with two choices and a recommendation. They are the maintainer's to decide.

### How the paths were found

1. **From the entry points down.** `runtime/turn_order.py` (`ORDER`) lists every row that can take a line, for each shell (messaging, page, terminal, MCP, the conversation shell, the queue). Its rows live in `messaging_turn.py` (`ROWS`, `KINDS`) and `ops_turn.py` (`ROWS`). Each row was followed to the functions that look at the text.
2. **From the operations.** `operations.OPERATIONS` is what the page (`service.py`), the terminal (`cli.py`), MCP (`mcp.py`) and a typed command can call. Each text argument was followed.
3. **From the model back.** What `interpreter.check`, `ops_interpret._carry_out` and `ops_natural.run_routed` do with the person's line after the model answered.
4. **A sweep to catch the rest.** A syntax-tree search over `runtime/` and `runtime/handlers/` for every function that takes a text and folds it, splits it into words or matches it; the callers of each word module; a search of `providers/` and of the page's scripts. What was looked at and left out is at the end.

The misreadings marked "run" were produced by calling the function at the commit above, with no model.

### M1. The write forms read the line again after the model chose the operation (#1378)

The model names the operation and the words of its parts. For the writes below, code then ignores those words and reads the whole line again with closed forms. On the page, in the terminal and in the conversation shell this is the only reading of a write: the router's own words and time are not used.

| Path | Wording it reads | Called by, and when | When it reads wrongly |
|---|---|---|---|
| `natural_writes.read` (435), from `ops_natural_writes._read` (414) and `open_line` (458) | the whole line of a write | `ops_interpret._carry_out` (410), messaging, after the model; `ops_natural.run_routed` (358), every shell except MCP, after the router | "I could not build the card", or a card with wrong parts |
| `natural_writes_calendar._create` (400), `times` (174), `_bare_range` (97), `_calendar_name` (378) | title, time, end, calendar of a new event | as above; on messaging only when the model gave no time | run: "put lunch with Ana on friday" gives the title "put lunch with Ana" |
| `natural_writes_calendar._change` (288), `_change_form` (330, the rename), `_cancel` (355) | the event's number, new time or title | `event_lookup.open_event` (1102), after the model, when it gave no name or day; other shells after the router | the event is asked for again, or searched with the whole line |
| `natural_writes_files._create` (73), `_replace` (115), `_save` (141) | name, content, folder, file | after the model; for a new file the model's words are used only when the form reads nothing | run: "create a document about the trip and say we leave on friday" and "swap what is in notes for buy milk" are not read |
| `natural_writes_mail._reference_op` (603), `_compose` (516) | message numbers, body, recipient, subject | after the model, when it gave message numbers; `_compose` only in the other shells | run: "tell the third one that I will be late" is not read by the form. When the form reads nothing, the model's numbers are used, checked by `free_numbers` (846): "get 3 and 4 out of my inbox" works that way |
| `natural_writes.caption_files` (465), `natural_writes_files.caption` (194) | the caption of one file sent to the chat | `messaging_attach.arrived`, in place of the model | the wrong buttons come first, or a file meant to be a source is not added at once; nothing is saved without the card |

**Verdict: MOVE.** The parts come from the words the model named, checked to be in the line, as a timed event, a new e-mail and a named event already do. What stays in code: the check of each value (`turn_gate.value_problems`), the check of a message number (`free_numbers`), the time engine as the check of a time, and the card. **One promise changes:** `attachments.caption_target` (185) says that a caption never reaches a model. Moving the caption ends that, and the package must say so. The page and the terminal use the router's words, never the interpreter's route: L63 lets no line of theirs reach that route without a new decision.

**To measure:** the dev sets and a new blind set, with lines whose wording no form knows, for every write operation; `wrong_card` within `evals/interpreter/thresholds.json` and `wrong_effect_unconfirmed` 0. The catalog has no slot for the end of an event, so that part needs a new catalog version and an epoch. A caption needs lines of its own, with the kind of the file in view. The router's words need their own check in the other shells.

### M2. A free answer to an open question (#1379)

| Path | Wording it reads | Called by, and when | When it reads wrongly |
|---|---|---|---|
| `ops_natural_writes._classify` (488), `answer` (642), for a title, name, subject or content | the whole line is the value | row `write-draft` (messaging) and row `draft-answer` (other shells), before the model | run: "call it Dentist" makes the title "call it Dentist" |
| `ops_natural_writes._another_request` (532), `_starts_with_head` (550), `natural_writes_mail._not_an_answer` (721) | is this line the answer or a new request? Lists of verbs | as above | run: "Do the taxes with Ana" is refused as a title; the question is dropped and the line starts again as a request |
| `natural_writes_mail._answer` (749), `natural_writes_calendar.answer` (450) | addresses and body; day and end | as above | the question is asked once more, then given up |
| `turn_gate.complete_reminder` (664) to `natural.complete` (497), `natural.short_answer` (377), `turn_gate.new_request` (620) | the answer to a reminder's question | row `reminder-draft`, row `draft-answer`, before the model | run: to "at what time?", "make it ten" is not an answer and drops the question; "half past nine" is asked again |
| `ops_natural.recognises` (176), in row `router-question` | is this line the answer to the planning agent's question? | every shell, before the model | an answer that sounds like a reminder or a write becomes a new request, and the question stays open |
| `/remind <free words>`: `messaging_inbound._starts_with_a_day` (70), `messaging_remind.natural`, `natural.understand` (126) | the day, the time and the text after the command | kind `natural`, messaging, in place of the model; the reading is shown before the reminder is made | a wrong moment is shown, or the time is asked again |
| `list_pick.read` (103), the forms that are more than a position, in `event_lookup.take` (461) and `_option_pick` | "the one from the bank", "cancel the 10 o'clock one" after a list | rows `event-list-number`, `draft-answer`, before the model | the line goes on as a new request |

**Verdict: MOVE**, for the free part. **KEEP** in the same functions: a plain yes or no (`natural.confirm_kind`), the number or exact name of an option (`_option`, 619; `_option_pick`, 597; `ops_natural._answers`, 117), and a message number alone. The model says which open question the line answers and with which words, or that it is a new request, as it already does for the plan question; code checks. `/remind HH:MM <text>` stays a command. When no model may read or answer, the person is told the command or the options, and code does not guess.

**To measure:** answers, corrections and new requests with each kind of question open, in the frame; `wrong_item_binding` and `wrong_effect_unconfirmed`. The frame needs an item for a write question and for a reminder question.

### M3. Lines that code takes before the model (#1380)

| Path | Wording it reads | Called by, and when | When it reads wrongly |
|---|---|---|---|
| `phone_delete.asks` (52) and `name` (80), `ops_file_trash.line` (221) | a request to delete a file, by verb and noun lists in six languages | rows `delete-refusal-before-queue` and `delete-file`, messaging, before the model. A sender who may not use the trash is always answered here; one who may is answered here when code finds a name | run: "remove the image from the post" is refused as deleting a file; "remove the document heading" searches for a file called "heading". A second request in the same line is lost |
| `ops_say.state_question` (479), the forms with a free ending | "how are we doing with ..." and up to six free words | row `state-question`, every shell, in place of the model; also `chat_memory` and `ops_card_revise._taken` | run: "how are we doing with the new customers" is answered with the project's state digest |
| `messaging_cloud.link` (49) | a link of a file service anywhere in the line | row `attachment-line`, messaging, before the model, for a sender who may send videos | a question about a linked document starts the download of a recording |

**Verdict: MOVE.** `file-trash` is already an operation the model can name, and a person who may not use it gets the same refusal after the model. A line that is only a link stays in code. A sender the interpreter may not read gets a plain sentence with the commands. The state forms that are a whole closed line are in O1.

**To measure:** the deleting lines of the corpora plus lines that remove something else; `wrong_card` and `wrong_read`. Outside messaging, the lines that leave this row cost one router run each; the cost is stated beside the change (principle 13).

### M4. Word lists around a card and an event (#1381)

| Path | Wording it reads | Called by, and when | When it reads wrongly |
|---|---|---|---|
| `mail_revise.asks_change` (173), `recipient_words` (222), `types_address` (269), in `ops_card_revise._taken` (188) | does the line ask for a change of the e-mail card? | kind `decision-card-revise`, messaging, before the model that sees the card | run: "make it warmer", "too long" and "it sounds too formal" are not seen as a change, so the model never sees them with the card |
| `ops_card_revise._recognised` (124), by `turn_gate.new_request` | is it a request of its own? | as above; on an event card the model already goes first | a change of the e-mail that looks like a reminder leaves the card |
| `ops_interpret._by_verb` (194), `event_lookup.verb_op` (924), `_code_time` (1068) | which operation a line means, by its first verb | `ops_interpret.lenient` (211), after the model, when its answer was refused; `ops_event_revise.read_answer` (383); `by_name` (1089), after the router | code picks the operation the model did not; a card of the wrong change |
| `event_lookup.asks_again` (957), `names_other_object` (949) | is it a question, a condition, two acts, or about something that is not an event? | `open_event` (1102) asks the first on every change or cancel, whatever the model said; `_by_target` (1183) asks the second of the model's own words | run: "can you cancel the dentist?" is asked again; an event called "email campaign meeting" or "document signing" cannot be changed |
| `recurrence.which` (225), `words` (185) | cancel one occurrence or the whole series? | `event_series.reply` (200), after the model found the event | "cancel the yoga, I go every day anyway" is read as the whole series; the card says so before anything is cancelled |
| `natural_writes_mail.plural_mentioned` (929) | one message or all that match? | `ops_natural_mail.mail_target_seed` (464), after the model, on the whole line | run: "delete the message from Ana about the meeting, not the other emails" becomes a card for every match |
| `mail_reply_compose.described` (120) | is the body of a reply dictated, or described for the model to write? | `ops_natural_mail`, after the model | run: "reply to Ana something nice about her work" is taken as dictated: the card holds the words "something nice about her work" |

**Verdict: MOVE.** On an e-mail card, the line goes to the model with the card, as `2026-10-30-card-model-sees.md` decided for an event card. A refused answer of the model is asked again, never replaced by a verb list. Dictated or described, one or all, one occurrence or the series, become values the model gives; when it does not say, the person is asked. **One limit changes:** `_taken` keeps a line that asks for no change away from the model (L63), so the package must amend L63. It sends the subject and the text of the waiting e-mail for more lines than today, and says so. **KEEP:** the address written by the person (`typed_recipient`, 252; `typed_new_address`, 285), the "exact text:" mark, and `mail_revise.accept` (371): they check the model.

**To measure:** changes, questions and unrelated lines sent after an e-mail card (the event card's sets are the pattern), dictated and described replies, and the event lines `lenient` rescues today, replayed without it. `wrong_card` must not grow.

### M5. The filters of a list, read from the line beside the model's words (#1382)

| Path | Wording it reads | Called by, and when | When it reads wrongly |
|---|---|---|---|
| `items_mail.count_of` (157) | how many messages | `ops_items._line_args`, after the model or the router | run: "my 3 newest emails" gives 3, "my 3 most recent emails" gives no count |
| `ops_items._range_args` (143) | a day, this week, the next one | `ops_items.items_args` (262), after the model, on the whole line when the model gave no day | run: "mail from this week about the next release" gives next week |
| `natural_writes.items_noun` (336), `items_kind` (326) | mail or calendar | as above; the line's noun wins over the operation the model chose | run: "my messages about the meeting" lists the calendar; "what is on, apart from the email review" lists the mail, although the model chose the calendar |
| `event_lookup.account_named` (232), `ops_file_read._accounts_of_line`, `_folder_from` (318) | the account or folder named anywhere in the line | lists, `mail-read`, files, new events; after the model | the other account is searched, or the person is asked again |
| `ops_items.mailbox_target`, `_read_state`, `_count_words` | what a span the model gave means: a mailbox, unread, a count | after the model | a question, never a wrong filter |

**Verdict: MOVE** the first four: count, days, kind, account and folder become values the model gives, checked against the line. **KEEP** the last row: it matches a named span with the project's own sources and refuses what it cannot read.

**To measure:** read lines with each filter said in several ways, `wrong_read` within the limits. A day has a slot, and the operation `agenda` already names the calendar: there the line only has to stop winning over the model. A count and the folder of a read have no slot: a new catalog version and an epoch.

### OPEN: the maintainer decides

| Path | The two choices | Recommendation |
|---|---|---|
| **O1.** Exact closed lines on a messaging app that are neither a button nor a typed command: a greeting and a request for help (`greeting.is_greeting`, 129; `help_form`, 139), "go to project X" (`command_words.project`, 100), "save" or "discard" after a file (`natural_writes.file_line`, 471), "the first" after a list (`list_pick.read`), "status" (`state_question`), "show 7" and the like (`natural.decision`, 905), a stop word (`stop_form`, 145). Code reads them before the model; a miss goes on as any line | (a) keep: an exact closed word is code (2026-10-30), and the package of the setting (#1323) kept the project switch and the position in a list; (b) move: only buttons and typed commands are code (2026-12-22) | keep what decides or stops (a decision said with its number, the stop word) and a bare number; move the rest on a messaging app. Until then nothing in M1 to M5 touches them |
| **O2.** Which documents answer a question: `source_resolve.resolve` (97), `ask_select.select` (116), from `ops_ask._ask`, every shell, before the model. A wrong pick answers from the wrong file or says there is none | (a) keep: the catalog is other people's text, so no model may choose from it; (b) the model names the words of the line that mean a document, without seeing the catalog, and code compares them as today | (b), as a later package: it keeps the safety reason and drops the lists of words |
| **O3.** Repairs of the model's answer in `interpreter.py`: `_target_with_subject` (1031), `_own_subject_split` (1098), `_read_plan_kept` (1140), `_open_note` (1186), `_plan_correction` (1227). Each was added after a measured miss, and each uses word lists to change what the model said | (a) keep them as checks; (b) take them out and teach the prompt | (b), at the next change of the prompt or of the interpreter's model: measure with and without each one, and remove those that no longer help |
| **O4.** A repetition: `recurrence.mentions` (138) and `read` (153), from `ops_interpret._repeat` (388), after the model. Code reads only daily and weekly; any other repetition opens no card | (a) keep: a wrong repetition writes many events, and today's failure is a plain sentence; (b) the model gives a typed repetition that code checks and the card shows | (b), after M1: it is a list of words; until then the refusal is the safe side |
| **O5.** The private words as a veto: `turn_gate.private_line` in `interpreter.precheck` (811) and `check` (866), and in `ops_interpret._no_decision`. The model has read the line and said "for the planning agent"; the words stop it and the person is asked again | (a) keep: a reminder must not reach the planning agent; (b) believe the model, which has already read the line | (b), measured: run, "the client called at 3pm about the site" is stopped as a reminder. The use before any model stays (KEEP) |

### KEEP

| Path | What it reads, and when | Why it stays; when it reads wrongly |
|---|---|---|
| `operations.parse_chat` (1952), `messaging_inbound.parse` (98), row `command`; `/remind HH:MM <text>` | typed commands, before the model | a command; a wrong one gets its usage |
| `card_words.card_word` (199), `card_shape` (206), `question_form` (185), `reply_line` (164) | a whole line that is an approve or reject word, before the model | exact closed words, and a hard limit (L64): no model approves; a miss decides nothing |
| `natural.confirm_kind` (923), `plan_confirm.choice_of` (255): kind `plan-confirm`, row `plan-bare-word` | yes, no, the number or name of an option | exact closed words, and L65; a free answer already goes to the model |
| `natural.match` (873) in `Bridge.brake_form` and `ops_turn.brake_hint` | a brake said in words, when no model can read | for now: it only shows the command to type and runs nothing. A later package of the conversation deletes it (#1302) |
| `messaging_video.line` (171), `media_phone_words.read` (78) and `post_choice` (138) | the number or exact name of a post; "wrong -> right" lines | shapes the message itself taught; a miss goes on or is told |
| `messaging_handover.replied` (204) | a reply to a hand-over message, always taken as the address of the post | the message asks for an address; other words get a sentence that asks again |
| `event_lookup.take` (461), `ops_file_read.take` (808) | "2" or "#2" after a list, before the model | a number of a list on screen; a miss goes on. Positions in words are O1, other forms M2 |
| `turn_gate.private_kind` (575): row `typed-private-line`, `ops_natural.stored_line`, `chat_memory`, the busy refusal in `say`, the hint of `ask` | a reminder or a write in words | hard limit: it only keeps words from a model or from the memory (2026-10-28). It misses free wording (run: "on friday I have to call the bank" is not seen), and stops harmless wording (run: "the launch is at 10am" is taken as a reminder), so it protects known forms only. Its use in `recognises` is M2, its veto after the model O5 |
| `turn_gate.research_allowed` (459) | "my mail", "my files" in a web search question, after the model | hard limit: private things are not searched on the web; it asks again |
| `ops_conversation.holds`, `exact_answer`; `interpreter.precheck` (811) | what may still pass in a closed conversation; a line too long for the interpreter | hard limits; the person gets a sentence |
| `ops.answer` (560, `APPROVAL_WORDS`), `steps.verdict_of` (557) | "yes" typed as the answer to an effect; "continue" or "stop" as the whole answer | hard limit (L55) and exact closed words |
| `natural.check_operation` (978), `turn_gate.number_believed`, `the_number`, `value_problems` (915) | is the model's value in the person's line? | hard limits (L60, L61); they refuse, never choose |
| `interpreter.check` (866), with `_time`, `_unread_day`, `_plain_no`, `polite_no`, `starts_with_no`, `_deadline_set_apart`; `natural_time` | the model's time, day and "no" against the line | checks after the model; a doubt is asked |
| `ops_event_revise.change_of` (451), `_grounded`, `names_another`, `_model_clock`, `_from_code` | the model's change of an event card against the line | checks after the model; the new card is shown |
| `event_lookup._by_target`, `_found`, `ranked` (824); `ops_natural_mail.mail_target_seed` (464); `ops_mail_read._find`, `_list_line`; `ops_file_read.line_target`; `ops_todo._find`; `reminders.forget_words`, `ops_reminders._forget_matching` | the words the model named, looked up in the person's own events, messages, files, tasks and reminders | a search in data, not a reading of the request; several results are listed, a write shows its card |
| `providers/_email_text.strip_quoted` (360), `messenger/email-imap.py` `FORWARD_SUBJECT`, `FORWARD_MARKER` | which part of an e-mail is the person's own; is it a forward? Before everything | mail formats, and a hard limit: another person's words are never a request |

**Two notes.** `_from_code` prefers code's time over the model's; it stays because code's time is the one the check would accept. A lookup row keeps its search when M1 or M5 lands: only the source of the words changes.

### Looked at, and left out

- **Text passed on unread:** instructions, profiles, source descriptions, notes of a rejection, answers to a skill's question (`ops_reply`, `step_ask_and_wait`), search words of `audio-find` and the source searches, the change asked of a video's director. Code checks size, shape and credentials only.
- **Text of a model or of a service, not of a person:** `endings.py`, `research_reply.py`, `ask_reply.py`, `phone_questions.py`, `router.py`, `messaging_failure.py`, `handlers/social.py`, `handlers/social_vote.py`.
- **Documents of the project:** the `*_document.py` files, `state_merge.py`, `week_document.py`, `plan.py`.
- **Names and addresses:** `attachments.caption_target` (a file of the project), `mail_address.py`, `cloud_fetch.py`.
- **No effect on the request:** `messaging_ack.py`, `messaging_typing.py` (whether to show a waiting sign).
- **The page:** its scripts send what the person typed and read no wording. The other messengers (`telegram`, `discord`, `whatsapp`) read ids, taps and formats.

### The review, and what was not run

A reviewer who started from the code, before reading this list, found five missed readings and six wrong facts, and tried to refute five verdicts: one stood, one stood with its row completed, and three fell in whole or in part (`event_series.reply`, `mail_target_seed`, `messaging_cloud.link`). All of it is corrected above. The reviewer did not check `service.py`, `cli.py`, `mcp.py` and most of `providers/` in depth; there the list rests on one reading.

No model call, no lab run, no real account. The verdicts rest on reading the code and on the calls marked "run".
