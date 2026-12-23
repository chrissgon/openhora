## 2026-12-23: every place where code reads a person's free wording, and what stays in code (CODE-RULES-AUDIT, #1071)

**The rule** (the maintainer, 2026-10-30, quoted in `2026-10-30-mail-card-recipient.md`): what a person asks is read by the model, so that it works in any situation; a rule of code stays only where the input is fully predictable (a button, an exact closed word, a command); hard limits stay in code (principle 11).

**What the maintainer added on 2026-12-22 and 2026-12-23**, for the conversation, first on a messaging app, then on the page and in the terminal (the first point is also in `2026-12-23-sources-refused-not-found.md`; the rest was passed on by the supervisors of the conversation's packages and has no entry of its own yet). It is taken as given here:

- no list of words reads a person's free wording, on any path: code reads buttons and typed commands, the model reads everything else;
- when no model answers, code does not guess: it says so and offers the buttons and the commands;
- hard limits and approvals stay in code;
- a decision said with its number ("approve 12", and the same for reject and release) shows the card again, and its button, or a yes or a no, decides (2026-12-23). A release is decided by its button alone (L64);
- the subject and the text of a waiting e-mail go to the model with each ordinary line written while its card is discussed; the recipients never do, nor a text marked as exact (2026-12-23).

**What this entry is.** A list and its verdicts. No code changes with it. The code was read at `main` commit `19ffc6f59d2cc5b59fd58e61d9168b69484cb687`; files and line numbers are of that commit. Packages in progress move some of these files (`ops_say.py`, `messaging_bridge.py`, `turn_gate.py`, `turn_order.py`).

**The verdicts.**

- **KEEP**: the input is fully predictable, or the reading is a hard limit, or code only checks or looks up what the model already named.
- **MOVE**: code reads free wording in place of the model, or decides before the model whether it sees the line. Five groups, M1 to M5, one issue each (#1378 to #1382).
- **DECIDED**: five points the rule of 2026-10-30 did not settle, O1 to O5. This list had them open; the decisions passed on with the draft below settle them. Each part that moves is in one of the five issues.

**A second list.** The conversation's packages had a draft of the same audit, made separately (70 paths, 17 packages, read at an earlier commit). The two were compared path by path and this list holds the result; "What the comparison changed" is near the end.

| Issue | Packages of the draft it covers (the draft's own numbers, not the groups of this list) |
|---|---|
| #1378 (group M1) | M2, M7 |
| #1379 (group M2) | M3, M4, M5; of M13 the planning agent's question; of M16 the position in a list said in words |
| #1380 (group M3) | M6, M12; of M13 the state question; of M16 the greeting, help, the words about a file, the brake hint |
| #1381 (group M4) | M1, M9, M10, M11, M17; of M8 one message or several |
| #1382 (group M5) | the rest of M8, M14, M15; of M16 the reminder hint of a question |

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
| `list_pick.read` (103), the forms that are more than a position, in `event_lookup.take` (461) and `_option_pick` | "the one from the bank", "cancel the 10 o'clock one", and a position in words ("the first", "the last one"; O1) after a list | rows `event-list-number`, `file-list-number`, `draft-answer`, before the model | the line goes on as a new request |

**Verdict: MOVE**, for the free part. **KEEP** in the same functions: a plain yes or no (`natural.confirm_kind`), the number or exact name of an option (`_option`, 619; `_option_pick`, 597; `ops_natural._answers`, 117), and a bare number after a list that code printed. The model says which open question the line answers and with which words, or that it is a new request, as it already does for the plan question; code checks. `/remind HH:MM <text>` stays a command. When no model may read or answer, the person is told the command or the options, and code does not guess.

**To measure:** answers, corrections and new requests with each kind of question open, in the frame; `wrong_item_binding` and `wrong_effect_unconfirmed`. The frame needs an item for a write question and for a reminder question.

### M3. Lines that code takes before the model (#1380)

| Path | Wording it reads | Called by, and when | When it reads wrongly |
|---|---|---|---|
| `phone_delete.asks` (52) and `name` (80), `ops_file_trash.line` (221) | a request to delete a file, by verb and noun lists in six languages | rows `delete-refusal-before-queue` and `delete-file`, messaging, before the model. A sender who may not use the trash is always answered here; one who may is answered here when code finds a name | run: "remove the image from the post" is refused as deleting a file; "remove the document heading" searches for a file called "heading". A second request in the same line is lost |
| `ops_say.state_question` (479), the forms with a free ending | "how are we doing with ..." and up to six free words | row `state-question`, every shell, in place of the model; also `chat_memory` and `ops_card_revise._taken` | run: "how are we doing with the new customers" is answered with the project's state digest |
| `messaging_cloud.link` (49) | a link of a file service anywhere in the line | row `attachment-line`, messaging, before the model, for a sender who may send videos | a question about a linked document starts the download of a recording |
| `greeting.is_greeting` (129), `help_form` (139) | a greeting, a request for help, as a whole line (O1) | rows `greeting`, `help-in-words`; `ops_card_revise._taken`; in place of the model | a greeting no list knows goes on to the model |
| `command_words.project` (100) | "go to project X": a phrase of a list and up to five free words (O1) | row `project-switch`, messaging, before the model | run: "go to project alpha and list the tasks" looks for a project called "alpha and list the tasks"; "let's talk about project alpha" is not seen |
| `natural_writes.file_line` (471) | "save it", "discard it", as a whole line after a file (O1) | row `attachment-line`, messaging, before the model | run: "keep this one" is not seen |
| `natural.match` (873), in `Bridge.brake_form` (1795) and `ops_turn.brake_hint` (274) | a brake said in words | messaging, when no model can read | it only shows the command to type and runs nothing; the sentence of an outage takes its place (package 2, #1302) |

**Verdict: MOVE**, on a messaging app first. `/help`, `/project`, `/add`, `/discard` and the buttons stay, with code's match of a name against the sender's own projects. `file-trash` is already an operation the model can name, and a person who may not use it gets the same refusal after the model. A line that is only a link stays in code. A sender the interpreter may not read gets a plain sentence with the commands. The state forms that are a whole closed line ("status") move too (O1). Deleting a file and the state question are held by the conversation's packages 3 and 4, which come after package 1c.

**To measure:** the deleting lines of the corpora plus lines that remove something else; `wrong_card` and `wrong_read`. Outside messaging, the lines that leave this row cost one router run each; the cost is stated beside the change (principle 13).

### M4. Word lists around a card and an event (#1381)

| Path | Wording it reads | Called by, and when | When it reads wrongly |
|---|---|---|---|
| `mail_revise.asks_change` (173), `recipient_words` (222), `types_address` (269), `only_an_address` (279), `_block_asked` (186, which text after a colon counts as quoted), in `ops_card_revise._taken` (188) | does the line ask for a change of the e-mail card? | kind `decision-card-revise`, messaging, before the model that sees the card | run: "make it warmer", "too long" and "it sounds too formal" are not seen as a change, so the model never sees them with the card |
| `ops_card_revise._recognised` (124), by `turn_gate.new_request`; `ops_event_revise.left_to_code` (443) | is it a request of its own? | as above; on an event card the model already goes first | a change of the e-mail that looks like a reminder leaves the card |
| `ops_interpret._by_verb` (194), `event_lookup.verb_op` (924), `_code_time` (1068), `ops_event_revise._from_code` (256) with `names_another` (149) | which operation a line means, by its first verb | `ops_interpret.lenient` (211), after the model, when its answer was refused; `ops_event_revise.read_answer` (383); `by_name` (1089), after the router | code picks the operation the model did not; a card of the wrong change. Run, on an event card: "change it to 5pm today" is rescued and "push it to 5pm today" is not, because the verb is not in the list |
| `event_lookup.asks_again` (957), `names_other_object` (949) | is it a question, a condition, two acts, or about something that is not an event? | `open_event` (1102) asks the first on every change or cancel, whatever the model said; `_by_target` (1183) asks the second of the model's own words | run: "can you cancel the dentist?" is asked again; an event called "email campaign meeting" or "document signing" cannot be changed |
| `recurrence.which` (225), `words` (185), `week_range` (235), `event_series.specific_day` (58), `bare_weekday` (69), `_days_asked` (139) | cancel one occurrence or the whole series, and which day? | `event_series.reply` (200), after the model found the event | "cancel the yoga, I go every day anyway" is read as the whole series; the card says so before anything is cancelled. Run: in "cancel the yoga, tomorrow I travel" the day is taken as the occurrence |
| `natural_writes_mail.plural_mentioned` (929) | one message or all that match? | `ops_natural_mail.mail_target_seed` (464), after the model, on the whole line | run: "delete the message from Ana about the meeting, not the other emails" becomes a card for every match |
| `mail_reply_compose.described` (120) | is the body of a reply dictated, or described for the model to write? | `ops_natural_mail`, after the model | run: "reply to Ana something nice about her work" is taken as dictated: the card holds the words "something nice about her work" |
| `natural.decision` (905), `ops_natural._decision` (709), `card_words.card_word` (199) with a number or an ordinal | "approve 12", "reject 3", "release 3", "approve the second" (O1) | row `tier-1-form` and kind `decision-card-word`, before the model | today a word with a number decides at once on a listed card, and "reject 3" asks "shall I go ahead?". Run: "approve request 12" is read and "approve card 12" is not |
| Repairs of the model's answer in `interpreter.py`: `_target_with_subject` (1031), `_own_subject_split` (1098), `_read_plan_kept` (1140), `_open_note` (1186), `_plan_correction` (1227) (O3) | the line, by word lists, to change what the model said | `interpreter.check`, after the model; each was added after a measured miss | the model's target or operation is replaced by code's |
| `turn_gate.private_line` as a veto (O5), in `interpreter.check` (866) | the words of a reminder or a write | after the model said "for the planning agent" | run: "the client called at 3pm about the site" is stopped as a reminder and the person is asked again |

**Verdict: MOVE.** On an e-mail card, the line goes to the model with the card, as `2026-10-30-card-model-sees.md` decided for an event card. A refused answer of the model is asked again, never replaced by a verb list. Dictated or described, one or all, one occurrence or the series, become values the model gives; when it does not say, the person is asked. A decision said with its number shows the card again, for approve, reject and release alike; the number is still the one the person wrote (L54). The repairs and the veto go one by one, each only after a measurement with it and without it. **Three limits change:** L64 and L65, for a decision said with its number; and L63: `_taken` keeps a line that asks for no change away from the model (L63), so the package must amend L63. It sends the subject and the text of the waiting e-mail for more lines than today, which the maintainer accepted. **KEEP:** the address written by the person (`typed_recipient`, 252; `typed_new_address`, 285), the "exact text:" mark, and `mail_revise.accept` (371): they check the model. The private words before any model, for what is stored and what is queued, stay too.

**To measure:** changes, questions and unrelated lines sent after an e-mail card (the event card's sets are the pattern), dictated and described replies, and the event lines `lenient` rescues today, replayed without it. `wrong_card` must not grow.

### M5. The filters of a list, read from the line beside the model's words (#1382)

| Path | Wording it reads | Called by, and when | When it reads wrongly |
|---|---|---|---|
| `items_mail.count_of` (157) | how many messages | `ops_items._line_args`, after the model or the router | run: "my 3 newest emails" gives 3, "my 3 most recent emails" gives no count |
| `ops_items._range_args` (143) | a day, this week, the next one | `ops_items.items_args` (262), after the model, on the whole line when the model gave no day | run: "mail from this week about the next release" gives next week |
| `natural_writes.items_noun` (336), `items_kind` (326) | mail or calendar | as above; the line's noun wins over the operation the model chose | run: "my messages about the meeting" lists the calendar; "what is on, apart from the email review" lists the mail, although the model chose the calendar |
| `event_lookup.account_named` (232), `ops_file_read._accounts_of_line`, `_folder_from` (318) | the account or folder named anywhere in the line | lists, `mail-read`, files, new events; after the model | the other account is searched, or the person is asked again |
| `ops_items.mailbox_target` (196) | does the sender the model named mean a mailbox? Lists of nouns and articles | `ops_natural.run`, after the model | run: "the inbox team" asks which mailbox; "my home insurance box" lists the whole mailbox called Home |
| `natural_writes_mail.says_newest` (823) | "the latest one" | `ops_mail_read`, after the model | run: "the one that just came in" is not seen; "the latest release" is taken as the newest message |
| `source_resolve.resolve` (97), with its lists of cues and general words (O2) | which document a question means, or a kind of document | `ops_ask._ask`, every shell, with no model before it on `/ask`; `ops_natural_files._replace` (79), after the model | the answer comes from another file, or says there is none |
| `ops_ask.ask` (221), by `turn_gate.private_kind` | is a question written as a reminder? | after the answer, with no model | one line too many at the end of the reply |
| `ops_items._read_state`, `_count_words` | what a span the model gave means: unread, a count | after the model | a question, never a wrong filter |

**Verdict: MOVE** all but the last row: count, days, kind, account, mailbox, folder and "the newest" become values the model gives, checked against the line. For a question, the model names the words that mean a document and does not see the catalog, which is other people's text; code compares them with it. **KEEP** the last row, the match of a named value with the project's own sources, an exact id or name, and `ask_select.select` (116), which ranks the sources by shared words and decides nothing about the question.

**To measure:** read lines with each filter said in several ways, `wrong_read` within the limits. A day has a slot, and the operation `agenda` already names the calendar: there the line only has to stop winning over the model. A count, the folder of a read and the document of a question have no slot: a new catalog version and an epoch.

### The five points that were open, and what was decided

Passed on by the supervisors, as the maintainer's.

| Point | Decided | Where it is |
|---|---|---|
| **O1.** Exact closed lines on a messaging app that are neither a button nor a typed command | 2026-12-22: **MOVE** a greeting, help in words, "status" and the state question, the words about the file just sent, a position in words, the change of project in words. **KEEP** a bare yes or no, a bare number after a list that code printed, a stop word, typed commands. 2026-12-23: a decision said with its number shows the card again | #1380; the position in #1379; the decision in #1381 |
| **O2.** Which document a question means | **MOVE**, after its measurement | #1382 |
| **O3.** Repairs of the model's answer | **MOVE**, each after its measurement | #1381 |
| **O4.** A repetition: `recurrence.mentions` (138) and `read` (153), from `ops_interpret._repeat` (388), after the model. Code reads only daily and weekly; any other repetition opens no card | **KEEP** now: never one event for a series. Later, the model may give a typed repetition that code checks and the card shows | no issue |
| **O5.** The private words as a veto after the model | **MOVE**, after its measurement. Before a model, for what is stored and what is queued, they stay | #1381 |

### KEEP

| Path | What it reads, and when | Why it stays; when it reads wrongly |
|---|---|---|
| `operations.parse_chat` (1952), `messaging_inbound.parse` (98), row `command`; `/remind HH:MM <text>` | typed commands, before the model | a command; a wrong one gets its usage |
| `command_words.stop_form` (145) | a stop word for the running research, as a whole line | a brake: it must work when no model answers |
| `recurrence.mentions` (138), `read` (153) | a repetition in the line, after the model (O4) | never one event for a series; another repetition gets a plain sentence |
| `board.after_of` (112) | "after #12" in the text of a task | a taught form with a number |
| `card_words.card_word` (199), `card_shape` (206), `question_form` (185), `reply_line` (164) | a whole line that is an approve or reject word with no number, before the model | exact closed words, and a hard limit (L64): no model approves; a miss decides nothing. With a number: M4 |
| `natural.confirm_kind` (923), `plan_confirm.choice_of` (255): kind `plan-confirm`, row `plan-bare-word` | yes, no, the number or name of an option | exact closed words, and L65; a free answer already goes to the model |
| `messaging_video.line` (171), `media_phone_words.read` (78) and `post_choice` (138) | the number or exact name of a post; "wrong -> right" lines | shapes the message itself taught; a miss goes on or is told |
| `messaging_handover.replied` (204) | a reply to a hand-over message, always taken as the address of the post | the message asks for an address; other words get a sentence that asks again |
| `event_lookup.take` (461), `ops_file_read.take` (808) | "2" or "#2" after a list, before the model | a number of a list on screen; a miss goes on. Positions in words and other forms are M2 |
| `turn_gate.private_kind` (575): row `typed-private-line`, `ops_natural.stored_line`, `chat_memory`, the busy refusal in `say` | a reminder or a write in words | hard limit: it only keeps words from a model or from the memory (2026-10-28). It misses free wording (run: "on friday I have to call the bank" is not seen), and stops harmless wording (run: "the launch is at 10am" is taken as a reminder), so it protects known forms only. Its use in `recognises` is M2, its veto after the model M4, the hint of `ask` M5 |
| `turn_gate.research_allowed` (459) | "my mail", "my files" in a web search question, after the model | hard limit: private things are not searched on the web; it asks again |
| `ops_conversation.holds`, `exact_answer`; `interpreter.precheck` (811), `ops_interpret._no_decision` (318) | what may still pass in a closed conversation; a line no model read, too long or refused, kept from the planning agent when its words are private | hard limits; the person gets a sentence |
| `ops.answer` (560, `APPROVAL_WORDS`), `steps.verdict_of` (557) | "yes" typed as the answer to an effect; "continue" or "stop" as the whole answer | hard limit (L55) and exact closed words |
| `natural.check_operation` (978), `turn_gate.number_believed`, `the_number`, `value_problems` (915) | is the model's value in the person's line? | hard limits (L60, L61); they refuse, never choose |
| `interpreter.check` (866), with `_time`, `_unread_day`, `_plain_no`, `polite_no`, `starts_with_no`, `_deadline_set_apart`; `natural_time` | the model's time, day and "no" against the line | checks after the model; a doubt is asked. The time engine has no tables in Spanish, French, German and Italian, so it asks more there |
| `ops_event_revise.change_of` (451), `_grounded`, `target_is_another`, `day_is_another`, `_model_clock` | the model's change of an event card against the line | checks after the model; the new card is shown |
| `event_lookup._by_target`, `_found`, `ranked` (824); `ops_natural_mail.mail_target_seed` (464); `ops_mail_read._find`, `_list_line`; `ops_file_read.line_target`; `ops_todo._find`; `reminders.forget_words`, `ops_reminders._forget_matching` | the words the model named, looked up in the person's own events, messages, files, tasks and reminders | a search in data, not a reading of the request; several results are listed, a write shows its card |
| `providers/_email_text.strip_quoted` (360), `messenger/email-imap.py` `FORWARD_SUBJECT`, `FORWARD_MARKER` | which part of an e-mail is the person's own; is it a forward? Before everything | mail formats, and a hard limit: another person's words are never a request |

**A note.** A lookup row keeps its search when M1 or M5 lands: only the source of the words changes.

### Looked at, and left out

- **Text passed on unread:** instructions, profiles, source descriptions, notes of a rejection, answers to a skill's question (`ops_reply`, `step_ask_and_wait`), search words of `audio-find` and the source searches, the change asked of a video's director. Code checks size, shape and credentials only.
- **Text of a model or of a service, not of a person:** `endings.py`, `research_reply.py`, `ask_reply.py`, `phone_questions.py`, `router.py`, `messaging_failure.py`, `handlers/social.py`, `handlers/social_vote.py`.
- **Documents of the project:** the `*_document.py` files, `state_merge.py`, `week_document.py`, `plan.py`.
- **Names and addresses:** `attachments.caption_target` (a file of the project), `mail_address.py`, `cloud_fetch.py`.
- **No effect on the request:** `messaging_ack.py`, `messaging_typing.py` (whether to show a waiting sign).
- **The page:** its scripts send what the person typed and read no wording. The other messengers (`telegram`, `discord`, `whatsapp`) read ids, taps and formats.

### What the comparison changed

- **Taken from the draft:** `_from_code` was KEEP here. It picks the operation by a list of verbs, like `_by_verb`, so it moves. `mailbox_target` was KEEP here as "never a wrong filter"; a run gave a wrong one, so it moves. New readings: `only_an_address`, `_block_asked`, `left_to_code`, `says_newest`, the days of `event_series`, and the hint of `ask` as a move.
- **Kept against the draft:** `messaging_cloud.link` was KEEP there, as an address checked by code. The code takes any line that holds the name of the service, before the model and before the address is read, so the line with other words moves; a line that is only a link stays.
- **Only here:** `_plan_correction`, the veto after the model, `messaging_handover.replied` for words that are no address, `ops.answer`, the reminders forgotten by their words, `board.after_of`, the own part of an e-mail in `providers/`, and what each path does in the shells other than messaging.
- **Corrected here:** the veto of O5 is in `interpreter.check` alone; `precheck` and `_no_decision` act on a line no model read, so they stay.
- **Open here, decided now:** the change of project in words (`command_words.project`) and the document a question means (`source_resolve.resolve`) were O1 and O2 of this list and MOVE in the draft; they move. `ask_select.select` was part of O2 here and KEEP there; it stays.

### The review, and what was not run

A reviewer who started from the code, before reading this list, found five missed readings and six wrong facts, and tried to refute five verdicts: one stood, one stood with its row completed, and three fell in whole or in part (`event_series.reply`, `mail_target_seed`, `messaging_cloud.link`). All of it is corrected above. The reviewer did not check `service.py`, `cli.py`, `mcp.py` and most of `providers/` in depth; there the list rests on one reading.

No model call, no lab run, no real account. The verdicts rest on reading the code and on the calls marked "run". The comparison with the draft was made after the review, and nobody reviewed it.
