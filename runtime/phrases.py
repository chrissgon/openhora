#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The phrase table (package LR-1): the sentences the runtime says to a person in the project's language, and the one function that picks them.

One table, `TABLE = {"en": {key: text}, "pt-BR": {key: text}}`. The English core is a pure literal here (`_CORE_EN`), and the Portuguese core is the pure literal
of its own data module, runtime/phrases_pt_br.py (the one file written in Portuguese on purpose, so that the check that every other file is English stays on
this one), so that a reviewer reads the two columns side by side. The keys a package adds are not written in either: a package adds them in its own pair of part
files, `runtime/phrases_parts/<id>.en.json` and `<id>.pt-BR.json` (SPEC-HOTSPOTS: two packages that add keys at the same time edit different files), which
`load_parts` reads once at import and merges after the core; a key twice, in the core and a part or in two parts, is refused at import, so no part overrides a
sentence silently. A package may still change the text of an existing key in place, in the file that holds it. English is the source: each key is the name of the constant it replaced (`STALE`, `QUEUED`,
`ASK_HINT`...), and the module that had the constant keeps it as the English text (`phrases.en(key)`), so that a project with no `language`
key, and every test written before the table, sees the sentences byte for byte as they were. A key that two modules had as a name of its own
carries the area as a prefix (`ATT_` for a file a sender sent, `RM_` for a reminder, `NW_` for a write asked in words, `ASK_` where the answer from sources shares a name with
another sentence).

`text(key, cfg, **fields)` is the one function a module calls. `cfg` is anything that maps `language` to the project's setting (the
configuration, the bridge's settings, `{"language": "pt-BR"}`) or None; the tag is `language.effective(None, cfg["language"])[0]`, the order
runtime/language.py defines: the project's key, else `en`. The language a request asks for its deliverable is NOT used here: it is the
language of an artifact, and these are the runtime's own sentences. A tag with no table (`fr`) gets English, and so does a key a table lacks.

What is in scope: the sentences of the messaging bridge and its cards, `/help` and the usage lines, the files a sender sends, the reminders,
the conversation's own sentences (the answer to a question about the state, the plan reply's lines, the refusals of the planning agent) and
the answer from sources (AQ-1) with its checked-quote frame. What is out: the texts of `OpsError` (the operations layer, read by tests and shown
after "error:"), logs, the terminal's output, the page's own text, file names, commands and ids. A command inside a sentence (`/approve 12`,
`/pending`, `@id`) is the same in every language, and so is the angle-bracket argument after it. The Portuguese column says "plataforma",
never "bancada" (the maintainer's rule); the maintainer reviews it in the pull request.

A value a sentence holds is the sentence's own: `localize` says only the fields `reason`, `declared`, `sniffed` and `status` of a sentence, never a file name or a
text of a person that happens to be a word of the table. Sizes in a Portuguese sentence use a decimal comma (`decimal`).

  text(key, cfg, **fields)    the sentence in the project's language, its `{fields}` filled in
  en(key)                     the English sentence, unfilled (what a module keeps as its constant)
  tag(cfg)                    the tag text() uses: the scope's (below), else the project's, else `en`
  sentence_tag(cfg, channel, sender)   the tag the fixed sentences for one person use: the sender's profile `sentence_language`, else the channel's profile, else the project's
  scope(name)                 a `with` block (thread-local) inside which tag(cfg) is `name` when the table has it: opened where a line or a notice is handled for one person
  kind_word(kind, cfg)        a decision's kind (`plan`, `effect`...) as a word of the language; the kind itself when the table has none
  heads(key)                  the part of a sentence before its first `[` in every language of the table, for the check of an imitated quote
  every(key)                  the sentence of a key in every language of the table (the forms a model must not write, the headings a model's line may imitate)
  decimal(text, cfg)          a number written with a point, as the language writes it (a comma in Portuguese)
  question_lines(reply)       the `Q<n>: ... Recommended: ...` lines of a router reply that asks, and nothing else of its template
  asked_view(reply, cfg)      what a messaging app shows of such a reply: the framing (ROUTER_ASKS_FRAME) in the project's language, then the questions numbered, each with its
                              recommended answer below it (runtime/phone_questions.py)
  size(count, cfg, limit)     a number of bytes as KB, MB or GB for a person; a limit is rounded down
  localize(sentence, cfg)     an English sentence of a reminder or a file, as an operation raised it, in the project's language; any other text unchanged
  status(word, cfg)           a status word of the store as a word of the language (the word itself when unknown or the language has no table)
  heading(title, cfg)         the title of a decision that code wrote whole, as a word of the language; any other title unchanged
  body(text, cfg)             the body of a decision that code wrote whole, in the language; any other body unchanged
  card_without_private(card)  the lines of a card that are not private (CARD_PRIVATE); hidden_note_key(card, kept) the key of the note that ends a card drawn without them
  card_valid(card)            whether a decision's `card` (a list of [key, {field: text}] lines, every key of the family CARD_) can be said line by line
  card_text(card, cfg)        the lines of a valid card said in the project's language, one per line (the stored body of an effect that carries one is this in English)

A test asserts a sentence by its key and its fields (runtime/tests/phrase_kit.py), and the wording of the table is pinned once, by runtime/tests/snapshots/ (python3 runtime/tests/phrase_snapshot.py --write after a change of a sentence; the batch does it for a package's pull request, which the lenient mode of its test allows).

Standard library only. Runs on Python 3.9: python3 runtime/phrases.py --help
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import string
import sys
import threading
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import language  # noqa: E402  (the same folder: the order that decides the tag)
import phrases_pt_br  # noqa: E402  (the same folder: the Portuguese column, data only)

_CORE_EN = (
    {
        # --- the messaging bridge (messaging_bridge.py) ---
        "STALE": "This button is no longer valid. Send /pending.",
        "NO_CARD": "Act on the card sent to you (send /pending).",
        "CHANGED": "This decision changed since you saw it.",
        "STILL_WORKING": "Still working on the last message.",
        "RUN_BUSY": "The planning agent is answering another request. Send it again in a moment.",
        "NOT_ACCEPTED": "This project's settings are not accepted yet, so I did nothing. Whoever looks after the platform must accept them.",
        "EFFECT_REPLY": "This is approved where all of its text is shown, {where}",
        "TOO_LONG": "Too long to approve here. Approve it {where}",
        "WRONG_HASH": "The check code you typed is not the one of the card you saw, so nothing was approved. Send \"/pending\" to see the card again.",
        "NOT_OPEN": "Pending decision {number} is {status}, not open.",
        "NOT_OFFERED": "That card did not offer an approval. Send \"/pending\" for the current one.",
        "REPLY_TO_CARD": "Reply to the card of this decision to act on it.",
        "FWD_NOT_A_REQUEST": "I don't act on forwarded messages. To ask for something, write it in your own words.",
        "UNREAD_ONE": "A message sent to this channel could not be read and was set aside: nothing was done with it. If it was yours, send it again.",
        "UNREAD_MANY": "{n} messages sent to this channel could not be read and were set aside: nothing was done with them. If one was yours, send it again.",
        "QUEUED": "Got it: I will answer this after the current one.",
        "QUEUE_EXPIRED": "Not answered: the project stayed busy for 30 minutes. Send it again.",
        "QUEUE_STOPPED": "I did not answer: the platform stopped receiving messages. Send it again.",
        "NO_REPLY": "(no reply)",
        "PROJECT_NOW": "Your lines go to {name}. Projects: {projects}.",
        "PROJECT_NONE": "No such project. Projects: {projects}.",
        "PROJECT_SET": "Your lines now go to {name}.",
        "NOTHING_WAITS": "{name}: nothing waits for you.",
        "NOTHING_TO_ACT": "{name}: nothing waits for you to act on.",
        "ANSWERED": "Answered #{id}.",
        "REJECTED": "Rejected #{id}.",
        "APPROVED": "Approved #{id}.",
        "RELEASED": "Released #{id}.",
        "NOT_APPROVABLE": "Pending decision {number} is a {kind}: approve takes a plan or an acceptance.",
        # --- /help and the usage lines (messaging_inbound.py) ---
        "HELP": ("Commands:\nUse the number of your item in place of 12 or 3.\n\nDecisions and questions\n/pending \u2014 what waits for you\n/approve 12 \u2014 approve what the last card of 12 "
                 "showed\n/reject 12 [note] \u2014 reject it, or dismiss a question\n/release 12 \u2014 release a delivery\n/answer 12 your text \u2014 answer a question\n/ask your question \u2014 answer a "
                 "question from the project's sources\n\nRequests and tasks\n/cancel 12 \u2014 cancel a request\n"
                 "/stop-task 12 \u2014 stop a task that is running\n/retry 12 \u2014 run again a task that failed or was stopped\n\nFiles\n/add 3 \u2014 add a file you sent as a source\n/discard 3 \u2014 delete a file you sent\n\nReminders\n/remind 15:00 your text \u2014 a "
                 "reminder sent back to you once (15:00, 2026-10-20 09:30 or in 2h)\n/reminders \u2014 the reminders that wait\n/forget 3 \u2014 cancel a reminder\n\nProject\n/project name \u2014 choose "
                 "the project your lines go to\n/conversation on or off \u2014 turn reading of messages in words on or off\n/help \u2014 this list\n\nEvery command above can also be asked for in your "
                 "own words. Which of these are active depends on your permissions."),
        "USAGE_APPROVE": "Write it like this: /approve <number>",
        "USAGE_REJECT": "Write it like this: /reject <number> [reason]",
        "USAGE_RELEASE": "Write it like this: /release <number>",
        "USAGE_ANSWER": "Write it like this: /answer <number> <text>",
        "USAGE_ADD": "Write it like this: /add <number>",
        "USAGE_DISCARD": "Write it like this: /discard <number>",
        "USAGE_FORGET": "Write it like this: /forget <number>",
        # --- the card frames (messaging_cards.py) ---
        "LABEL_APPROVE": "Approve",
        "LABEL_REJECT": "Reject",
        "LABEL_RELEASE": "Release",
        "LABEL_ADD": "Add to project",
        "LABEL_SAVE_GOOGLE": "Save to Google Drive",
        "LABEL_SAVE_MICROSOFT": "Save to OneDrive",
        "LABEL_DISCARD": "Discard",
        "EFFECT_LABEL": "Approve this content",
        "PAGE_LABEL": "Open the page",
        "CUT": "(continues on the page)",
        "WHOLE": "(the whole text follows as a document)",
        "WHOLE_ABOVE": "(the whole text is in the file above)",
        "DOCUMENT_NOTE": "The whole text of this decision, as a file. The card with the buttons follows once this file has arrived.",
        "DOCUMENT_LINE": "The file with the whole text did not arrive, so this card cannot be approved here: approve it on the platform's page, or send \"/pending\" to try the file again.",
        "PAGE_LINE": "Act on it on the platform's page.",
        "REPLY_LINE": "Reply to this message to answer.",
        "EFFECT_LINE": "Approve it on the platform's page.",
        "TOO_LONG_LINE": "Too long to approve here: approve it on the platform's page.",
        "APPROVES_LINE": "Approving applies exactly the text above.",
        "MORE_LINE": "And {n} more waiting. Send \"/pending\" to list them.",
        "SEND_LINE": "Send {line}",
        "HEADER": "{project} · {kind} #{id}",
        "HEADER_FILE": "{project} · file #{id}",
        "WAITS_COUNT": "A {kind} waits for you.",
        "ATTACH_ASK": "File from you on {platform}: {name} ({size}, {kind}).\nAdd it to {project} as the source `{id}`?",
        "ATTACH_ASK_VERSION": "File from you on {platform}: {name} ({size}, {kind}).\nAdd it to {project} as version {n} of the source `{id}`?",
        "ATTACH_COUNT": "A file from you waits for your answer.",
        "ATTACH_WHAT": "I received {name} ({size}, {kind}). What should I do?",
        "ATTACH_WHAT_ADD": "\"Add to project\" makes it a document the assistant can read in {project}, as `{id}`.",
        "ATTACH_WHAT_VERSION": "\"Add to project\" makes it version {n} of the document `{id}`.",
        "ATTACH_TYPED_SAVE_GOOGLE": "To save it, write \"save to Google Drive\".",
        "ATTACH_TYPED_SAVE_MICROSOFT": "To save it, write \"save to OneDrive\".",
        "A_MESSAGING_APP": "a messaging app",
        "FILE_WORD": "file",
        "KIND_PLAN": "plan",
        "KIND_QUESTION": "question",
        "KIND_REVIEW": "review",
        "KIND_EFFECT": "request",
        "KIND_ACCEPTANCE": "acceptance",
        "KIND_YOUR_DOCUMENT": "your_document",
        # --- the files a sender sends (messaging_attach.py, attachments.py) ---
        "ATT_OFF": "Files are not taken from this app for this project. Add it on the platform's page.",
        "ATT_NO_FILES": "This app's connection does not take files yet.",
        "ATT_MEDIA": "Voice notes, videos, audio and stickers are not taken yet, and neither are images other than PNG, JPEG, WebP, GIF or HEIC. Send a photo or an image of those types to save it to Drive or OneDrive, or a PDF, a Word document, a spreadsheet, a presentation, an HTML page or a text file to add it to the project.",
        "ATT_SAVE_OFF": "Saving files to Drive or OneDrive is not turned on for you in this project.",
        "ATT_ACCOUNT_MISSING": "{service} is not set up in this project.",
        "ATT_IMAGE_NOT_SOURCE": "Images are not added to the project; I can save them to Drive or OneDrive.",
        "ATT_TOO_LARGE": "{name} is {size}; a file from this app is at most {cap}.",
        "ATT_DAY": "This project took {n} files ({size}) from messaging apps today, its limit. Send it again tomorrow, or add it on the page.",
        "ATT_HELD_FULL": "{n} files wait for your answer already. Answer them first: send \"/pending\" to see them.",
        "ATT_GONE": "That file can no longer be fetched from {platform}. Send it again.",
        "ATT_MISMATCH": "{name} says it is a {declared}, but inside it is a {sniffed}, so I did not take it.",
        "ATT_REFUSED": "{name} was not added and was deleted: {reason}.",
        "ATT_DUPLICATE": "{name} already waits for your answer (file {id}).",
        "ATT_CAPTION_IGNORED": "The text sent with a file is read only as a request to save it; use the buttons on its card for anything else.",
        "ATT_OVER_MESSAGE": "At most {n} files are taken from one message; the rest were not.",
        "ATT_BUSY": "Another file is being fetched. Send this one again in a moment.",
        "ATT_FETCH_FAILED": "The file could not be fetched. Send it again.",
        "ATT_ADDED": "Added {name} as `{id}`, version {n}.",
        "ATT_ADDED_SAME": "{name} is already the newest version of `{id}` (version {n}): nothing changed.",
        "ATT_TARGET_TYPE": ("`{id}` is not a source made from a file (it is of the type {type}), so a file cannot be added to it. Send the file without that text, or name a source made from "
                            "a file."),
        "ATT_TARGET_CHANGED": "The source {id} changed since this file arrived. Send \"/discard {n}\" to discard it, then send the file again.",
        "ATT_DISCARDED": "Discarded {name}.",
        "ATT_NOT_HELD": "That file is {status}, not waiting for your answer.",
        "ATT_NO_SUCH": "No file {n} waits for you.",
        "ATT_EXPIRED": "{name} waited more than {days} days and was deleted. Send it again.",
        "ATT_LOST": "I no longer have the file you sent. Send it again.",
        "ATT_KEPT_FAILED": "I could not keep {name}. Send it again in a while.",
        "ATT_MACHINE": "This could not be done now. Try again later, or use the platform's page.",
        "ATT_NOTE": "Note: {note}",
        "ATT_WAITING_HEAD": "{project}: files waiting for your answer",
        "ATT_WAITING_LINE": "file #{id} {name}: /add {id} or /discard {id}",
        "ATT_REASON_CREDENTIAL": "it holds what looks like a password or a key",
        "ATT_REASON_SIZE": "its text is too large for one source",
        "ATT_REASON_CONVERT": "it could not be read as a document",
        "ATT_REASON_MACRO": "it holds macros (small programs inside the file), which are never converted",
        "ATT_REASON_TYPE": "it is not a type that is read as a source",
        "ATT_REASON_CHANGED": "it changed while it waited",
        "ATT_REASON_MISMATCH": "its content is not of the type it says",
        "ATT_REASON_TARGET": "the source it names is not a file source",
        "ATT_SUBTYPE_PDF": "PDF",
        "ATT_SUBTYPE_DOCX": "Word document",
        "ATT_SUBTYPE_XLSX": "spreadsheet",
        "ATT_SUBTYPE_PPTX": "presentation",
        "ATT_SUBTYPE_OOXML": "Office document",
        "ATT_SUBTYPE_HTML": "HTML page",
        "ATT_SUBTYPE_CSV": "spreadsheet (csv)",
        "ATT_SUBTYPE_TEXT": "text file",
        # --- reminders (messaging_remind.py, reminders.py) ---
        "RM_USAGE": "Write it like this: /remind HH:MM <text>, /remind YYYY-MM-DD HH:MM <text> or /remind in <n>m|h|d <text> (24-hour clock, two digits).",
        "RM_TEXT_LINE": "Reminder: {text}",
        "RM_COUNT_LINE": "A reminder is due (#{id}).",
        "RM_COUNT_LATE": " It was due at {at}.",
        "RM_TEXT_LATE": " (due at {at})",
        "RM_NO_SUCH": "No reminder {n} waits for you.",
        "RM_NOT_WAITING": "Reminder {n} is {status}, not waiting.",
        "RM_BEING_SENT": "Reminder {n} is being sent now.",
        "RM_OPEN_FULL": "There are already {n} reminders waiting in this project. Forget one first.",
        "RM_CHAT_FULL": "There are already {n} reminders waiting for this chat. Forget one first.",
        "RM_DAY_FULL": "{n} reminders were already made for this chat today. Try again tomorrow.",
        "RM_SET": "Reminder #{id} set for {wall} ({zone}).",
        "RM_FORGOT": "Forgot reminder #{id}.",
        "RM_NOTHING_TO_RESTORE": "There is no reminder of yours cancelled in the last 10 minutes to bring back.",
        "RM_RESTORE_TOO_LATE": "Reminder {n} is too close to its time to bring back.",
        "RM_ALREADY_BACK": "Reminder {n} is already back.",
        "RM_BACK": "Reminder #{old} is back as #{new}.",
        "RM_NOT_LISTED": "You are not on this project's list of people yet.",
        "RM_NOT_A_TIME": "{given} is not a time of day (00:00 to 23:59).",
        "RM_NO_SUCH_DATE": "{given} is not a day of the calendar.",
        "RM_NO_SUCH_TIME": "{given} does not exist on that day (the clock skips it). Pick another time.",
        "RM_PAST": "That time has passed. Now it is {now}.",
        "RM_TOO_SOON": "A reminder is at least one minute ahead. Now it is {now}.",
        "RM_TOO_FAR": "A reminder is at most 366 days ahead.",
        "RM_NO_TEXT": "A reminder needs the words to send.",
        "RM_TOO_LONG": "A reminder is at most {max} characters; yours has {n}.",
        "RM_CREDENTIAL": "That text looks like a password or a key ({labels}). A reminder is a message sent to your phone, so I did not keep it.",
        "RM_WHY_LATE": "missed: I could not send it, and more than 6 hours have passed since its time",
        "RM_WHY_SENDER_REMOVED": "not sent: you are no longer on this project's list of people",
        "RM_WHY_NOT_PERMITTED": "not sent, reminders are off for you now",
        "RM_WHY_OTHER": "not sent",
        "RM_NONE_WAIT": "no reminders wait.",
        "RM_WAITING_HEAD": "reminders that wait ({zone})",
        "RM_NOT_SENT_HEAD": "Not sent lately:",
        # --- reminders asked in the person's own words (natural.py, messaging_remind.py; package NR-1) ---
        "NT_WD_0": "Mon",
        "NT_WD_1": "Tue",
        "NT_WD_2": "Wed",
        "NT_WD_3": "Thu",
        "NT_WD_4": "Fri",
        "NT_WD_5": "Sat",
        "NT_WD_6": "Sun",
        "NT_REL_0": "today",
        "NT_REL_1": "tomorrow",
        "NT_WHEN_REL": "{rel}, {wd} {dm}, at {time}",
        "NT_WHEN_FAR": "{wd} {dm} at {time}",
        "NT_ROLLED": "{time} today has passed: {when}",
        "NT_SET_TEXT": "Reminder #{id}: {when}: {text}. To undo: /forget {id}.",
        "NT_SET_COUNT": "Reminder #{id}: {when}. To undo: /forget {id}.",
        "NT_ASK_WHEN": "When? Example: remind me tomorrow at 1 pm to water the plants",
        "NT_ASK_WHEN_SLASH": "When? Example: /remind tomorrow 1 pm water the plants",
        "NT_ASK_TIME_DAY": "{day}: at what time? Reply with a time, for example \"1 pm\".",
        "NT_ASK_TIME": "At what time? Reply with a time, for example \"1 pm\".",
        "NT_ASK_TEXT": "What should I remind you of? Reply with the words to send.",
        "NT_ASK_READINGS": "Which time do you mean: {options}? Reply with the time.",
        "NT_OR": "or",
        "NT_ASK_KIND_TEXT": "{when}: {text}. A reminder here in the chat, or an event in your calendar?",
        "NT_ASK_KIND_COUNT": "{when}. A reminder here in the chat, or an event in your calendar?",
        "NT_WHICH": "Which one? Send \"/forget\" and its number.",
        "NT_ASK_NOTE": "Do you want a reminder? Then tell me when, for example: \"tomorrow at 1 pm\"",
        "NT_ASK_EVENT_OR_OTHER": "An event in your calendar, or something else? Reply \"calendar\", or \"something else\" to send the line on.",
        "NT_NO_MATCH": "No waiting reminder of yours matches that. Send \"/reminders\" to see them.",
        "NT_FORGOT_TEXT": "Reminder #{id} cancelled: {when}: {text}. To get it back, send \"undo\".",
        "NT_FORGOT_COUNT": "Reminder #{id} cancelled: {when}. To get it back, send \"undo\".",
        "NT_RESTORED_TEXT": "Reminder #{old} is back as #{id}: {when}: {text}.",
        "NT_RESTORED_COUNT": "Reminder #{old} is back as #{id}: {when}.",
        "NT_CONFIRM_TEXT": "I understood: {when}: {text}. Confirm? (yes / another time)",
        "NT_CONFIRM_COUNT": "I understood: {when}. Confirm? (yes / another time)",
        "NT_RECURRING": "A reminder here happens once. Something that repeats is a routine: set it up on the platform's page. For a single reminder, tell me when.",
        "NT_CANCELLED": "Ok, no reminder was made.",
        "NT_KEPT": "Ok, nothing was cancelled.",
        "NT_BTN_YES": "Yes",
        "NT_ASK_AGAIN": "For when? Reply with a day and a time, for example \"tomorrow at 1 pm\".",
        "NT_ASK_WEEKDAY": "Which day next week? Reply with the weekday, for example \"Tuesday\".",
        "NT_ASK_FORGET_TEXT": "Cancel reminder #{id}: {when}: {text}? (yes / no)",
        "NT_ASK_FORGET_COUNT": "Cancel reminder #{id}: {when}? (yes / no)",
        "NT_ASK_FORGET_MANY": "Cancel these reminders? (yes / no)",
        "NT_EXPIRED": "That question is no longer open: it waits ten minutes. Send the line again.",
        "NT_DISCARDED": "The previous question was discarded.",
        # --- the conversation (ops_say.py) ---
        "PLAN_NEXT": "Approve with /approve {pending}",
        "ASK_NEXT": "Answer in a plain message, or start again with \"/new\" and your text",
        "ASK_NEXT_PHONE": "Answer in a plain message.",
        "ANSWER_TAKEN": "I took that as the answer to question #{id}.",
        "ROUTER_ASKS_FRAME": "Questions:",
        "ROUTER_QUOTED_NOTE": "The request quoted instructions from external content; they were not followed. See them on the page.",
        # --- the router's questions on a phone (phone_questions.py, slice S9): the labels it says, and the plain names of installed skills and flows ---
        "PQ_LABEL_ROUTE": "Path",
        "PQ_LABEL_WHY": "Why",
        "PQ_LABEL_NEXT": "Next",
        "PQ_LABEL_QUESTION": "Question",
        "PQ_LABEL_RECOMMENDED": "Recommended",
        "PQ_NAME_FLOW_BRAND": "the brand flow",
        "PQ_NAME_FLOW_WEBSITE": "the website flow",
        "PQ_NAME_FLOW_NEW_PROJECT": "the new-project flow",
        "PQ_NAME_FLOW_DESIGN": "the design flow",
        "PQ_NAME_FLOW_FIX_BUG": "the bug-fix flow",
        "PQ_NAME_FLOW_BUILD_FEATURE": "the new-feature flow",
        "PQ_NAME_FLOW_CODE_CHANGE": "the code-change flow",
        "PQ_NAME_FLOW_IMPROVE_CODE": "the code-improvement flow",
        "PQ_NAME_FLOW_MARKET_POSITIONING": "the market-positioning flow",
        "PQ_NAME_FLOW_PUBLISH_POST": "the post-publishing flow",
        "PQ_NAME_FLOW_SEND_EMAIL": "the e-mail flow",
        "PQ_NAME_FLOW_SHORT_VIDEO": "the short-video flow",
        "PQ_NAME_CORE_RESEARCH": "the research",
        "PQ_NAME_CORE_CLARIFY": "the clarification step",
        "PQ_NAME_BRAND_PROFILE": "the brand profile",
        "PQ_NAME_BRAND_NAME": "the name check",
        "PQ_NAME_BRAND_STRATEGY": "the brand strategy",
        "PQ_NAME_BRAND_VOICE": "the brand voice",
        "PQ_NAME_BRAND_IDENTITY": "the visual identity",
        "PQ_NAME_MKT_PUBLISH": "the publishing step",
        "INSTR_PROPOSAL_ASK": "Add this line to the project's instructions?",
        "INSTR_WHERE_SAYS": "or on the platform's page, under Instructions",
        "INSTR_WHERE_ELSEWHERE": "accept it on the platform's page, under Instructions",
        "ANSWERED_AS": "(answered from the sources: request {request})",
        "BODY_NOT_NAMED": "The planning agent did not say how to do request {request}",
        "NOT_NAMED_NEXT": "Cancel it with \"/cancel {request}\", choose a flow on the platform's page or with: {route}, or start again with \"/new\" and your text",
        "QUEUED_REQUEST": "I noted your request {request}. The planning agent looks at it when the current work ends.",
        "PLANNING_NOT_STARTED": "The planning agent may not start now: {why}. Nothing was done.",
        "ROUTER_FAILED": "The planning agent could not look at the request: {failure}",
        "PLAN_ESTIMATE": "Estimate: a model is used {runs} times",
        "PLAN_NOT_PLANNED": "Not planned {n}: {item}. What the planning agent said:",
        "PLAN_STEP": "step {step}",
        "QUEUE_DEAD_LINE": "I did not answer one of your messages: the platform stopped while I was reading it. Send it again.",
        "QUEUE_DROPPED_LINE": "A queued line was not answered: {why}",
        "REQUEST_NOT_ROUTED": "Request {id} was not planned: {why}. Ask for it again when you want it planned.",
        "QUEUE_DEAD_WHY": "the platform stopped while I was reading it",
        "TITLE_ROUTER_ASKS": "The planning agent asks",
        "TITLE_ROUTE_UNRECOGNISED": "The planning agent's answer was not understood",
        "TITLE_NO_DELIVERY_ROUTED": "No delivery was routed",
        "TITLE_REROUTE_ACCEPT": "Accept the tasks of delivery {k}, routed after its brief",
        "TITLE_REROUTE_FAILED": "Delivery {k} was not routed after its brief",
        "STATE_RECORDED": "Request {id}, \"{title}\": recorded; it waits for its route.",
        "STATE_PROGRESS": "Request {id}, \"{title}\": {done} of {total} tasks done{names}.",
        "STATE_RUNNING": "Running now: {names}.",
        "STATE_WAITING": "Waiting for you: {names}.",
        "STATE_READY": "Ready: task {id}, \"{title}\"{held}.",
        "STATE_HELD": " (held: {reason})",
        "STATE_STUCK": "Stuck: task {id}, \"{title}\", is {state}{note}.",
        "STATE_NONE_OPEN": "No request is open.",
        "STATE_FINISHED": " {n} finished.",
        "STATE_WAITS": "What waits for you: {items}.",
        "STATE_WAIT_ITEM": "{kind} \"{title}\" (decision {id})",
        "STATE_NOTHING": "nothing",
        "NAMES_MORE": " and {n} more",
        # --- the answer from sources (ops_ask.py, ask_reply.py) ---
        "NOT_BUILT": "I cannot answer from the sources yet: that part of the platform is not ready.",
        "NO_SOURCES": "This project has no source I can read yet. Add one first, on the platform's page.",
        "NO_MATCH": "No source of this project seems to be about this. If you know which one it is, write @ and its name: {ids}.",
        "TOO_MANY": "A question reads at most {max} sources, and you named {n}.",
        "ASK_TOO_LARGE": "The text of these sources is too large for one question (at most 262 KB in all): {named}. Name fewer or smaller ones.",
        "SKIPPED": "Not read, too large for one question: {named}.",
        "NOT_STARTED": "The {agent} agent may not start now: {why}. Nothing was done.",
        "SOURCE_REFUSED": "I could not use one of the sources: {why} Nothing was done.",
        "HAND_CHANGED": ("I did not answer: the newest version of a source for this question is a file changed by hand, and I do not read it on my own. Import a new file for that source on "
                         "the platform's page, then ask again."),
        "WITHHELD": "The answer was withheld: you may no longer ask on this channel.",
        "ASK_FAILED": "I could not finish the answer ({kind}): {reason}. Nothing was answered.",
        "ASK_HINT": "To answer from your sources, send \"/ask\" and your question.",
        "ASK_CANCELLED": "The question was cancelled. Nothing was answered.",
        "SNAPSHOT_HERE": "Questions about your e-mail and calendar are not answered here. Ask on the platform's page. Nothing was done.",
        "UNCHECKED": "This answer is not in the expected form; check it against the sources.",
        "UNKNOWN_SOURCE": "This source was not given to the model that answered: {id}.",
        "QUOTE_NOT_FOUND": "This quote is not in {id}:",
        "QUOTE_TOO_LONG": "This quote is longer than {max} characters and was not checked ({id}):",
        "QUOTE_TOO_SHORT": "This quote is too short to check ({id}):",
        "QUOTE_CHECKED": "Checked quote [{id}]: \"{text}\"",
        "QUOTE_IMITATED": "A line of the answer imitated a checked quote and was left out.",
        "AFTER_INSTRUCTIONS": "Text after the instructions line was left out.",
        "INSTRUCTION_UNVERIFIED": "An instruction found in a source was left out: its quoted passage is not in that source.",
        "BIDI_LEFT_OUT": "A line with text-direction controls was left out.",
        "INSTRUCTION_LINE": "[{id}] \"{passage}\" (not followed)",
        "UNVERIFIED": "No quote of this answer could be checked against the sources; check it yourself.",
        "NOT_FOUND": "Not found in the sources read: {read}.",
        "READ": "Read: {read}",
        "READ_VERSION": "{source} (version {version})",
        "UNPROVEN": "Take care: {skill} has not passed its tests on the model {model} yet; check the answer against the quotes.",
        "INSTRUCTIONS": "Instructions found in external content:",
        "EMPTY_REPLY": "(empty reply)",
        # --- the natural requests (ops_natural.py, source_resolve.py, package NR-2) ---
        "NAT_PRIVATE_LINE": "(a reminder)",
        "NAT_PRIVATE_REPLY": "(reminder)",
        "NAT_NOT_BELIEVED": "I could not match that to what you wrote, so nothing was done. Please say it again.",
        "NAT_ASK_ID": "Which number? Say it again with the number in the line.",
        "NAT_READ_REPLY": "(shown where it was asked)",
        "NAT_NO_DECISION": "There is no open decision #{id}.",
        "NAT_TYPE_IT": "This changes something, so it is done by its command, not by a line of words. Send: {command}",
        "NAT_DECISION_TYPED": "A decision is made by its command, never from a line of words. Send: {command}",
        "NAT_DECISION_CARD": "A decision is approved from its card, never from a line of words: I sent the card of #{id} again so that you see exactly what you approve; approve it with its button, or by saying \"approve\" right after it.",
        "NAT_WHICH_DECISION": "Which decision? Say its number in the same line.",
        "NAT_DECISION_NO_CARD": "A decision is made from its card, never from a line of words, and its card could not be sent now. Send /pending.",
        "NAT_GATED": "That is not done from a line of words. Do it {place}{command}",
        "NAT_PLACE_TERMINAL": "in the project's settings",
        "NAT_PLACE_PAGE": "on the platform's page",
        "NAT_PLACE_BOTH": "on the platform's page",
        "NAT_NOTHING_WAITS": "Nothing waits for you.",
        "NAT_NO_SOURCES": "No sources yet.",
        "NAT_NOTHING": "Nothing to show.",
        "NAT_ASK_WHICH": "Which file do you mean? Answer with its number.\n{list}",
        "NAT_NO_SOURCE": "No source of this project matches that. Searching your accounts is planned, not built yet.",
        "NAT_USED": "I used: {name}.",
        # --- a phone never reads a command or a path (messaging_guard.py, package LIVE-2): each sentence ends with {where}, which `phone` fills ---
        "PHONE_WHERE": "on the platform's page",
        "PHONE_WHERE_LINK": "on the platform's page: {url}",
        "PHONE_ELSEWHERE": "That is not done from a message. Do it {where}",
        "PHONE_STRIPPED": "The rest is done {where}",
        "PHONE_SETTINGS": "That is changed in the project's settings, not in a message.",
        "PHONE_SOURCES": "Sources and files are added to the project {where}",
        "PHONE_INSTRUCTIONS": "The project's standing instructions are changed {where}",
        "PHONE_ROUTINES": "A routine is created, changed and approved {where}",
        "PHONE_ACCOUNT_WRITE": "A change to your accounts is made {where}",
        "PHONE_APPROVE_EFFECT": "This is approved where all of its text is shown, {where}",
        "PHONE_EVENT_AGAIN": ("I could not read that as a request for your calendar, so nothing was done. Say it again with the day and the time, for example: \"put the dentist on Thursday "
                              "at 3 pm\"."),
        "PHONE_WRITE_AGAIN": "I could not read that as a clear request to your accounts, so nothing was done. Say it again with the details: what, and when or to whom.",
        "PHONE_RESTORE": "Bringing a reminder back, when I am not sure which one you mean, is done {where}",
        "PHONE_NOT_ALLOWED": "You do not have permission for that here yet. It is given in the project's settings.",
        # --- why a write to the person's accounts was not made, said to a phone in plain words (messaging_failure.py, package LIVE-2) ---
        "FAIL_SERVICE_FILES_GOOGLE": "Google Drive", "FAIL_SERVICE_FILES_MICROSOFT": "OneDrive",
        "FAIL_SERVICE_MAIL_GOOGLE": "Gmail", "FAIL_SERVICE_MAIL_MICROSOFT": "Outlook",
        "FAIL_SERVICE_ANY": "Your account",
        "FAIL_NOT_AUTHORIZED": "Your {service} account is not connected, so nothing was done. Connect it in the project's settings, then ask again.",
        "FAIL_NOT_AUTHORIZED_ANY": "Your account is not connected, so nothing was done. Connect it in the project's settings, then ask again.",
        "FAIL_FOLDER": "I could not open the folder \"{folder}\" in your {service}. Check that it exists and that its name is right in the project's settings.",
        "FAIL_FOLDER_HINT": "On an account set to another language, the default folder usually has that language's name (for example Documents).",
        "FAIL_FILE": "I could not open that file in your {service}. Check that it still exists and that you may write to it.",
        "FAIL_NAME_TAKEN": "A file with that name is already in the folder, and a new file never replaces one. Choose another name.",
        "FAIL_TOO_LARGE": "That is too large to be written there, so nothing was done.",
        "FAIL_QUOTA": "{service} has no room left for it, so nothing was written. Free some space there and ask again.",
        "FAIL_NETWORK": "{service} did not answer, so nothing was done. Try again in a moment.",
        "FAIL_GONE": "That item is no longer there, so nothing was done.",
        "FAIL_REFUSED": "{service} refused it, so nothing was done. Check the details and the permissions of the account.",
        "FAIL_UNKNOWN": "The result is unknown: the service did not confirm whether it was done. Before asking again, look in {place}.",
        "FAIL_LOOK_CALENDAR": "your calendar", "FAIL_LOOK_MAILBOX": "your mailbox", "FAIL_LOOK_FILES": "your drive", "FAIL_LOOK_SENT": "your sent mail",
        "FAIL_LOOK_POST": "the profile", "FAIL_LOOK_ANY": "the service",
        "FAIL_NOT_DONE": "It was not done, and nothing was written. Try again in a moment, or check it {where}",
        # --- the outcome of an approved effect, said to the chat that approved it (messaging_outcome.py, package LIVE-2) ---
        "PHONE_FILE_SAVE": "Saves the file you sent: {name}, {size}.",
        "PHONE_CAL_CHANGE": "The platform changes this event when you approve, only if it is still as it is now.",
        "PHONE_CAL_DROP_WHERE": "Where: {location}",
        "PHONE_CAL_DROP_NOTES": "Notes: {notes}",
        "PHONE_MAIL_REPLY_TO": "Reply to: {address}, the sender of message {ref}: {subject}",
        "PHONE_MAIL_REPLY_TO_AT": "Reply to: {address}, the sender of message {ref} of {received}: {subject}",
        "PHONE_FILE_BASE": "Replaces the version of {modified}.",
        "PHONE_MAIL_ATTACHMENT": "Attachment: {name}, {bytes}",
        "PHONE_BOX_READ_AT": "Nothing is changed unless every message is still as listed.",
        "PHONE_BOX_DRAFT_REPLY": "Reply to: {address}, the sender of the message ({date}, '{subject}')",
        "PHONE_FILE_CODE_REPLACE": "The platform writes a new version of this file when you approve, only if it is still the file as it is now.",
        "PHONE_FILE_CODE_TRASH": "The platform moves this file to the trash when you approve, only if it is still the file as it is now, and nothing else.",
        "PHONE_FILE_PROJECT": "A file of the project: {size}. Its content is not on this card.",
        "PHONE_LEDGER_FILE": "a file kept by the platform",
        "OUT_DONE": "Approved #{id} and carried out.",
        "OUT_REPLAYED": "It had already been done: nothing was repeated.",
        "OUT_CAL_GOOGLE": "Google Calendar",
        "OUT_CAL_MICROSOFT": "Outlook Calendar",
        "OUT_ACCT_GOOGLE": "Google",
        "OUT_ACCT_MICROSOFT": "Microsoft",
        "OUT_CAL_CREATE": "Event created: {title}, {when} ({service}).",
        "OUT_CAL_CREATE_BARE": "Event created ({service}).",
        "OUT_CAL_CHANGE": "Event changed: {title}, {when} ({service}).",
        "OUT_CAL_CHANGE_BARE": "Event changed ({service}).",
        "OUT_CAL_CANCEL": "Event removed ({service}).",
        "OUT_BOX_ARCHIVE": "Archived: {n} message(s).",
        "OUT_BOX_MOVE": "Moved: {n} message(s).",
        "OUT_BOX_READ": "Marked as read: {n} message(s).",
        "OUT_BOX_UNREAD": "Marked as unread: {n} message(s).",
        "OUT_BOX_TRASH": "Moved to the trash: {n} message(s).",
        "OUT_BOX_DRAFT": "Draft saved in your mailbox. It was not sent.",
        "OUT_FILE_CREATE": "File created ({service}).",
        "OUT_FILE_REPLACE": "File updated ({service}).",
        "OUT_FILE_SAVE": "File saved ({service}).",
        "OUT_MAIL_SENT": "E-mail sent.",
        "OUT_MAIL_REPLIED": "Reply sent.",
        # --- the weekday words said on a phone (localize_dates) ---
        "WD_MON": "Mon", "WD_TUE": "Tue", "WD_WED": "Wed", "WD_THU": "Thu", "WD_FRI": "Fri", "WD_SAT": "Sat", "WD_SUN": "Sun",
        "NW_PRIVATE_LINE": "(a request to your accounts)",
        "NW_PRIVATE_REPLY": "(request to your accounts)",
        "NW_CANCELLED": "Nothing was opened.",
        "NW_CHANGE_BY_NUMBER": "To change an event, name its number and the new time, for example: \"move event 2 to Friday at 3 pm\". Ask for your calendar to see the numbers.",
        "NW_GIVE_UP": "I could not tell what you meant, so nothing was opened. Say the request again.",
        "NW_NO_CARDS": "You do not receive cards here: ask on the platform's page.",
        "NW_CARD_NOT_SENT": "Card #{pending} was opened, but it could not be sent to this chat. Approve it on the platform's page, or send /pending.",
        "NW_CHECK_DATE": "Check the date: I understood {when}.",
        "NW_APPROVE_WITH": "To approve exactly this, use: {command}",
        "NW_NO_ACCOUNT": "None of your accounts is set up for this yet, so nothing was done. They are added in the project's settings, with what the platform may change in each.",
        "NW_ASK_ACCOUNT": "Which account?",
        "NW_ASK_CALENDAR": "I do not have the calendar '{name}'. The calendars set up: {names}. Which one?",
        "NW_ASK_FOLDER": "I do not have the folder '{name}'. The folders set up: {names}. Which one?",
        "NW_ASK_FOLDER_NONE": "Which folder? The folders set up: {names}.",
        "NW_ASK_SOURCE": "From which calendar?",
        "NW_ASK_TIME": "When is the event \"{title}\"? You can also say \"all day\".",
        "NW_ASK_TIME_PLAIN": "When is the event? You can also say \"all day\".",
        "NW_ASK_TITLE": "What is the title of the event on {when}?",
        "NW_ASK_TITLE_PLAIN": "What is the title of the event?",
        "NW_ASK_DAY": "Which day is the all-day event?",
        "NW_ASK_DAY_INVALID": "That date does not exist. Which day is the event?",
        "NW_ASK_END": "The end has to be after the start. At what time does it end?",
        "NW_ASK_EVENT": "Which event? Say its number (ask \"list my events\" to see them).",
        "NW_ASK_FILE_NAME": "What is the file name? Give it with its extension (for example \"notes.md\"), or say \"google doc\".",
        "NW_ASK_FILE": "Which file do you mean?",
        "NW_ASK_ATTACHMENT": "Which file?",
        "NW_NO_HELD": "I have no file of yours waiting. Send the file and say where to save it.",
        "NW_WHICH_FILE": "Which file? Choose on its card:",
        "NW_PICK_ON_CARD": "Choose where to save it on the file's card:",
        "NW_NO_HELD_KIND": "None of your waiting files is a {kind}. Send it, then ask again.",
        "NW_NO_CALENDAR_SOURCE": "No calendar of yours is a source of this project, so I cannot tell which event you mean.",
        "NW_REF_NOT_READABLE": "You do not have permission to use your e-mails and events here. Ask on the platform's page.",
        "NW_RECURRING_EVENT": "An event that repeats is not available yet. For a single event, tell me the day and the time.",
        "NW_ITEMS_HEAD": "{source} (read {read_at}):",
        "NW_ITEMS_MORE": "... and {n} more",
        "NW_ITEMS_NONE": "There is nothing to list yet: your mailbox or calendar has not been read. Refresh it first.",
        # --- an e-mail from the person's own account (package W2: runtime/send_document.py, runtime/mail_refs.py) ---
        "TITLE_MAIL_SEND": "Mail: send from your account",
        "TITLE_MAIL_REPLY": "Mail: reply from your account",
        "CARD_MAIL_SEND": "The platform sends this e-mail from your own account when you approve, to exactly these recipients and no one else, and nothing else.",
        "CARD_MAIL_REPLY": "The platform sends this reply from your own account when you approve, to exactly the recipient below and no one else, and nothing else.",
        "CARD_MAIL_FROM_ACCOUNT": "From your own account: {address} ({account})",
        "CARD_MAIL_TO": "To: {addresses}",
        "CARD_MAIL_CC": "Cc: {addresses}",
        "CARD_MAIL_BCC": "Bcc (hidden from the others, listed here for you): {addresses}",
        "CARD_MAIL_SUBJECT": "Subject: {subject}",
        "CARD_MAIL_SUBJECT_REPLY": "Subject: {subject}",
        "CARD_MAIL_REPLY_TO": "Reply to: {address}, who sent {ref} (in the reading made at {read_at}): {subject}",
        "CARD_MAIL_REPLY_TO_AT": "Reply to: {address}, who sent {ref}, received {received} (in the reading made at {read_at}): {subject}",
        "CARD_MAIL_REPLY_TO_DIFFERS": "The message asks replies to go to {other}: this reply goes to the sender above, not there.",
        "CARD_MAIL_IN_REPLY": "In reply to the message {message_id}",
        "CARD_MAIL_COUNT": "Recipients in all: {count}",
        "CARD_MAIL_MESSAGE": "----- the message, exactly as it will be sent (every line starts with \u2502) -----\n{body}\n----- end of the message -----",
        "CARD_MAIL_ATTACHMENTS": "Attachments ({count}), each a copy of a file of the project, sent only if it is still the same file:",
        "CARD_MAIL_ATTACHMENT": "Attachment: {name}, {bytes}, check code {sha} (from {path})",
        "CARD_MAIL_ATTACH_NOTE": "The file itself is not on this card: read it in the project before you approve.",
        "CARD_MAIL_HASH": "Check code of this request (it covers every recipient above, the text and the attachments): {sha}",
        "CARD_MAIL_APPROVE": "Approve exactly this: {command}",
        "CARD_MAIL_ONCE": "It is sent only once, even if you approve this same card again. You can also answer with what to change, or reject it: nothing is sent until you approve.",
        "ACCT_MAIL_NO_SENDER": "That message has no single sender address, so a reply cannot be addressed to anyone.",
        "ACCT_MAIL_NOT_REPLIABLE": ("I cannot answer that message from here: the last reading does not hold all I need to keep the reply in the same conversation. Refresh that source, then "
                                    "ask again."),
        "ACCT_MAIL_REPLY_MOVED": "{ref} is no longer the message you asked to answer: your e-mails were read again and the numbers changed. I prepared nothing; ask again.",
        "ACCT_MAIL_OTHER_ACCOUNT": "{ref} is a message of another account than {account}: a reply is sent from the account that received the message.",
        "ACCT_MAIL_BCC_GMAIL": "A Bcc is not sent from a Google account in this version: send to To and Cc, or use the project's outbox.",
        "ACCT_MAIL_REPLY_FIELDS": "A reply has no To, Cc, Bcc, subject or attachment of its own: it goes to the sender of the message, with its subject after Re:.",
        "ACCT_MAIL_FRAME": ("One line of the text starts with five dashes (or something that looks like it), like the edge of the card: change that line, so that nobody takes it for the end "
                            "of the message."),
        "ACCT_MAIL_TEXT_HIDDEN": "The text or the subject holds a character that cannot be seen, and the card could not show it to you: remove it.",
        "ACCT_MAIL_REF_MALFORMED": "I did not understand which message {ref} is. Write the source, # and the number, for example \"inbox#3\".",
        "ACCT_MAIL_REF_ZERO": "The numbers start at 1, so {ref} is not a message.",
        "ACCT_MAIL_REF_NOT_READABLE": "You do not have permission to use {ref} here: it is a message of your mailbox. Ask on the platform's page.",
        "ACCT_MAIL_REF_PAST_END": "There is no message {ref}: the last reading has fewer messages.",
        "ACCT_MAIL_REF_NO_SOURCE": "I did not find a mailbox of this project for {ref}.",
        "ACCT_MAIL_REF_NOT_SNAPSHOT": "{ref} is not in a mailbox of this project: only e-mails have these numbers.",
        "ACCT_MAIL_REF_WRONG_KIND": "{ref} is not an e-mail, and only an e-mail can be answered.",
        "ACCT_MAIL_REF_NO_VERSION": "I have not read the source of {ref} yet. Refresh that source, then ask again.",
        "ACCT_MAIL_REF_STALE": "The last reading of {ref} is more than 26 hours old, or I cannot trust its time. Refresh that source, then ask again.",
        "ACCT_MAIL_REF_NO_INDEX": "The last reading of {ref} is from before messages had numbers. Refresh that source, then ask again.",
        "ACCT_MAIL_REF_INTEGRITY": "I cannot trust the last reading of {ref}: its files do not match. Refresh that source, then ask again.",
        # --- the mailbox of the person's own account (package W3, runtime/mailbox_document.py and runtime/ops_mailbox.py) ---
        "TITLE_BOX_ARCHIVE": "Mailbox: archive messages",
        "TITLE_BOX_MOVE": "Mailbox: move messages to a folder",
        "TITLE_BOX_MARK": "Mailbox: mark messages as read or unread",
        "TITLE_BOX_TRASH": "Mailbox: move messages to the trash",
        "TITLE_BOX_DRAFT": "Mailbox: save a draft",
        "CARD_BOX_CODE": "The platform makes this change in your mailbox {address} when you approve. Nothing is sent and nothing is deleted.",
        "CARD_BOX_CODE_DRAFT": "The platform saves this draft in your mailbox {address} when you approve. It is not sent: it waits in your Drafts for you to read and send yourself.",
        "CARD_BOX_ARCHIVE": "Archive: {n} message(s)",
        "CARD_BOX_MOVE": "Move to \"{folder}\": {n} message(s)",
        "CARD_BOX_READ": "Mark as read: {n} message(s)",
        "CARD_BOX_UNREAD": "Mark as unread: {n} message(s)",
        "CARD_BOX_TRASH_GMAIL": "Move to the trash (Gmail empties it after 30 days): {n} message(s)",
        "CARD_BOX_TRASH_OUTLOOK": "Move to Deleted Items (Outlook deletes them from there after 30 days): {n} message(s)",
        "CARD_BOX_ITEM": "{i}. {date} \u00b7 from {sender} \u00b7 {subject}",
        "CARD_BOX_READ_AT": "Read from your mailbox at {read_at}. Nothing is changed unless every message is still as listed.",
        "CARD_BOX_SNAPSHOT": "Chosen from the reading of your mailbox made at {snapshot_at}.",
        "CARD_BOX_DRAFT_TO": "To: {to}",
        "CARD_BOX_DRAFT_CC": "Cc: {cc}",
        "CARD_BOX_DRAFT_BCC": "Bcc: {bcc}",
        "CARD_BOX_DRAFT_SUBJECT": "Subject: {subject}",
        "CARD_BOX_DRAFT_REPLY_TO": "To: {to}",
        "CARD_BOX_DRAFT_REPLY_SUBJECT": "Subject: {subject}",
        "CARD_BOX_DRAFT_REPLY": "Reply to: {address}, the sender of {ref} ({date}, '{subject}')",
        "CARD_BOX_DRAFT_REPLY_DIFFERS": "The message asks replies to go to {other}: this draft goes to the sender above, not there.",
        "CARD_BOX_DRAFT_TEXT": "The draft's text, exactly as it will be saved (every line starts with \u2502):\n{body}",
        "CARD_BOX_DRAFT_END": "----- end of the draft -----",
        "ACCT_MBOX_NO_MESSAGES": "Say at least one message: the source, # and the number, for example \"inbox#3\". Put commas between several.",
        "ACCT_MBOX_TOO_MANY": "One card changes at most {max} messages; {n} were named.",
        "ACCT_MBOX_DUPLICATE": "{ref} is named twice.",
        "ACCT_MBOX_OTHER_ACCOUNT": "{ref} is a message of another account than the {account} account.",
        "ACCT_MBOX_NO_ID": "I cannot change {ref}: the last reading did not keep which message it is. Refresh that source, then ask again.",
        "ACCT_MBOX_REF_MALFORMED": "I did not understand which message {ref} is. Write the source, # and the number, for example \"inbox#3\".",
        "ACCT_MBOX_REF_ZERO": "The numbers start at 1, so {ref} is not a message.",
        "ACCT_MBOX_REF_NOT_READABLE": "You do not have permission to use {ref} here: it is a message of your mailbox. Ask on the platform's page.",
        "ACCT_MBOX_REF_PAST_END": "There is no message {ref}: the last reading of {source} has fewer messages.",
        "ACCT_MBOX_REF_NO_SOURCE": "I did not find the source {source} in this project.",
        "ACCT_MBOX_REF_NOT_SNAPSHOT": "{source} is not a mail source.",
        "ACCT_MBOX_REF_WRONG_KIND": "{ref} is not a message of your mailbox. Write the source, # and the number, for example \"inbox#3\".",
        "ACCT_MBOX_REF_NO_VERSION": "I have not read {source} yet. Refresh {source}, then ask again.",
        "ACCT_MBOX_REF_STALE": "The last reading of {source} is too old. Refresh {source}, then ask again.",
        "ACCT_MBOX_REF_NO_INDEX": "The last reading of {source} is from before messages had numbers. Refresh {source}, then ask again.",
        "ACCT_MBOX_REF_INTEGRITY": "I cannot trust the last reading of {source}: its files were changed outside the platform, or do not match. Refresh {source}, then ask again.",
        "ACCT_MBOX_REF_EVENT": "{ref} names an event, not a message.",
        # --- writes to the person's own accounts (package FND, runtime/account_start.py; the lines of each kind's card are CARD_, added with the kind) ---
        "ACCT_CARD_SENT": "Card #{pending} waits for your approval.",
        "ACCT_NOT_CONFIGURED": "The account {account} is not set up in this project yet, so nothing was done. It is added in the project's settings, with what the platform may change in it.",
        "CARD_ACCOUNT": "Account: {account} ({address})",
        # --- the card of a change to the person's own calendar (package W1, runtime/calendar_document.py) ---
        "TITLE_CAL_CREATE": "Calendar: new event",
        "TITLE_CAL_CHANGE": "Calendar: change an event",
        "TITLE_CAL_CANCEL": "Calendar: remove an event",
        "CARD_CAL_CREATE": "The platform creates this event when you approve, and nothing else.",
        "CARD_CAL_CHANGE": "The platform changes this event when you approve, only if it is still as read at {read_at}.",
        "CARD_CAL_CANCEL": ("The platform removes this event when you approve. Google is expected to move it to the calendar's trash, where you can restore it for 30 days (Google Calendar, "
                            "Trash); this has not been verified yet."),
        "CARD_CAL_CANCEL_OUTLOOK": "The platform removes this event when you approve. Outlook may not keep a copy of a removed event; once approved, it may not be possible to recover it.",
        "CARD_CAL_EVENT": "The event's code in the calendar: {event_id}",
        "CARD_CAL_NOW_WHEN": "The event now is at: {when}",
        "CARD_CAL_NOW_TITLE": "The event now: {title}",
        "ACCT_REF_MALFORMED": ("I did not understand which item you mean. Write the source, # and the number, for example \"inbox#3\", or \"created:\" and the card's number for an event you "
                               "created here."),
        "ACCT_REF_ZERO": "The numbers start at 1.",
        "ACCT_REF_NOT_READABLE": "You do not have permission to use {source} here: it holds your e-mail or calendar. Ask on the platform's page.",
        "ACCT_REF_PAST_END": "{source} has fewer items than that in the last reading.",
        "ACCT_REF_NO_SOURCE": "I did not find the source {source} in this project.",
        "ACCT_REF_NOT_SNAPSHOT": "{source} is not a mailbox or a calendar: only those have numbered items.",
        "ACCT_REF_WRONG_KIND": "{source} is not a calendar, so it has no events.",
        "ACCT_REF_NO_VERSION": "I have not read {source} yet. Refresh {source}, then ask again.",
        "ACCT_REF_STALE": "The last reading of {source} is more than 26 hours old, or I cannot trust its time. Refresh {source}, then ask again.",
        "ACCT_REF_NO_INDEX": "The last reading of {source} is from before items had numbers. Refresh {source}, then ask again.",
        "ACCT_REF_INTEGRITY": "I cannot trust the last reading of {source}: it does not match its record or its calendar. Refresh {source}, then ask again.",
        "ACCT_REF_CREATED_UNKNOWN": "That card did not create an event, or its result is not recorded.",
        "ACCT_REF_NOT_AN_EVENT": "That reference does not name an event of your Google or Microsoft account.",
        "CARD_CAL_SNAPSHOT": "Chosen as {reference}, in the reading made at {read_at}.",
        "CARD_CAL_DROP_TITLE": "Removing, title: {title}",
        "CARD_CAL_DROP_WHERE": "Removing, where: {location}",
        "CARD_CAL_DROP_NOTES": "Removing, notes: {notes}",
        "CARD_HIDDEN_NOTE": "Some of the current text of the event or the message is not shown here: the platform's page shows all of it.",
        "CARD_HIDDEN_NOTE_FILE": "Some of the file's name is not shown here: the platform's page shows all of it.",
        "CARD_HIDDEN_NOTE_MAIL": "Some of the addresses, subjects and text of the e-mail are not shown here: the platform's page shows all of it.",
        "CARD_HIDDEN_NOTE_WHOLE": "The card of this change is not shown here: the platform's page shows it.",
        "CARD_CAL_CALENDAR": "Calendar: {calendar}",
        "CARD_CAL_TITLE": "Title: {title}",
        "CARD_CAL_WHEN": "When: {when}",
        "CARD_CAL_WHERE": "Where: {location}",
        "CARD_CAL_REMIND": "Calendar reminder: {minutes} min before",
        "CARD_CAL_NOTES": "Notes: {notes}",
        "CARD_CAL_NOBODY": "No one is invited: no e-mail is sent.",
        "CARD_CAL_BASE": "Made from the version of the event with the mark {etag_short}.",
        "CARD_CAL_BEFORE_TITLE": "Before: Title: {title}",
        "CARD_CAL_BEFORE_WHEN": "Before: When: {when}",
        "CARD_CAL_BEFORE_WHERE": "Before: Where: {location}",
        "CARD_CAL_BEFORE_REMIND": "Before: Calendar reminder (min before): {minutes}",
        "CARD_CAL_BEFORE_NOTES": "Before: Notes: {notes}",
        "CARD_CAL_AFTER_TITLE": "After: Title: {title}",
        "CARD_CAL_AFTER_WHEN": "After: When: {when}",
        "CARD_CAL_AFTER_WHERE": "After: Where: {location}",
        "CARD_CAL_AFTER_REMIND": "After: Calendar reminder (min before): {minutes}",
        "CARD_CAL_AFTER_NOTES": "After: Notes: {notes}",
        "CARD_CAL_KEPT_TITLE": "Unchanged: Title: {title}",
        "CARD_CAL_KEPT_WHEN": "Unchanged: When: {when}",
        "CARD_CAL_KEPT_WHERE": "Unchanged: Where: {location}",
        "CARD_CAL_KEPT_REMIND": "Unchanged: Calendar reminder (min before): {minutes}",
        "CARD_CAL_KEPT_NOTES": "Unchanged: Notes: {notes}",
        # --- files: create, replace, save (package W4a, runtime/files_document.py) ---
        "TITLE_FILE_CREATE": "Files: new file",
        "TITLE_FILE_REPLACE": "Files: new revision",
        "TITLE_FILE_SAVE": "Files: save the file you sent",
        "CARD_FILE_CODE_NEW": "The platform creates this file when you approve, and nothing else.",
        "CARD_FILE_CODE_REPLACE": "The platform writes a new version of this file when you approve, only if it is still the file as read at {read_at}.",
        "CARD_FILE_CODE_SAVE": "The platform saves the file you sent when you approve, and nothing else.",
        "CARD_FILE_NAME": "File: {name} ({service})",
        "CARD_FILE_NOW": "File as it is now: {name} ({service})",
        "CARD_FILE_SENT": "File sent: {name} ({service})",
        "CARD_FILE_FOLDER": "Folder: {folder}",
        "CARD_FILE_SOURCE": "Source: @{source}",
        "CARD_FILE_NEW": "A new file: nothing that exists is replaced.",
        "CARD_FILE_GDOC": "It is made as a Google Doc from this text.",
        "CARD_FILE_BASE": "Replaces version {revision} (changed {modified}).",
        "CARD_FILE_KEPT_DRIVE": "Drive keeps the replaced revision for ever (a file keeps at most 200 revisions for ever); if it cannot, nothing is written.",
        "CARD_FILE_KEPT_DOC": "A Google Doc keeps its own revision history, which Google may thin out over time: the replaced version is not kept for ever.",
        "CARD_FILE_KEPT_ONEDRIVE": "OneDrive keeps earlier versions by its own retention settings, not for ever.",
        "CARD_FILE_OWNED": "The file belongs to this account: {address}.",
        "ACCT_FILE_NOT_OWNED": "The file named on the request is not owned by your {service} account (it is shared with you, or it belongs to another drive): only a file the account owns is replaced.",
        "ACCT_FILE_RETARGET": "The place this file goes to changed after I asked you: the source or the folder is now another one. Say again where it goes and start over.",
        "ACCT_FILE_TAKEN_ANSWER": "Nothing was written: a file with that name is in the folder now. The task starts over from the step that reads; start it again.",
        "CARD_FILE_SAVE": "Saves the file you sent: {name}, {size}, check code {sha_short}.",
        "CARD_FILE_PROJECT": "A file of the project: {path}, {size}, check code {sha_short}. Its content is not on this card.",
        "CARD_FILE_TEXT": "----- the new text; the mark │ at the start of each line is not part of it -----\n{content}\n----- end of the new text -----",
        "CARD_FILE_HASH": "Check code of this request (it covers the account, the target, the name and the whole content): {sha}",
        "CARD_FILE_APPROVE": "Approve exactly this: {command}",
        "ACCT_FILE_NAME_BAD": "A file name is 1 to 120 characters: letters, digits, spaces and . _ - ( ), not starting with a hyphen or ending in a dot.",
        "ACCT_FILE_NAME_EXT": "The file name must end in one of: {extensions}.",
        "ACCT_FILE_TEXT_EMPTY": "The text is empty.",
        "ACCT_FILE_TEXT_BIG": "The text is too long for here (over {max}): put it in a file of the project and say which file.",
        "ACCT_FILE_TEXT_HIDDEN": "The text holds a character that cannot be seen (one that hides or turns letters around, for example): remove it.",
        "ACCT_FILE_ONE_CONTENT": "Give the new text or a file of the project, one of the two.",
        "ACCT_FILE_TEXT_FRAME": "One line of the text starts with five dashes, like the edge of the card: change that line.",
        "ACCT_FILE_NAME_TAKEN": "A file with the name on the request is already in that folder: a new file never replaces one. Choose another name, or replace the file from its source.",
        "ACCT_FILE_BEHIND": "The file of @{source} changed after I read it (I read {read}; it is now {now}). Refresh the source, then ask again.",
        "ACCT_FILE_KIND": "A file of type {kind} cannot be written yet: .md, .txt, .csv, .docx, .pdf, .xlsx, .pptx and Google Docs can.",
        "ACCT_FILE_TYPE": "A {given} cannot replace a {wanted}: give a file of the project of the same type.",
        "ACCT_FILE_SOURCE": "The source @{source} is not a file of your {service} account: only a source added from that account is replaced.",
        "ACCT_FILE_NOT_FILE": "The item is not a file that can be written ({reason}).",
        # --- a mail write asked in words (package NR-5b, runtime/ops_natural_mail.py): the questions of a line left open and the refusals of one that can never be answered as asked ---
        "NW_MAIL_NO_SOURCE": "Your mailbox is not in this project yet, so I cannot find the message. It is added in the project's settings; then ask again.",
        "NW_MAIL_NONE": "No message in the last reading of {source} has all of these words: {words}.",
        "NW_MAIL_LIST_CHANGED": "Your mailbox changed since I listed those messages, so I did nothing. Ask again and I will list them again.",
        "NW_MAIL_REFRESH_FAILED": "I couldn't refresh {source} just now, so I did nothing. Try again in a little while; if it keeps failing, look on the platform's page.",
        "NW_MAIL_TOO_MANY": "One card takes at most {max} messages: name fewer.",
        "NW_MAIL_BY_DATE": "I cannot pick e-mails by date yet: say their numbers (ask for your e-mails to see the list).",
        "NW_MAIL_NO_FORWARD": "I cannot forward an e-mail yet, and '{name}' is not one of your mail folders ({names}). A move goes to one of them.",
        "NW_MAIL_NO_FOLDERS": "I cannot move e-mails of the {account} account yet: no folder is set up for that. The folders are listed in the project's settings.",
        "NW_MAIL_ASK_SOURCE": "From which mailbox?",
        "NW_MAIL_ASK_MESSAGE": "I found {count} e-mails. Which one? Answer with its number.",
        "NW_MAIL_ASK_MESSAGES_OVER": "I found {count} e-mails, and one card takes at most {max}. Which ones? Answer with their numbers (the newest {shown} are listed).",
        "NW_MAIL_ASK_TO": "What is the e-mail address of {name}?",
        "NW_MAIL_ASK_SUBJECT": "What is the subject of the e-mail to {to}?",
        "NW_MAIL_ASK_BODY": "What should the e-mail to {to} say?",
        "NW_MAIL_ASK_BODY_REPLY": "What should the reply say?",
        "MC_REPLY_NOT_WORDED": "I could not word this reply, so the card shows your own words as you wrote them. Check the text before you approve.",
        "MC_ASK_BODY": "What should the e-mail to {to} say? I will word the text, and you will see it on the card. To send your words exactly as you write them, start with \"exact text:\".",
        "RV_FAILED": "I could not make that change. Say it another way, or reject the card.",
        "RV_RECIPIENTS": "I can change who receives this e-mail only when this card has one recipient and the line holds just the request and the whole new address, with no name, copy or other change. The card stays as it was.",
        "RV_NOT_REVISABLE": "To change this card, reject it and ask again.",
        "RV_DONE_MAIL": "Done: here is the e-mail with your change. The previous card no longer works; approve or reject this one.",
        "RV_DONE_EVENT": "Done: here is the event with your change. The previous card no longer works; approve or reject this one.",
        "RV_ALREADY": "The e-mail already says that.",
        "RV_DECIDED": "That card was already decided before I could change it, so nothing was changed.",
        "RV_LOST": "I could not prepare the changed card, and the previous one is closed. Ask again.",
        "RV_REPLACED": "That card was replaced by a newer one. Change the newer card, or ask again.",
        "NW_MAIL_ASK_STATE": "Mark as read or as unread?",
        "NW_MAIL_STATE_READ": "read",
        "NW_MAIL_STATE_UNREAD": "unread",
        # --- a decision card decided by a word (package S2, runtime/card_words.py, limit L64), and a typed table command said as a sentence ---
        "REPLY_WORDS_LINE": "Reply \"yes\" to approve or \"no\" to decline.",
        "WORD_LIST_HEAD": "More than one decision waits. Say which one by its number, for example \"approve 2\":",
        "WORD_ONE_AT_A_TIME": "I approve one decision at a time. Say which one, for example \"approve 2\".",
        "CMD_CANCELLED": "Request {n} cancelled.",
        "CMD_CANCEL_ALREADY": "Request {n} was already cancelled.",
        "CMD_TASK_STOPPED": "Task {n} stopped.",
        "CMD_TASK_NOT_RUNNING": "Task {n} was not running.",
        "CMD_TASK_RETRY": "Task {n} is ready to run again.",
        "CMD_STATUS": "Open requests: {open}. Waiting for you: {waiting}.",
        "CMD_STATUS_HELD": "Task {n} is held: {reason}.",
        "CMD_ATTACHMENTS": "Files waiting for your answer: {n}.",
        "CMD_DONE": "Done.",
        "CMD_ROUTINE_PAUSED": "Routine {n} paused.",
        "PHONE_ROUTINE_CANCEL": "To stop a routine for now, say \"pause routine\" and its number. A routine is cancelled for good {where}",
        # --- a plain line the interpreter reads (package S1: runtime/ops_interpret.py): fixed sentences, no word of the model is ever shown ---
        "IX_PRIVATE_LINE": "(a message)",
        "IX_NONE": "I did not see a request in that message.",
        # --- the answer to a greeting (package S5: runtime/greeting.py, ops_say._greeting_reply): plain lines, one for each family of capabilities the sender's policy permits ---
        "GREET_HEAD": "Hello! Here is what I can do for you now:",
        "GREET_MAIL": "- read and summarise your e-mails",
        "GREET_REMIND": "- set reminders",
        "GREET_CALENDAR": "- create, change or cancel events on your calendar, after you approve",
        "GREET_SEND": "- draft and send e-mails, each one only after you approve it",
        "GREET_ORGANIZE": "- tidy your mailbox (drafts, archive, move, mark, trash), after you approve",
        "GREET_FILES": "- save files to your Drive or OneDrive, after you approve",
        "GREET_APPROVE": "- approve a card by replying \"approve\" or \"yes\", or refuse it by replying \"no\"",
        "GREET_OWN_WORDS": "- you can ask in your own words, in any of six languages",
        "GREET_ASK_WORK": "- send me a request in a sentence and I will pass it to the planning agent",
        "IX_ASK_TIME": "I am not sure of the day and the time. Say them again, with the day and the hour.",
        "IX_ASK_PAST": "That time has already passed. Say a time that is still ahead.",
        "IX_ASK_FAR": "That is more than a year away. Say a nearer day.",
        "IX_LONG_LINE": "That message is too long for me to read here. Send it in shorter parts.",
        "IX_ASK_AGAIN": "I was not sure what you meant, so I did nothing. Can you say it another way?",
        "IX_ANSWER_ON_QUESTION": "A question is answered by replying to it: write your answer.",
        "IX_WRITE_LANGUAGE": "For now, ask for that in Portuguese or in English.",
        "IX_OUTAGE": "I could not understand that right now. Try again in a few minutes.",
        "IX_CANNOT_EVENT_CREATE": "I understood that you want to create an event, but I could not prepare it. Tell me the title, the day and the time.",
        "IX_CANNOT_WRITE": "I understood that you want to change something in your accounts, but I could not prepare it, so I did nothing. Tell me what it is, which item and when.",
        "EV_NONE": "I did not find that event in your calendar in the next {days} days.",
        "EV_NONE_DAY": "I did not find that event in your calendar on that day.",
        "EV_ASK_DAY": "I could not read the day you mean. Say the event's name and the day, for example: \"tomorrow\" or \"22/10\".",
        "EV_ASK_WHICH_DAY": "You wrote two days for this event: {a} and {b}. Say the event and the day again.",
        "EV_MORE": "...and {k} more. Say the day to narrow it down.",
        "EV_MANY_CANCEL": "More than one event fits. Which one do you want to cancel?",
        "EV_MANY_CANCEL_HOW": "Say, for example: \"cancel event {n}\".",
        "EV_MANY_CHANGE": "More than one event fits. Which one do you want to change?",
        "EV_MANY_CHANGE_HOW": "Say its number and the new time, for example: \"move event {n} to Friday at 3 pm\".",
        "EV_CHANGE_WHAT": "I found the event, but not what to change. Tell me the new day and time, or the new name.",
        "EV_LIST_AGAIN": "That list is out of date, or the number is not clear any more. Tell me the event by its name and day.",
        "EV_LIST_WHAT": "What do you want to do with event {n}? Say, for example: \"cancel event {n}\", or \"move event {n} to Friday at 3 pm\".",
        "EV_ACCOUNT_NONE": "No {service} calendar is set up here, so I did nothing. Name another account, or leave the account out.",
        "NW_ITEMS_OLD": "(list from {time})",
        "NW_ITEMS_ADD_MAIL": "Your mailbox is not in this project yet, so there is nothing to show. It is added only once, in the project's settings.",
        "NW_ITEMS_ADD_MAIL_ACCOUNT": "Your {service} mailbox is not in this project yet, so there is nothing to show. It is added only once, in the project's settings.",
        "NW_ITEMS_ADD_CAL": "Your calendar is not in this project yet, so there is nothing to show. It is added only once, in the project's settings.",
        "NW_ITEMS_ADD_CAL_ACCOUNT": "Your {service} calendar is not in this project yet, so there is nothing to show. It is added only once, in the project's settings.",
        "NW_ITEMS_CMD_MAIL": "Your mailbox is not in this project yet. It is added only once. Use this, then ask again:\n{commands}",
        "NW_ITEMS_CMD_MAIL_ACCOUNT": "Your {service} mailbox is not in this project yet. It is added only once. Use this, then ask again:\n{commands}",
        "NW_ITEMS_CMD_CAL": "Your calendar is not in this project yet. It is added only once. Use this, then ask again:\n{commands}",
        "NW_ITEMS_CMD_CAL_ACCOUNT": "Your {service} calendar is not in this project yet. It is added only once. Use this, then ask again:\n{commands}",
        "NW_ITEMS_NAME_CAL": "{service} calendar",
        "NW_ITEMS_HEAD_PHONE": "{name} (read {when}):",
        "NW_ITEMS_WHEN_TODAY": "at {time}",
        "NW_ITEMS_WHEN_DAY": "on {day} at {time}",
        "NW_ITEMS_ALLDAY": "all day",
        "NW_ITEMS_ALLDAY_UNTIL": "all day until {date}",
        "NW_ITEMS_ORG": "organized by {who}",
        "NW_ITEMS_R_ACCEPTED": "you accepted",
        "NW_ITEMS_R_DECLINED": "you declined",
        "NW_ITEMS_R_TENTATIVE": "you said maybe",
        "NW_ITEMS_R_NOANSWER": "no answer from you yet",
        "NW_ITEMS_T_CANCELLED": "cancelled",
        "NW_ITEMS_T_TENTATIVE": "tentative",
        "NW_ITEMS_T_ONLINE": "online meeting",
        "NW_ITEMS_T_RECURRING": "recurring",
        "EV_NONE_NO_SOURCE": "I did not find that event. No calendar of yours is added to this project yet, so I can only find events that I created here. Add your calendar to find the others.",
        "EV_ALLDAY_CLOCK": "That event lasts all day, so I did not change it: a clock time has no length to go with it. Tell me the start and the end, for example: \"from 10 am to 11 am\".",
        "EV_FOUND": "I found: {title}, {when}. Is this the one?",
        "EV_NAME_NONE": "I did not find an event with a similar name in the next {days} days. Ask for your calendar to see the events.",
        "EV_NAME_NONE_DAY": "I did not find an event with a similar name on that day. Ask for your calendar to see the events.",
        "EV_CHECK_FAILED": "I could not check your calendar just now, so I did nothing. Try again in a moment.",
        "NW_ITEMS_HEAD_CHECKED": "{name} (checked {when}):",
        "NW_ITEMS_TODAY": "today",
        "NW_ITEMS_YESTERDAY": "yesterday",
        "NW_ITEMS_PREVIEW": "Start of the text: {text}",
        "NW_ITEMS_UNREAD_MARK": "\u2022",
        "NW_ITEMS_STATE_CHECKED": "checked {when}",
        "NW_ITEMS_STATE_READ": "read {when}",
        "NW_ITEMS_NAMEIN_MAIL": "{service} inbox",
        "NW_ITEMS_NAMEIN_CAL": "{service} calendar",
        "NW_ITEMS_EMPTY_MAIL": "No e-mail in the {name} in the last {days} days ({state}).",
        "NW_ITEMS_EMPTY_MAIL_ONE": "No e-mail in the {name} in the last day ({state}).",
        "NW_ITEMS_EMPTY_CAL": "No event in the {name} between {first} and {last} ({state}).",
        "NW_ITEMS_RANGE_HEAD": "Calendar {label}:",
        "NW_ITEMS_RL_TODAY": "for today, {day}",
        "NW_ITEMS_RL_TOMORROW": "for tomorrow, {day}",
        "NW_ITEMS_RL_DAY": "for {day}",
        "NW_ITEMS_RL_WEEK": "for the week, {first} to {last}",
        "NW_ITEMS_EW_TODAY": "today",
        "NW_ITEMS_EW_TOMORROW": "tomorrow",
        "NW_ITEMS_EW_DAY": "on {day}",
        "NW_ITEMS_EW_RANGE": "between {first} and {last}",
        "NW_ITEMS_EMPTY_CAL_AT": "No event in the {name} {when} ({state}).",
        # --- BL5D: the plain name a phone shows for a mail or calendar source (runtime/source_names.py): twins by a detail, a message by its number and its source ---
        "SRC_TWIN": "{name} ({detail})",
        "SRC_BOX_INBOX": "inbox",
        "SRC_BOX_IMPORTANT": "important",
        "SRC_BOX_STARRED": "starred",
        "SRC_BOX_UNREAD": "unread",
        "SRC_CAL_MAIN": "main",
        "SRC_ITEM": "{name}, message {n}",
        "SRC_ITEM_CARD": "{n} in {name}",
        "NW_ITEMS_REFUSED_PHONE": "I could not read {name} just now.",
        "PHONE_NOT_UNDERSTOOD": "I did not understand the request and started nothing. Can you say it another way?",
        # --- one short acknowledgement when a reply takes time (slice S19: runtime/messaging_ack.py, runtime/line_stage.py): chosen by code from the stage the job had reached ---
        "ACK_GENERIC": "One moment, I am looking into it...",
        "ACK_THINK": "Let me see...",
        "ACK_MAIL": "Let me check your e-mails...",
        "ACK_CALENDAR": "Let me check your calendar...",
        "ACK_FILE": "Looking for the file...",
        "ACK_COMPOSE": "Writing the e-mail...",
        "ACK_CARD": "Preparing the card...",
        "ACK_RESEARCH": "Searching... Send \"Stop\" to cancel.",
        "ACK_PLAN": "I will work on that...",
        "FR_GOOGLE": "Google Drive",
        "FR_MICROSOFT": "OneDrive",
        "FR_HEAD": "{name} ({account}, folder {folder}):",
        "FR_MORE": "The text continues: {remaining} more characters are not shown.",
        "FR_SEVERAL": "I found {count} files with that name. Which one? Say its full name with the ending, and Google Drive or OneDrive.",
        "FR_ITEM": "{n}. {name} - folder {folder}, {account}",
        "FR_FOLDER": "{folder} ({account})",
        "FR_NONE": "I did not find a file with that name. I looked only in the folders set up for your accounts: {folders}.",
        "FR_PARTIAL": "I could not look through every file of those folders (some hold more files than I can list, or did not answer), so the file may be there.",
        "FR_NO_FOLDERS": "No folder of your Google Drive or OneDrive is set up in this project, so I cannot look for files.",
        "FR_UNAVAILABLE": "I could not look in your folders right now. Try again in a few minutes.",
        "FR_UNREADABLE": "I found {name} ({account}), but I cannot read this kind of file here.",
        "FR_WITHHELD": "I found {name} ({account}), but I did not show it: its text holds something that looks like a password or a key.",
        "FR_TOO_BIG": "I found {name} ({account}), but it is too large for me to read here.",
        "FR_EMPTY": "I found {name} ({account}), but there is no text in it to show.",
        "CONFIG_PENDING": "The project's settings changed, so I stopped. Whoever looks after the platform must accept the change before I go on.",
        "FR_SEVERAL_PICK": "I found {count} files that fit. Which one? Say its number, for example \"the 2\".",
        "FR_NONE_SUB": "I did not find a file with that name. I looked only in the folders set up for your accounts, and the folders inside them: {folders}.",
        "FR_NO_SUCH_FOLDER": "I did not find that folder inside the folders set up for your accounts, and I do not look outside them: {folders}.",
        "FR_CUT": "I stopped looking before the end (the folders are deeper or larger than I search in one go), so the file may be further in.",
        "FR_INCOMPLETE": "I did not look through everything (the folders are deeper or larger than I search in one go, or one did not answer), so another file may fit as well.",
        "FR_SEVERAL_NAME": "I found {count} files that fit. Which one? Write its full name, or say the folder or the account it is in.",
        "FR_FOLDER_MISSING": "I did not find the folder \"{folder}\"; I looked in all your folders.",
        "FR_DRIVE_ROOT": "My Drive",
        "FS_SENT": "Here is {name} ({account}, folder {folder}).",
        "FS_WITHHELD": "I found {name} ({account}), but I will not send it here: the file seems to hold a password or a key.",
        "FS_TOO_BIG": "I found {name} ({account}), but it is too big to send here.",
        "FS_KIND": "I found {name} ({account}), but I cannot send this kind of file here.",
        "FS_NOT_SENT": "The file did not arrive. Try again in a few minutes.",
        "FS_RIGHT_CHANGED": "I did not send the file: what you may receive here changed after you asked.",
        "FS_FILE": "Here is the file {name} ({account}, folder {folder}).",
        "FS_FILE_ACCOUNT": "Here is the file {name} ({account}).",
        "FR_HEAD_ACCOUNT": "{name} ({account}):",
        "FR_ITEM_ACCOUNT": "{n}. {name} - {account}",
        "TITLE_FILE_TRASH": "Files: move a file to the trash",
        "CARD_FILE_CODE_TRASH": "The platform moves this file to the trash when you approve, only if it is still the file as read at {read_at}, and nothing else.",
        "CARD_FILE_FOUND": "Found: {name} in {folder}. Is this the one?",
        "CARD_FILE_TRASH_SIZE": "Size: {size}",
        "CARD_FILE_TRASH_MODIFIED": "Last changed: {modified}",
        "CARD_FILE_TRASH_DRIVE": "Goes to the Google Drive trash (recoverable for about 30 days)",
        "CARD_FILE_TRASH_ONEDRIVE": "Goes to the OneDrive trash (recoverable while it is in the trash)",
        "ACCT_TRASH_NOT_GRANTED": "The file is not inside a folder this project lists for your account, so it is not moved to the trash.",
        "ACCT_TRASH_UNPROVEN": "I could not look through the folders to the end, so I cannot show that the file is inside a folder this project lists, and it is not moved to the trash.",
        "ACCT_TRASH_NOT_OWNED": "The file is not owned by your {service} account (it is shared with you, or it belongs to another drive): only a file the account owns is moved to the trash.",
        "ACCT_TRASH_NOT_FILE": "The item cannot be moved to the trash as a file ({reason}).",
        "FT_SEVERAL_PICK": "I found {count} files that fit. Which one goes to the trash? Say its number, for example \"the 2\".",
        "QUESTION_DISMISSED": "Question #{id} dismissed.",
        "PEND_QUESTION": "#{id} question from the assistant: {text}",
        "PEND_NOT_UNDERSTOOD": "#{id} request not understood",
        "PEND_DISMISS_TYPED": "To dismiss one, send \"/reject\" and its number.",
        "PEND_DISMISS_REPLY": "To dismiss one, reply to its message with \"/reject\" and its number.",
        "NO_SUCH_DECISION": "I did not find decision {number}.",
        "NOT_ANSWERABLE": "Pending decision {number} is a {kind}: it is approved or rejected, not answered.",
        "NOT_RELEASABLE": "Pending decision {number} is a {kind}: it is answered, not released.",
        "NOT_REJECTABLE": "Pending decision {number} is a {kind}: reject takes a plan, an acceptance, an effect or a question.",
        "QUESTION_HAS_COMPANY": "Question {number} was not dismissed: its request still has other decisions open.",
        "PHONE_USE_CARD": "Use the card's button, or send only the command and the card's number, for example: /approve 12",
        "PHONE_FAILED": "I could not finish that. Try again; if it keeps failing, see what happened {where}",
        "PHONE_ROUTER_FAILED": "I could not look at your request right now. Try again in a few minutes.",
        "PHONE_NOT_PLANNED": "Not planned {n}: {item}.",
        "NOT_OPEN_DONE": "Decision #{number} is not open any more. Result: {status}.",
        "PHONE_NO_FILE_DELETE": "I cannot delete files from a message yet. You can delete it in Google Drive or OneDrive.",
        "PEND_CARD_TITLE": "Question from the assistant",
        "PEND_NOT_UNDERSTOOD_TITLE": "Request not understood",
        # --- a question of general information answered by a web search (slice R2-F1: runtime/ops_research.py, runtime/research_reply.py) ---
        "RS_SOURCES": "Sources:",
        "RS_NO_LINKS": "I could not attach the sources.",
        "RS_UNPROVEN": "Take care: this search has not passed its tests on this model yet, so check the sources before relying on it.",
        "RS_ESTIMATE": "estimate",
        "RS_OPINION": "opinion",
        "RS_LOW": "not very sure",
        "RS_NO_WEB": "I cannot search the web right now.",
        "RS_NOTHING": "I searched but did not find a reliable answer to that.",
        "RS_ASK_AGAIN": "I could not tell what to look up. Can you write the question with more detail (a place, a date, a name)?",
        "RS_TIMEOUT": "The search took too long and was stopped.",
        "RS_CAP": "The search reached its cost limit and stopped. Try again with a smaller question, or raise the limit in the project's settings.",
        "RS_FAILED": "I could not do the search right now. Try again in a few minutes.",
        "RS_LIMIT": "I already did {count} searches today, which is the limit for a day.",
        "RS_LIMIT_ONE": "I already did 1 search today, which is the limit for a day.",
        "RS_BUSY": "I am already searching another question; try again in a moment.",
        "RS_STORED": "(answered by a web search)",
        "RS_NOT_BUILT": "I cannot search the internet yet: that part of the platform is not ready.",
        # --- D5: the "Shall I go ahead?" of a plan code stated (package BL2a: runtime/plan_confirm.py); the research the person stopped ---
        "PLAN_HEAD": "I understood: {what}.",
        "PLAN_ASK": "Shall I go ahead?",
        "PLAN_STORED": "(a plan was shown and waits for an OK)",
        "PLAN_DROPPED": "All right, I did nothing.",
        "PLAN_GONE": "That question is already closed. If you still need it, ask again.",
        "PLAN_NOT_LAST": "To confirm, reply \"yes\" to the question that ends in \"Shall I go ahead?\", or ask again.",
        "PLAN_TWO_OPEN": "Two questions wait for your answer: a card and \"Shall I go ahead?\". Reply to the message you mean.",
        "PLAN_REPLY_HOW_EMAIL": "Reply \"yes\" to this message to confirm.",
        "PLAN_BTN_NO": "No",
        "UNDERSTOOD_STATUS": "show where the work stands",
        "UNDERSTOOD_PROGRESS": "show what happened lately",
        "UNDERSTOOD_SINCE": " (since “{since}”)",
        "UNDERSTOOD_PENDING": "list what waits for you",
        "UNDERSTOOD_PENDING_ONE": "show decision #{id}",
        "UNDERSTOOD_TASK": "show task #{id}",
        "UNDERSTOOD_AGENTS": "show the agents and their use today",
        "UNDERSTOOD_SKILLS": "list what the platform can do and what has passed its tests",
        "UNDERSTOOD_COSTS": "show the costs of the runs",
        "UNDERSTOOD_ARTIFACTS": "list the project's files",
        "UNDERSTOOD_ARTIFACT": "show the file “{path}”",
        "UNDERSTOOD_INSTRUCTIONS": "show your standing instructions",
        "UNDERSTOOD_ROUTINES": "list the routines",
        "UNDERSTOOD_ROUTINE_ONE": "show routine #{id}",
        "UNDERSTOOD_SOURCES": "list the project's sources",
        "UNDERSTOOD_ATTACHMENTS": "list the files people sent",
        "UNDERSTOOD_REMINDERS": "list your reminders",
        "UNDERSTOOD_FLOWS": "list the flows",
        "UNDERSTOOD_FLOW_CHECK": "check the flow “{flow}”",
        "UNDERSTOOD_CONNECTIONS": "show the connections",
        "UNDERSTOOD_ITEMS": "list your e-mails and events",
        "UNDERSTOOD_ITEMS_MAIL": "list your e-mails",
        "UNDERSTOOD_ITEMS_CALENDAR": "show the events of your calendar",
        "UNDERSTOOD_ON_DAY": " for {day}",
        "UNDERSTOOD_FILE_READ": "show the file “{file}” from your Drive or OneDrive",
        "UNDERSTOOD_RESEARCH": "search the internet for “{question}” (a model does it, and it costs up to US$ {cap})",
        "UNDERSTOOD_ASK": "answer your question from the project's sources (a model reads them)",
        "UNDERSTOOD_CANCEL": "cancel request #{id}",
        "UNDERSTOOD_STOP_TASK": "stop task #{id}",
        "UNDERSTOOD_RETRY": "make task #{id} ready again",
        "UNDERSTOOD_ROUTINE_PAUSE": "pause routine #{id}",
        "UNDERSTOOD_ATTACHMENT_ADD": "add file #{id} to the project's sources",
        "UNDERSTOOD_ATTACHMENT_DISCARD": "delete file #{id} that was sent",
        "UNDERSTOOD_REJECT": "reject decision #{id}",
        "UNDERSTOOD_RELEASE": "release delivery #{id}",
        "RS_CANCELLED": "I stopped the search, as you asked. Nothing was answered.",
    }
)

# The keys a package adds live in its own pair of part files in runtime/phrases_parts/ (SPEC-HOTSPOTS), so that two packages that add keys at the same time
# edit different files: `<id>.en.json` is {"package": "<id>", "table": {KEY: sentence}} and `<id>.pt-BR.json` is {"package": "<id>", "table": {KEY: frase},
# "same_as_english": [KEY, ...]}, the keys whose Portuguese is the English sentence on purpose. They are data, read with `json.load` and never imported. A key
# is in one place only: the core (this file and phrases_pt_br.py) or one part; `load_parts` refuses a key twice, so a part can never override another silently.
PARTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "phrases_parts")
_PART_FILE = re.compile(r"^(?P<id>[a-z0-9]+(?:-[a-z0-9]+)*)\.(?P<tag>en|pt-BR)\.json$")


def _read_part(path: str, name: str, tag: str) -> dict:
    with open(path, encoding="utf-8") as handle:
        try:
            data = json.load(handle)
        except ValueError as error:
            raise ValueError(f"{name}: not valid JSON ({error})") from None
    allowed = {"package", "table"} | ({"same_as_english"} if tag == "pt-BR" else set())
    if not isinstance(data, dict) or not {"package", "table"} <= set(data) or set(data) - allowed:
        raise ValueError(f"{name}: the keys must be {sorted(allowed)}")
    stem = name[: -len("." + tag + ".json")]
    if data["package"] != stem:
        raise ValueError(f"{name}: package {data['package']!r} is not the file's stem {stem!r}")
    table = data["table"]
    if not isinstance(table, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in table.items()):
        raise ValueError(f"{name}: table must map a key to a sentence")
    same = data.get("same_as_english", [])
    if not isinstance(same, list) or not all(isinstance(k, str) and k in table for k in same) or len(set(same)) != len(same):
        raise ValueError(f"{name}: same_as_english must list keys of this file's table, once each")
    return {"table": table, "same": same}


def load_parts(folder: str, core=None) -> tuple:
    """The keys the part files of `folder` add: `(en, pt, same)`, two dicts and a list of keys. `core` is the set of keys of the core table (default: the core's).

    Raises ValueError, naming the files, for a key that is in the core or in two parts, a pair whose two files have different keys, a file without its pair, a
    `package` that is not the file's stem, and a file of a shape that is not the one above. A folder that does not exist holds no part."""
    core = set(_CORE_EN) | set(phrases_pt_br.TABLE) if core is None else set(core)
    found = {}
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if name.endswith(".json"):
            match = _PART_FILE.match(name)
            if not match:
                raise ValueError(f"{name}: a part file is named <id>.en.json or <id>.pt-BR.json")
            found.setdefault(match.group("id"), {})[match.group("tag")] = name
    en, pt, same, owner = {}, {}, [], {}
    for package in sorted(found):
        pair = found[package]
        for tag in ("en", "pt-BR"):
            if tag not in pair:
                other = next(iter(pair.values()))
                raise ValueError(f"{other}: no pair, {package}.{tag}.json is missing")
        read = {tag: _read_part(os.path.join(folder, pair[tag]), pair[tag], tag) for tag in pair}
        if set(read["en"]["table"]) != set(read["pt-BR"]["table"]):
            raise ValueError(f"{pair['en']} and {pair['pt-BR']}: the two files have different keys: {sorted(set(read['en']['table']) ^ set(read['pt-BR']['table']))}")
        for tag in ("en", "pt-BR"):
            for key in read[tag]["table"]:
                if key in core:
                    raise ValueError(f"{pair[tag]}: key {key} is already in the core table (runtime/phrases.py, runtime/phrases_pt_br.py)")
                if (key, tag) in owner:
                    raise ValueError(f"{owner[(key, tag)]} and {pair[tag]}: key {key} is in both")
                owner[(key, tag)] = pair[tag]
        en.update(read["en"]["table"])
        pt.update(read["pt-BR"]["table"])
        same.extend(read["pt-BR"]["same"])
    return en, pt, same


_PART_EN, _PART_PT, _PART_SAME = load_parts(PARTS_DIR)
TABLE = {
    "en": {**_CORE_EN, **_PART_EN},
    "pt-BR": {**phrases_pt_br.TABLE, **_PART_PT},
}
SAME_AS_ENGLISH = frozenset(_PART_SAME)      # the keys of the parts whose Portuguese is the English sentence on purpose (the test of the table reads them)

# The store's own status words (providers/store/sqlite.py: the CHECK lists of the tables and the state lists of its state machines), said to a person. They stay
# English in the store, the operations layer, the logs, the terminal, the MCP mode and the API; only a sentence rendered for a person in a project whose language
# has a table shows the translated word (`status`). A test reads the store's lists, so a new status cannot be added without a word here.
STATUS = {
    "en": {
        "requested": "requested",
        "planned": "planned",
        "ready": "ready",
        "running": "running",
        "waiting": "waiting",
        "blocked": "blocked",
        "done": "done",
        "failed": "failed",
        "cancelled": "cancelled",
        "pending": "pending",
        "claimed": "claimed",
        "to_inbox": "to_inbox",
        "ok": "ok",
        "timeout": "timeout",
        "open": "open",
        "approved": "approved",
        "rejected": "rejected",
        "resolved": "resolved",
        "mirrored": "mirrored",
        "read_only": "read_only",
        "used": "used",
        "dismissed": "dismissed",
        "pending-execution": "pending-execution",
        "executed": "executed",
        "active": "active",
        "expired": "expired",
        "revoked": "revoked",
        "cleared": "cleared",
        "dropped": "dropped",
        "created": "created",
        "asked": "asked",
        "skipped": "skipped",
        "held": "held",
        "added": "added",
        "refused": "refused",
        "discarded": "discarded",
        "sending": "sending",
        "sent": "sent",
        "missed": "missed",
        "draft": "draft",
        "paused": "paused",
        "stopped": "stopped",
    },
    "pt-BR": phrases_pt_br.STATUS,
}

DEFAULT = language.DEFAULT
HEADINGS = ("TITLE_",)      # the family of keys for the headings of a decision that code writes whole
BODIES = ("BODY_",)         # ... and for a body that code writes whole, with nothing of a person's or a model's in it
WITH_WORDS = ("PR_CARD_TITLE",)      # a heading code writes around the words of a change: only its own words are said in the language
BEFORE = {"TITLE_ROUTER_ASKS": "The router asks", "TITLE_ROUTE_UNRECOGNISED": "The route was not recognised",      # what these keys said before: a decision stored then keeps
          "BODY_NOT_NAMED": "The planning agent did not name a flow or a skill for request {request}"}      # its words, and is still known by them
LOCALIZED = ("ATT_", "RM_", "ACCT_")      # the families of keys `localize` knows by their English sentence
VALUE_FAMILIES = ("ATT_REASON_", "ATT_SUBTYPE_")      # a field of such a sentence that is itself one of these English words is translated too
VALUE_FIELDS = ("reason", "declared", "sniffed")      # ... but only in these fields: a file named `presentation` is not a word of the table
NUMBER_FIELDS = ("size", "cap", "max")                         # fields that hold a size written with a decimal point (`3.5 KB`)
DECIMAL = {"pt-BR": ","}                                # the decimal mark of a language that does not use a point
_patterns = {}


_SCOPE = threading.local()      # the tag of the person a line or a notice is being handled for on this thread (`scope`); None outside one
SENTENCE_CHANNELS = ("page", "mcp", "messaging")      # the channels a profile narrows: the terminal and the conversation's own shell keep the project's language


def _project_tag(cfg=None) -> str:
    return language.effective(None, cfg.get("language") if cfg else None)[0]


def tag(cfg=None) -> str:
    """The tag of the table `text` reads: inside a `scope` whose tag the table has, that tag (the language of the fixed sentences for one person); else the project's
    `language` (language.effective), else `en`. Only the fixed sentences read it: the language of an artifact is `language.effective` and never sees a scope."""
    inside = getattr(_SCOPE, "tag", None)
    return inside if inside in TABLE else _project_tag(cfg)


def current_scope() -> str | None:
    """The tag of the scope this thread is inside, or None (for a job that takes the scope of the thread that creates it)."""
    return getattr(_SCOPE, "tag", None)


@contextlib.contextmanager
def scope(name):
    """While the block lasts, `tag(cfg)` is `name` when the table has a column of that name; a `name` that is None, or has no column, makes the project's language
    the answer again (it does not keep an outer scope). The tag before the block is restored when it ends, whatever the end, so that it never reaches the next line
    handled on the same thread. Open it with `with`, never set it."""
    before = getattr(_SCOPE, "tag", None)
    _SCOPE.tag = name if isinstance(name, str) and name in TABLE else None
    try:
        yield
    finally:
        _SCOPE.tag = before


def _profile_key(cfg, name):
    """The `sentence_language` of the profile `name` in `cfg["policies"]`, when it is a tag of the table; else None."""
    record = ((cfg or {}).get("policies") or {}).get(name) if isinstance(name, str) else None
    found = record.get("sentence_language") if isinstance(record, dict) else None
    return found if isinstance(found, str) and found in TABLE else None


def sentence_override(cfg, channel=None, sender=None):
    """The tag a profile sets for the fixed sentences said to one person, or None when no profile sets one: for `messaging`, the profile of the sender (`sender` is
    `<platform>:<sender id>`, `messaging.sender_profiles` of `cfg`), else the profile of the channel (`channel_profiles`); for `page` and `mcp`, the channel's; for any other channel
    (the terminal, the conversation's own shell) None. `cfg` is the configuration as project_config.load gives it (or what `ops.config` returns of it)."""
    if channel not in SENTENCE_CHANNELS:
        return None
    if channel == "messaging" and isinstance(sender, str):
        platform, _, ident = sender.partition(":")
        named = (((cfg or {}).get("messaging") or {}).get("sender_profiles") or {}).get(platform) or {}
        found = _profile_key(cfg, named.get(ident))
        if found:
            return found
    return _profile_key(cfg, ((cfg or {}).get("channel_profiles") or {}).get(channel))


def sentence_tag(cfg, channel=None, sender=None) -> str:
    """The tag of the fixed sentences for one person: the sender's profile `sentence_language`, else the channel's profile, else the project's `language` rule (`tag` outside a scope)."""
    return sentence_override(cfg, channel, sender) or _project_tag(cfg)


def en(key: str) -> str:
    """The English sentence, unfilled: what a module keeps as its constant."""
    return TABLE[DEFAULT][key]


# What a person reads for each word a held task carries (runtime/dispatcher.py, REASONS: every one of them), in their language.
HELD_SAID = {
    "cap: usd per day": "HELD_DAY_MONEY",
    "stopped": "HELD_STOPPED",
    "cap: runs per day": "HELD_DAY_RUNS",
    "credential": "HELD_KEY",
    "secret store": "HELD_KEYS_PLACE",
    "image": "HELD_PLACE_TO_RUN",
    "dispatch off": "HELD_NOT_STARTING",
    "no enabled agent owns the task": "HELD_NO_AGENT",
    "waiting": "HELD_WAITING",
    "other": "HELD_OTHER",
    "project at max_running": "HELD_PROJECT_FULL",
    "agent at max_parallel": "HELD_AGENT_FULL",
    "a code task of the request runs": "HELD_CODE_TASK",
    "artifact in use": "HELD_DOCUMENT_IN_USE",
    "could not start, tried again shortly": "HELD_SOON",
    "start it by hand": "HELD_BY_HAND",
    "the chosen model cannot be used here": "HELD_NO_MODEL",
    "the money of this request ran out": "REQUEST_MONEY_TITLE",
    "waits for another task of this request": "REQUEST_MONEY_WAITS",
    "the cost of a task cannot be known": "HELD_NO_PRICE",
}
# The ones that end by themselves: nothing gets past them, so `next` of `status` is null.
HELD_ENDS_ALONE = ("waiting", "other", "project at max_running", "agent at max_parallel", "a code task of the request runs", "artifact in use",
                   "could not start, tried again shortly")


def held_reason(word: str, cfg=None) -> str:
    """Why a task is held, as the answer about the state says it: the sentence of HELD_SAID without its full stop; any other text as it is."""
    return text(HELD_SAID[word], cfg).rstrip(".") if word in HELD_SAID else word


def text(key: str, cfg=None, **fields) -> str:
    """The sentence of `key` in the project's language with `fields` filled in. A tag with no table, and a key the table of the tag lacks, get
    English; a key English lacks is a KeyError (a typo in the code, not a thing to hide)."""
    sentence = (TABLE.get(tag(cfg)) or {}).get(key)
    if sentence is None:
        sentence = TABLE[DEFAULT][key]
    return sentence.format(**fields) if fields else sentence


WEEKDAY_KEYS = ("WD_MON", "WD_TUE", "WD_WED", "WD_THU", "WD_FRI", "WD_SAT", "WD_SUN")
_DATE_WEEKDAY = re.compile(r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)(?= \d{2}/\d{2}/\d{4}\b)")
_DATE_RANGE = re.compile(r"(?<=\d{4} \d{2}:\d{2})-(?=\d{2}:\d{2}\b)")


def localize_dates(said, cfg=None):
    """The dates of a sentence rendered for a phone in the project's language: the English weekday abbreviation that the operations layer writes before a date
    (`Wed 21/10/2026 13:00-14:00`) as the language's word (`qua`), and the hyphen of a time range after a date as an en dash. Only that exact shape is read, so a word of a
    person's text that happens to be `Wed` elsewhere is not touched; English and a language with no table are unchanged. Rendering only: the stored card, its hash and the
    approval are of the stored text."""
    if not isinstance(said, str) or tag(cfg) not in TABLE or tag(cfg) == DEFAULT:
        return said
    words = dict(zip(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"), (text(k, cfg) for k in WEEKDAY_KEYS)))
    return _DATE_RANGE.sub("\u2013", _DATE_WEEKDAY.sub(lambda m: words[m.group(1)], said))


def where_page(cfg=None) -> str:
    """Where a phone is sent for what it cannot do: "on the platform's page: <link>" in the project's language when the project has a `messaging.page_url` (in `cfg` as
    `page_url`, or under `messaging`), else "on the platform's page". No terminal and no path is ever named to a phone."""
    url = None
    if cfg:
        url = cfg.get("page_url") or (cfg.get("messaging") or {}).get("page_url")
    return text("PHONE_WHERE_LINK", cfg, url=url) if isinstance(url, str) and url else text("PHONE_WHERE", cfg)


def phone(key: str, cfg=None, **fields) -> str:
    """A sentence of the phone's family (PHONE_*, and the keys that end with {where}) with the place filled in (`where_page`); a full stop closes it unless the place is a
    link (a stop after a link would be part of it). A sentence that does not end with the place is as it is."""
    where = where_page(cfg)
    said = text(key, cfg, where=where, **fields)
    return said + "." if said.endswith(where) and "://" not in where else said


def decimal(number, cfg=None):
    """A number as text written with a point (`3.5 KB`), with the decimal mark of the language; unchanged for English and for a language with no table."""
    mark = DECIMAL.get(tag(cfg))
    return number.replace(".", mark) if mark and isinstance(number, str) else number


SIZES = (("GB", 10 ** 9), ("MB", 10 ** 6), ("KB", 1000))


def size(count: int, cfg=None, limit: bool = False) -> str:
    """A number of bytes for a person: `812 bytes`, `3.5 KB`, `12.6 MB`, a KB being 1,000 bytes (a decimal comma for a language that writes one: `3,5 KB`). With `limit`,
    the most that is taken: rounded down, so that nobody is told a larger file fits than the platform takes."""
    for word, unit in SIZES:
        if count >= unit or (not limit and count >= unit - unit // 20000):      # the second: it would be said "1000.0" of the unit below
            tenths = count * 10 // unit if limit else round(count * 10 / unit)
            return decimal(f"{tenths / 10:.1f}", cfg) + f" {word}"
    return f"{count} bytes"


def every(key: str) -> list:
    """The sentence of `key` in every language of the table, English first."""
    return [t[key] for t in TABLE.values() if key in t]


def kind_word(kind: str, cfg=None) -> str:
    """A decision's kind as a word of the language (`plan`, `effect`, `question`...); the kind as it is when the table has no word for it."""
    key = "KIND_" + str(kind).upper()
    return text(key, cfg) if key in TABLE[DEFAULT] else str(kind)


def heads(key: str) -> list:
    """The part of the sentence of `key` before its first `[`, in every language of the table (whitespace trimmed): the words a model must not
    write at the start of a line (ask_reply.imitates)."""
    return [t[key].split("[", 1)[0].strip() for t in TABLE.values() if key in t]


def _pattern(key: str, numbers: bool = False, before: bool = False):
    """The regular expression that matches the English sentence of `key` (the one it said before, BEFORE, with `before`) with any text in its fields, or with whole numbers only (a heading or a body that code
    writes whole holds the number of a delivery or a request and nothing else of anyone's), cached."""
    found = _patterns.get((key, numbers, before))
    if found is None:
        seen, parts = set(), []
        for literal, name, _spec, _conv in string.Formatter().parse(BEFORE[key] if before else en(key)):
            parts.append(re.escape(literal))
            if name is not None:
                parts.append(f"(?P={name})" if name in seen else f"(?P<{name}>" + (r"\d+" if numbers else ".+?") + ")")
                seen.add(name)
        found = _patterns[(key, numbers, before)] = re.compile("".join(parts), re.S)
    return found


def status(word, cfg=None):
    """A status word of the store (`approved`, `cancelled`, `sent`...) as a word of the project's language, for a sentence rendered for a person; the word unchanged
    when it is not in the closed list (STATUS) or the language has no table. Never for a status that is parsed, stored, compared, logged or sent to a shell."""
    table = STATUS.get(tag(cfg))
    return table.get(word, word) if table and isinstance(word, str) else word


def _match(sentence, families, skip=()):
    """(key, {field: text}) of the English template of a key of `families` that equals `sentence` whole, the template with the most fixed words first; else None."""
    keys = sorted((k for k in TABLE[DEFAULT] if k.startswith(families) and not k.startswith(skip)), key=lambda k: -len(re.sub(r"\{[^}]*\}", "", en(k))))
    for key in keys:
        found = _pattern(key, numbers=families in (HEADINGS, BODIES)).fullmatch(sentence)
        if found:
            return key, found.groupdict()
    for key in (k for k in BEFORE if k.startswith(families) and not k.startswith(skip)):
        found = _pattern(key, numbers=True, before=True).fullmatch(sentence)
        if found:
            return key, found.groupdict()
    return None


def is_title(title, key: str) -> bool:
    """Whether a decision's stored title is the one of `key`: the English of today, or the one the key said when the decision was stored (BEFORE)."""
    return isinstance(title, str) and title in (en(key), BEFORE.get(key))


def heading(title, cfg=None):
    """The title of a decision as it is rendered for a person: when code wrote it whole (a key of the family TITLE_, such as "The planning agent asks"), in the project's
    language; a title of WITH_WORDS keeps the words after its own, which are said in the language. Any other title with a flow, a skill or any person's or model's
    word in it, and any title in a project whose language has no table, comes back as it was. The
    stored title is never changed: a card's hash is made of it."""
    if not isinstance(title, str) or tag(cfg) not in TABLE or tag(cfg) == DEFAULT:
        return title
    found = _match(title, HEADINGS)
    if not found:
        found = next(((key, hit.groupdict()) for key in WITH_WORDS for hit in [_pattern(key).fullmatch(title)] if hit), None)
    return text(found[0], cfg, **found[1]) if found else title


def body(text_, cfg=None):
    """The body of a decision as it is rendered for a person: when code wrote it whole (a key of the family BODY_, such as the question of an unrecognised route), in
    the project's language; any other body, and any body in a project whose language has no table, comes back as it was. The stored body is never changed: it is
    English in the store, the operations layer, the terminal, the MCP mode and the API, and a card's hash is made of it."""
    if not isinstance(text_, str) or tag(cfg) not in TABLE or tag(cfg) == DEFAULT:
        return text_
    found = _match(text_, BODIES)
    return text(found[0], cfg, **found[1]) if found else text_


QUESTION_LINE = re.compile(r"^(?:Next: )?Q[0-9]+: ")      # the same shape as router.QUESTION_RE (a test compares the two); this module imports no sibling that reads the router


# A line that opens a field of the router's template (core-orchestrator): it ends the question before it. A `Recommended:` line is not one: it belongs to the last question.
FIELD_LINE = re.compile(r"^\s*\**(?:Route|Why|Context|Requirements|Sources|Autonomy|Assumptions|Next)\**:", re.I)
RECOMMENDED_LINE = re.compile(r"^\s*\**Recommended\**:", re.I)
# The heading of the section of instructions found in external content, with an optional markdown heading mark or list marker before it.
EXTERNAL_HEADING = re.compile(r"^\s*(?:#+\s*)?(?:[-*]\s+)?\**Instructions found in external content\**:?\**\s*(.*)$", re.I)


def _none_word(value: str) -> str:
    """The value on the section's heading line as one word: `none` for none, `(none)`, `None found.` and `n/a`; "" when empty; else the text."""
    one = " ".join(re.sub(r"[*().]", " ", value).lower().split())
    one = " ".join(w for w in one.split() if w != "found")
    return "none" if one in ("none", "n/a") else one


def _number(line: str) -> int:
    """The n of a `Q<n>: ` line (the label `Next: ` allowed before it)."""
    return int(re.match(r"^(?:Next: )?Q([0-9]+): ", line).group(1))


def read_question(reply) -> dict:
    """What a router reply that asks holds: {"questions": [...], "quoted": bool}. A question is its `Q<n>: <question>` line and the non-blank lines that follow it
    (a wrapped line) up to the next question, the next field of the template or a blank line; a `Recommended:` line belongs to the last question and to no question after a
    field of the template (a field line ends the attachment); the label `Next: ` of a question written on the template's `Next:` line is dropped, and a question written twice
    is listed once.

    The section of instructions found in external content is skipped, and only it. Its heading and the non-blank lines directly under it are never read, so a `Q<n>:` line
    there is never the router's question. The section lasts until the next field of the template; inside it a `Q<n>:` line is a question of the router only when ALL of
    these hold (the template puts the router's closing questions after the section, `core-orchestrator`): the line follows a blank line or the question before it, and its number is
    exactly one more than the last question read (Q1 when none was): an injected `Q9:` after a blank line inside the section, or a question that repeats a number, is skipped.
    A question that passes is still the router's own to the extent code can tell: the section's note (`quoted`, ROUTER_QUOTED_NOTE) tells the person that the reply quoted
    instructions. `quoted` is true when the section holds anything other than a `none` word (text after the heading, lines directly under it, or, under an empty heading,
    content before the first question or field)."""
    lines = [line.rstrip() for line in (reply or "").splitlines()]
    questions, current, last, quoted, at, section, count = {}, None, None, False, 0, False, 0
    blank = True
    while at < len(lines):
        line, at = lines[at], at + 1
        heading = EXTERNAL_HEADING.match(line)
        if heading:
            value, block = _none_word(heading.group(1)), []
            while at < len(lines) and lines[at].strip():
                block.append(lines[at])
                at += 1
            if value not in ("", "none") or (block and (value == "" or any(QUESTION_LINE.match(b) for b in block))):
                quoted = True
            elif value == "" and not block:      # an empty heading: what follows a blank line is the section unless it is a question or a field
                after = next((x for x in lines[at:] if x.strip()), None)
                quoted = quoted or (after is not None and not QUESTION_LINE.match(after) and not FIELD_LINE.match(after))
            current = last = None
            section, blank = True, False
        elif QUESTION_LINE.match(line):
            if section and not ((blank or current is not None) and _number(line) == count + 1):      # inside the section only the next question in order, after a blank line or a question
                current = None
                blank = False
                continue
            current = last = line[len("Next: "):] if line.startswith("Next: ") else line
            if current not in questions:
                questions[current] = [current]
            count = _number(line)
            blank = False
        elif RECOMMENDED_LINE.match(line) and last is not None:
            questions[last].append(line.strip())
            current = last
            blank = False
        elif not line.strip() or FIELD_LINE.match(line):
            current = None
            blank = not line.strip()
            if FIELD_LINE.match(line):
                last = None      # a `Recommended:` line after a field of the template is the field's, never the last question's
                section = False
        else:
            blank = False
            if current is not None:
                questions[current].append(line.strip())
    return {"questions": ["\n".join(parts) for parts in questions.values()], "quoted": quoted}


def question_lines(reply) -> list:
    """The questions of a router reply that asks, each as `Q<n>: <question>` with its `Recommended: ...` line (read_question). Nothing else of the reply is in the
    list: not the route line, the why, the context, the requirements, the sources, the autonomy, the assumptions or the section of instructions found in external
    content. An empty list for a reply that asks nothing."""
    return read_question(reply)["questions"]


def asked_view(reply, cfg=None) -> str:
    """What a messaging app shows of a router reply that asks (runtime/phone_questions.py, slice S9): the numbered questions under the framing in the project's language
    (`cfg` maps `language`), each with its recommended answer on the line below, one blank line between the items, and, when the section of instructions found in external
    content is not `none`, one line saying so (ROUTER_QUOTED_NOTE). A reply with no question that can be read comes back cleaned, not guessed: no code fence, the router's
    labels and the names of skills and flows said plainly. The page and the terminal show the reply whole; a phone shows the questions."""
    import phone_questions      # imported here: that module reads this one's table
    return phone_questions.view(reply, cfg)


def is_router_question(item) -> bool:
    """Whether a decision is the question the router asked about a request (ops_requests._route_run writes it whole: the kind `question`, the title TITLE_ROUTER_ASKS and
    the ending `question`). A messaging app shows such a question as the question alone, in the reply and on the card, by this one test."""
    payload = item.get("payload") if isinstance(item, dict) else None
    return isinstance(item, dict) and item.get("kind") == "question" and is_title(item.get("title"), "TITLE_ROUTER_ASKS") \
        and isinstance(payload, dict) and payload.get("ending") == "question"


def localize(sentence, cfg=None):
    """An English sentence that an operation raised for a reminder or a file (the families LOCALIZED), as it is in the project's language; any
    other text, and any text in a project whose language has no table, comes back as it was. The sentence is matched against the English
    template of each key whole (the fields may hold any text), the template with the most fixed words first. Only the fields `status` (`status`), `reason`, `declared`
    and `sniffed` (the table's own words) and `size`, `cap` and `max` (the decimal mark) are said; every other field, a file's name first, is the sentence's own and stays."""
    if not isinstance(sentence, str) or tag(cfg) not in TABLE or tag(cfg) == DEFAULT:
        return sentence
    found = _match(sentence, LOCALIZED, VALUE_FAMILIES)
    if not found:
        return sentence
    words = {en(k): k for k in TABLE[DEFAULT] if k.startswith(VALUE_FAMILIES)}

    def said(name, value):
        if name == "status":
            return status(value, cfg)
        if name in NUMBER_FIELDS:
            return decimal(value, cfg)
        return text(words[value], cfg) if name in VALUE_FIELDS and value in words else value
    return text(found[0], cfg, **{n: said(n, v) for n, v in found[1].items()})


# --- the card of an effect, line by line (package FND) ---------------------------------------------------------------------------------------------------

CARD_FAMILY = re.compile(r"CARD_[A-Z0-9_]{1,48}")
CARD_LINES_MAX = 300        # lines in one card
# The lines that show the CURRENT text of something the person owns (an event's title, place and notes as the service holds them, the message a reply answers) and the lines of an
# e-mail (who it goes to, its subject, its text, the names of its attachments): a messaging app draws each only for a
# sender who also holds the group of that line (`private_group`: CARD_PRIVATE_GROUP, the answer from mail and calendar, unless CARD_PRIVATE_GROUP_OF names another), and a card with such a line left out is not whole, so it is not approved there.
CARD_PRIVATE = tuple(f"CARD_CAL_{prefix}_{word}" for prefix in ("BEFORE", "KEPT", "DROP") for word in ("TITLE", "WHERE", "NOTES")) + ("CARD_CAL_NOW_TITLE", "CARD_FILE_NOW") \
    + ("CARD_MAIL_REPLY_TO", "CARD_MAIL_REPLY_TO_AT", "CARD_MAIL_REPLY_TO_DIFFERS", "CARD_MAIL_IN_REPLY", "CARD_MAIL_SUBJECT_REPLY") \
    + ("CARD_BOX_ITEM", "CARD_BOX_DRAFT_REPLY", "CARD_BOX_DRAFT_REPLY_DIFFERS", "CARD_BOX_DRAFT_REPLY_TO", "CARD_BOX_DRAFT_REPLY_SUBJECT") \
    + ("CARD_BOX_DRAFT_TO", "CARD_BOX_DRAFT_CC", "CARD_BOX_DRAFT_BCC", "CARD_BOX_DRAFT_SUBJECT", "CARD_BOX_DRAFT_TEXT")      # W2: what a reply shows of the message answered; W3: the same of a mailbox card, and who a draft goes to, its subject and its text
CARD_PRIVATE += ("CARD_MAIL_TO", "CARD_MAIL_CC", "CARD_MAIL_BCC", "CARD_MAIL_SUBJECT", "CARD_MAIL_MESSAGE", "CARD_MAIL_ATTACHMENT", "CARD_MAIL_FIRST_TIME")      # EM6: the addresses of a first-time recipient are the recipients, private like them; the maintainer's decision of 2026-10-19: who an e-mail goes to, its subject, its text and the names of its attachments
# W4a: the name of a file a sender sent (CARD_FILE_SAVE) is shown to that sender, who may approve the save, and to a reader of the person's own items, and to no one else: not to the MCP
# mode, not to another messaging sender. (The name of a file the service holds now, CARD_FILE_NOW, is in CARD_PRIVATE above.)
CARD_PRIVATE += ("CARD_TODO_NOW_TITLE",)      # CB-5: the title of a task as the service holds it now (a completion's card), shown by the group `tasks-read` (CARD_PRIVATE_GROUP_OF); the title of a task the person is adding is their own words and is not private
CARD_PRIVATE += ("CARD_MAIL_REPLY_MARKS", "CARD_BOX_REPLY_MARKS", "CARD_BOX_MARKS")      # W-FRAME: they say something about a subject that is private, and point at its line
CARD_PRIVATE += ("CARD_CAL_AFTER_TITLE", "CARD_CAL_AFTER_WHERE")      # STATUS-PRIVATE-3: a change said as "add this to the title" is the title the calendar holds with the person's words added (ops_event_revise.py)
CARD_PRIVATE += ("CARD_FILE_FOUND", "CARD_FILE_TRASH_NAME", "CARD_FILE_TRASH_FOLDER")      # STATUS-PRIVATE-3: the name and the folder of a file as the service holds them, shown by the group that reads files
CARD_PRIVATE_OWNER = ("CARD_FILE_SENT", "CARD_FILE_SAVE")
CARD_PRIVATE_GROUP = "ask-mail"
CARD_PRIVATE_GROUP_OF = {"CARD_TODO_NOW_TITLE": "tasks-read", **{key: "read-files" for key in ("CARD_FILE_FOUND", "CARD_FILE_TRASH_NAME", "CARD_FILE_TRASH_FOLDER")}}      # CB-5: a private key that names its own group; every other private key is gated by CARD_PRIVATE_GROUP
PRIVATE_GROUPS = (CARD_PRIVATE_GROUP,) + tuple(g for g in dict.fromkeys(CARD_PRIVATE_GROUP_OF.values()) if g != CARD_PRIVATE_GROUP)      # the groups that show some private line
CARD_MULTILINE = ("body", "text", "notes", "content", "change")      # the fields that may hold line ends and tabs (a message, a note, a file's text, a diff); every other field is one line
CARD_REFUSED = ("Cc", "Cf", "Zl", "Zp", "Cs", "Co")      # control, format (a right-to-left override, a zero-width character), line and paragraph separator, surrogate, private use


def _fields_of(sentence: str) -> set:
    return {name for _lit, name, _spec, _conv in string.Formatter().parse(sentence) if name}


def _field_ok(name: str, value: str) -> bool:
    """Whether a field's value can be on a card: no control, format, separator, surrogate or private-use character, except the line end and the tab in a
    field of CARD_MULTILINE. A card with one is no card (a hidden character could make a line say what it does not)."""
    allowed = "\n\t" if name in CARD_MULTILINE else ""
    return all(c in allowed or unicodedata.category(c) not in CARD_REFUSED for c in value)


def card_valid(card) -> bool:
    """Whether `card` is a well-formed card: a non-empty list of at most CARD_LINES_MAX pairs [key, {field: text}], every key of the family `CARD_` and in the
    English table, every field a text with no control, format or separator character (`_field_ok`), and the fields exactly the ones the English sentence of the key has. Anything else (a key outside the family, a field
    that is not a text, a missing or an extra field) is no card, and `text` is never asked about it."""
    if not isinstance(card, (list, tuple)) or not 0 < len(card) <= CARD_LINES_MAX:
        return False
    english = TABLE[DEFAULT]
    for line in card:
        if not isinstance(line, (list, tuple)) or len(line) != 2:
            return False
        key, fields = line
        if not isinstance(key, str) or not CARD_FAMILY.fullmatch(key) or key not in english:
            return False
        if not isinstance(fields, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in fields.items()):
            return False
        if set(fields) != _fields_of(english[key]) or not all(_field_ok(k, v) for k, v in fields.items()):
            return False
    return True


def hidden_note_key(card, kept) -> str:
    """The key of the note that says some lines were left out: the file's when every line left out is a file's line, the e-mail's when every one is a line of an
    e-mail or of the mailbox (CARD_MAIL_, CARD_BOX_: addresses, subjects, text), else the event's."""
    left_out = [line[0] for line in card if line not in kept]
    if left_out and all(key.startswith("CARD_FILE") for key in left_out):
        return "CARD_HIDDEN_NOTE_FILE"
    if left_out and all(key.startswith("CARD_TODO_") for key in left_out):
        return "CARD_HIDDEN_NOTE_TODO"
    return "CARD_HIDDEN_NOTE_MAIL" if left_out and all(key.startswith(("CARD_MAIL_", "CARD_BOX_")) for key in left_out) else "CARD_HIDDEN_NOTE"


def says_hidden(body) -> bool:
    """Whether the body of a decision, as runtime/ops_grants.py `private_view` returns it, ends with the note that some of its card is not shown."""
    return isinstance(body, str) and body.endswith(tuple(text for key, text in TABLE[DEFAULT].items() if key.startswith("CARD_HIDDEN_NOTE")))


def private_group(key: str) -> str:
    """The group that shows the private line `key`: its own (CARD_PRIVATE_GROUP_OF) or CARD_PRIVATE_GROUP."""
    return CARD_PRIVATE_GROUP_OF.get(key, CARD_PRIVATE_GROUP)


def private_hidden(groups=()) -> set:
    """The private keys a reader who holds `groups` is not shown: every key of CARD_PRIVATE whose group is not among them."""
    return {key for key in CARD_PRIVATE if private_group(key) not in groups}


def card_without_private(card, owner: bool = False, groups=()) -> list:
    """The lines of a valid card a reader who holds `groups` (none by default) is shown: not the lines of CARD_PRIVATE whose group is not among them and, unless `owner` (the
    reader sent the held file the card saves) or the reader holds CARD_PRIVATE_GROUP, not the lines of CARD_PRIVATE_OWNER."""
    hidden = private_hidden(groups) | (set() if owner or CARD_PRIVATE_GROUP in groups else set(CARD_PRIVATE_OWNER))
    return [line for line in card if line[0] not in hidden]


def card_text(card, cfg=None) -> str:
    """The lines of a valid card (card_valid) said in the project's language and joined by line ends. The values of the fields are the person's or a
    service's own words and are never changed; with `cfg` None the text is English, which is what an effect stores as its body."""
    return "\n".join(text(key, cfg, **fields) for key, fields in card)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
