# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The messaging bridge's logic (runtime/messaging.py is its shell): notices out, intents in, every operation through
one call path. No model sits between a messaging app and the operations layer; free text goes to `say`.

The one call path (`Bridge.run_op`): every operation a person asks for from a messaging app is called from there, with
the channel `messaging`, after `operations.permitted` (the channel policy, decision M-8) said yes for it. The policy is
read from the project's accepted configuration at each call, so a change the person accepted takes effect at once, and
a configuration that is not accepted refuses everything. The operations layer enforces the same policy itself for a
command typed into `say` and for `approve`, so a mistake here cannot widen it.

Senders. An update from a sender who is not in `messaging.senders.<platform>` of at least one served project, or from a
chat that is not private, is dropped with no reply and no log of who or what. A sender who is listed in several
projects chooses with /project; the default is the first.

Taps. Every tap that reaches the bridge leaves exactly one log line: a card kind, the decision number and the operation word the card gave the button ("a tap was
received: effect card, decision 7, approve"; "... reminder card, yes" when the card has no decision), or "a tap was received on a card this chat no longer has". Never the
chat, the sender, a title or text, or the action id. A tap from an unlisted chat leaves only the line of an unlisted sender.

Reads. The bridge reads `pending` itself, outside the policy's `read` group, to build cards and to bind an approval to
the card the person saw; `read` only decides what a person may ask for (/pending, `status`, and the like), and a policy
without it also switches the notices off.

Hand-overs (PB29). A week published by hand has no job: at each tick (`--notice-every`, 60 s by default) the bridge sends each post due `lead_minutes` before its slot to the listed senders
that may approve a post, as separate messages with no button (runtime/messaging_handover.py), and a reply to one of them is the post's address.

Skip and re-check. A project whose configuration is not accepted, or that lists no sender for the platform, is skipped, not
a reason to stop: the bridge says why in one log line when the project's state changes, looks again every notice period
(`recheck`, at the start of each tick), and serves the project from its accepted file the moment it is ready. With every
project skipped it keeps running.

Notices. Each tick, per project, every open decision gets one card per listed sender, once per content (the ledger,
runtime/messaging_ledger.py). A changed plan, or any decision whose content hash changed, gets a new card. At most 10
cards per project and tick; the rest are announced in one line.

Deferred. A provider whose platform lets a business write first only inside a window (the official WhatsApp API) answers a send
`ok: false, kind: "deferred"`. That is not an error: the card is not recorded in the ledger, so it is tried again at the next
notice period and at once when the person writes (the chat is remembered), and the bridge logs one line for a card and a chat
at most every 24 hours, never every tick.

Approvals. A tap or /approve is bound to the card the person saw. A plan is approved with the hash the ledger recorded
(ops.approve refuses a plan that changed). An acceptance has no hash, so the bridge compares the decision's text now with
the hash recorded for the card and approves nothing when they differ. An effect is approved here only when the project's accepted
policy grants the messaging channel that effect's word (`approve-effect-<word>`, operations.GRANTS; POL-1) and ALL of these hold:
the card the person saw carried the whole text (the ledger's `whole`), the decision says the whole effect fits on a card
(`effect_on_cards`: not an e-mail with an attachment; a post with an image only in a chat where the provider confirmed the image, sent first as a file (`messaging_post_image`, PB19)), and the card's hash is the decision's own
`payload_sha256` (a card made for an earlier content is `CHANGED`, nothing runs and a new card is sent). A line typed with a hash must carry the
card's hash. Otherwise the reply says to approve it on the platform's page (decision D8, the default; no command and no hash on a phone, limit L62). The approval runs in a job thread:
an effect may take minutes.

Who acted (POL-2). The update's sender is the one the PROVIDER authenticated (Telegram's user id, a snowflake, the signed phone digits), and a card is
sent to a private chat whose id is that sender's: the bridge makes the sender's key (`<platform>:<id>`, operations.sender_key) and asks the policy for
THAT sender, so each listed sender has the profile `runtime.json` gives them (`messaging.senders`), else the channel's. Nothing a sender sends can name
a profile or change one: a profile changes only by accept-config in the terminal. Every check reads the accepted configuration when the sender ACTS
(`settings` at each call), never when the card was sent, so a sender removed or narrowed since loses the act at once; a card is acted on only in the
chat it was sent to (the ledger's `chat` must be the acting sender's); the operations layer is told the sender and records it with the decision
(ops_actor); and a profile with `notices: actionable` is sent a card only for a decision it can act on or answer.

A platform that declares `actions_need_reply` (e-mail) acts on a typed approve, reject, release or answer only when the update is a reply to the
ledger's card of that very decision in that chat, and the action is bound to that card, not to the newest one.

Unread messages. A provider that gives up a message it could not read (the e-mail provider, after the server refused it for an hour) writes an error
event of kind `skipped`; the listen session only counts them (`take_unread`). At the end of each tick (`notify_unread`) the bridge sends the senders
the "N more waiting" line goes to (`hears_count`) one fixed sentence of its own, never the provider's reason, a uid, a Message-ID, an address or a
subject, at most once an hour to a chat, and only to a sender who still hears the count when the line goes out (the policy is read again then); the count of what
a chat has not been told lives in memory, so a restart forgets it (the provider's log line stays). A line that failed to send is tried again an hour later.
A message the provider set aside for its size (the e-mail provider, over 1 MiB) is the same with an error event of kind `too-large`, counted by the session
apart from `skipped` (`take_too_large`), with its own sentence (`TOO_LARGE_ONE`, `TOO_LARGE_MANY`), its own count and its own hour per chat (AT2b): a
chat may be told one line of each kind in the same hour. Nothing is known of who sent such a message, so the line goes to the listed senders, never addressed to the writer as such: the writer gets the line only as a listed sender who hears the count.

Files (ATT-1b). A file a listed sender sends is fetched only when THAT sender's profile permits `attachment-hold` (the group `add-sources`, or the grant
`add-sources-direct`); runtime/messaging_attach.py does the work, from the update to the fetch, the hold, the card or the add, and from the card's answer to the
add or the discard. The bridge dispatches to it in three places: an update of the kind `attachment`, a tap on a card of the kind `attachment`, and `/add <n>` and
`/discard <n>`; `/pending` also lists the files that wait.

Videos (V1d-1). A video a listed sender sends is taken only when THAT sender's profile permits `video-phone-in` (the group `media-phone`, in no default policy:
`accept-config --widen` turns it on); runtime/messaging_video.py does the work and the rules are the operations of runtime/ops_media_phone.py. A recording is fetched
only after its declared size was found within the least of the media store's bound, the quota left and the provider's file limit; a larger one is never fetched. The
caption words go back to the chat that sent the recording, a reply to the caption card corrects them (`wrong -> right`) or continues, and a correction at the delivery
card renders the video again. The bridge dispatches to it from three rows of runtime/messaging_turn.py (a video that arrives, a line that names the post, a reply to a
card) and adds no row to the precedence table.

Waiting lines (BQ-1). A text line that would run `say` (a plain line, `/new`, `/ask`) and meets a busy project is kept, not refused: when a model job of the
project holds its slot (`shell_kit.Busy`), or the operation answers `RunBusy` (a run of another shell holds the planning agent), the bridge keeps the line in
MEMORY (at most 1 per chat, 5 per project; beyond that the sentence it always gave) and answers `QUEUED`. The oldest line of a project whose slot is free is
started at each iteration of the loops and at the end of each job, through `run_op`, so the sender's policy is read again when the line runs: a sender removed
from the configuration meanwhile is dropped with no reply, one narrowed is refused with the policy's sentence. A line waiting `QUEUE_WAIT` seconds is dropped
with `QUEUE_EXPIRED`; a stop tells each waiting chat `QUEUE_STOPPED`; a crash loses them. The text is never logged and never written to the ledger (the ledger holds
no text of a project). A tap, and every command the bridge or the table handles (`/progress`, `/cancel`, `/approve`...), is never kept. What was open when a line came goes with it (`arrived`, LINE-ONCE-2): a
"Shall I go ahead?" that waited is closed while the line is read, and ends when the line waits, is refused or is lost; the reply says so once.

Reminders (RM-1). `/remind <time> <text>`, `/reminders` and `/forget <n>` are done by runtime/messaging_remind.py through the one call path (the group
`reminders`, in no default policy, so a sender must be given it and the person confirms that with `accept-config --widen`). At the end of each tick
`Reminders.deliver` sends what is due: only to the private chat of the sender it was made for, with that sender's own words (none in `notices: count`),
after the operations layer read the configuration and the sender's profile again, so a sender removed or narrowed before the time gets nothing.
A reminder is a notice and never an effect (limit L51).
Reminders in the person's own words (NR-1). A plain line that code matched to a reminder operation, and `/remind <rest>` outside the strict grammar, arrive as
the intent `natural` and are done by `remind.natural` with no model, no route lock and no model slot; a question the bridge asked about a reminder is kept as a draft
in `self.remind.drafts` (memory only) and the next update of that chat finishes it or drops it (`remind.answer`).

Language (LR-1). Every sentence the bridge says is the phrase table's (runtime/phrases.py) in the project's language: `Bridge.cfg` reads the key `language` from
`config` when the sentence is said (an unaccepted file too), `Bridge.t` picks the sentence, and `cards.build` is handed the settings for the frames of a card. A project with
no `language` gets the English constants below, byte for byte; a tag with no table gets English. The decision's own text, the project's name, the commands, ids and the
text of an `OpsError` are not translated (contracts/runtime.md, "The language of a deliverable").

Words that decide a card (S2, limit L64; the words are runtime/card_words.py). A plain line that is, whole, only an approve or a reject form ("Aprovo", "sim", "pode marcar", "nao",
"aprovo o 2") decides a decision card exactly as that card's own button would (the kind `decision-card-word` of runtime/messaging_turn.py -> `word_last` or `word_reply` -> `Bridge.act`, which asks the policy for the sender, binds the act to the card's hash and
runs the same operation), and only when ALL of these hold: the update is a private line of a listed sender in the chat the card was sent to and is not a forwarded message; the card is
the LAST message the platform sent to that chat (`last_sent`, memory only: every message, a reply or a delivered reminder included, so any later message ends it and a restart forgets it; it is read again under
the send lock just before the act, `still_last`, L64H: a message sent since decides nothing and the card is sent once more);
it is the only decision card of that sender in that chat that a word could decide (sent whole, offering the act); the decision is open and its content hash is the card's (`CHANGED` and a
new card otherwise). Several such cards: one numbered list is sent (kind and name, `item_name`) and nothing is decided; a card the person named is the exception (`named_cards`), decided by the next word; for `LIST_SECONDS`, while the list is the last message, a position
("aprovo o 2") rejects that card, or approves it when what it does is on `item_name.AT_ONCE` or it is a plan or an acceptance, else sends it again; "approve all" is never done (`WORD_ONE_AT_A_TIME`); "todos nao" rejects every card of the list, each through its own card. A line that is a reply
(the reply gesture) to a decision card decides THAT card, whether or not it is the last message. A platform that declares `actions_need_reply` (e-mail) is decided only by a reply to
the card. A bare word with no reply while no such card is the last message decides nothing and the card is sent again (several: the list; the kind `decision-card-again`, `word_again`, ACEITE-37). Anything else is not touched: the line goes on as it always did. A card on a platform with no buttons ends with `REPLY_WORDS_LINE` in place of "Send /approve 12".
A table command typed on a phone (`/cancel 8`) is answered with a sentence in the project's language (`command_sentence`), never the operation's JSON.

Words that change a card (S13, limits L63 and L64). A plain line that is not such a word is about the card that waits when that card is the LAST message sent to the chat (or the line replies to
it): `revise_waiting`, called by the kind `decision-card-revise` after the card words, asks the operations layer (`card_revise_check`) what the line is for that card; the change itself (`card_revise`) runs in a job, because it calls a model,
and ends in one sentence and the new card, which is the last message and is decided by the same words and buttons, or in one plain sentence with the old card still open. The old card is ended
by the operations layer and its hash is never approvable again. A line that proves not to be a change goes on as it would have. Nothing is sent or written by this path. A plain line that asks about the card
(ANY-QUESTION) is answered by code and changes nothing: `waiting_card` reads the card that is the last message again at the moment `line` runs, and `line` leaves its number for the operations layer on the line's thread
(runtime/line_card.py), which answers from the card's own lines and sends the card again.

Every command in words (S20, limits L54 and L64). A command a sender can type can be asked for in words, and the words are the typed command. The operations layer reads the line (a closed form
of the tier-1 tables, or the interpreter's decision) and hands the bridge the typed line it stands for (`result["typed"]`); `line` then handles it exactly as it handles the typed one
(`handle`: `/reject`, `/release`, `/add`, `/discard`, `/pending`), or says the reply of a table command as `command_sentence` says the typed one's. The only things not done from words are
the ones the typed line does not do either: an approval is never made (the reply sends the decision's card again and leaves it the last message, so that the word that follows decides it),
and an answer keeps its words. A closed form of a decision or an act is answered by code, so `say` starts it without the project's model slot (a brake said in words works while the planning
agent answers); `project_line` reads "muda para o projeto X" (runtime/command_words.py) and does what `/project X` does.

The OK of a plan (D5, package BL2b, limits L64 and L65). A read or an act asked in words is answered by the operations layer with a question code wrote from the typed call ("I understood: ... Shall I
go ahead?"; runtime/plan_confirm.py), and `line` sends it with `ask_plan` (a Yes and a No button when the platform has them, one line "reply yes" on e-mail) and records it in the ledger as a
record of kind `plan-confirm` (ids, a hash and an operation name, never text). the kind `plan-confirm` of the row `frame` (runtime/messaging_turn.py) takes the OK, in the order of `turn_order.FRAME_KINDS`, right before the card words, under the conditions of L64: a private line of
a listed sender, not forwarded, a yes or no word code reads (`natural.confirm_kind`; never a greeting in question form, "oi, tudo bem?": `greeting.as_question`, L64H) when the question is the LAST message the platform sent to the chat or the line replies to it (e-mail: only a
reply); a yes starts the confirmed call as a job with the plan's item and hash (`plan_ok`; with no reply it reads the last message again just before, `still_last`, else `PLAN_NOT_LAST`), a no drops the plan. The question's own buttons do the same (`plan_tapped`). Any other line goes on as
it did; a correction reaches `say`, where the interpreter reads it with the plan as a typed frame item. A card that came after a question whose plan still waits is not decided by a bare word
(`word_last`: `PLAN_TWO_OPEN`, whichever of the two was recorded first; a reply names the message it means). A research that runs is stopped by its asker's stop word (the kind `research-run`, right AFTER the card words).

The order of the claims (S41-2 and S41-8, PLAN-BRAIN section 4 step 1). Who takes an update first is not decided in this file: the order is `runtime/turn_order.py` `ORDER` (stage `bridge` for `_handle`, stage `bridge-say` for the start of
`say`), dispatched by `runtime/messaging_turn.py`, whose rows hold the conditions and the calls and call the claimers below (`project_line`, `say_queue`, and the modules of the reminders, the writes and the files). The
answers to what is open (a question about a reminder or a write, the OK of a plan, the words that decide or change a card, the stop of a search) are ONE row, `frame`, over the pending kinds of
`turn_order.FRAME_KINDS`: the envelope every kind checked for itself (not a tap, not empty, not a command, not forwarded, an e-mail only as a reply) is read once, from the `Turn`, and each kind keeps its own
predicate and its own call (`plan_decide`, `word_reply`, `word_last`, `word_act`, `revise_waiting`, `revise_now`, ... stay here; the second checks of `word_act` and `plan_decide` are the acts' own). A claimer is moved
or removed by changing the table, and L63(3) says in its row what replaces one that is removed.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import contextlib
import datetime
import inspect
import json
import os
import re
import threading
import time

import card_words
import command_words
import drafts
import greeting
import item_name
import line_card
import line_received
import messaging_ack as ack
import messaging_aside as aside
import messaging_attach as attach
import messaging_cards as cards
import messaging_failure as failure
import messaging_file as sendfile
import messaging_guard as guard
import messaging_outcome as outcome
import messaging_pending as pending_view
import messaging_preview as preview
import messaging_post_image as post_image
import messaging_inbound as inbound
import messaging_provider as provider
import messaging_publish as publish_notices
import messaging_handover as handover
import messaging_notice as notice
import messaging_remind as remind
import messaging_turn
import messaging_typing as indicator
import messaging_video as video
import natural
import natural_time
import phone_errors
import phone_refusal
import phrases
import shell_kit
import typed_command

CHANNEL = "messaging"
CARDS_PER_TICK = 10
POLL_SECONDS = 25
DEFERRED_LOG_EVERY = 86400.0   # seconds between two log lines about one deferred card
RETRY_SECONDS = 5
ACK_ONCE_SECONDS = 120.0       # a line acknowledged by one part of its job is not acknowledged again by the next part (S19)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DROPPED = "dropped an update from an unlisted sender"
# One log line per tap that reaches the bridge (M41-3, package P2). Each holds a card kind, a decision number and a closed operation word, nothing of who or what.
TAP_RECEIVED = "a tap was received: {kind} card, decision {pending}, {op}"
TAP_OTHER = "a tap was received: {kind} card, {op}"      # a card with no decision number (a reminder, an attachment, a plan question)
TAP_STALE = "a tap was received on a card this chat no longer has"
# The sentences a person reads are the phrase table's (runtime/phrases.py, package LR-1): these names keep the English text (a test, a card and the docs read
# them) and each place below says the sentence in the project's language. NOT_ACCEPTED_WHY and the other *_WHY texts are for the log, and stay English.
STALE = phrases.en("STALE")
NO_CARD = phrases.en("NO_CARD")
CHANGED = phrases.en("CHANGED")
STILL_WORKING = phrases.en("STILL_WORKING")
RUN_BUSY = phrases.en("RUN_BUSY")
NOT_ACCEPTED = phrases.en("NOT_ACCEPTED")
NOT_ACCEPTED_WHY = "its configuration is not accepted (run accept-config in the terminal)"
NO_SENDER_WHY = "runtime.json messaging.senders.{platform} lists no sender"
UNREADABLE_WHY = "its configuration cannot be read"
EFFECT_REPLY = phrases.en("EFFECT_REPLY").replace("{where}", "").rstrip()      # the sentence up to the place it points to ({where}: the page, with its link)
TOO_LONG = phrases.en("TOO_LONG").replace("{where}", "").rstrip()      # the sentence up to the place it points to ({where}: the page, with its link)
WRONG_HASH = phrases.en("WRONG_HASH")
TAP_REPLACED = phrases.en("TAP_REPLACED")
TAP_CLOSED = phrases.en("TAP_CLOSED")
NOT_OFFERED = phrases.en("NOT_OFFERED")
REPLY_TO_CARD = phrases.en("REPLY_TO_CARD")
FWD_NOT_A_REQUEST = phrases.en("FWD_NOT_A_REQUEST")
UNREAD_ONE = phrases.en("UNREAD_ONE")
UNREAD_MANY = phrases.en("UNREAD_MANY")
TOO_LARGE_ONE = phrases.en("TOO_LARGE_ONE")
TOO_LARGE_MANY = phrases.en("TOO_LARGE_MANY")
UNREAD_EVERY = 3600.0   # seconds between two such lines to one chat
QUEUED = phrases.en("QUEUED")
QUEUE_EXPIRED = phrases.en("QUEUE_EXPIRED")
QUEUE_STOPPED = phrases.en("QUEUE_STOPPED")
QUEUE_WAIT = 1800     # seconds a line may wait for the project
QUEUE_PER_CHAT = 1    # waiting lines of one chat
TURN_WAIT = 30.0      # seconds a decide leg waits for the earlier lines of its chat to be decided (S41-11): a bound, never a reason to hold a line for good
QUEUE_PER_PROJECT = 5
QUEUE_RETRY = 1.0     # seconds before a line that met `RunBusy` is started again
QUEUE_POLL = 2        # seconds a polling loop waits for the messenger while a line waits out a `RunBusy` pause (a held slot is looked at when its job ends)
QUEUE_STOP_WAIT = 10.0   # seconds, in all, the stop messages may take (they go out together); the runs end after that
LIST_SECONDS = 600.0   # seconds the numbered list of cards waits for a position: the conversation spec's choice (3.5, LIST_TTL), not measured
LIST_MAX = 10          # cards the numbered list names (the newest)
NOT_DECISION = ("reminder", "question", "attachment", "plan-confirm", "handover", "conversation-notice")   # the kinds of ledger record that are not a decision card a word could decide
NOTE_ASKED_S = 3600      # how long "say what to change" stays asked on a card
RESEND_EVERY = 60.0   # seconds: a decision named in words has its card sent again at most this often to one chat
SENT_IDS = 50   # message ids of each chat the bridge remembers having sent (memory only): an e-mail stop word must reply to one of them
PLAN_TEXT = "plan"   # what the typing indicator and the acknowledgement are shown for a confirmed plan, whose line is a bare "yes" (a card word, which neither of them serves)
QUEUE_COMMANDS = ("new", "ask")   # the slash commands that may wait: the ones that run the planning agent or the answer run; the others are not lines but acts


def home_folders() -> list:
    """The person's home folder as it is spelled and as it resolves (a link), longest first; none for an empty home or the root."""
    found = []
    for spelled in (os.path.expanduser("~"), os.environ.get("HOME", "")):
        for path in (spelled, os.path.realpath(spelled) if spelled else ""):
            path = path.rstrip("/")
            if path and path not in found:
                found.append(path)
    return sorted(found, key=len, reverse=True)


def scrub(text):
    """The text with the home folder replaced by `~`, so that a message to a phone carries no username or folder layout, and a command in it still
    works when pasted in the person's shell: an unquoted `~/x` is expanded by the shell, and a quoted path (`'<home>/my folder'`, which the
    command builders quote when it has a space) becomes `~/'my folder'`, where the tilde stays outside the quotes."""
    if not isinstance(text, str):
        return text
    for home in home_folders():
        quoted = re.escape(home)
        text = re.sub(r"'" + quoted + r"(/[^']*)?'", lambda m: "~/'" + m.group(1)[1:] + "'" if m.group(1) else "~", text)
        text = re.sub(r"(?<![\w.~/-])" + quoted + r"(?=/|\.?(?:[\s'\"`)\]>:,;]|$))", "~", text)
    return text


def scrub_message(message: dict) -> dict:
    """A neutral message as it goes out: the text and the file (name and text) scrubbed; buttons and the link are the bridge's own and carry no path."""
    out = dict(message)
    out["text"] = scrub(out.get("text"))
    footer = out.get("footer")
    if isinstance(footer, list):      # the lines a card ends with, handed over beside the text (e-mail): scrubbed with it, so that the text still ends with them
        out["footer"] = [scrub(line) for line in footer]
        tail = "\n\n" + "\n".join(out["footer"])
        if not (out["footer"] and isinstance(out["text"], str) and out["text"].endswith(tail)):
            del out["footer"]         # a footer the text no longer ends with is not handed over (the provider would not move it)
    document = out.get("document")
    if isinstance(document, dict):
        out["document"] = {**document, "name": scrub(document.get("name")), "text": scrub(document.get("text"))}
    return out


def dated(message: dict, cfg) -> dict:
    """The message with its dates said in the project's language (phrases.localize_dates): the text, the footer lines and the document's text, the same way, so that a footer
    the text ends with is still the text's ending. Rendering only: the stored decision, its hash and the approval are of the stored text."""
    out = dict(message)
    out["text"] = phrases.localize_dates(out.get("text"), cfg)
    if isinstance(out.get("footer"), list):
        out["footer"] = [phrases.localize_dates(line, cfg) for line in out["footer"]]
    document = out.get("document")
    if isinstance(document, dict):
        out["document"] = {**document, "text": phrases.localize_dates(document.get("text"), cfg)}
    return out


def line_group(text):
    """The group a plain line needs for the bridge's own reading, when there is no project to ask: `pending` for a decision said in words (S41-11: the one closed reading code keeps, a read of its
    card; `natural.needs` before PR 2b), else None (the line needs `talk`)."""
    return "pending" if natural.decision(text) is not None else None


def queueable(text) -> bool:
    """Whether a line may wait for the project: a plain line, or the slash command `new` or `ask` (with or without `@bot`). Any other command is an
    act of the table (`/approve`, `/progress`...) and is never kept: a busy project refuses it, except a command of `SLOT_FREE_COMMANDS`, which takes no
    slot (`slot_free`). A brake kept behind the run it should stop is of no use."""
    text = typed_command.unaddressed(text or "")
    if not text.startswith("/"):
        return bool(text)
    return typed_command.split(text)[0] in QUEUE_COMMANDS


# The typed commands that stop work, or undo a stop (#1414): each calls no model, so its job takes no model slot and it runs while the planning agent answers.
SLOT_FREE_COMMANDS = ("cancel", "stop-task", "retry")


def slot_free(operations, text):
    """The name of the command when the line is a typed command of `SLOT_FREE_COMMANDS` as the conversation reads it (`operations.parse_chat`: a missing or
    wrong number is not one), else None. The name only labels the job."""
    parsed = operations.parse_chat((text or "").strip())
    return parsed[0] if parsed and parsed[0] in SLOT_FREE_COMMANDS else None


def not_understood(operations, text) -> bool:
    """Whether the line starts with `/` and is no command of the conversation with its arguments (#1435). Such a line is never kept and takes no model slot: its row
    calls no model, so the help it gets (runtime/ops_say.py) is sent at once, also while the planning agent answers."""
    text = (text or "").strip()
    return text.startswith("/") and operations.parse_chat(text) is None


def reason_of(error) -> str:
    """Why a configuration cannot be read, for the log: the refusal of runtime.json (a sentence about a key, never a sender: digits of eight or more are
    masked all the same, and so is what it quotes, a value of the file), else nothing."""
    text = " ".join(str(error).split())
    if not text.startswith("runtime.json "):
        return ""
    text = re.sub(r"""(['"]).*?\1""", "<value>", text)
    text = re.sub(r"(unknown key )(?!<value>).*?(?= \(known|$)", r"\1<value>", text)      # a key of the file that a sentence does not quote
    return ": " + re.sub(r"\d{8,}", "<digits>", text)[:200]


class Fatal(Exception):
    """The bridge cannot go on (the provider is not configured): the shell prints the sentence and exits 3."""


class Refused(Exception):
    """A request the bridge answers with a sentence and no operation."""


class Bridge(shell_kit.Jobs):
    Refused, NOT_ACCEPTED, NO_CARD = Refused, NOT_ACCEPTED, NO_CARD      # what messaging_attach reads of the bridge
    DROPPED = DROPPED      # what messaging_turn reads of the bridge (the rows `drop-unlisted` and `reply`)

    def __init__(self, ops_module, projects, messenger, ledger, platform: str, log=None, clock=None):
        super().__init__(ops_module, projects, log)
        try:
            natural_time.languages()      # the language tables are read and checked once, here: a table that breaks the schema stops the bridge with a sentence (NR-1)
        except ValueError as e:
            raise Fatal(f"the natural-request language tables are not valid: {e}") from None
        self.aside = aside.Aside(self, CHANNEL)      # SERVICE-STARTS: the projects that cannot be read now
        self.marks = aside.Marks(self)
        self.attach = attach.Attachments(self)
        self.notice = notice.Notices(self)      # 1c: the notice to each sender, and the line it holds
        self.wall = time.time      # the clock of the moment a line was received and of the notice's delivery (a test moves it)
        self.remind = remind.Reminders(self)
        self.publications = publish_notices.Notices(self)      # PB18: the notices of the job that publishes an approved post at its slot
        self.handovers = handover.Handovers(self)      # PB29: a week published by hand: the hand-overs at their time, and the address sent back
        self.video = video.Videos(self)      # V1d-1: a video from a messaging app
        self.messenger, self.ledger, self.platform = messenger, ledger, platform
        self.remind.drafts.clear()      # a new bridge starts with no question open: they are lost on a restart (the store of drafts is shared with the operations layer)
        self.clock = clock or shell_kit.now
        self.chosen = {}       # sender -> project id
        self.more = {}         # (project id, chat) -> the number last announced as waiting to that chat (set once the line went out)
        self.policy_noted = set()
        self.everyone = list(self.projects)   # every project given; `self.projects` is the part that is ready to serve
        self.skipped = {}                     # project id -> why it is skipped now (absent: served)
        self.config_told = set()              # (chat, configuration hash) already told that the configuration must be accepted (memory only; S12)
        self.deferred = {}                    # (project id, pending id, chat) -> when it was last logged as deferred
        self.deferred_chats = set()           # chats with a card kept for later: an update from one asks for a notice at once
        self.unread_waiting = {}              # chat -> how many skipped messages it has not been told of (memory only)
        self.unread_told = {}                 # chat -> time.monotonic() of the last line about skipped messages
        self.too_large_waiting = {}           # chat -> how many too-large messages it has not been told of (memory only)
        self.too_large_told = {}              # chat -> time.monotonic() of the last line about too-large messages
        self.monotonic = time.monotonic       # the clock of the waiting lines (a test moves it)
        self.resent = {}                      # (project id, chat, decision) -> when its card was last sent again to that chat (NR-2: at most once in RESEND_EVERY seconds)
        self.last_sent = {}                   # chat -> the id of the last message of any kind sent to it (memory only; S2, limit L64): a word decides a card only while the card is it
        self.sent_ids = {}                    # chat -> the ids of the last SENT_IDS messages sent to it (memory only): on e-mail a stop word of a research must reply to one of them
        self.last_at = {}                     # chat -> when a message last went out to it (`wall`; memory only): a line received before that was written without it (CARD-CANCEL)
        self.send_seq = {}                    # chat -> how many sends to it have started (memory only): `last_sent` is stored only by the send that started last
        self.send_lock = threading.Lock()     # guards `send_seq` and `last_sent`: the update thread and the job threads all send
        self.card_lists = {}                  # chat -> the numbered list of cards last sent: {"message_id", "at" (monotonic), "cards": [(project id, pending id, content hash)]} (memory only)
        self.named_cards = {}                 # chat -> (project id, pending id, message id) of the card last sent because the person named it (memory only): the next word decides that card also when others wait
        self.list_message = {}                # chat -> the id of the message that showed the chat a numbered list the operations layer still holds (memory only): a list is open only while it is the last message (ACEITE-37)
        self.last_message = {}                # chat -> the id of the last message sent to it (memory only): the question a draft asked is answered by a reply to it
        self.waiting = []                     # the lines kept for a busy project, oldest first (memory only): {"n", "project", "chat", "text", "since", "after"}
        self.ticket = 0
        self.queue_lock = threading.Lock()    # guards `waiting` and `ticket`
        self.turn_lock = threading.Condition()   # S41-11: the decide legs of one chat run in the order the lines came (`decide`): the number last issued and the next to run, by chat
        self.turn_taken, self.turn_next = {}, {}
        self.drain_lock = threading.Lock()    # one drain at a time, so that lines start in order
        self.scope = threading.local()        # the languages read for the update, the tick or the drain being handled on this thread (`read_once`)
        self.session_ready = None             # a listen provider: whether its session is ready (the loop sets it); no waiting line starts while it is not

    # --- the projects and their settings ---------------------------------------------------------------------

    def settings(self, project: dict):
        """The accepted settings of a project for this platform, or None when its configuration is not accepted."""
        if project["id"] in self.aside.why and not getattr(self.scope, "looking", False):
            raise self.ops.OpsError(UNREADABLE_WHY, 3)
        try:
            found = self.ops.config(project["path"])
        except Exception as e:      # whatever the store or the file raises: this project is set aside, and the others go on (SERVICE-STARTS)
            self.aside.put(project, e)
            if isinstance(e, self.ops.OpsError):
                raise
            raise self.ops.OpsError(UNREADABLE_WHY, 3) from e      # the log says where (`recheck`); no sentence of it names a file
        self.aside.back(project, found)
        if not found.get("accepted"):
            return None
        messaging = found.get("messaging") or {}
        return {"senders": list((messaging.get("senders") or {}).get(self.platform) or []), "language": found.get("language"),
                "notices": messaging.get("notices") or "text", "page_url": messaging.get("page_url"),
                "policy": found.get("channels") or {}, "profiles": found.get("policies") or {},
                "sender_profiles": (messaging.get("sender_profiles") or {}).get(self.platform) or {},
                "channel_profile": (found.get("channel_profiles") or {}).get(CHANNEL), "source_names": self.source_names(project)}

    def source_names(self, project: dict) -> dict:
        """{source id: plain name} of a project for the cards (BL5D: a phone says "3 do Gmail", not `caixa-gmail#3`); {} when the facade has none or cannot read it: presentation only."""
        try:
            read = getattr(self.ops, "source_names", None)
            names = read(project["path"]) if read else {}
            return names if isinstance(names, dict) else {}
        except Exception:      # noqa: BLE001 - a phone then shows what it showed before
            return {}

    def cfg(self, project=None, chat=None) -> dict:
        """What the phrase table reads of a project: {"language": its `language` setting}, with its `page_url` and its `text_limit` (runtime/person_text.py), read from its configuration now (an unaccepted one included: the
        sentence that says so is said in the project's language too), or {} when it cannot be read. With no project, the first project served that lists `chat`.
        Inside `read_once` (an update, a tick, a drain, and the jobs they start) a project is read once and the answer is kept until the scope ends."""
        cache = getattr(self.scope, "cache", None)
        try:
            if project is None and chat is not None:
                project = next(iter(self.projects_for(chat)), None)
            if project is None:
                return {}
            if cache is not None and project["id"] in cache:
                return cache[project["id"]]
            if project["id"] in self.aside.why:
                return (self.aside.known.get(project["id"]) or {}).get("cfg") or {}
            read = self.ops.config(project["path"])
            page_url = (read.get("messaging") or {}).get("page_url")
            found = {"language": read.get("language"), **({"page_url": page_url} if page_url else {}), **({"text_limit": read["text_limit"]} if read.get("text_limit") else {})}
            if cache is not None:
                cache[project["id"]] = found
            return found
        except Exception:      # a sentence is never held back by a configuration that cannot be read: it is said in English
            return {}

    @contextlib.contextmanager
    def read_once(self):
        """The scope inside which `cfg` reads a project's language once: the handling of one update, one tick, one drain. A job it starts keeps the languages
        read (`inherit`), so a long job says its last sentence in the language it began with."""
        if getattr(self.scope, "cache", None) is not None:
            yield
            return
        self.scope.cache = {}
        try:
            yield
        finally:
            self.scope.cache = None

    def inherit(self, call):
        """`call` as a job that sees the languages read by the thread that creates it, and the language of the fixed sentences for the person it is run for (`sentences_for`)."""
        cache = getattr(self.scope, "cache", None)
        said = phrases.current_scope()
        received = line_received.current()      # 1c: the job of a line knows when the line was received
        if cache is None and said is None and received is None:
            return call

        def run():
            self.scope.cache = cache
            try:
                with phrases.scope(said), line_received.hold(received):
                    return call()
            finally:
                self.scope.cache = None
        return run

    def sentence_name(self, chat: str, project=None):
        """The tag a profile sets for the fixed sentences said to `chat`'s sender (TT-2: `sentence_language` of the sender's profile, else of the channel's, in the ACCEPTED
        configuration), or None: then the sentences are the project's language, as they always were. With no `project`, the first served project that lists `chat`.
        Read once per scope (`read_once`). A project that cannot be read, or an unaccepted file, gives None."""
        try:
            if project is None:
                project = next(iter(self.projects_for(chat)), None)
            if project is None:
                return None
            if project["id"] in self.aside.why:
                return ((self.aside.known.get(project["id"]) or {}).get("said") or {}).get(chat)
            cache = getattr(self.scope, "cache", None)
            key = ("sentences", project["id"], chat)
            if cache is not None and key in cache:
                return cache[key]
            read = self.ops.config(project["path"])
            found = phrases.sentence_override(read, CHANNEL, self.key(chat)) if read.get("accepted") else None
            if cache is not None:
                cache[key] = found
            return found
        except Exception:      # a sentence is never held back by a configuration that cannot be read: it is said in the project's language
            return None

    def sentences_for(self, chat: str, project=None):
        """The `with` block (phrases.scope) inside which every fixed sentence is said in the language of `chat`'s sender: opened where a line or a notice is handled for one person,
        closed on every path, so that it never reaches the next line handled on the thread. Outside one, the project's language."""
        return phrases.scope(self.sentence_name(chat, project))

    def t(self, key: str, project=None, chat=None, cfg=None, **fields) -> str:
        """The sentence `key` in the project's language (runtime/phrases.py). `cfg` is the language already read (a settings dict), else it is read from
        `project`, else from the first served project that lists `chat`."""
        cfg = cfg if cfg is not None else self.cfg(project, chat)
        if "{where}" in phrases.en(key):      # a sentence that points to the page (package LIVE-2): the place is the project's page link, else the words
            return phrases.phone(key, cfg, **fields)
        return phrases.text(key, cfg, **fields)

    def key(self, sender: str) -> str:
        """The key of a sender in the policy: `<platform>:<id>` (operations.sender_key)."""
        return self.ops.operations.sender_key(self.platform, sender)

    def for_reader(self, project: dict, item: dict, key: str) -> dict:
        """The decision as the card for `key` (a sender key) is drawn: the save of a file a sender sent also says, as a boolean, whether `key` is that sender
        (`reader_sent_file`; the sender's account stays in the store, W4a). The review of a pull request that was not opened, and a review, question or acceptance that carries `notes`, also carry `said_body`,
        its text in the language of `key`: the card shows it, and its hash stays that of the stored `body` (REFUSAL-NOTE-3). Any other decision is returned as it is."""
        payload = item.get("payload") or {}
        if (item.get("kind") == "review" and isinstance(payload.get("effect"), dict)) or (item.get("kind") in ("review", "question", "acceptance") and payload.get("notes")):
            return {**item, "said_body": self.ops.pending(project["path"], pending_id=item["id"], channel=CHANNEL, sender=key)["body"]}
        if item.get("kind") == "effect" and any(line[:1] == ["CARD_MAIL_ONCE"] for line in payload.get("card") or []) and hasattr(self.ops, "card_takes_words") \
                and not self.messenger.capabilities().get("actions_need_reply"):      # there no plain line changes a card
            item = {**item, "takes_words": self.ops.card_takes_words(project["path"], item["id"], sender=key)}      # the card says so only while a line changes it
        if item.get("kind") != "effect" or item.get("effect_sender_only") is not True:
            return item
        asked = self.ops.pending(project["path"], pending_id=item["id"], reader=key)
        return {**item, "reader_sent_file": asked.get("reader_sent_file") is True}

    def wants(self, project: dict, settings: dict, item: dict, sender: str) -> bool:
        """Whether this sender is sent a card for the decision: their profile permits reading the pending decisions and, when the profile says
        `notices: actionable`, the card would offer them something to act on or answer."""
        operations = self.ops.operations
        key = self.key(sender)
        if not operations.permitted("pending", CHANNEL, settings["policy"], None, key):
            return False
        named = settings["sender_profiles"].get(sender) or settings["channel_profile"]
        if (settings["profiles"].get(named) or {}).get("notices") != "actionable":
            return True
        seen = item if item.get("kind") == "review" else self.for_reader(project, item, key)      # what a review offers does not depend on the language of its text: no read for it
        built = cards.build(project["name"], seen, self.messenger.capabilities(), settings["policy"], settings["notices"],
                            settings["page_url"], operations=operations, sender=key, cfg=settings)
        return bool(built["actionable"])

    def hears_count(self, settings: dict, sender: str):
        """The sender, when the "N more waiting" line may go to them: their profile reads what waits and sends them every notice (a count of decisions
        they are not sent a card for would tell a profile what it may not know)."""
        named = settings["sender_profiles"].get(sender) or settings["channel_profile"]
        if (settings["profiles"].get(named) or {}).get("notices") == "actionable":
            return None
        return sender if self.ops.operations.permitted("pending", CHANNEL, settings["policy"], None, self.key(sender)) else None

    def recheck(self, again=True) -> None:
        """Look at every project again: serve those with an accepted configuration that lists a sender for the platform,
        skip the others. One log line when a project's state changes, none otherwise. Without `again`, a project whose store did not answer is not asked now."""
        ready = []
        for project in self.everyone:
            if self.aside.just_waited(project) or (not again and self.aside.why.get(project["id"], ("",))[0] == "busy"):
                continue
            self.scope.looking, place = True, ""
            try:
                found = self.settings(project)
                why = NOT_ACCEPTED_WHY if found is None else (None if found["senders"] else NO_SENDER_WHY.format(platform=self.platform))
            except self.ops.OpsError as e:
                why = UNREADABLE_WHY + (reason_of(e) or f" ({self.aside.why.get(project['id'], ('fault',))[0]})")
                place = "" if e.__cause__ is None else ": " + shell_kit.trail(e.__cause__)
            finally:
                self.scope.looking = False
            if why is None:
                ready.append(project)
            if self.skipped.get(project["id"]) != why:
                if why:
                    self.log(f"skipping {project['name']}: {why}{place}")
                    self.skipped[project["id"]] = why
                else:
                    self.log(f"{project['name']} is ready: now served")
                    del self.skipped[project["id"]]
        self.projects = ready

    def projects_for(self, sender: str) -> list:
        out = []
        for project in self.projects:
            try:
                settings = self.settings(project)
            except self.ops.OpsError:
                continue
            if settings and sender in settings["senders"]:
                out.append(project)
        return out

    def config_pending(self, update: dict, sender: str, chat: str, of=None) -> None:
        """A sender whose line cannot be served because the project's configuration is not accepted is told so, once per chat and per hash of the file (S12): one plain sentence
        in the project's language, with no hash, path or command (limit L62; those are in the terminal and in the log). The line is never acted on. Who is told is read from the
        file itself (the senders it lists for this platform), the one read of an unaccepted file: the sentence says nothing of the project; a chat that is not the sender's own
        private chat, an empty update and a sender no file lists are told nothing. `of`: the id of the one project that may speak (the line is a reply to its card)."""
        if not (update.get("private") and chat == sender and ((update.get("text") or "").strip() or update.get("action") or update.get("attachments") or update.get("text_length"))):
            return
        for project in self.everyone:
            if project["id"] in self.aside.why or (of is not None and project["id"] != of):
                continue
            try:
                found = self.ops.config(project["path"])
            except Exception:      # it is set aside at the next look
                continue
            listed = ((found.get("messaging") or {}).get("senders") or {}).get(self.platform) or []
            key = (chat, found.get("sha256"))
            if found.get("accepted") or sender not in listed or key in self.config_told:
                continue
            if self.reply(chat, self.t("CONFIG_PENDING", cfg={"language": found.get("language")}), project):
                self.config_told.add(key)
            return

    def listed_in(self, project: dict, sender: str) -> bool:
        """Whether the sender is listed for this very project: a card of one project is acted on only by its senders."""
        try:
            settings = self.settings(project)
        except self.ops.OpsError:
            return False
        return bool(settings) and sender in settings["senders"]

    def project_of(self, sender: str, listed: list) -> dict:
        wanted = self.chosen.get(sender)
        return next((p for p in listed if p["id"] == wanted), listed[0])

    # --- sending ---------------------------------------------------------------------------------------------

    def deliver(self, chat: str, message: dict, guard_text: bool = False):
        """The one point where the bridge sends anything: every reply, card and file passes the filter that keeps the home folder off a phone and says its dates in the
        project's language. With `guard_text` (the error text of the operations layer: platform text that is not built from a phrase key) it also passes the net that
        keeps a command or a path of this machine off a phone (messaging_guard, limit L62). A card and a reply that quotes the person's data never do: what is quoted is
        theirs, and a card shows what is approved exactly as it is."""
        cfg = self.cfg(chat=chat)
        message = dated(scrub_message(message), cfg)
        with self.send_lock:
            seq = self.send_seq[chat] = self.send_seq.get(chat, 0) + 1
            self.last_sent[chat] = None      # while a message is on its way no card is the last one (S2: a word that comes in that moment decides nothing)
            mine = getattr(self.scope, "seqs", None)
            if mine is not None:
                mine.append(seq)
        sent = self.messenger.send(chat, guard.guard_message(message, cfg, self.guarded) if guard_text else message)
        with self.send_lock:
            if self.send_seq.get(chat) == seq:      # a send that started later decides what the last message is, whichever of the two the platform finished first
                self.last_sent[chat] = str(sent) if sent else None
            if sent:
                self.last_at[chat] = self.wall()
                self.sent_ids.setdefault(chat, []).append(str(sent))
                del self.sent_ids[chat][:-SENT_IDS]
        return sent

    def guarded(self, kinds: list) -> None:
        """What the net under the phone's sentences (messaging_guard) cut from a message: the kinds only, never the text."""
        self.log(f"a message carried {' and '.join(kinds)} of this machine; it was cut before it was sent")

    def reply(self, chat: str, text: str, project=None, guard=False, attachment=None):
        """`send_reply`, and what became of it for the question of a write that the text holds (DRAFT-ONCE): when it went out, or that it did not."""
        done = None
        try:
            done = self.send_reply(chat, text, project, guard, attachment)
            return done
        finally:
            drafts.sent(CHANNEL, self.key(chat), text, done is True, self.wall(), getattr(self.scope, "replied", None))

    def send_reply(self, chat: str, text: str, project=None, guard=False, attachment=None):
        """Send a reply. True when every piece went out, False when a send failed (logged), None when the platform deferred it
        (it cannot take a message yet: not an error, not logged, and the caller may try again). `project` names the language of the line that says there is
        no reply. `attachment` (S18) is the file the reply carries ({"name", "kind", "data"}): it goes with the last piece, from one temporary file removed when the send ends."""
        caps = self.messenger.capabilities()
        if text:
            text = phone_errors.said(phone_refusal.plain(text, self.cfg(project, chat)), self.cfg(project, chat))      # S14: an `error: ` text of the operations layer is the language's sentence on a phone (phone_errors). S10: the operations layer's own refusal (a Refused or an OpsError a path above passes on) is one plain sentence on a phone: never "error:", a command or an operation's name; any other text is as it was
        pieces = cards.split(text or self.t("NO_REPLY", project=project, chat=chat), caps["max_text"])
        for number, piece in enumerate(pieces, 1):
            message = {"text": piece, "actions": [], "link": None, "document": None}
            try:
                if attachment is not None and number == len(pieces):
                    try:
                        sent = self.deliver_file(chat, message, attachment, guard)
                        failed = getattr(sent, "document_failed", False)      # the text went out and the file did not (the provider says so)
                    except provider.MessengerError as e:
                        if e.kind == "usage":
                            sent, failed = None, True      # the provider refused the file before it sent anything: only the sentence goes (S18b: the caption promised a file)
                        elif e.kind == "timeout":
                            self.log("a reply with a file ran over the time of the send")      # the text may have gone out already: it is NOT sent again (a second copy), and the person is told about the file
                            sent, failed = None, True
                        else:
                            raise
                    if failed:      # one plain sentence, never the platform's words
                        said_last = self.deliver(chat, {"text": self.t("FS_NOT_SENT", project=project, chat=chat), "actions": [], "link": None, "document": None})
                        sent = sent or said_last
                else:
                    sent = self.deliver(chat, message, guard)
                self.last_message[chat] = str(sent) if sent else None
                self.scope.replied = str(sent) if sent else None      # this thread's own last piece, for `note_asked`: the shared dict above can be changed meanwhile by another thread's send
            except provider.MessengerError as e:
                if e.kind == "deferred":
                    return None
                self.log(f"a reply could not be sent ({e.kind})")
                return False
        return True

    def deliver_file(self, chat: str, message: dict, attachment: dict, guard_text: bool = False):
        """`deliver` with a file: the bytes are written to one temporary file (messaging_file.staged), the message carries its path, and the file is gone when the send ends,
        whatever the end. Nothing of the file is logged."""
        with sendfile.staged(attachment) as entry:
            return self.deliver(chat, dict(message, file=entry), guard_text)

    def file_to_send(self, project: dict, chat: str, attachment):
        """(file, why): the file a reply may carry NOW, and why not when it may not. The sender's profile in the configuration read at this moment must still hold `send-files` and
        `read-files`, and the file must be within what the app takes (messaging_file.refusal). `why` is "" (it goes), "read" (the right to read files is gone: nothing that was found is
        shown), "right" (the right to receive files is gone) or "limit" (the app cannot carry it)."""
        if attachment is None:
            return None, ""
        try:
            settings = self.settings(project)
            why = "read" if settings is None else sendfile.refusal(self.ops.operations, settings["policy"], self.key(chat), attachment, sendfile.limits(self.messenger.capabilities()))
        except Exception:      # noqa: BLE001 - a configuration or a provider that cannot be read sends no file
            why = "limit"
        return (attachment if not why else None), why

    def ask_yes(self, project: dict, chat: str, text: str) -> bool:
        """Send a question about a reminder with ONE button, "Yes" (NR-1), and bind it in the ledger (kind `reminder`; the ledger holds no text: the project, the chat, the
        message and the action id). False when the platform has no buttons, the text does not fit one message, or the send failed: the caller then sends the plain
        question, which is answered by a typed "yes". The tap is handled by `remind.tapped`."""
        caps = self.messenger.capabilities()
        if not (caps.get("buttons") and caps.get("max_buttons", 0) >= 1) or len(text) > int(caps.get("max_text") or 0):
            return False
        action = f"{self.ledger.next_seq()}:yes"
        try:
            sent = self.deliver(chat, {"text": text, "actions": [{"id": action, "label": phrases.text("NT_BTN_YES", self.cfg(project))}], "link": None, "document": None})
        except provider.MessengerError:
            return False
        self.last_message[chat] = str(sent) if sent else None
        try:
            self.ledger.add({"project": project["id"], "pending_id": None, "kind": "reminder", "content_sha256": "", "chat": chat, "message_id": sent, "actions": {action: "yes"},
                             "sent_at": self.clock(), "whole": True, "approvable": False, "blocked": None, "effect_word": None})
        except OSError as e:
            self.log(f"the ledger could not be written ({e.__class__.__name__})")
        return True

    def allow(self, project: dict, op: str, kind=None, sender=None) -> dict:
        """The project's accepted settings when the policy permits the operation (for this kind of decision) to THIS sender (their profile, read now),
        else Refused with the sentence the operations layer uses too."""
        if sender is None:
            raise RuntimeError("the bridge asks the policy for a sender, never for the channel alone")
        settings = self.settings(project)
        if settings is None:
            raise Refused(self.t("NOT_ACCEPTED", project=project))
        operations = self.ops.operations
        if not operations.permitted(op, CHANNEL, settings["policy"], kind, self.key(sender)):
            raise Refused(operations.not_enabled(op, CHANNEL))
        return settings

    def run_op(self, project: dict, op: str, kind=None, sender=None, allow_as=None, **args):
        """The one call path: the policy first (for the sender's profile), then the operation, as the channel `messaging` and, when it takes one,
        as that sender (the layer asks the policy again for them and records who acted). `allow_as` names the operation whose group the
        policy is asked for when it is not the one called: a typed `/ask` is a `say`, and needs the group `ask`, not `talk`."""
        self.allow(project, allow_as or op, kind, sender)         # raises when no sender is named
        row = self.ops.operations.by_name(op)
        function = getattr(self.ops, row["call"])
        if row.get("channel_arg"):
            args["channel"] = CHANNEL
            if sender is not None:
                params = inspect.signature(function).parameters.values()
                if any(p.name == "sender" for p in params):
                    args["sender"] = self.key(sender)
                elif not any(p.kind == p.VAR_KEYWORD for p in params):      # a real operation that cannot be told who acts would be asked for the channel alone: never
                    raise RuntimeError(f"the operation {op} takes no sender: the bridge does not call it")
        return function(project["path"], **args)

    def send_card(self, project: dict, settings: dict, item: dict, chat: str) -> bool:
        with self.sentences_for(chat, project):      # TT-2: a card is drawn in the language of the sender it is sent to
            return self._send_card(project, settings, item, chat)

    def _send_card(self, project: dict, settings: dict, item: dict, chat: str) -> bool:
        operations = self.ops.operations
        caps = self.messenger.capabilities()
        sender = self.key(chat)
        item = self.for_reader(project, item, sender)
        card = cards.build(project["name"], item, caps, settings["policy"], settings["notices"],
                           settings["page_url"], operations=operations, sender=sender, cfg=settings)
        watched = None
        if preview.applies(item) and card["approvable"]:
            # decision 14: the preview goes first, as a video of its own; the card offers its approval only after the provider confirmed it
            try:
                watched = preview.send(self, project, item, chat, settings)
            except provider.MessengerError as e:      # only "not-configured" is raised by it, as send_document does
                raise Fatal(e.reason) from None
            if watched is None:
                return False
            if watched == "failed":
                card = cards.build(project["name"], item, caps, settings["policy"], settings["notices"], settings["page_url"],
                                   operations=operations, delivery="failed", sender=sender, cfg=settings)
        imaged = None
        if post_image.applies(item) and card["approvable"]:
            # PB19: the post's image goes first, as a file of its own; the card offers its approval only after the provider confirmed it in this chat
            try:
                imaged = post_image.send(self, project, item, chat, settings)
            except provider.MessengerError as e:      # only "not-configured" is raised by it
                raise Fatal(e.reason) from None
            if imaged is None:
                return False
            if imaged["state"] != "sent":
                card = cards.build(project["name"], item, caps, settings["policy"], settings["notices"], settings["page_url"],
                                   operations=operations, delivery="image-failed", sender=sender, cfg=settings)
        document = card["message"]["document"]
        if document and card["gated"] and card["approvable"]:
            # An approval needs the whole text DELIVERED: the file goes first, as a message of its own, and the card with the buttons only after
            # the provider confirmed it. A file that failed (or a send that could not be told) makes a card with no approval that says so.
            state = self.send_document(project, item, chat, document, settings)
            if state is None:
                return False
            card = cards.build(project["name"], item, caps, settings["policy"], settings["notices"], settings["page_url"],
                               operations=operations, delivery=state, sender=sender, cfg=settings)
        seq = self.ledger.next_seq()
        message = dict(card["message"])
        made = {f"{seq}:{a['op']}": a["op"] for a in message["actions"]}
        message["actions"] = [{"id": f"{seq}:{a['op']}", "label": a["label"]} for a in message["actions"]]
        try:
            message_id = self.deliver(chat, message)
        except provider.MessengerError as e:
            if e.kind == "deferred":
                self.defer(project, item, chat)
                return False
            self.log(f"a card could not be sent ({e.kind})")
            if e.kind == "not-configured":
                raise Fatal(e.reason) from None
            return False
        # `whole` is recorded true only for a text that arrived: no file travelled in this message, or the provider confirmed the one that did.
        # A plain str (a provider that never said) is not a confirmation. A card sent while it was not approvable carries its file inline.
        confirmed = not message.get("document") or getattr(message_id, "document_failed", True) is False
        try:
            self.ledger.add({"project": project["id"], "pending_id": item["id"], "kind": item["kind"],
                             "content_sha256": card["content_sha256"], "chat": chat, "message_id": message_id,
                             "actions": made, "sent_at": self.clock(), "whole": bool(card.get("whole")) and confirmed and watched != "failed" and (imaged is None or imaged["state"] == "sent"),
                             "approvable": bool(card.get("approvable")), "offers": list(card.get("offers") or []), "blocked": card.get("blocked"),
                             "effect_word": item.get("effect_word"),
                             "image_sha256": imaged["sha256"] if imaged is not None and imaged["state"] == "sent" else None})
        except OSError as e:  # the card went out and the process keeps the record in memory; it is not sent again
            self.log(f"the ledger could not be written ({e.__class__.__name__})")
        return True

    def send_document(self, project: dict, item: dict, chat: str, document: dict, cfg=None):
        """The whole text of a decision as a file, before its card. "sent" when the provider confirmed the document, "failed" when it did not
        (a document that failed after the text, or a send that raised), None when the platform deferred it (nothing is recorded; it is tried
        again). A provider that cannot tell is "failed": the card is then not approvable here."""
        try:
            sent = self.deliver(chat, cards.document_message(project["name"], item, document, cfg))
        except provider.MessengerError as e:
            if e.kind == "deferred":
                self.defer(project, item, chat)
                return None
            self.log(f"the file of a card could not be sent ({e.kind})")
            if e.kind == "not-configured":
                raise Fatal(e.reason) from None
            return "failed"
        if getattr(sent, "document_failed", True) is not False:
            self.log("the file of a card was not delivered: its card has no approval")
            return "failed"
        return "sent"

    def defer(self, project: dict, item: dict, chat: str) -> None:
        """The platform cannot take this card now: keep it (nothing is recorded), remember the chat, and say so once a day."""
        self.deferred_chats.add(chat)
        key = (project["id"], item["id"], chat)
        now = time.monotonic()
        last = self.deferred.get(key)
        if last is None or now - last >= DEFERRED_LOG_EVERY:
            self.deferred[key] = now
            self.log("a card is kept for later: the platform cannot take it yet (deferred)")

    # --- notices ---------------------------------------------------------------------------------------------

    def notify_project(self, project: dict, only_chat=None, cap: int = CARDS_PER_TICK, retry_blocked: bool = False) -> int:
        """Send the cards a project's open decisions lack (to `only_chat`, or to every listed sender). Returns how many
        decisions are left over for the next tick."""
        settings = self.settings(project)
        if not settings or not settings["senders"]:
            return 0
        chats = [c for c in ([only_chat] if only_chat else settings["senders"])
                 if self.ops.operations.permitted("pending", CHANNEL, settings["policy"], None, self.key(c))]
        if not chats:
            if project["id"] not in self.policy_noted:
                self.policy_noted.add(project["id"])
                self.log("notices are off: the project's channel policy does not permit reads")
            return 0
        left = sent = 0
        for listed in self.ops.pending(project["path"])["pending"]:
            item = self.ops.pending(project["path"], pending_id=listed["id"])
            if item.get("status", "open") != "open":
                continue
            digest = cards.content_sha256(item)
            lacking = [c for c in chats if self.wants(project, settings, item, c)
                       and (not self.ledger.sent(project["id"], item["id"], digest, c) or self.outdated(project, settings, item, c, retry_blocked))]
            if not lacking:
                continue
            if sent >= cap:
                left += 1
                continue
            for chat in lacking:
                self.send_card(project, settings, item, chat)
            sent += 1
        return left

    def outdated(self, project: dict, settings: dict, item: dict, chat: str, retry_blocked: bool = False) -> bool:
        """An effect, or a plan that reaches the network, whose card was sent without an approval (the project had not granted it yet, or the notices
        carried no text) gets a new card once the policy lets this card offer one; a card that already offered it, or that still could not, is not
        sent again. A card whose file did not arrive (`blocked` "document") is not sent again either (nor one whose post image did not arrive, `blocked` "image", PB19: `/pending` tries it again, the image first): it said where to approve, and a file that
        failed once would fail on every tick (the simplest rule; a changed content is a new card anyway). The person's own /pending
        (`retry_blocked`) tries such a card again, once per request: the file first, with the same confirmation rules."""
        if not cards.gated(item):
            return False
        last = self.ledger.last_card(project["id"], item["id"], chat)
        if last is None or last.get("approvable") or (last.get("blocked") and not retry_blocked):
            return False
        built = cards.build(project["name"], self.for_reader(project, item, self.key(chat)), self.messenger.capabilities(), settings["policy"], settings["notices"],
                            settings["page_url"], operations=self.ops.operations, sender=self.key(chat), cfg=settings)
        return bool(built["approvable"])

    def tick(self) -> None:
        with self.read_once():
            self._tick()

    def tick_safely(self) -> None:
        """A tick of the loop: whatever a project or the messenger raises, the loop goes on, and the next tick tries again."""
        try:
            self.tick()
        except Fatal:
            raise
        except provider.MessengerError as e:
            self.log(f"a notice could not be sent ({e.kind})")
        except Exception as e:
            self.say_once("tick", f"the notices failed: {shell_kit.trail(e)}", type(e).__name__)
        else:
            self.unread.pop("tick", None)

    def _tick(self) -> None:
        self.recheck()
        for project in self.projects:
            try:
                left = self.notify_project(project)
                settings = self.settings(project)
            except (Fatal, provider.MessengerError):
                raise
            except Exception as e:      # this project alone has no notice in this tick
                self.say_once(("notices", project["id"]), f"a project could not be read for notices: {project['id']}: {shell_kit.trail(e)}", type(e).__name__)
                continue
            self.unread.pop(("notices", project["id"]), None)
            for chat in (self.hears_count(settings, c) for c in (settings["senders"] if settings else [])):
                if chat is None:
                    continue
                key = (project["id"], chat)
                if not left:
                    self.more.pop(key, None)
                elif self.more.get(key) != left:
                    with self.sentences_for(chat, project):
                        sent = self.reply(chat, phrases.text("MORE_LINE", settings, n=left), project)
                    if sent is not None:
                        self.more[key] = left      # a deferred line is not recorded: it is tried again at the next notice period
        self.part("sweep", self.notice.sweep)
        self.part("reminders", self.remind.deliver)
        self.part("publications", self.publications.deliver)
        self.part("hand-overs", self.handovers.deliver)      # PB29: the hand-over of each post of a week published by hand, `lead_minutes` before its slot (this tick is its timer: no scheduler job)
        self.part("skipped messages", self.notify_unread)

    def part(self, name: str, call) -> None:
        """One part of a tick: a fault in it is logged, and the parts after it still run."""
        try:
            call()
        except (Fatal, provider.MessengerError):
            raise
        except Exception as e:
            self.say_once(("tick", name), f"a part of the notices failed ({name}): {shell_kit.trail(e)}", type(e).__name__)
        else:
            self.unread.pop(("tick", name), None)

    def hearers(self) -> set:
        """The chats that may be told about a skipped or too-large message NOW: for every served project, the senders `hears_count` returns under the accepted
        settings read at this moment. A project whose settings cannot be read adds none."""
        heard = set()
        for project in self.projects:
            try:
                settings = self.settings(project)
            except self.ops.OpsError:
                continue
            for chat in (self.hears_count(settings, c) for c in (settings["senders"] if settings else [])):
                if chat is not None:
                    heard.add(chat)
        return heard

    def notify_unread(self) -> None:
        """Tell the senders who hear the count that the provider gave up a message (`UNREAD_ONE`, `UNREAD_MANY`) or set one aside for its size
        (`TOO_LARGE_ONE`, `TOO_LARGE_MANY`): two kinds, each with its own count, its own sentence and its own hour. The hearers are read first, and
        only then is the count taken from the messenger (an error while reading them loses nothing). A count is added to the chats that hear now;
        a chat that no longer hears (removed from the list, narrowed to `actionable`, no longer permitted to read) loses what it was owed, so a line
        held back for the hour is never sent to a sender the policy has since closed. A chat is told at most once in `UNREAD_EVERY` of a kind, the count carrying
        the rest; a deferred reply is tried again at the next tick, and a failed one (logged by `reply`) is tried again an hour later, never at every tick.
        Nothing of the provider's reason is used."""
        heard = self.hearers()
        for taker_name, waiting, told, one, many in (("take_unread", self.unread_waiting, self.unread_told, "UNREAD_ONE", "UNREAD_MANY"),
                                                     ("take_too_large", self.too_large_waiting, self.too_large_told, "TOO_LARGE_ONE", "TOO_LARGE_MANY")):
            taker = getattr(self.messenger, taker_name, None)      # as `session` in serve_loop: a messenger object that counts nothing has nothing to tell
            found = taker() if taker is not None else 0
            if found > 0:
                for chat in heard:
                    waiting[chat] = waiting.get(chat, 0) + found
            for chat in [c for c in waiting if c not in heard]:
                del waiting[chat]
            now = time.monotonic()
            for chat, count in list(waiting.items()):
                last = told.get(chat)
                if last is not None and now - last < UNREAD_EVERY:
                    continue
                with self.sentences_for(chat):
                    sent = self.reply(chat, self.t(one, chat=chat) if count == 1 else self.t(many, chat=chat, n=count))
                if sent is None:
                    continue
                told[chat] = now
                if sent:
                    del waiting[chat]

    # --- updates in ------------------------------------------------------------------------------------------

    def handle(self, update: dict) -> None:
        with line_received.hold(update.get("received")), self.read_once():
            self._handle(update)

    def _handle(self, update: dict) -> None:
        """One update in. The order in which it is claimed is the table `turn_order.ORDER` (stage `bridge`), dispatched by runtime/messaging_turn.py; the rows hold the conditions and the calls."""
        sender, chat = str(update.get("sender")), str(update.get("chat"))
        own = bool(update.get("private")) and chat == sender
        if own:
            self.aside.look(sender)
        listed = self.projects_for(sender) if own else []
        turn = messaging_turn.Turn(update=update, sender=sender, chat=chat, listed=listed, bridge=self)
        if own and self.aside.answer(update, sender, chat, listed, turn.record):
            return
        with self.sentences_for(sender, self.project_of(sender, listed) if listed else None):      # TT-2: the sender's `sentence_language`, for every sentence of this line
            try:
                messaging_turn.dispatch(self, turn)
            finally:
                self.scope.only = None      # what `frame` chose was for this line only

    def greets(self, project: dict, chat: str, text: str) -> bool:
        """S5: whether a help line in words ("ajuda", "what can you do") is a greeting that `say` answers with the summary of what this sender may do: the whole line is a greeting or
        a help form (runtime/greeting.py) and the sender holds `talk`. Any other sender keeps the fixed help of this app."""
        if not greeting.is_greeting(text):
            return False
        try:
            self.allow(project, "say", None, chat)
        except (Refused, self.ops.OpsError):
            return False
        return True

    # --- the OK of a plan, the question "Posso?" (D5, limits L64 and L65) ------------------------------------------------------------------------------------

    def ask_plan(self, project: dict, chat: str, said: str, plan: dict) -> None:
        """Send the question of a plan that the operations layer kept (`plan` is its {"item", "sha256", "op"}) and bind it in the ledger as a record of kind `plan-confirm`. On a
        platform with buttons, and when the text fits one message, the question carries a Yes and a No button; otherwise it is sent as text, and on a platform whose acts are replies
        (e-mail) a line says to reply yes. The record holds the project, the chat, the message, the two action ids, the plan's item, hash and operation, never a word of the question or of the
        line. The question is the last message sent (`deliver` sets it), so that a "yes" that comes next is the OK under L64's rule. A question that could not be sent or bound drops the plan: nothing
        waits for an OK the person was never shown. One that was asked before (`again`) stays: its first question is there."""
        caps = self.messenger.capabilities()
        cfg = self.cfg(project, chat)
        text = said or self.t("NO_REPLY", project=project)
        labels = plan.get("choices") or []      # mail-list-account: a question that asks for an account has one button for each option in place of Yes and No (the plain names, the last one "All")
        limit = int(caps.get("max_button_label") or 0)
        yes_no = bool(caps.get("buttons") and int(caps.get("max_buttons") or 0) >= (len(labels) or 2) and len(text) <= int(caps.get("max_text") or 0) and (not limit or all(len(label) <= limit for label in labels)))
        actions, sent = {}, None
        if yes_no:
            seq = self.ledger.next_seq()
            yes, no = f"{seq}:plan-yes", f"{seq}:plan-no"
            buttons = [{"id": f"{seq}:plan-pick-{n}", "label": label} for n, label in enumerate(labels)] or [{"id": yes, "label": phrases.text("NT_BTN_YES", cfg)}, {"id": no, "label": phrases.text("PLAN_BTN_NO", cfg)}]
            message = {"text": text, "actions": buttons, "link": None, "document": None}
            try:
                sent = self.deliver(chat, message)
            except provider.MessengerError as e:
                if e.kind != "deferred":
                    self.log(f"a question could not be sent ({e.kind})")
            actions = {button["id"]: f"pick:{n}" for n, button in enumerate(buttons)} if labels else {yes: "yes", no: "no"}
            self.last_message[chat] = str(sent) if sent else None
        else:
            if caps.get("actions_need_reply"):
                text = text + "\n" + phrases.text("PLAN_REPLY_HOW_ACCOUNT" if labels else "PLAN_REPLY_HOW_EMAIL", cfg)
            self.scope.replied = None
            if self.reply(chat, text, project) is True:
                sent = getattr(self.scope, "replied", None)
        if not sent:
            if not plan.get("again"):
                self.ops.plan_drop(project["path"], self.key(chat), plan["item"], once=True)
            return
        delivered = self.wall()
        self.plan_tell("plan_shown", project["path"], self.key(chat), plan["item"], delivered)      # LINE-ONCE-2: a no received before this is not its answer
        try:
            self.ledger.add({"project": project["id"], "pending_id": None, "delivered": delivered, "kind": "plan-confirm", "content_sha256": "", "chat": chat, "message_id": str(sent), "actions": actions,
                             "sent_at": self.clock(), "whole": True, "approvable": False, "blocked": None, "effect_word": None,
                             "plan_item": plan["item"], "plan_sha256": plan["sha256"], "plan_op": plan["op"], **({"plan_picks": len(labels)} if labels else {})})      # the number of options only: no label and no source id in the ledger
        except OSError as e:
            self.log(f"the ledger could not be written ({e.__class__.__name__})")
            if not plan.get("again"):
                self.ops.plan_drop(project["path"], self.key(chat), plan["item"], once=True)

    def plan_tell(self, name: str, *args):
        """A call of the operations layer about a plan; None for an operations object that has no such entry (a test's)."""
        found = getattr(self.ops, name, None)
        return None if found is None else found(*args)

    def plan_decide(self, target: dict, chat: str, rec: dict, word: str, said: str, last=None) -> None:
        """The decision on a plan's question once the OK or the refusal was read (a word under L64's rule, or a button): "no" drops the sender's plan; "yes" starts the confirmed call as a job
        labelled with the plan's operation (a read that calls no model takes no model slot; research and ask take it, and a busy project answers `STILL_WORKING`), but only while the
        plan that is live is the one this question was drawn for (its item AND its hash); the operations layer takes it once and asks the policy again. With `last` (the id of the message the word
        was read against: a word with no reply) a yes reads the last message again, the last thing before it starts (`still_last`, L64H): another message sent since says `PLAN_NOT_LAST` and the plan waits. While a newer line of the sender is read, a yes is answered `PLAN_READING` and decides nothing."""
        key = self.key(chat)
        try:
            live = self.ops.plan_live(target["path"], key)
        except self.ops.OpsError:
            live = None
        current = live is not None and live["item"] == rec.get("plan_item") and live["sha256"] == rec.get("plan_sha256")
        if word == "no":
            dropped = current and self.ops.plan_drop(target["path"], key, live["item"])      # the plan THIS question was drawn for; a newer plan of the sender (an older question's No) is left to its own question
            self.reply(chat, self.t("PLAN_DROPPED" if dropped else "PLAN_GONE", project=target), target)      # "I did nothing" only of a plan that waited: one that ran, or was replaced, is closed
            return
        if not current:
            self.reply(chat, self.t("PLAN_GONE", project=target), target)
            return
        if live.get("reading"):      # LINE-ONCE-2: a newer line of the sender is being read, and may change the plan: no OK is taken until it was; the operations layer refuses it too
            self.reply(chat, self.t("PLAN_READING", project=target), target)
            return
        if last is not None and not self.still_last(chat, last):
            self.reply(chat, self.t("PLAN_NOT_LAST_ACCOUNT" if rec.get("plan_picks") else "PLAN_NOT_LAST", project=target), target)      # the plan waits; the person replies to the question, or asks again
            return
        if rec.get("plan_picks") and word == "yes":
            self.ask_plan(target, chat, live.get("question") or "", {**live, "again": True})      # a yes names no account: the question again, with its buttons; nothing is read
            return
        pick = {"choice": int(word[5:])} if word.startswith("pick:") else {}      # the option the person chose; `take` checks it against the plan's options
        ok = {"item": rec["plan_item"], "sha256": rec["plan_sha256"], **pick}
        if getattr(self.ops, "plan_accept", None) is not None:
            token = self.ops.plan_accept(target["path"], key, ok)      # LINE-ONCE-2: from here on a newer line takes nothing from this OK
            if token is None:      # a line, or another OK, came between the look above and now
                self.reply(chat, self.t("PLAN_READING" if self.ops.plan_live(target["path"], key) else "PLAN_GONE", project=target), target)
                return
            ok["accepted"] = token
        started = False
        try:
            started = self.start(target, chat, rec["plan_op"], self.line(target, chat, said, None, plan_ok=ok, allow_as=rec["plan_op"]))
        finally:
            if not started:
                self.plan_tell("plan_give_back", ok)

    queueable = staticmethod(queueable)      # for the rows of runtime/messaging_turn.py

    # --- what was open when a line arrived (LINE-ONCE-2) ---------------------------------------------------------------------------------------------

    def arrived(self, project: dict, chat: str, text: str):
        """The moment of a line that goes to `say`, or that a model reads for a card or a write: what was open when it ARRIVED (`ops_turn.line_arrived`). It is taken once, on the thread that handles the
        update, and goes with the line through its legs, the queue and every try. The plan that waited is closed until the line was read. None for an operations object that has no such entry (a
        test's), and when even the closing failed: the line is answered all the same."""
        found = getattr(self.ops, "line_arrived", None)
        if found is None:
            return None
        try:
            return found(project["path"], self.key(chat), text, **{name: value for name in ("of_card", "only") if (value := getattr(self.scope, name, None))})
        except Exception as e:      # noqa: BLE001  (whatever it is, it never stops the line)
            self.log(f"what waited when a line came could not be read ({e.__class__.__name__})")
            return None

    def settled(self, moment, keep: bool = False) -> None:
        """The line is done; `keep`: it said nothing of the plan, which is open again. Nothing for a line that was settled before (`say` does it for each line it reads)."""
        if moment is not None:
            self.ops.line_settled(moment, keep)

    def ended(self, project: dict, moment) -> str:
        """For a line that waits, is refused or is lost: its plan ends, and this is what the reply adds, once for each line: the sentence that the older question no longer waits, or nothing."""
        return self.t("PLAN_ENDED", project=project) if moment is not None and self.ops.line_ended(moment) else ""

    def refuse(self, project: dict, chat: str, said: str, moment, guard: bool = False) -> None:
        """Say why the line is not answered, and that the older question no longer waits when the line ended it (a message of its own beside a text that the guard may replace)."""
        note = self.ended(project, moment)
        self.reply(chat, said if guard or not note else f"{said} {note}", project, **({"guard": True} if guard else {}))
        if guard and note:
            self.reply(chat, note, project)

    def lost(self, project: dict, chat: str, moment) -> None:
        """A line that a fault lost before it was answered: the person is told that the older question no longer waits, when the line ended it."""
        note = self.ended(project, moment)
        if note:
            self.reply(chat, note, project)

    def plan_tapped(self, project: dict, chat: str, rec: dict, word: str) -> None:
        """A tap on the Yes or No button of a question: the same decision as the word (`plan_decide`); a button names its message, so it needs no last-message rule. The checks of `tapped`
        (the record is this chat's, the sender is listed) came before."""
        self.plan_decide(project, chat, rec, word, phrases.text("NT_BTN_YES", self.cfg(project, chat)) if word == "yes" or word.startswith("pick:") else "")

    def unseen(self, project: dict, error: Exception) -> None:
        """What waits in one project could not be read while a word was weighed: it is logged by its place, once while it repeats, and the other projects are still read."""
        self.say_once(("waits", project["id"]), f"what waits in a project could not be read: {project['id']}: {shell_kit.trail(error)}", type(error).__name__)

    def plan_waits(self, listed: list, chat: str) -> bool:
        """Whether a question of a plan whose plan still waits (live: inside its 600 s and neither taken nor dropped) has been sent to this chat (D5, the two-question guard of L64): then a bare word
        on a decision card decides nothing, because it may be meant for either. No "before the card" condition: `last_sent` follows the order sends START and a ledger record is added when its send
        RETURNS, so two threads can record the card first and the question after it; a question sent after the card is the last message and the kind `plan-confirm` takes the word before it gets here."""
        with self.ledger.lock:
            records = [dict(c) for c in self.ledger.data["cards"] if self.ledger._mine(c) and c.get("chat") == chat and c.get("kind") == "plan-confirm"]
        for rec in records:
            target = next((p for p in listed if p["id"] == rec.get("project")), None)
            if target is None:
                continue
            try:
                live = self.ops.plan_live(target["path"], self.key(chat))
            except Exception as e:      # noqa: BLE001 - that project's question is not seen; the others are
                self.unseen(target, e)
                continue
            if live is not None and live["item"] == rec.get("plan_item"):
                return True
        return False

    # --- words that decide a card (S2, limit L64) ---------------------------------------------------------------------------

    @staticmethod
    def offers(card: dict) -> set:
        """The acts a ledger record says its card offered, among approve and reject: `approve` when it was `approvable`, and the acts listed in `offers` (a card made since S2) or
        behind a button (`actions`)."""
        acts = set(card.get("offers") or []) | set((card.get("actions") or {}).values())
        if card.get("approvable") is True:
            acts.add("approve")
        return acts & {"approve", "reject"}

    def word_cards(self, listed: list, chat: str, every: bool = False) -> list:
        """[(project, record, decision)], oldest first, of the decision cards of this chat that a word could decide: the newest ledger record of each decision that is open now,
        sent whole, offering approve or reject, in a project that lists the sender. A question, a reminder and a file are not decision cards. With `every`, also the cards that take no word."""
        with self.ledger.lock:
            records = [dict(c) for c in self.ledger.data["cards"] if self.ledger._mine(c) and c.get("chat") == chat]
        newest = {}
        for rec in records:
            if rec.get("kind") in NOT_DECISION or rec.get("pending_id") is None or not rec.get("message_id"):
                continue
            key = (rec["project"], rec["pending_id"])
            newest.pop(key, None)
            newest[key] = rec
        found = []
        for rec in newest.values():
            project = next((p for p in listed if p["id"] == rec["project"]), None)
            if project is None or not every and (rec.get("whole") is not True or not self.offers(rec)):
                continue
            try:
                item = self.ops.pending(project["path"], pending_id=rec["pending_id"])
            except Exception as e:      # noqa: BLE001
                self.unseen(project, e)
                continue
            if item.get("status", "open") == "open":
                found.append((project, rec, item))
        return found

    def word_last(self, listed: list, chat: str, word: dict, last: str) -> bool:
        """A card word (`card_words.card_word`) on a line that replies to nothing, on a platform with buttons, while `last` is the id of the chat's last message (the kind `decision-card-word` of
        runtime/messaging_turn.py read the line, the word and the envelope, and took `last` from `last_sent`): True when it was taken (it decided a card, or sent the list of cards, or said it approves one
        at a time), False when the line is not for the cards and goes on as it always did. Every condition of L64 that this method checks is checked again by `word_act` against the ledger and the decision as
        they are now."""
        found = self.word_cards(listed, chat)
        shown = self.card_lists.get(chat)
        if shown and shown["message_id"] == last and self.monotonic() - shown["at"] < LIST_SECONDS:
            return self.word_on_list(chat, word, found, shown)
        newest = next((c for c in found if str(c[1]["message_id"]) == last), None)
        if newest is None:
            return False      # the last message is not a card a word could decide
        if self.plan_waits(listed, chat):
            self.reply(chat, self.t("PLAN_TWO_OPEN", project=newest[0]), newest[0])      # D5, L64: a "Posso?" still waits and a card came after it: a bare word may be meant for either, so it decides neither (a reply names the message it means)
            return True
        if word["all"] and word["op"] == "approve":
            self.keep_cards(chat, self.t("WORD_ONE_AT_A_TIME", project=newest[0]), newest[0])
        elif len(found) > 1 and not (word["n"] is None and not word["all"] and self.named_cards.get(chat) == (newest[0]["id"], newest[1]["pending_id"], newest[1]["message_id"])):
            self.send_list(chat, found)
        elif word["n"] is not None:
            return False      # a position chooses from the list only
        else:
            return self.word_act(newest[0], chat, newest[1], word["op"], last=last) or False
        return True

    def question_waits(self, listed: list, chat: str, but=None) -> bool:
        """Whether the card of a question, still open, was sent to this chat: a bare word may be its answer, and the operations layer reads it next (ACEITE-37). `but`: a question (its project's id, its number) that is not looked at."""
        with self.ledger.lock:
            records = [dict(c) for c in self.ledger.data["cards"] if self.ledger._mine(c) and c.get("chat") == chat and c.get("kind") == "question" and c.get("pending_id") is not None]
        for rec in records:
            target = next((p for p in listed if p["id"] == rec.get("project")), None)
            if target is None or (rec["project"], rec["pending_id"]) == but:
                continue
            try:
                if self.ops.pending(target["path"], pending_id=rec["pending_id"]).get("status", "open") == "open":
                    return True
            except Exception as e:      # noqa: BLE001
                self.unseen(target, e)
        return False

    def asks_last(self, listed: list, chat: str, last) -> bool:
        """Whether the last message sent to this chat is a question that waits for the line, so that a bare word may be its answer and brings no card back (ACEITE-37, limit L64). It is known from
        the ledger, never from the text of a message: the record of the last message is a file card (kind `attachment`: "what do I do with it?"; a router question's card, kind `question`, is read by
        `question_waits`, and a plan's question by `plan_waits`), or the operations layer says a numbered list of events or of files, the question "which one?", is the last thing it said to this sender
        (`list_waits`) and the bridge sent that list as the chat's last message (`note_list`, `list_message`). A reminder that was delivered, a greeting and any other plain sentence are no question."""
        rec = self.ledger.by_message(chat, last) if last else None
        if rec is not None and rec.get("kind") == "attachment":
            return True
        return bool(last) and self.list_message.get(chat) == last and self.list_waits(listed, chat)      # the list is open only while it is the last message: a reminder delivered after it, or any later message, closes it

    def note_list(self, project: dict, chat: str) -> None:
        """After the reply to a line was sent: remember the id of the last message when the operations layer holds a numbered list it showed in it, else forget (ACEITE-37). `asks_last` is true only
        while that message is still the last one."""
        mark = self.last_sent.get(chat) if self.list_waits([project], chat) else None
        if mark:
            self.list_message[chat] = mark
        else:
            self.list_message.pop(chat, None)

    def list_waits(self, listed: list, chat: str) -> bool:
        """Whether the operations layer holds a numbered list it showed this sender that the next line may answer (a list of events: "which one do you want to cancel?"; a list of files). An operations
        object without the read (a test's) has none."""
        found = getattr(self.ops, "list_waits", None)
        if found is None:
            return False
        for target in listed:
            try:
                if found(target["path"], self.key(chat)):
                    return True
            except self.ops.OpsError:
                continue
        return False

    def word_again(self, listed: list, chat: str, word: dict, last) -> bool:
        """A card word with no reply that `word_last` did not take (the kind `decision-card-again`, ACEITE-37, limit L64). It decides nothing: one open card is sent again, with a new message id, new
        buttons and the hash of the decision as it is now, and stays the last message, so that its button or the next word decides it; several get the numbered list. False, and the line goes on as
        it always did, for a position, no open card, a card that IS the last message, a plan that waits (the row `plan-bare-word` answers), an open question (a router question, a file card that is the last message, a numbered list of events or of files that waits and is still the last message), and an act the one card does not offer."""
        if word["n"] is not None:
            return False
        found = self.word_cards(listed, chat)
        if not found or (last and any(str(c[1]["message_id"]) == last for c in found)):
            return False
        if self.plan_waits(listed, chat) or self.question_waits(listed, chat) or self.asks_last(listed, chat, last):
            return False
        if len(found) > 1:
            self.send_list(chat, found)
            return True
        project, card, _ = found[0]
        if word["op"] not in self.offers(card):
            return False
        if self.resend(project, chat, card["pending_id"], force=True):
            self.keep_cards(chat, self.t("WORD_CARD_AGAIN", project=project), project)
        else:
            self.reply(chat, self.t("NAT_DECISION_NO_CARD", project=project), project)
        return True

    # --- the project the lines go to, said in words (S20) -----------------------------------------------------------------------

    def typed_line(self, project: dict, chat: str, typed: str) -> None:
        """The typed line that a command in words stands for (S20), done for THIS line's project and chat, as the typed line is: `/reject`, `/release`, `/add`, `/discard`, `/pending`. It is
        not read again as a new update (that would choose the project again and meet the reminders' questions again, and a `/project X` said meanwhile would move the act): the
        kind is dispatched here. A platform whose acts are replies (e-mail) needs the reply to the card, which a line in words is not."""
        intent = inbound.parse({"text": typed})
        kind = intent["kind"]
        if kind in ("reject", "release"):
            if self.messenger.capabilities().get("actions_need_reply"):
                self.reply(chat, self.t("REPLY_TO_CARD", project=project), project)
                return
            self.act(project, chat, kind, intent["id"], note=intent.get("note"))
        elif kind in ("add", "discard"):
            self.attach.typed(project, chat, kind, intent["id"])
        elif kind == "pending":
            self.listing(project, chat)
        else:
            self.log("a typed line handed over by the operations layer was not one the bridge answers itself")

    def project_line(self, intent: dict, kind: str, listed: list, sender: str, chat: str) -> bool:
        """A plain line that is, whole, a form of runtime/command_words.py ("muda para o projeto northwind", "which project am I using"): True when it was taken, and then it did what the
        typed `/project [name]` does (`choose`: the same projects, the same sentences). The name is looked for among the projects THIS sender is listed in; a name that is none gets the
        typed command's "No such project" when the lead can only mean a switch, and a lead that may begin another request (`weak`) is a form only for a name that is a project of the sender."""
        if kind != "text":
            return False
        found = command_words.project(intent.get("text") or "")
        if found is None:
            return False
        name = found["name"]
        if name:
            exact = command_words.resolve(name, [(p["name"], p["id"]) for p in listed])
            if exact is not None:
                name = exact
            elif found["weak"] or len(name.split()) > 3:
                return False
        self.choose(sender, chat, listed, name)
        return True

    # --- words that change a waiting card (S13, limits L55 and L64) -------------------------------------------------------------

    def waiting_card(self, project: dict, chat: str):
        """The number of the decision card that is the LAST message sent to this chat, for a plain line that may ask about it (ANY-QUESTION), else None: `revise_waiting`'s own conditions read again at the
        moment the line runs. None on a platform whose acts are replies (e-mail; limit L64), when the last message is not a decision card of this project sent whole to this chat, when it is not open,
        or when its content is no longer the card's hash. Nothing is sent or written."""
        try:
            if self.messenger.capabilities().get("actions_need_reply"):
                return None
            last = self.last_sent.get(chat)
            rec = self.ledger.by_message(chat, last) if last else None
            if (rec is None or rec.get("project") != project["id"] or rec.get("kind") in NOT_DECISION or rec.get("pending_id") is None
                    or rec.get("whole") is not True or rec.get("chat") != chat):
                return None
            item = self.ops.pending(project["path"], pending_id=rec["pending_id"])
            if cards.content_sha256(item) != rec["content_sha256"] or item.get("status", "open") != "open":
                return None
            return rec["pending_id"]
        except Exception:      # noqa: BLE001 - nothing of the fault is kept: no card is in view
            return None

    def note_age(self, project: dict, pending_id: int, chat: str):
        """How many seconds ago a note was asked on the card of a decision, or None: never asked, over NOTE_ASKED_S ago, or
        another card was sent to the chat since."""
        when = self.ledger.note_asked(project["id"], pending_id, chat)
        if not isinstance(when, str):
            return None
        try:
            age = (datetime.datetime.fromisoformat(self.clock()) - datetime.datetime.fromisoformat(when)).total_seconds()
        except (TypeError, ValueError):
            return None
        return max(0, int(age)) if age < NOTE_ASKED_S else None

    def revise_waiting(self, card, replied, text: str, kind: str, listed: list, chat: str, earlier=None) -> bool:
        """A plain line that changes a word of the card that waits ("after Regards, put my name", "muda para as 10h"): True when it was taken. The kind `decision-card-revise` of
        runtime/messaging_turn.py read the line (a plain line, no command, no forward, not on a platform whose acts are replies) and found the record `card` of the message it is about: the one the line
        replies to (`replied`) or, with no reply, the chat's LAST message. It is a card to change when it is a decision card of this chat sent whole, still open and unchanged (its hash is the card's),
        in a project that lists the sender. A line that is a word that decides a card went before (`word_last`). What the line is for that card is the operations layer's (`card_revise_check`): None goes
        on as it always did, a card of a write that cannot be changed by words gets one sentence, and the change itself runs in a job (it calls a model) and ends in the new card or one plain sentence.
        For an e-mail card the layer answers "mail" for any line that code does not own, so `earlier` (the rows of the bridge that code owns and that stand after this one) is asked first, and the
        job waits its turn behind the chat's earlier lines, as `decide` does."""
        project = next((p for p in listed if card and p["id"] == card["project"]), None)
        if card is None or project is None or card.get("kind") in NOT_DECISION or card.get("pending_id") is None or card.get("whole") is not True or card.get("chat") != chat:
            return False
        checker = getattr(self.ops, "card_revise_check", None)          # an operations object without it (a test's) has nothing to change
        if checker is None:
            return False
        try:
            item = self.ops.pending(project["path"], pending_id=card["pending_id"])
            if cards.content_sha256(item) != card["content_sha256"] or (item.get("status", "open") != "open" and not (isinstance(replied, str) and replied)):
                return False      # a card that is not open is asked about only when the line replies to it (the layer says whether a revision replaced it)
            # after a bare no to the week's topics the bridge asked what to change: the next line about that card may be the note, once
            age = self.note_age(project, card["pending_id"], chat)
            found = checker(project["path"], card["pending_id"], card["content_sha256"], text, channel=CHANNEL, sender=self.key(chat),
                            **({} if age is None else {"asked": age}))
            if age is not None and found != "topics":      # a line code takes as its own spends the question
                self.ledger.ask_note(project["id"], card["pending_id"], chat, None)
        except self.ops.OpsError:
            return False
        if found == "sentence":
            self.keep_cards(chat, self.t("RV_NOT_REVISABLE", project=project), project)
            return True
        if found == "replaced":
            self.reply(chat, self.t("RV_REPLACED", project=project), project)
            return True
        if found is None:
            return False
        if found == "mail" and earlier is not None and earlier():
            return True
        try:
            closed = self.closed_state(project, chat)
            told = None if closed is not None else self.notice_state(project, chat, text, card=True)
        except self.ops.OpsError as e:
            self.oops(chat, e, project)
            return True
        if closed is not None:          # 1b: the change of a waiting card is refused here: the sentence, then the card again as the last message
            self.reply(chat, self.t(closed, project=project), project)
            self.resend(project, chat, card["pending_id"], force=True)
            return True
        if told == "due":          # 1c: the sender was not told: the line waits, and no model reads it
            self.notice.hold(project, chat, text, card=card)
            return True
        if told == "told":
            self.notice.read_normally(project, chat)
        moment = self.arrived(project, chat, text)
        to_card = card if getattr(self.scope, "of_card", None) else None

        mail = found == "mail"
        waiting = self.waiting_card(project, chat) if mail else None      # read now: an acknowledgement sent while the model reads the line would hide the card from a line that goes on

        def revise():
            with self.about_card(to_card):
                self.revise_now(project, chat, card, text, kind, moment, *((True, waiting) if mail else ()))
        if not mail:
            self.start(project, chat, "event-create", revise, moment)          # the label of a row that takes no model slot: the model here is the daily route's
            return True
        number, call = self.in_turn(chat, revise)
        started = False
        try:
            started = self.start(project, chat, "event-create", call, moment)
        finally:
            if not started:      # a job that does not start leaves no number behind: the lines after it must not wait for it
                self.turn_passed(chat, number)
        return True

    def revise_now(self, project: dict, chat: str, card: dict, text: str, kind: str, moment=None, mail: bool = False, waiting=None) -> None:
        """The body of the job of `revise_waiting`: the change, then the new card (sent as every card is) after one sentence, or one plain sentence and the old card still open; a line
        that proved not to be a change goes on as it would have (a write form to its family, any other line to the conversation). A plan that waited stays when the line was the card's, and ends when the line could not be read."""
        try:
            self._revise_now(project, chat, card, text, kind, moment, mail, waiting)
        except Exception:
            self.lost(project, chat, moment)
            raise
        finally:
            self.settled(moment)

    def _revise_now(self, project: dict, chat: str, card: dict, text: str, kind: str, moment, mail: bool = False, waiting=None) -> None:
        shown = acked = None
        try:
            try:
                shown = indicator.Typing(self.messenger).begin(chat, text)
            except Exception:      # never a lost reply
                shown = None
            acked = self.ack_begin(project, chat, text)      # the acknowledgement starts with the card call, not with the plain call that may follow it: the card call is a model call too
            age = self.note_age(project, card["pending_id"], chat)
            asked = {} if age is None else {"asked": age}
            self.ledger.ask_note(project["id"], card["pending_id"], chat, None)      # spent as it is read
            result = self.ops.card_revise(project["path"], card["pending_id"], card["content_sha256"], text, channel=CHANNEL, sender=self.key(chat), **asked)
        except self.ops.OpsError:
            result = {"say": self.t("RV_FAILED", project=project), "resend": None, "unread": True}
        finally:
            if shown is not None:
                shown.stop()
            self.ack_end(acked)
        if result.get("unread"):      # nobody read the line: it may have been about the plan, which ends (LINE-ONCE-2)
            result = {**result, "say": " ".join(filter(None, (result.get("say"), self.ended(project, moment))))}
        elif not result.get("pass"):
            self.settled(moment, keep=True)      # the line was the card's
        if result.get("notice"):          # 1c: the lock behind the two places: the card call was not made
            self.notice.hold(project, chat, text, card=card)
            return
        if result.get("cancel"):      # the line cancels what the card belongs to: as a no or a cancel replied to a card does, with its question
            self.card_cancel([project], chat, card, text)
            return
        if result.get("pass"):
            if kind == "natural":
                self.write_now(project, chat, text, moment=moment)
            elif result.get("decide") or mail:
                self.line(project, chat, text, None, decide=True, moment=moment, waiting=waiting)()      # a line code owns (a reminder, a bare time, a write in words) and any line that was not a change of an e-mail card go on as they went before the card call: the first leg of a plain line, which takes no model slot, in this job so that the acknowledgement is not sent twice
            else:
                self.line(project, chat, text, None, moment=moment)()
            return
        if result.get("say"):
            self.reply(chat, result["say"], project)
        if result.get("resend") is not None and not self.resend(project, chat, result["resend"], force=True):          # the old card, sent once more after a sentence, is the last message again
            self.reply(chat, self.t("NW_CARD_NOT_SENT", project=project, pending=result["resend"]), project)
        elif result.get("ask_note"):      # nobody read the line: the question stands on the card just sent
            self.ledger.ask_note(project["id"], result["resend"], chat, self.clock())

    def word_reply(self, listed: list, chat: str, word: dict, card) -> bool:
        """A word sent as a reply to a message: it decides THAT card when the message is a decision card of this chat (it need not be the last message: the reply names it). `card` is the ledger's
        record of the message the line replies to, or None when there is none (the turn read it, once, for every kind: runtime/messaging_turn.py `Turn.replied_record`)."""
        project = next((p for p in listed if card and p["id"] == card["project"]), None)
        if card is None or project is None or card.get("kind") in NOT_DECISION or card.get("pending_id") is None:
            return False
        if word["all"] and word["op"] == "approve":
            self.keep_cards(chat, self.t("WORD_ONE_AT_A_TIME", project=project), project)
            return True
        if word["all"] or word["n"] is not None:
            return False
        return self.word_act(project, chat, card, word["op"])

    def card_cancel(self, listed: list, chat: str, card: dict, text: str) -> bool:
        """A no or a cancel sent as a reply to `card`, which no kind of the frame took (CARD-CANCEL): the request of an open decision is cancelled as a cancel in words is (the sender's right to cancel, then "Shall I go
        ahead?": `ops_turn.card_cancel`); a decision or a question that is closed, and a card with nothing to cancel, are said so. A card of a project that does not list the sender gets no answer and is made nowhere.
        False, with nothing said, for the question of the plan that waits now."""
        project = next((p for p in listed if p["id"] == card["project"]), None)
        if project is None:
            self.log(DROPPED)      # the card's project does not list the sender (any more): nothing is made, here or in another project
            return True
        try:
            if card.get("kind") == "plan-confirm" and (self.ops.plan_live(project["path"], self.key(chat)) or {}).get("item") == card.get("plan_item"):
                return False      # the question of the plan that waits is not closed: the line is read with that plan, as any line sent as a reply to it
            if card.get("pending_id") is None:
                self.reply(chat, self.t("PLAN_GONE" if card.get("kind") in ("reminder", "plan-confirm") else "CARD_NO_CANCEL", project=project), project)
                return True
            item = self.ops.pending(project["path"], pending_id=card["pending_id"])
            if item.get("status", "open") != "open":
                self.reply(chat, self.t(self.closed_card_key(project, item), project=project), project)
                return True
            done = self.ops.card_cancel(project["path"], self.key(chat), item["task_id"], text)
        except self.ops.OpsError as e:
            self.oops(chat, e, project)
            return True
        if done.get("plan_confirm"):
            self.ask_plan(project, chat, done["reply"], done["plan_confirm"])
        else:
            self.reply(chat, self.command_sentence(project, done.get("typed") or "", done["reply"]), project, guard=True)
        return True

    def asked(self, listed: list, chat: str) -> dict:
        """{(what, the project): the id of its message} of what waits for this sender in the operations layer (`asked_open`): "draft" (one for the person, project None), "plan" and "router"."""
        found, waits = getattr(self.ops, "asked_open", None), {}
        for target in listed if found is not None else ():
            try:
                mine = found(target["path"], self.key(chat))
            except Exception as e:      # noqa: BLE001
                self.unseen(target, e)
                continue
            for name, of in mine.items():
                waits[(name, None if name == "draft" else target["id"])] = of
        return waits

    def asks(self, listed: list, chat: str, record, message: str) -> bool:
        """Whether the message a line replies to (`record`: the ledger's, when it holds one) asks the person something."""
        return (record or {}).get("kind") in ("plan-confirm", "question") or str(self.asked(listed, chat).get(("draft", None))) == message

    def one_question(self, turn):
        """The one question a bare word acts on (CARD-CANCEL, limit L64). None: read as it always was, since nothing of the person's own waits (a question about a reminder or a write, a plan, the
        router's question), or a plan alone does (its word has its own rules, L65). "notice": the notice of the conversation is the last message, so the word is the notice's answer or nobody's. "alone": one question waits and no card: the same, but the stop of
        a search gives way to it. More wait: the one that is the chat's LAST message ("draft", "plan", "router"), or the message the line replies to; else "none", and nothing is done (`TWO_WAIT`). A card
        never takes the word while such a question waits, and a word received before the last message went out acts on nothing."""
        chat, replied = turn.chat, turn.update.get("reply_to")
        waits = self.asked(turn.listed, chat)
        if not waits:
            return None
        newest = (turn.last_record or {}).get("kind")      # the kind of the ledger's record of the chat's last message
        if not replied and not turn.email and newest == "conversation-notice":
            return "notice"
        with self.ledger.lock:
            records = [dict(c) for c in self.ledger.data["cards"] if self.ledger._mine(c) and c.get("chat") == chat]
        asks = {("plan", c["project"], c.get("plan_item")) if c.get("kind") == "plan-confirm" else ("router", c["project"], c.get("pending_id")): c.get("message_id") for c in records if c.get("kind") in ("plan-confirm", "question")}
        last = self.last_sent.get(chat)
        if len(waits) == 1:
            (name, where), of = next(iter(waits.items()))
            if name == "plan":
                return None
            own = str(of if name == "draft" else asks.get((name, where, of)))
            closed = newest not in (None, "reminder", "handover") and str(last) != own      # the last message asked something else, closed elsewhere since: the word was not said to this question
            if turn.email or not (self.word_cards(turn.listed, chat, every=True) or self.question_waits(turn.listed, chat, but=(where, of)) or self.asks_last(turn.listed, chat, last) or closed):
                return "alone"
        received = turn.update.get("received")
        if not replied and type(received) in (int, float) and received <= self.last_at.get(chat, received - 1):
            return "none"
        shown = replied or last
        for (name, where), of in waits.items():
            if shown and str(shown) == str(of if name == "draft" else asks.get((name, where, of))):
                return "none" if name == "plan" and turn.email or name == "router" and where != turn.project["id"] else name
        return "none"

    @contextlib.contextmanager
    def about_card(self, card):
        """`say` for a line that is a reply to `card` (None: it is not): what was open when it came is not offered the line, and waits (`arrived`), but for the plan whose own question the card is."""
        self.scope.of_card = None if card is None else card.get("plan_item") or True
        try:
            with contextlib.nullcontext() if card is None else line_received.reply_to_card():
                yield
        finally:
            self.scope.of_card = None

    def noted_review(self, card: dict) -> bool:
        """Whether the ledger's card is of a review that says "answer here" (ops.refusal_note.asks), so that a reply to it answers it."""
        target = next((p for p in self.projects if p["id"] == card["project"]), None)
        if target is None or card.get("kind") != "review":
            return False
        try:
            return self.ops.refusal_note.asks(self.ops.pending(target["path"], pending_id=card["pending_id"]))
        except self.ops.OpsError:
            return False

    def word_on_list(self, chat: str, word: dict, found: list, shown: dict) -> bool:
        """The line came while the numbered list is the last message: a position decides that card; "all" is rejected for each card of the list and never approved; anything
        else, or a list that is no longer true (a card closed or changed), sends the list again (one card left: that card again)."""
        by_key = {(p["id"], r["pending_id"]): (p, r, i) for p, r, i in found}
        named = [by_key.get((pid, number)) for pid, number, _ in shown["cards"]]
        if any(n is None or n[1]["content_sha256"] != sha for n, (_, _, sha) in zip(named, shown["cards"])):
            if len(found) > 1:
                self.send_list(chat, found)
            elif found:
                self.resend(found[0][0], chat, found[0][1]["pending_id"], force=True)      # forced: a card sent again less than RESEND_EVERY ago (`word_again`) would make a plain resend return True with nothing sent, and the person silence (ACEITE-37)
            else:
                return False
            return True
        if word["all"] and word["op"] == "approve":
            self.keep_cards(chat, self.t("WORD_ONE_AT_A_TIME", project=named[0][0]), named[0][0])
        elif word["all"]:
            if not self.still_last(chat, shown["message_id"]):      # once, before the loop: each reject replies, and that reply is itself the last message (L64H)
                self.send_list(chat, found)
                return True
            for number, (project, card, _) in enumerate(named, 1):
                self.word_act(project, chat, card, "reject", place=(number, shown["names"][number - 1]))
        elif word["n"] is not None and 1 <= word["n"] <= len(named):
            project, card, _ = named[word["n"] - 1]
            if not self.word_act(project, chat, card, word["op"], last=shown["message_id"], place=(word["n"], shown["names"][word["n"] - 1])):
                self.send_list(chat, found)
        else:
            self.send_list(chat, found)
        return True

    def reply_alone(self, chat: str, text: str, project: dict, restore: bool = False):
        """Say `text` and return the id of the chat's last message after it when this reply was the whole of what was sent to the chat since the last message was read, else None.
        All under `send_lock` and the per-chat send sequence, so that a job thread that delivers at the same moment makes the answer None. With `restore` the last message is put
        back to what it was before the reply (a compare and set, in the same lock hold as the check) and that earlier id is returned."""
        with self.send_lock:
            before, start = self.last_sent.get(chat), self.send_seq.get(chat, 0)
        self.scope.seqs = mine = []
        try:
            said = self.reply(chat, text, project)
        finally:
            self.scope.seqs = None
        with self.send_lock:
            alone = said is True and mine == list(range(start + 1, start + 1 + len(mine))) and self.send_seq.get(chat) == start + len(mine)
            if not alone:
                return None
            if restore and before:
                self.last_sent[chat] = before
            return self.last_sent.get(chat)

    def still_last(self, chat: str, last) -> bool:
        """Whether `last` is still the id of the chat's last message, read under `send_lock` (L64, L64H): a message another thread sent since, or one on its way, makes it False."""
        with self.send_lock:
            return bool(last) and self.last_sent.get(chat) == last

    def keep_cards(self, chat: str, text: str, project: dict) -> None:
        """Say `text` about the cards a word was about and leave the last message as it was: the sentence is the answer to that word and shows no other subject, so the card (or
        the list) it was about is still the last thing the person was shown, and the next word may decide it. A compare and set: the last message is put back only when this reply
        was the only thing sent to the chat since it was read; a message another thread sent meanwhile stays the last one."""
        self.reply_alone(chat, text, project, restore=True)

    def send_list(self, chat: str, found: list) -> None:
        """The numbered list of the cards a word could decide (the newest LIST_MAX): the position, the kind and the name of the item (runtime/item_name.py). It is remembered with
        the hash of each card, so that a position decides only the card it named, and with each name, so that the reply says it again; it is the last message only if nothing else was sent after it."""
        found = found[-LIST_MAX:]
        lines, names = [], []
        for number, (project, _, item) in enumerate(found, 1):
            names.append(self.name_of(project, chat, item))
            lines.append(f"{number}. {phrases.kind_word(item['kind'], self.cfg(project))}: {names[-1]}")
        project = found[-1][0]
        listed = self.reply_alone(chat, self.t("WORD_LIST_HEAD", project=project) + "\n" + "\n".join(lines), project)
        if listed:
            self.card_lists[chat] = {"message_id": listed, "at": self.monotonic(), "cards": [(p["id"], r["pending_id"], r["content_sha256"]) for p, r, _ in found], "names": names}

    def name_of(self, project: dict, chat: str, item: dict) -> str:
        """The name of a decision as this sender may see it (runtime/item_name.py): a plan or an acceptance by its request's number and title, an effect by its card."""
        cfg, sender = self.cfg(project), self.key(chat)
        try:
            if item["kind"] in ("plan", "acceptance"):
                try:
                    row = self.ops.task(project["path"], task_id=item["task_id"], channel=CHANNEL, sender=sender)["task"]
                except (self.ops.OpsError, KeyError, TypeError):      # the number is still said, with the decision's own title
                    row = None
                return item_name.request(item["task_id"], row, item.get("title"), cfg)
            settings = self.settings(project)
            if item["kind"] == "effect" and settings is not None:
                seen = self.for_reader(project, item, sender)
                return item_name.effect(seen, cards.private_groups(settings["policy"], sender, self.ops.operations), seen.get("reader_sent_file") is True, cfg)
        except self.ops.OpsError as e:
            self.unseen(project, e)
        return item_name.plain(item.get("title"), cfg)

    def name_card(self, project: dict, chat: str, pending_id: int) -> None:
        """The card of this decision that was just sent was asked for by name: the next word decides it (`word_last`). Each one replaces the older."""
        card = self.ledger.last_card(project["id"], pending_id, chat)
        if card is not None:
            self.named_cards[chat] = (project["id"], pending_id, card.get("message_id"))

    def word_act(self, project: dict, chat: str, card: dict, op: str, last=None, place=None) -> bool:
        """Decide `card` with `op` as its button would: the same call (`act`: the policy for the sender, the hash of the card, the operation). False, with nothing said and
        nothing done, when the card was not sent whole to this chat or did not offer the act; a decision no longer open or changed since the card is said so (TAP_REPLACED or TAP_CLOSED,
        CHANGED and a new card) and nothing is decided. With `last` (a word with no reply: the id of the message it was read against) the last message is read again, the last thing before
        the act (`still_last`, L64H): another message sent since decides nothing, and the card is sent once more so that the next word decides it."""
        if card.get("chat") != chat or card.get("whole") is not True or op not in self.offers(card):
            return False
        try:
            item = self.ops.pending(project["path"], pending_id=card["pending_id"])
        except self.ops.OpsError:
            return False
        if item.get("status", "open") != "open":
            self.reply(chat, self.t(self.closed_card_key(project, item), project=project), project)
        elif cards.content_sha256(item) != card["content_sha256"]:
            self.reply(chat, self.t("CHANGED", project=project), project)
            self.renew(project, chat, item["id"], card)
        elif last is not None and not self.still_last(chat, last):
            if not self.resend(project, chat, card["pending_id"], force=True):      # the card again, the last message once more: the next word decides it
                self.reply(chat, self.t("REPLY_TO_CARD", project=project), project)
        else:
            self.act(project, chat, op, card["pending_id"], card=card, place=place)
        return True

    @staticmethod
    def reason_of_hold(held: dict) -> str:
        """Why a task is held, as the dispatcher wrote it: a text of one line cut at 120 characters, nothing else (the reply that carries it also passes the net of `messaging_guard`)."""
        reason = held.get("reason")
        return " ".join(reason.split())[:120] if isinstance(reason, str) else ""

    def command_sentence(self, project: dict, text: str, said: str) -> str:
        """A table command typed on a phone (`/cancel 8`) is answered with a sentence in the project's language, never the operation's result as JSON: `said` is the reply of `say`
        and is returned as it is unless the line is a command of the table and the reply is the JSON of its result. The numbers are the ones the person typed."""
        if not (isinstance(text, str) and text.startswith("/") and isinstance(said, str) and said.lstrip().startswith(("{", "["))):
            return said
        try:
            out, parsed = json.loads(said), self.ops.operations.parse_chat(text)
        except ValueError:
            return said
        if not isinstance(out, (dict, list)) or parsed is None or not isinstance(parsed[1], dict):
            return said
        name, args = parsed
        if not isinstance(out, dict):
            return self.t("CMD_DONE", project=project)
        def number(*keys):      # a whole number, from the result or else from the line the person typed; never a list, a text or anything else of the result
            for source in (out, args):
                for key in keys:
                    value = source.get(key)
                    if isinstance(value, int) and not isinstance(value, bool):
                        return value
            return ""
        listed = lambda key: out[key] if isinstance(out.get(key), list) else []  # noqa: E731
        if name == "cancel":
            return self.t("CMD_CANCEL_ALREADY" if out.get("already") else "CMD_CANCELLED", project=project, n=number("request", "request_id"))
        if name == "stop-task":
            return self.t("CMD_TASK_NOT_RUNNING" if out.get("already") else "CMD_TASK_STOPPED", project=project, n=number("task", "task_id"))
        if name == "retry":
            return self.t("CMD_TASK_RETRY", project=project, n=number("task_id"))
        if name == "status":
            shut = ("done", "failed", "cancelled")
            lines = [self.t("CMD_STATUS", project=project, open=sum(1 for r in listed("requests") if isinstance(r, dict) and r.get("state") not in shut), waiting=len(listed("pending")))]
            lines += [self.t("CMD_STATUS_HELD", project=project, n=h["task_id"], reason=self.reason_of_hold(h)) for h in listed("held")[:3]
                      if isinstance(h, dict) and isinstance(h.get("task_id"), int) and not isinstance(h.get("task_id"), bool)]      # a held task says why, never the command that gets past it
            return "\n".join(lines)
        if name == "attachments":
            return self.t("CMD_ATTACHMENTS", project=project, n=len(listed("held")))
        return self.t("CMD_DONE", project=project)

    def replied_card(self, sender: str, chat: str, reply_to, pending_id: int):
        """(project, card) when `reply_to` names the ledger's card of decision `pending_id` in this chat and the card's project lists the
        sender; else None. Only a platform that declares `actions_need_reply` asks."""
        card = self.ledger.by_message(chat, reply_to) if isinstance(reply_to, str) and reply_to else None
        if card is None or card["pending_id"] != pending_id:
            return None
        target = next((p for p in self.projects if p["id"] == card["project"]), None)
        return (target, card) if target is not None and self.listed_in(target, sender) else None

    def tapped(self, chat: str, action_id: str, action_ref) -> None:
        if action_ref:
            try:
                self.messenger.ack(action_ref)
            except provider.MessengerError as e:
                self.log(f"a button could not be acknowledged ({e.kind})")
        card = self.ledger.by_action(chat, action_id)
        project = next((p for p in self.projects if card and p["id"] == card["project"]), None)
        if card is None or project is None or card.get("chat") != chat:      # a card is acted on only in the chat it was sent to, by that chat's sender
            self.log(TAP_STALE)
            self.reply(chat, self.t("STALE", project=project, chat=chat), project)
            return
        if not self.listed_in(project, chat):
            self.log(DROPPED)      # an unlisted chat keeps only this line: no card kind, no decision number
            return
        kind, pending, op = card.get("kind") or "decision", card.get("pending_id"), card["actions"].get(action_id)      # all three are words and numbers the bridge itself wrote into the ledger
        self.log(TAP_RECEIVED.format(kind=kind, pending=pending, op=op) if pending is not None else TAP_OTHER.format(kind=kind, op=op))
        if card.get("kind") == "reminder":
            self.remind.tapped(project, chat, card)
            return
        if card.get("kind") == "attachment":
            self.attach.tapped(project, chat, card, card["actions"][action_id])
            return
        if card.get("kind") == "plan-confirm":
            self.plan_tapped(project, chat, card, card["actions"][action_id])
            return
        if card.get("kind") == notice.KIND:
            self.notice.answer(project, chat, card, card["actions"].get(action_id))
            return
        self.act(project, chat, card["actions"][action_id], card["pending_id"], card=card)

    def choose(self, sender: str, chat: str, listed: list, name: str) -> None:
        names = ", ".join(p["name"] for p in listed)
        if not name:
            current = self.project_of(sender, listed)
            self.reply(chat, self.t("PROJECT_NOW", project=current, name=current["name"], projects=names), current)
            return
        found = next((p for p in listed if name.lower() in (p["name"].lower(), p["id"])), None)
        if found is None:
            self.reply(chat, self.t("PROJECT_NONE", project=self.project_of(sender, listed), projects=names), self.project_of(sender, listed))
            return
        self.chosen[sender] = found["id"]
        self.reply(chat, self.t("PROJECT_SET", project=found, name=found["name"]), found)

    def listing(self, project: dict, chat: str) -> None:
        try:
            found = self.run_op(project, "pending", sender=chat)["pending"]
        except (Refused, self.ops.OpsError) as e:
            self.oops(chat, e, project)
            return
        files = self.attach.waiting(project, chat)      # this sender's own files that wait for an answer and have a card in this chat (their profile permits `attachments`), else None
        if not found:
            self.reply(chat, self.t("NOTHING_WAITS", project=project, name=project["name"]), project)
            if files:
                self.reply(chat, files, project)
            return
        settings = self.settings(project)
        if settings is not None:      # a profile that is sent only what it can act on is listed only that
            found = [i for i in found if self.wants(project, settings, self.ops.pending(project["path"], pending_id=i["id"]), chat)]
            if not found:
                self.reply(chat, self.t("NOTHING_TO_ACT", cfg=settings, name=project["name"]), project)
                if files:
                    self.reply(chat, files, project)
                return
        lines = [self.pending_line(project, i, settings) for i in found] + [pending_view.footer(found, self.messenger.capabilities(), settings)]
        self.reply(chat, f"{project['name']}: " + "\n".join(line for line in lines if line), project)
        if files:
            self.reply(chat, files, project)
        try:
            self.notify_project(project, only_chat=chat, retry_blocked=True)
        except self.ops.OpsError as e:
            self.log(f"cards could not be sent ({e.__class__.__name__})")

    def pending_line(self, project: dict, listed: dict, settings) -> str:
        """One line of `/pending`: a question is said in plain words (messaging_pending: what it asks, or that the request was not understood), any other decision as its kind and its title."""
        if listed["kind"] == "question" and (settings or {}).get("notices") == "text":      # what is asked is the project's text: a project whose notices carry none of it lists the question as it always did
            try:
                item = self.ops.pending(project["path"], pending_id=listed["id"])
                said = pending_view.line({**item, "body": self.ops.refusal_note.unnoted(item)}, settings)      # the notes on top of a run's card are not what it asks
            except self.ops.OpsError:
                said = None
            if said:
                return said
        return f"#{listed['id']} {phrases.kind_word(listed['kind'], settings)}: {phrases.heading(listed['title'], settings)}"

    def oops(self, chat: str, error, project: dict) -> None:
        """Say an error of the operations layer to the chat: its precise text on an English phone, the language's sentence on any other (phone_errors). An error of a project
        that cannot be read is never said: the chat is told that the project cannot be used."""
        if self.aside.failed(project, chat, error):
            return
        self.reply(chat, phone_errors.said(str(error), self.cfg(project, chat), failure=True), project, guard=True)

    def act(self, project: dict, chat: str, op: str, pending_id: int, card=None, note=None, text=None, typed_hash=None, place=None) -> None:
        """approve, reject, release or answer one decision, bound to the card the person saw. A tap (or a card word) on a card whose decision is no longer open says so in one plain sentence
        (`closed_card_key`) and does nothing: for a reject or a release the refusal comes before `run_op`; a typed `/reject 64` has no card in hand and keeps its path. `place`: (the position, the
        name) when a position of the numbered list decides; the reply then says both, and an effect outside `item_name.AT_ONCE` is shown again instead of approved (`approve_effect`)."""
        tapped = card is not None      # the card came with the act (a button or a card word), not from the ledger's newest card of the number a typed line named
        try:
            card = card or self.ledger.last_card(project["id"], pending_id, chat)
            if card is not None and card.get("chat") != chat:      # never another chat's card
                card = None
            if op in ("answer", "reject", "release") and card is None and not (op == "reject" and self.is_question(project, pending_id)):     # a decision is acted on from the card its sender was sent, as an approval is; a question is turned down with no hash and no effect (S14)
                self.reply(chat, self.t("NO_CARD", project=project), project)
                return
            if op == "answer":
                self.run_op(project, "answer", sender=chat, pending_id=pending_id, text=text)
                self.reply(chat, self.t("ANSWERED", project=project, id=pending_id), project)
                return
            item = self.ops.pending(project["path"], pending_id=pending_id)
            if tapped and op in ("reject", "release") and item.get("status", "open") != "open":
                self.reply(chat, self.t(self.closed_card_key(project, item), project=project), project)      # nothing is rejected or released: the refusal comes before run_op
                return
            if op == "approve":
                self.approve(project, chat, item, card, typed_hash, place)
            elif op == "reject":
                out = self.run_op(project, "reject", sender=chat, pending_id=pending_id, **({"note": note} if note else {}))
                if isinstance(out, dict) and out.get("topics_back"):      # nothing was turned down for good: the plan redoes the topics
                    said = self.t("TOPICS_SENT_BACK", project=project)
                elif place:
                    said = self.t("LP_REJECTED", project=project, n=place[0], name=place[1])
                else:
                    said = self.t("QUESTION_DISMISSED" if item["kind"] == "question" else "REJECTED", project=project, id=pending_id)
                self.reply(chat, said, project)
            else:
                self.release(project, chat, pending_id)
        except Refused as e:
            self.reply(chat, str(e), project, guard=True)
        except self.ops.OpsError as e:
            self.oops(chat, e, project)
            if op == "reject" and card is not None and str(e) == phrases.text("TOPICS_NO_WORDS", self.cfg(project)):
                if self.resend(project, chat, pending_id, force=True):      # the card is the last message again: what is said next is about it
                    self.ledger.ask_note(project["id"], pending_id, chat, self.clock())
            if op == "approve":
                self.renew(project, chat, pending_id, card)

    def closed_card_key(self, project: dict, item: dict) -> str:
        """The phrase key for a tap on a card whose decision is no longer open: TAP_REPLACED when the card was replaced by a revised one (`card_replaced` of the operations layer, which an
        operations object without it, a test's, does not have), else TAP_CLOSED. No number, no status word and no command in either sentence."""
        replaced = getattr(self.ops, "card_replaced", None)
        return "TAP_REPLACED" if callable(replaced) and replaced(item) else "TAP_CLOSED"

    def is_question(self, project: dict, pending_id: int) -> bool:
        """Whether the pending decision is a question, as it is now (S14: a question is turned down without the card it was asked on)."""
        try:
            return self.ops.pending(project["path"], pending_id=pending_id).get("kind") == "question"
        except self.ops.OpsError:
            return False

    def renew(self, project: dict, chat: str, pending_id: int, card) -> None:
        """After a refusal, the decision as it is now, when it changed since the card: a new card."""
        try:
            item = self.ops.pending(project["path"], pending_id=pending_id)
            if item.get("status", "open") == "open" and (card is None or cards.content_sha256(item) != card["content_sha256"]):
                self.send_card(project, self.settings(project), item, chat)
        except self.ops.OpsError:
            pass

    def approve(self, project: dict, chat: str, item: dict, card, typed_hash=None, place=None) -> None:
        kind, number = item["kind"], item["id"]
        if kind == "effect":
            self.approve_effect(project, chat, item, card, typed_hash, place)
            return
        if kind not in ("plan", "acceptance"):
            self.reply(chat, self.t("NOT_APPROVABLE", project=project, number=number, kind=phrases.kind_word(kind, self.cfg(project))), project)
            return
        self.allow(project, "approve", kind, chat)
        if card is None:
            self.reply(chat, self.t("NO_CARD", project=project), project)
            return
        if typed_hash is not None and typed_hash != card["content_sha256"]:
            self.reply(chat, self.t("WRONG_HASH", project=project), project)         # a hash typed with /approve is the card's, for an effect, a plan and an acceptance
            return
        if kind == "plan" and item.get("plan_networked") is True:       # a plan that reaches the network: its destinations must have been shown, whole
            self.allow(project, "approve", "plan:networked", chat)
            if card.get("whole") is not True or self.settings(project)["notices"] != "text":
                self.reply(chat, self.t("TOO_LONG", project=project), project)      # the page shows it whole: no command, no hash (limit L62)
                return
            if card.get("approvable") is not True:       # only a gated card (an effect, a networked plan) must have offered the approval;
                self.reply(chat, self.t("NOT_OFFERED", project=project), project)           # a plain plan or an acceptance is checked against the policy when the person acts
                return
        if kind == "acceptance" and cards.content_sha256(item) != card["content_sha256"]:
            self.reply(chat, self.t("CHANGED", project=project), project)
            self.renew(project, chat, number, card)
            return
        args = {"pending_id": number}
        if kind == "plan":
            args["sha256"] = card["content_sha256"]
        self.run_op(project, "approve", kind=kind, sender=chat, **args)
        if not place:
            self.reply(chat, self.t("APPROVED", project=project, id=number), project)
            return
        # "ask me to cancel it" is said only when it is true: a plan, or new tasks that join the request, a sender who may cancel, and the project the next line goes to (the request's number says no project)
        here = self.project_of(chat, self.projects_for(chat) or [project])["id"] == project["id"]
        cancels = here and (kind == "plan" or (item.get("payload") or {}).get("what") == "subtasks") and self.ops.operations.permitted("cancel", CHANNEL, self.settings(project)["policy"], None, self.key(chat))
        self.reply(chat, self.t("LP_APPROVED_CANCEL" if cancels else "LP_APPROVED", project=project, n=place[0], name=place[1]), project)

    def approve_effect(self, project: dict, chat: str, item: dict, card, typed_hash=None, place=None) -> None:
        """An effect, from a tap or a typed line. By default (the policy does not grant the word) the reply says to approve it on the page (no command: LIVE-2).
        Granted, every one of these must hold or nothing runs: a card (NO_CARD), a card that carried the whole text and a decision whose
        whole effect fits on a card (TOO_LONG), for a post with an image a card recorded after the provider confirmed THAT image in THIS chat
        (`image_sha256` equal to the decision's `effect_image_sha256`: POST_IMAGE_NOT_HERE; PB19), a typed hash that is the card's, a card whose hash is the decision's own payload hash
        (CHANGED, and a new card), a decision still open. The call is the operations layer's approve with the CARD's hash, in a job thread. From a position of the numbered list (`place`) only a word of
        `item_name.AT_ONCE` gets that far: any other, and no word, has its card sent again and nothing is approved."""
        number = item["id"]
        word = item.get("effect_word")
        ask = "effect:" + word if isinstance(word, str) and word else "effect"
        settings = self.settings(project)
        if settings is None:
            raise Refused(self.t("NOT_ACCEPTED", project=project))
        say = lambda key, **fields: self.reply(chat, self.t(key, cfg=settings, **fields), project)  # noqa: E731
        if not self.ops.operations.permitted("approve", CHANNEL, settings["policy"], ask, self.key(chat)) or settings["notices"] != "text":
            self.reply(chat, self.t("EFFECT_REPLY", cfg=settings), project)     # not granted, or a card that carries none of the text: it is approved on the page (no command on a phone, limit L62)
            return
        if card is None:
            say("NO_CARD")
            return
        if card.get("whole") is not True or item.get("effect_on_cards") is not True:
            self.reply(chat, self.t("TOO_LONG", cfg=settings), project)
            return
        wanted = item.get("effect_image_sha256")
        if wanted is not None and (not isinstance(wanted, str) or card.get("image_sha256") != wanted):
            say("POST_IMAGE_NOT_HERE")      # PB19: approvable only from a card after which the provider confirmed THIS image in THIS chat
            return
        if typed_hash is not None and typed_hash != card["content_sha256"]:
            say("WRONG_HASH")
            return
        if card.get("approvable") is not True:       # only a card that offered the approval can be approved by a typed line
            say("NOT_OFFERED")
            return
        if item.get("status", "open") != "open":
            say(self.closed_card_key(project, item))
            return
        if card["content_sha256"] != item.get("payload_sha256"):
            say("CHANGED")
            self.renew(project, chat, number, card)
            return
        shown = card["content_sha256"]
        if place and word not in item_name.AT_ONCE:      # after every refusal above, before any call: the card is what the person decides from
            say("LP_SHOWN_AGAIN", n=place[0])
            if self.resend(project, chat, number, force=True):
                self.name_card(project, chat, number)
            else:
                say("NAT_DECISION_NO_CARD")
            return

        def call():
            try:
                done = self.run_op(project, "approve", kind=ask, sender=chat, pending_id=number, sha256=shown)
                said = outcome.sentence(item, (done or {}).get("result") if isinstance(done, dict) else None, settings)
                if place and (not said or not outcome.names(item) or place[1].rstrip("…") not in said):      # the reply names the item the position chose
                    named = self.t("LP_APPROVED", cfg=settings, n=place[0], name=place[1])
                    said = f"{named} {said}" if said else named
                self.reply(chat, said or self.t("APPROVED", cfg=settings, id=number), project)      # what was done in plain words, else the plain approval
            except Refused as e:
                self.reply(chat, str(e), project, guard=True)
            except self.ops.OpsError as e:
                self.reply(chat, self.failed(e, item, settings), project)      # what failed and what to check, in plain words (messaging_failure); the full text is the terminal's
                self.renew(project, chat, number, card)
        self.start(project, chat, "approve", call)

    def lead_first(self, project: dict, chat: str, result: dict, said: str) -> tuple:
        """Send the line that introduces a card ("Encontrei: ... É este?", result["lead"]) as a message BEFORE the card, and return (`said` without it, whether the line was sent): the card
        is then the last message (S2), and the line names the event as the card has it (it was written from the card's own lines). Nothing is sent when the result has no such line or `said`
        does not hold it. When the line was sent, the caller sends the card again whatever it was sent before (RESEND_EVERY would skip it, and the line would be the last message)."""
        lead = result.get("lead")
        if not isinstance(lead, str) or not lead or lead not in said:
            return said, False
        self.reply(chat, lead, project)
        return said.replace(lead, "", 1).strip("\n"), True

    def without_card_line(self, said: str, pending, project) -> str:
        """`said` without the line that tells a card of this decision waits for approval (ACCT_CARD_SENT): the card was just sent to this chat and says it itself. Called only
        when the card went out; where no card was shown the line stays, and so does any other line (a doubt about the date, a rolled day)."""
        if pending is None:
            return said
        card_line = self.t("ACCT_CARD_SENT", project=project, pending=pending)
        return "\n".join(line for line in said.split("\n") if line != card_line).strip("\n")

    def failed(self, error, item: dict, cfg) -> str:
        """The sentence for an approval that did not write: the operations layer's `phone` sentence when it wrote one, else the plain words messaging_failure picks from its
        code and words, with the effect's word. The error's own text (a step name, a hash, a command) stays in the terminal and the page."""
        said = getattr(error, "phone", None)
        return phone_errors.safe(str(said), cfg) if said else failure.from_error(error, cfg, word=item.get("effect_word"), account=(item.get("payload") or {}).get("account"))

    def release(self, project: dict, chat: str, pending_id: int) -> None:
        def call():
            try:
                self.run_op(project, "release", sender=chat, pending_id=pending_id)
                self.reply(chat, self.t("RELEASED", project=project, id=pending_id), project)
            except Refused as e:
                self.reply(chat, str(e), project, guard=True)
            except self.ops.OpsError as e:
                self.oops(chat, e, project) if type(e).__name__ != "RunBusy" else self.reply(chat, self.t("RUN_BUSY", project=project), project)
        self.start(project, chat, "release", call)

    def closed_state(self, project: dict, chat: str):
        """The phrase key of the sentence of the closed state of the conversation for this sender (off, or not accepted), else None; None for an operations object that has none (a test's)."""
        found = getattr(self.ops, "conversation_closed", None)
        return None if found is None else found(project["path"], self.key(chat))

    def closed_line(self, project: dict, chat: str, text: str) -> bool:
        """True when this free line stops here (1b): the conversation is closed to the sender and no exact answer takes it. A fault of the check takes the line too: it is never read on a guess."""
        try:
            sentence = self.closed_state(project, chat)
            if sentence is None or self.ops.exact_answer(project["path"], self.key(chat), text):
                return False
        except self.ops.OpsError as e:
            self.oops(chat, e, project)
            return True
        self.reply(chat, self.t(sentence, project=project), project)
        return True

    def holds_line(self, project: dict, chat: str, text: str) -> bool:
        """Whether this line will be refused or held, so that an open question or draft it does not answer stays (1b)."""
        found = getattr(self.ops, "conversation_holds", None)
        if found is None:
            return False
        try:
            return bool(found(project["path"], self.key(chat), text))
        except self.ops.OpsError:
            return True

    def talks(self, project: dict, chat: str) -> bool:
        """Whether this sender may talk to the planning agent in this project (the policy read now); False on any fault."""
        try:
            self.allow(project, "say", None, chat)
        except (Refused, self.ops.OpsError):
            return False
        return True

    def notice_state(self, project: dict, chat: str, text: str, card: bool = False):
        """1c: "due" when this line needs the notice first, "told" when the sender was told before it was received, else None (code answers it, or no model would read it). With `card` the line changes a
        waiting card, so what code answers by itself is not asked about. An operations object without it (a test's) has nothing to tell."""
        found = getattr(self.ops, "notice_state", None)
        return None if found is None else found(project["path"], self.key(chat), text, card=card)

    @staticmethod
    def card_hash(item: dict) -> str:
        return cards.content_sha256(item)

    def conversation_command(self, project: dict, chat: str, arg: str) -> None:
        """/conversation [on|off] for the chosen project: the operations layer writes the choice and words the reply; a line that was waiting for the project is not sent when it goes off."""
        self.conversation_reply(project, chat, arg)
        if arg == "off" and self.notice.dropped_by_off(project, chat):
            self.notice.not_sent(project, chat)

    def conversation_reply(self, project: dict, chat: str, arg: str) -> None:
        try:
            said = self.ops.conversation_command(project["path"], self.key(chat), arg)
        except self.ops.OpsError as e:
            self.oops(chat, e, project)
            return
        self.reply(chat, said, project)

    def say(self, project: dict, chat: str, text: str) -> None:
        """A free line to the planning agent. A line that may wait (`queueable`) and meets a project that is busy is kept (`keep`) and answered `QUEUED`;
        a line that comes while others wait goes behind them (also one that is being started), so that the lines start in the order they came."""
        messaging_turn.dispatch(self, messaging_turn.Turn(project=project, chat=chat, text=text), stage="bridge-say")      # the order of the claims made before a line is queued: `turn_order.ORDER`, stage `bridge-say`

    def reads_words(self, project: dict, chat: str) -> bool:
        """S41-11: whether a plain line of this chat's sender is decided first, with no slot (the group `interpret`; the operations layer decides). False for an operations object that cannot say, or
        on a fault: the restrictive default is today's single leg."""
        found = getattr(self.ops, "reads_words", None)
        if found is None:
            return False
        try:
            return bool(found(project["path"], self.key(chat)))
        except self.ops.OpsError:
            return False

    def in_turn(self, chat: str, inner) -> tuple:
        """(the number of this line in the chat, the call that runs `inner` when the chat's earlier lines are done and then lets the next one go)."""
        with self.turn_lock:
            self.turn_taken[chat] = number = self.turn_taken.get(chat, 0) + 1

        def call():
            with self.turn_lock:
                self.turn_lock.wait_for(lambda: self.turn_next.get(chat, 1) == number or self.stopping.is_set(), timeout=TURN_WAIT)
            try:
                inner()
            finally:
                self.turn_passed(chat, number)
        return number, call

    def turn_passed(self, chat: str, number: int) -> None:
        with self.turn_lock:
            self.turn_next[chat] = max(self.turn_next.get(chat, 1), number + 1)
            self.turn_lock.notify_all()

    def decide(self, project: dict, chat: str, text: str) -> None:
        """The first leg of a plain line of a sender whom the interpreter reads (A11-2, SPEC-S41-11-BRAKE): a job that takes no model slot, run behind the earlier lines of this chat (a plan or a draft
        changes in the order the lines came). Everything that takes the line answers from it; a line nothing takes comes back (`line` sees `to_agent`) and is queued for the agent's turn."""
        moment = self.arrived(project, chat, text)      # before the number: a line that fails here leaves none behind for the next one to wait for
        number, call = self.in_turn(chat, self.line(project, chat, text, None, decide=True, moment=moment))
        try:
            self.start_job(project["id"], "say", self.inherit(self.aside.told(project, chat, call)), slot=False)
        except BaseException as e:      # a job that does not start leaves no number behind: the lines after it must not wait for it
            self.turn_passed(chat, number)
            if isinstance(e, shell_kit.Stopping):
                self.settled(moment)
                return
            self.lost(project, chat, moment)
            raise

    def start_line(self, project: dict, chat: str, op: str, text: str, slot=None) -> None:
        """Start a line that never waits in the queue, as a job labelled `op`; `slot=False` takes no model slot, whatever the row of `op` says."""
        moment = self.arrived(project, chat, text)
        self.start(project, chat, op, self.line(project, chat, text, None, moment=moment), moment, slot)

    def say_unread(self, project: dict, chat: str, text: str) -> bool:
        """Start a line that starts with `/` and is not understood, at once and with no model slot (#1435): `/new` with no text must not wait in the queue. False for any other line."""
        if not not_understood(self.ops.operations, text):
            return False
        self.start_line(project, chat, "say", text, slot=False)
        return True

    def say_queue(self, project: dict, chat: str, text: str, route_pass=None, moment=None) -> None:
        """The last row of the stage `bridge-say`: the line is started, or kept in the queue of the project (BQ-1), as `say` always did once nothing before it took the line. A command is never kept: it is
        started as a job labelled `say`, or, for a command of `SLOT_FREE_COMMANDS`, with that command's name, whose row takes no model slot; it runs `say` either way. `route_pass` is the pass the
        decide leg handed back with the line (S41-11): the route leg carries it, so that the interpreter is not asked a second time; `moment` is the one that leg had.
        A line that starts with `/` and is not understood never comes here: the row before takes it (`say_unread`)."""
        if not queueable(text):
            self.start_line(project, chat, slot_free(self.ops.operations, text) or "say", text)
            return
        moment = self.arrived(project, chat, text) if moment is None else moment
        with self.queue_lock:
            mine = [e for e in self.waiting if e["project"]["id"] == project["id"]]
        held = False
        if not mine:
            try:
                self.start_job(project["id"], "say", self.inherit(self.aside.told(project, chat, self.line(project, chat, text, None, route_pass=route_pass, moment=moment))))
                return
            except shell_kit.Busy:
                held = True
            except shell_kit.Stopping:      # refused before anything of the line began: "send it again" repeats nothing
                self.settled(moment)
                self.tell_stopped(chat, project)
                return
            except Exception:      # the job did not start (no thread, for one)
                self.lost(project, chat, moment)
                raise
        # beyond the caps the line gets the sentence it always got: the router's when the lines only wait out a `RunBusy` pause, else the slot's
        now = self.monotonic()
        busy_elsewhere = bool(mine) and not held and all(e["after"] > now for e in mine)
        self.keep_or_refuse(project, chat, text, "RUN_BUSY" if busy_elsewhere else "STILL_WORKING", route_pass=route_pass, moment=moment)
        self.drain()      # the job that held the slot may have ended between the refusal and the keeping

    def write_open(self, project: dict, chat: str) -> bool:
        """Whether this chat has a live question about a write to the person's accounts (memory only, the one store of drafts)."""
        found = getattr(self.ops, "natural_draft", None)          # an operations object without it (a test's) has no question open
        if found is None:
            return False
        try:
            return bool(found(project["path"], self.key(chat)))
        except self.ops.OpsError:
            return False

    def write_answers(self, project: dict, chat: str, text: str) -> bool:
        """Whether a plain line answers the chat's open question about a write (the operations layer decides: `natural_needs` names the draft's operation then)."""
        try:
            return self.ops.natural_needs(project["path"], text, sender=self.key(chat), channel=CHANNEL) is not None
        except self.ops.OpsError:
            return False

    def write_forget(self, project: dict, chat: str) -> bool:
        """Drop the chat's open question about a write; True when it was dropped. One asked after the line came stays (DRAFT-ONCE)."""
        draft, found = drafts.get(CHANNEL, self.key(chat), "write"), getattr(self.ops, "natural_forget", None)
        if found is None or (draft is not None and line_received.newer(draft)):
            return False
        found(project["path"], self.key(chat))
        return True

    def write(self, project: dict, chat: str, text: str, seed=None, answers: bool = False) -> None:
        """A line that asks for a write to the person's own accounts, or the answer to a question about one (package NR-5): handled by code in a job of its own, with no model,
        no route lock and no place in the router's queue, and not stored in the conversation. The card of the exact content is what it opens. `answers`: the line answered the question
        that waited when it came, so it is never read as a new line (DRAFT-ONCE)."""
        moment = self.arrived(project, chat, text)
        self.start(project, chat, "event-create", lambda: self.write_now(project, chat, text, seed, moment, answers), moment)          # the job is labelled with a row that calls no model, so it takes no model slot

    def write_now(self, project: dict, chat: str, text: str, seed=None, moment=None, answers: bool = False) -> bool:
        """The body of `write`, for a caller that is already in a job (the caption of a file that was just held, a button of its card). True when the card of the write
        was sent to the chat. A plan that waited stays when the line was a write, and ends when the line could not be read or went on to the conversation."""
        opened = (moment or {}).get("draft")
        stops = opened.get("said") if opened and natural.confirm_kind(text) == "no" else None
        try:
            with line_received.line((moment or {}).get("n"), stops), drafts.turn(CHANNEL, self.key(chat)) if answers else contextlib.nullcontext():
                return self._write_now(project, chat, text, seed, moment, answers)
        except Exception:
            self.lost(project, chat, moment)
            raise
        finally:
            self.settled(moment)

    def write_unsent(self, chat: str) -> bool:
        """Whether the send of the chat's open question about a write failed: the next line gets the question again (DRAFT-ONCE)."""
        draft = drafts.get(CHANNEL, self.key(chat), "write")
        return bool(draft and draft.get("failed"))

    def question_passed(self, project: dict, chat: str, moment) -> bool:
        """A line that is no answer to the question that waits, or whose question is gone (DRAFT-ONCE): the one that waits is asked again, else one sentence, which leaves a card that went out the last message."""
        self.settled(moment, keep=True)
        draft = drafts.get(CHANNEL, self.key(chat), "write")
        if draft is None:
            self.keep_cards(chat, self.t("PLAN_GONE", project=project), project)
        else:
            drafts.again(CHANNEL, self.key(chat), line_received.tick(), time.time())      # one that never went out is made anew: a line that already waited does not answer it
            self.reply(chat, draft["question"], project)
            self.note_list(project, chat)
        return False

    def _write_now(self, project: dict, chat: str, text: str, seed, moment, answers: bool = False) -> bool:
        if answers:
            draft = drafts.get(CHANNEL, self.key(chat), "write")
            if draft is None or line_received.newer(draft, text):
                return self.question_passed(project, chat, moment)
        needed = None
        try:
            needed = seed["op"] if seed else self.needs(text, project, chat)
            if needed:
                self.allow(project, needed, sender=chat)          # the operation's own group, never `talk`: the layer asks it again
            acked = self.ack_begin(project, chat, text)      # S19: the card of a write may wait for a read or for the model that words an e-mail
            try:
                result = self.ops.natural_write(project["path"], text, channel=CHANNEL, sender=self.key(chat), seed=seed)
            finally:
                self.ack_end(acked)      # before anything is sent
        except Refused as e:
            self.refuse(project, chat, self.t("ATT_SAVE_OFF", project=project) if needed == "file-save" else str(e), moment, guard=True)          # a plain sentence for a save, never the name of an operation
            return False
        except self.ops.OpsError as e:
            self.refuse(project, chat, f"error: {e}", moment, guard=True)
            return False
        if result.get("reply") is not None or result.get("silent"):
            self.settled(moment, keep=True)
        if result.get("silent"):          # the line opens nothing and says nothing (a caption never asks a question): the caller sends the file's card
            return False
        said = result.get("reply")
        if said is None and answers:          # the question went while the line was read
            return self.question_passed(project, chat, moment)
        if said is None:          # no write and no answer: a plain line, as it always was
            self.line(project, chat, text, None, moment=moment)()
            return False
        opened = result.get("resend") is not None
        led = False
        if opened:
            said, led = self.lead_first(project, chat, result, said)      # S16c: "Encontrei ... É este?" goes before the card, never after it
        if opened and not self.resend(project, chat, result["resend"], **({"force": True} if led else {})):      # a line was just sent: the card goes again, so that it is the last message
            said, opened = self.t("NW_CARD_NOT_SENT", project=project, pending=result["resend"]), False
        if result.get("asked") and chat in self.remind.discarded:
            self.remind.discarded.discard(chat)
            said = self.t("NT_DISCARDED", project=project) + " " + said
        said = self.without_card_line(said, result.get("resend"), project)      # the card went out and says it waits: the line that says so again is not sent
        if said.strip():
            if opened:
                self.keep_cards(chat, said, project)      # a doubt or a rolled day said with the card, in the same turn, is about that card: the card stays the last message (S2)
            else:
                self.reply(chat, said, project)
                self.note_list(project, chat)
        if result.get("cards"):          # the files to choose among, or the file whose card says where to save it: their cards (ATT-3)
            self.attach.resend(project, chat, result["cards"])
        return result["resend"] if opened else None

    def line(self, project: dict, chat: str, text: str, entry, plan_ok=None, allow_as=None, decide=False, route_pass=None, stored_line=None, moment=None, waiting=None):
        """The call that runs one line through `say`. `entry` is the kept line this run answers (None: the line has just come); it leaves the waiting
        list when the run begins. The policy is read by `run_op` now; a kept line also needs the project to be accepted and its sender still listed in
        it, else it is dropped with no reply, as an update from an unlisted sender is. `plan_ok` ({"item", "sha256"}, D5) makes the call the confirmed run of the plan those name,
        which only the kind `plan-confirm` (through `plan_decide`) and `plan_tapped` pass after they read the person's OK; `allow_as` is then the plan's operation, whose group the policy is asked for (the operations
        layer asks it again) in place of `self.needs`. `decide` (S41-11) runs the first leg of a plain line: a result that comes back with `to_agent` is queued (`say_queue`, with the route pass) and nothing is
        said; `route_pass` is the second leg's pass. `stored_line` (LINE-ONCE) is the pass of the message a refused try of this line left in the conversation: `say` gave it in the RunBusy's `again`, the
        kept line carries it, and the next try hands it back, so that the line stands there once. `moment` (LINE-ONCE-2) is what was open when the line
        arrived (`arrived`), taken here when the line has just come; whatever ends the call, the plan it closed is settled."""
        if moment is None and plan_ok is None and entry is None:
            moment = self.arrived(project, chat, text)

        def call():
            if entry is not None:
                self.leave(entry)
            seen_card = (waiting or self.waiting_card(project, chat)) if plan_ok is None and route_pass is None else None      # ANY-QUESTION: before the indicator and the acknowledgement, which can send a message
            try:
                if entry is not None:
                    try:
                        settings = self.settings(project)
                    except self.ops.OpsError:
                        self.aside.tell(project, chat)      # it was set aside as the line began: nothing was done, and the person knows
                        return
                    if settings is None or chat not in settings["senders"]:
                        self.log(DROPPED)
                        return
                shown = acked = result = None
                seen = text if plan_ok is None else PLAN_TEXT      # the person's "yes" is a card word: neither the indicator nor the acknowledgement serves it, and a research they confirmed must tell them the word that stops it
                try:
                    try:
                        shown = indicator.Typing(self.messenger).begin(chat, seen)      # S10: "typing..." while the reply is prepared, on a platform that has it
                    except Exception:      # never a lost reply
                        shown = None
                    acked = self.ack_begin(project, chat, seen)      # S19: one short sentence if the reply takes more than a moment
                    if plan_ok is None:
                        legs = ({"decide": True} if decide else {}) | ({"route_pass": route_pass} if route_pass is not None else {}) | ({"stored_line": stored_line} if stored_line is not None else {}) | ({"moment": moment} if moment is not None else {})
                        with line_card.hold(seen_card):
                            result = self.run_op(project, "say", kind="interpret" if decide and self.reads_words(project, chat) and not self.talks(project, chat) else None, sender=chat, allow_as=self.needs(text, project, chat), text=text, **legs, **self.send_arguments())      # review C1-b: leg 1 asks the policy with the kind `interpret`, so that `interpret` alone reaches the decision (the refusal after it is the operations layer's, decision #6)
                    else:
                        result = self.run_op(project, "say", sender=chat, allow_as=allow_as, text=text, plan_ok=plan_ok, **self.send_arguments())
                finally:
                    if shown is not None:
                        shown.stop()      # before anything is sent: no call is made after this
                    self.ack_end(acked)
                if result.get("to_agent"):      # S41-11: the decide leg handed the line back: the route leg, with its pass, as `say_queue` always did (nothing was stored, nothing is said)
                    self.say_queue(project, chat, text, route_pass=result["to_agent"], moment=moment)
                    return
                if result.get("notice"):      # 1c: the sender was not told: the line waits here, the notice is sent, and nothing else is said
                    self.notice.hold(project, chat, text)
                    return
                planned = result.get("plan_confirm")
                if isinstance(planned, dict):      # the reply is the question "Posso?" of a plan (D5): it is sent with its buttons and bound in the ledger
                    self.ask_plan(project, chat, result.get("reply") or "", planned)
                    return
                typed = result.get("typed")
                if typed and not result.get("reply"):      # a command asked for in words that the bridge answers itself (S20): it does what it does for the typed line
                    self.typed_line(project, chat, typed)
                    return
                raw = result.get("reply") or self.t("NO_REPLY", project=project)
                said = self.command_sentence(project, typed or text, raw)
                converted = said is not raw      # a sentence made from a command's result carries a text of the operations layer (a held task's reason): it passes the net of `messaging_guard`
                carded = result.get("resend") is not None
                led = False
                if carded:
                    said, led = self.lead_first(project, chat, result, said)      # S16c: "Encontrei ... É este?" goes before the card, never after it
                if carded and not self.resend(project, chat, result["resend"], force=bool(result.get("resend_forced")) or led):      # a decision named in words (NR-2): its card goes out again
                    said, carded = self.t("NAT_DECISION_NO_CARD", project=project), False      # and the sentence says so only when a card is there
                else:
                    if carded and result.get("resend_forced"):
                        self.name_card(project, chat, result["resend"])      # the person named it: the next word decides it
                        said = self.sent_again(said, result, project)
                    said = self.without_card_line(said, result.get("resend"), project) or ("" if result.get("resend") is not None else said)
                if not said:
                    return
                if carded and result.get("attachment") is None and result.get("pending_id") is None:      # the sentence about the card sent again leaves the card the last message, so that the word that follows ("aprovo") decides it (S20, limit L64)
                    self.keep_cards(chat, said, project)
                    return
                self.scope.replied = None
                if result.get("ask_yes") and result.get("attachment") is None and not carded and self.remind.ask_yes_shared(project, chat, said):
                    return      # review C2-d: a reminder question of the interpreter's carry-out goes with the one-tap Yes button and is bound in the ledger
                attached, why = self.file_to_send(project, chat, result.get("attachment"))
                if why == "read":      # the right to read files is gone since the search: neither the file nor the text found is sent, and the reply says that the right changed
                    said = self.t("FS_RIGHT_CHANGED", project=project)
                elif why == "right":      # the right to receive files is gone: the file stays home and the reply says that the right changed (S18b: no caption that promises a file, no preview)
                    said = self.t("FS_RIGHT_CHANGED", project=project)
                elif why:      # the app cannot carry the file now
                    said = self.t("FS_NOT_SENT", project=project)
                if self.reply(chat, said, project, guard=converted, attachment=attached) is True and result.get("pending_id") is not None:
                    self.note_asked(project, chat, result["pending_id"], getattr(self.scope, "replied", None))      # the router's question reached this chat as the reply: its notice would be the same question twice
                self.note_list(project, chat)
            except Refused as e:
                self.refuse(project, chat, str(e), moment, guard=True)
            except self.ops.OpsError as e:
                if self.aside.failed(project, chat, e, done=result is not None):
                    return
                again = getattr(e, "again", None) or {}      # LINE-ONCE: the passes of a line that was stored before it was refused; a refusal at the first look has none, and the ones this try did not use stay good
                if type(e).__name__ != "RunBusy":
                    self.refuse(project, chat, f"error: {e}", moment, guard=True)
                elif entry is not None:       # a kept line met the busy router again: it waits on, with its place and its time
                    entry.update(again)
                    if not self.keep(project, chat, text, entry=entry, retry=True):
                        self.reply(chat, self.t("QUEUE_STOPPED", project=project), project)       # the bridge is stopping; not `tell_stopped`: the request may be recorded already
                elif plan_ok is not None or not queueable(text) or not self.keep(project, chat, text, retry=True, **{"route_pass": route_pass, "moment": moment, **again}):      # a confirmed plan is never kept as a line: its OK was spent
                    self.refuse(project, chat, self.t("RUN_BUSY", project=project), moment)
                else:
                    self.reply(chat, self.queued(project, moment), project)
            except Exception:
                self.lost(project, chat, moment)
                raise
            finally:
                self.settled(moment)
                if plan_ok is not None:
                    self.plan_tell("plan_give_back", plan_ok)      # LINE-ONCE-2: an OK that was refused before it took the plan
        return call

    def sent_again(self, said: str, result: dict, project: dict) -> str:
        """The sentence after a card sent again for "reject 3" or "release 3", for an app that cannot do what it says: on e-mail a rejection is a reply to the card, and with no button a delivery is released as its card says."""
        caps = self.messenger.capabilities()
        if result.get("again") == "reject" and caps.get("actions_need_reply"):
            return self.t("REPLY_TO_CARD", project=project)
        if result.get("again") == "release" and (caps.get("actions_need_reply") or not caps.get("buttons")):
            return self.t("LP_AGAIN_RELEASE_NO_BUTTONS", project=project, id=result["resend"])
        return said

    def queued(self, project: dict, moment) -> str:
        """The sentence of a line that is kept; a shorter one, with what became of the older question, when the line ended a plan."""
        note = self.ended(project, moment)
        return f"{self.t('QUEUED_NEXT', project=project)} {note}" if note else self.t("QUEUED", project=project)

    def send_arguments(self) -> dict:
        """What the app can carry as a file, for the call of `say` (S18): `{"can_send": limits}` when the provider declares `send_files`, else nothing (the call is the one it always was)."""
        try:
            found = sendfile.limits(self.messenger.capabilities())
        except Exception:      # noqa: BLE001
            found = None
        return {"can_send": found} if found else {}

    def ack_begin(self, project: dict, chat: str, text: str):
        """S19: start the timer of the one acknowledgement of this line (runtime/messaging_ack.py), on the thread that runs it. None when this thread already has one (a write
        that turns out to be a plain line calls `line` inside `write_now`: one line, one acknowledgement) and on any fault: never a lost reply."""
        if getattr(self.scope, "ack", None) is not None:
            return None
        sent = getattr(self.scope, "ack_sent", None)
        if sent is not None and sent[0] == (chat, text) and self.monotonic() - sent[1] < ACK_ONCE_SECONDS:
            return None      # this very line has been acknowledged by the part of the job that ran first
        try:
            handle = ack.Ack(lambda to, stage: self.acknowledge(project, to, stage)).begin(chat, text)
        except Exception:
            return None
        self.scope.ack = handle
        return handle

    def ack_end(self, handle) -> None:
        """Stop the timer before the reply is sent: nothing starts after this (the reply never waits for an acknowledgement that is on its way)."""
        if handle is not None:
            handle.stop()
            self.scope.ack = None
            if handle.sent:
                self.scope.ack_sent = ((handle.chat, handle.text), self.monotonic())

    def acknowledge(self, project: dict, chat: str, stage) -> None:
        """Send the acknowledgement for the stage the job had reached (`ACK_<STAGE>` of the phrase table, in the chat's language): the plain sentence, no model, no word of the person's."""
        self.deliver(chat, {"text": self.t(ack.key(stage), project=project, chat=chat), "actions": [], "link": None, "document": None})

    def note_asked(self, project: dict, chat: str, pending_id: int, message_id=None) -> None:
        """The reply to a line was the router's question and it went out in `chat`: the ledger records that this decision, with this content, is in this chat
        already, so that the notice does not send the same question a second time (decision id, project and chat; another listed sender still gets it). The
        record is a card of kind `question` with `message_id`, the id of the last piece THIS reply sent (read by `reply` on the calling thread, never from the shared `last_message`; S4: decision 229 (1), "afterwards by reply-to") and no action: a reply
        to that message answers the question at any age, a tap cannot, and `/answer` from this chat finds the sender's own question. Anything else the reply said (a plan, an unrecognised route) keeps its card."""
        try:
            item = self.ops.pending(project["path"], pending_id=pending_id)
            if item.get("status", "open") != "open" or not cards.router_asks(item):
                return
            self.ledger.add({"project": project["id"], "pending_id": item["id"], "kind": "question", "content_sha256": cards.content_sha256(item),
                             "chat": chat, "message_id": message_id, "actions": {}, "sent_at": self.clock(), "whole": True, "approvable": False,
                             "blocked": None, "effect_word": None})
        except (self.ops.OpsError, OSError) as e:
            self.log(f"the question's reply could not be recorded ({e.__class__.__name__})")

    def leave(self, entry: dict) -> None:
        """A kept line whose run has begun is no longer waiting (until then it stays in the list, marked `starting`, so that a line that comes meanwhile
        goes behind it)."""
        with self.queue_lock:
            self.waiting = [e for e in self.waiting if e is not entry]
            entry["starting"] = False

    def needs(self, text: str, project=None, chat=None):
        """The operation whose group a line needs when it is not `say`'s own: a typed `/ask <question>` is a `say`, and needs the group `ask`, not
        `talk` (a profile may ask and not talk, or talk and not ask). A plain line (NR-2) that code takes with no model (a form of a read or a notice, a
        decision named in words, the answer to the sender's own draft) needs the group of that operation, never one whose row does not list this channel; the
        layer asks `talk` again for a line no form takes, so a sender without it never reaches the router. None for every other line. The one place that
        chooses: `keep_or_refuse` asks the policy for it when the line comes and `line` when it runs."""
        named = self.ops.operations.parse_chat(text)
        if named is not None:
            return "ask" if named[0] == "ask" else None
        if greeting.is_greeting(text):
            return None      # S5: a greeting, or a help line in words, is answered by `say` with the summary: it needs `talk`, whatever read the fixed help would have needed
        if project is not None and chat is not None and hasattr(self.ops, "natural_needs"):
            try:
                return self.ops.natural_needs(project["path"], text, sender=self.key(chat), channel=CHANNEL)
            except self.ops.OpsError:
                return None
        found = line_group(text)
        return found if found is not None and CHANNEL in self.ops.operations.by_name(found)["channels"] else None

    def resend(self, project: dict, chat: str, pending_id: int, force: bool = False) -> bool:
        """Send the card of an open decision again to the chat that named it in words (NR-2): the same card, under the same rules, so the decision is
        made from it. True when the card is there for the sender: sent now, or sent less than RESEND_EVERY seconds ago (a line repeated is not a flood).
        False for a decision that is not open, or that the sender is not sent a card for."""
        key = (project["id"], chat, pending_id)
        now = self.monotonic()
        last = self.resent.get(key)
        if not force and last is not None and now - last < RESEND_EVERY:          # `force`: a card that a sentence of the change pushed up from the last place (S13) is sent whatever it was sent before
            return True
        try:
            item = self.ops.pending(project["path"], pending_id=pending_id)
            settings = self.settings(project)
            if settings is None or item.get("status", "open") != "open" or not self.wants(project, settings, item, chat):
                return False
            sent = self.send_card(project, settings, item, chat)
        except self.ops.OpsError as e:
            self.log(f"a card could not be sent again ({e.__class__.__name__})")
            return False
        if sent:
            self.resent[key] = now
        return bool(sent)

    def keep_or_refuse(self, project: dict, chat: str, text: str, refusal: str, route_pass=None, moment=None) -> None:
        """Keep the line and say so, or say `refusal` (the phrase table's key of the sentence the line always got when the project was busy: `RUN_BUSY` or
        `STILL_WORKING`). A sender whose policy refuses the line is told so now, and nothing is kept for it.
        The plan that waited ends now, not at the retry (LINE-ONCE-2)."""
        self.settled(moment)
        try:
            self.allow(project, self.needs(text, project, chat) or "say", sender=chat)
        except Refused as e:
            self.refuse(project, chat, str(e), moment, guard=True)
            return
        except self.ops.OpsError:
            self.refuse(project, chat, self.t(refusal, project=project), moment)
            return
        if self.keep(project, chat, text, route_pass=route_pass, moment=moment):
            self.reply(chat, self.queued(project, moment), project)
        else:
            self.refuse(project, chat, self.t(refusal, project=project), moment)

    def keep(self, project: dict, chat: str, text: str, entry=None, retry: bool = False, route_pass=None, stored_line=None, moment=None) -> bool:
        """Keep a line in memory for the project. A new line (no `entry`) is kept when the bridge is not stopping, the chat has none waiting and the
        project has fewer than QUEUE_PER_PROJECT; `entry` puts a line that was started and met a busy router back where it was. `retry` makes it wait
        QUEUE_RETRY seconds before it is started again. True when the line is kept. Nothing about the line is logged beyond a count."""
        with self.queue_lock:
            if self.stopping.is_set():
                return False
            if entry is None:
                if sum(1 for e in self.waiting if e["chat"] == chat) >= QUEUE_PER_CHAT \
                        or sum(1 for e in self.waiting if e["project"]["id"] == project["id"]) >= QUEUE_PER_PROJECT:
                    return False
                self.ticket += 1
                entry = {"n": self.ticket, "project": project, "chat": chat, "text": text, "since": self.monotonic(), "after": 0.0, "starting": False, "route_pass": route_pass, "stored_line": stored_line, "moment": moment, "received": line_received.current()}
            if retry:
                entry["after"] = self.monotonic() + QUEUE_RETRY
            self.waiting.append(entry)
            self.waiting.sort(key=lambda e: e["n"])
        return True

    def drain(self) -> None:
        with self.read_once():
            self._drain()

    def _drain(self) -> None:
        """Drop the lines that waited QUEUE_WAIT seconds (each chat is told) and start the oldest line of every project whose slot is free (a listen
        provider whose session is not ready starts none). Called at each iteration of the loops and at the end of each job. One drain at a time: the lines
        of a project start in the order they were kept. A line being started stays in the list, marked, until its run begins."""
        if not self.waiting:
            return
        told, expired, stopped = [], [], []
        try:
            with self.drain_lock:
                now = self.monotonic()
                with self.queue_lock:
                    expired = [e for e in self.waiting if not e["starting"] and now - e["since"] >= QUEUE_WAIT]
                    self.waiting = [e for e in self.waiting if not any(e is x for x in expired)]
                told += [(e["chat"], "QUEUE_EXPIRED", e["project"]) for e in expired]
                ready = self.session_ready is None or self.session_ready()
                seen = list(self.aside.why)      # the lines of a project set aside wait for it, until they expire
                while ready:
                    with self.queue_lock:
                        oldest = next((e for e in self.waiting if e["project"]["id"] not in seen), None)
                        if oldest is None:
                            break
                        seen.append(oldest["project"]["id"])
                        if oldest["starting"] or oldest["after"] > now:     # being started, or it met a busy router a moment ago: the lines behind it wait too
                            continue
                        oldest["starting"] = True
                    try:
                        with line_received.hold(oldest.get("received")), self.sentences_for(oldest["chat"], oldest["project"]):      # TT-2: the job says its sentences in the language of the chat's sender; 1c: it keeps the line's moment
                            job = self.inherit(self.aside.told(oldest["project"], oldest["chat"], self.line(oldest["project"], oldest["chat"], oldest["text"], oldest, route_pass=oldest.get("route_pass"), stored_line=oldest.get("stored_line"), moment=oldest.get("moment"))))
                        self.start_job(oldest["project"]["id"], "say", job)
                    except shell_kit.Stopping:
                        self.leave(oldest)
                        stopped.append((oldest["chat"], oldest["project"]))
                    except BaseException as e:      # Busy (the slot is taken), a thread that cannot start, or the shell's Stop: the line is not being started
                        with self.queue_lock:
                            oldest["starting"] = False      # it stays, in its place: later drains, its expiry and the stop's message reach it
                        if not isinstance(e, shell_kit.Busy):
                            raise
        finally:
            if expired:
                self.log(f"{len(expired)} waiting line(s) dropped after {QUEUE_WAIT // 60} minutes")
            for chat, project in stopped:
                self.tell_stopped(chat, project)
            for chat, key, project in told:
                with self.sentences_for(chat, project):
                    self.reply(chat, self.t(key, project=project), project)

    def drain_safely(self) -> None:
        try:
            self.drain()
        except Exception as e:  # the loop goes on; the type and the place say what failed, never the content
            self.log(f"the waiting lines could not be looked at: {shell_kit.trail(e)}")

    def job_ended(self, job: dict) -> None:
        """The kit calls this when a job ended and its slot is free: the oldest waiting line of the project is started."""
        self.drain_safely()

    def tell_stopped(self, chat: str, project=None) -> None:
        try:
            with self.sentences_for(chat, project):
                self.reply(chat, self.t("QUEUE_STOPPED", project=project, chat=chat), project)
        except Exception as e:  # best effort: the stop goes on, and the type and the place say what failed, never the content
            self.log(f"a waiting line's chat could not be told of the stop: {shell_kit.trail(e)}")

    def close_queue(self) -> None:
        """At a stop (the end of `serve_loop`, before the runs end and the provider closes): every chat that has a line waiting is told QUEUE_STOPPED
        (best effort) and the lines are forgotten. The messages go out together and the stop waits QUEUE_STOP_WAIT seconds for all of them, so that a
        provider that does not answer cannot hold back the end of the runs. A line already being started runs: its job began before the stop."""
        with self.queue_lock:
            left = [e for e in self.waiting if not e["starting"]]
            self.waiting = [e for e in self.waiting if e["starting"]]
        senders = [threading.Thread(target=self.tell_stopped, args=(e["chat"], e["project"]), daemon=True) for e in left]
        for thread in senders:
            thread.start()
        end = time.monotonic() + QUEUE_STOP_WAIT
        for thread in senders:
            thread.join(max(0.0, end - time.monotonic()))
        late = sum(1 for thread in senders if thread.is_alive())
        if left:
            self.log(f"stopped with {len(left)} waiting line(s): their chats were told" + (f" ({late} message(s) not out in {QUEUE_STOP_WAIT:g} s)" if late else ""))

    def start(self, project: dict, chat: str, op: str, call, moment=None, slot=None) -> bool:
        """A call that may take minutes runs in a thread; a model call takes the project's slot, one at a time. `moment` is that of the line the call reads: a line that is not started ends its plan. True
        when the job started."""
        try:
            self.start_job(project["id"], op, self.inherit(self.aside.told(project, chat, call)), slot=slot)
            return True
        except shell_kit.Busy:
            self.refuse(project, chat, self.t("STILL_WORKING", project=project), moment)
        except shell_kit.Stopping:
            self.settled(moment)
        except Exception:      # the job did not start (no thread, for one)
            self.lost(project, chat, moment)
            raise
        return False

    # --- the loop --------------------------------------------------------------------------------------------

    def handle_safely(self, update: dict) -> None:
        try:
            self.handle(update)
        except Fatal:
            raise
        except Exception as e:  # one update never ends the bridge; the type and the place say what failed, never the content
            self.log(f"an update failed: {shell_kit.trail(e)}")
            if update.get("private") and str(update.get("chat")) == str(update.get("sender")):
                self.aside.broke(str(update.get("chat")))

    def poll_once(self, timeout: int) -> int:
        """One receive and the handling of what it returned. Returns the number of updates handled."""
        found = self.messenger.receive(self.ledger.offset, timeout)
        received = self.wall()      # 1c: two updates of one poll have the same moment
        for update in found["updates"]:
            self.handle_safely(dict(update, received=received))
        try:
            self.ledger.set_offset(found["next_offset"])
        except OSError as e:
            self.log(f"the ledger could not be written ({e.__class__.__name__})")
        return len(found["updates"])

    def listen_loop(self, stop: threading.Event, notice_every: float, session, poll: int = POLL_SECONDS) -> None:
        """The loop for a provider that listens: updates arrive from the session, never by receive, and the ledger's offset
        is not touched. Notices wait until the provider is ready (a card is never sent to one that is not) and are looked
        at again at once when it becomes ready, so a card that failed to go out is sent after a restart."""
        due, seen = 0.0, 0
        self.session_ready = session.is_ready      # no waiting line starts while the provider is not ready
        while not stop.is_set():
            if session.fatal:
                raise Fatal(session.fatal)
            if session.generation != seen:
                seen, due = session.generation, 0.0
            now = time.monotonic()
            if now >= due and session.is_ready():
                self.tick_safely()
                due = time.monotonic() + notice_every
            wait = min(poll, 1.0, max(0.0, due - time.monotonic())) if session.is_ready() else min(poll, 1.0)
            self.drain_safely()
            update = session.next_update(max(wait, 0.05))
            if update is not None:
                self.handle_safely(update)
                if update.get("chat") in self.deferred_chats:   # the person wrote: a kept card can go out now
                    self.deferred_chats.discard(update.get("chat"))
                    due = 0.0

    def serve_loop(self, stop: threading.Event, notice_every: float, poll: int = POLL_SECONDS) -> None:
        """The loop until `stop` is set (or a signal raises the shell's Stop, or the provider is not configured). However it ends, the bridge is stopping
        from then on: no waiting line starts, and each chat with one is told (`close_queue`) while the provider is still open."""
        try:
            self.loop(stop, notice_every, poll)
        finally:
            self.stopping.set()
            self.close_queue()

    def loop(self, stop: threading.Event, notice_every: float, poll: int = POLL_SECONDS) -> None:
        sendfile.sweep()      # S18: a crash may have left the folder of a file that was being sent; the ones older than an hour are removed (this module's prefix, this user's, mode 0700)
        session = getattr(self.messenger, "session", None)
        if session is not None:
            return self.listen_loop(stop, notice_every, session, poll)
        due = 0.0
        while not stop.is_set():
            now = time.monotonic()
            if now >= due:
                self.tick_safely()
                due = time.monotonic() + notice_every
            wait = max(1, min(poll, int(due - time.monotonic())))
            self.drain_safely()
            if any(e["after"] > self.monotonic() for e in list(self.waiting)):      # a line waits out a `RunBusy` pause: look again soon (a held slot is looked at when its job ends)
                wait = min(wait, QUEUE_POLL)
            try:
                self.poll_once(wait)
            except provider.MessengerError as e:
                if e.kind == "not-configured":
                    raise Fatal(e.reason) from None
                self.log(f"the messenger did not answer ({e.kind}); trying again")
                stop.wait(RETRY_SECONDS)
