#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The operations over reminders (package RM-1): make one, list them, forget one, and what the messaging bridge asks of the store to send them. The
words a person types, the caps and the sentences are runtime/reminders.py; the table is migration 20 of the store; the bridge's part is
runtime/messaging_remind.py.

A reminder is a stored one-shot notice: the person's own words, sent at a moment to the chat that made it, by the messaging bridge, with no model in
between. It is a notice and never an effect (limit L51, contracts/runtime.md): it reaches only a sender the project lists, only in that sender's own
private chat, with text that sender (or the person at the terminal) wrote, and nothing is done in the world.

  remind(project, when, text[, to])     make a reminder. From a messaging app: for the sender who asks, in their own chat (`to` is refused). From the
                                        terminal or the page: for the listed sender `to` names (`<platform>:<id>`), who must hold the group `reminders`
                                        (the terminal), or that a reference of `reminder_recipients` stands for (the page, which never holds an id)
  reminder_recipients(project)          the page's list of who may get a reminder: a reference and a short name for each, never an id
  reminders_read(project)               the waiting reminders and the ones that did not go out in the last 7 days. From a messaging app, only the ones
                                        for the sender who asks, and no text when the project's notices are `count`
  reminder_forget(project, id)          cancel a waiting reminder (from a messaging app, one of yours)

Who may call what is the table of operations (runtime/operations.py: the group `reminders`, in no default policy, never on the MCP mode) and, for a
messaging sender, `ops_actor.guard` (the profile of THAT sender, read from the configuration loaded for this call).

What the bridge asks, not operations of the table (no sender can type them; the bridge calls them from its tick):

  reminders_due(project, platform)      the reminders of the platform that are due now and may go out, each one CLAIMED (`sending`) in the same call;
                                        the ones later than the late window end `missed`; the ones whose sender is no longer listed, or whose profile no
                                        longer holds the group, end `dropped`: the configuration and the profile are read now, not when it was made
  reminders_sent(project, id)           the line went out: `sent`
  reminders_retry(project, id)          it did not (a failed or deferred send): `open` again, tried after a pause of 1, 2, 4, 8 ... minutes until the window ends

The text of a reminder is the person's own words. It is never written to a log, never put in a notice, an error or a catalog, and never in the store's
export; it leaves the store through `reminders_read` and `reminders_due` alone, and only toward the chat of the sender it was made for (or the terminal
and the page, which are the person's own). A text that looks like a credential is refused when the reminder is made.

Sibling of runtime/ops.py, which exposes the operations under their names. The shared names come from ops_core, read as `core.<name>` at call time.
It reaches no operation of ops.py. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import hashlib
import hmac
import os
import secrets
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import operations  # noqa: E402
import ops_actor  # noqa: E402
import natural  # noqa: E402  (the same folder: a request in the person's own words, package NR-1)
import turn_gate  # noqa: E402  (the same folder: `complete_reminder`, the one home of the call to the reminder question engine, and the code guard it passes)
import ops_core as core  # noqa: E402
import messaging_delivery  # noqa: E402  (the name of an app as a person calls it)
import person_text  # noqa: E402  (the limit of a person's text, asked before the line is read)
import reminders as rm  # noqa: E402
import workcopy  # noqa: E402

MESSAGING = "messaging"
PAGE = "page"
REF_KEY = secrets.token_bytes(32)      # made once in each process and kept nowhere: a reference is good until the service stops, and no reader of the page can try ids against it
REF_CHARS = 16
UTC = datetime.timezone.utc


def now() -> datetime.datetime:
    """The clock a reminder's time is read from: the machine's local time, with its zone. A test replaces this function."""
    return datetime.datetime.now().astimezone()


def local_of(instant: datetime.datetime) -> datetime.datetime:
    """An instant read in the machine's local time of THAT day (its rules then, a clock change included). A test replaces it with the rules of the
    zone it stands for."""
    return instant.astimezone()


def day_start(clock: datetime.datetime) -> datetime.datetime:
    """The real start of the local day of `clock`, by the rules of that day (not the offset `clock` carries: on the day a clock changes the two differ)."""
    return local_at(datetime.datetime.combine(clock.date(), datetime.time(0, 0)))


def local_at(naive: datetime.datetime) -> datetime.datetime:
    """The aware datetime of a local wall time, by the rules of the machine's zone on that day (a clock change included). A test replaces it with the
    rules of the zone it stands for."""
    return naive.astimezone()


def _fail(sentence: str, code: int = 1) -> "core.OpsError":
    return core.OpsError(sentence, code)


def _iso(moment: datetime.datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _moment(text: str) -> datetime.datetime:
    return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=UTC)


def _listed(cfg: dict, platform: str) -> list:
    return list(((cfg.get("messaging") or {}).get("senders") or {}).get(platform) or [])


def _notices_text(cfg: dict) -> bool:
    return ((cfg.get("messaging") or {}).get("notices") or "text") == "text"


def _key(platform: str, chat: str) -> str:
    return operations.sender_key(platform, chat)


def _people(cfg: dict) -> list:
    """The people the project lists, in the order of its settings: {"key": the sender key, "shown": "Telegram 1", the app and the place in that app's list,
    "profile"}. The place counts everyone listed, so a person who may not get a reminder changes nobody's number; taking a person off the list moves the ones after."""
    out, places = [], {}
    for platform, idents in ((cfg.get("messaging") or {}).get("senders") or {}).items():
        app = messaging_delivery.app_name(platform)
        for ident in idents:
            places[app] = places.get(app, 0) + 1
            key = _key(platform, ident)
            out.append({"key": key, "shown": f"{app} {places[app]}", "profile": ops_actor.profile_of(cfg, key)})
    return out


def _may_get(cfg: dict, key: str) -> bool:
    return operations.permitted("remind", MESSAGING, cfg["channels"], None, key)


def _ref(cfg: dict, key: str) -> str:
    """The page's name for one listed person of one project: a keyed hash, so it says nothing of the id, and the same person of another project has another."""
    return hmac.new(REF_KEY, f"{os.path.realpath(cfg['project'])}\0{key}".encode("utf-8"), hashlib.sha256).hexdigest()[:REF_CHARS]


def reminder_recipients(project: str) -> dict:
    """Who may get a reminder (#1523), for the page: {"recipients": [{"ref", "shown", "profile"}], "listed": how many people the project lists}. `remind` from the
    page takes a `ref`. A listed person whose profile lacks the group `reminders` is left out; the count tells that from a project that lists nobody. No id is in it."""
    cfg = core.context(project)["cfg"]
    people = _people(cfg)
    return {"recipients": [{"ref": _ref(cfg, p["key"]), "shown": p["shown"], "profile": p["profile"]} for p in people if _may_get(cfg, p["key"])], "listed": len(people)}


def _of_ref(cfg: dict, ref) -> str:
    """The sender key a reference of the page stands for now: read from the settings of this call, so a person taken off the list, or who lost the group, is refused.
    The refusal repeats nothing of what was sent."""
    if isinstance(ref, str):
        for person in _people(cfg):
            if hmac.compare_digest(_ref(cfg, person["key"]).encode(), ref.encode("utf-8", "replace")) and _may_get(cfg, person["key"]):
                return person["key"]
    raise _fail(rm.CHOOSE_AGAIN)


def _shown(row: dict, cfg: dict, with_text: bool, channel=None) -> dict:
    """A reminder as a shell reads it: when, for whom (the profile and the platform, never the id; on the page the name `reminder_recipients` gives, while the
    person is listed), and the text only if `with_text`."""
    out = {"id": row["id"], "due": row["due_local"].replace("T", " "), "zone": row["zone"], "status": row["status"], "platform": row["platform"],
           "for": f"{ops_actor.profile_of(cfg, _key(row['platform'], row['chat']))} on {row['platform']}",
           "created_by": ops_actor.public(row["created_by"])}
    if channel == PAGE:
        out["for"] = next((f"{p['shown']} ({p['profile']})" for p in _people(cfg) if p["key"] == _key(row["platform"], row["chat"])), out["for"])
    if row.get("why"):
        out["why"] = row["why"]
    if with_text:
        out["text"] = row["text"]
    return out


def _own(row: dict, channel, sender) -> None:
    """On a messaging app a sender sees and forgets only the reminders made for THEM (their platform and chat); another's is answered as one that
    does not exist, so that the answer tells nothing of it."""
    if channel != MESSAGING:
        return
    platform, ident = ops_actor.split(sender)
    if (row["platform"], row["chat"]) != (platform, ident):
        raise _fail(rm.NO_SUCH.format(n=row["id"]))


def remind(project: str, when: str | None = None, text: str | None = None, to: str | None = None, channel: str | None = None, sender: str | None = None,
           said: str | None = None, how: str = "trigger", draft: dict | None = None) -> dict:
    """Make a reminder. `when` is HH:MM, YYYY-MM-DD HH:MM or in <n>m|h|d (runtime/reminders.py resolve), `text` the words to send. Returns {"reminder":
    the reminder as a shell reads it (with its text), "reply": the sentence a terminal or a page shows, "human": the facts a chat shows (the day, the time, the
    zone, the days from today, and whether a time with no day rolled over to tomorrow)}. A refusal is an OpsError whose message is the sentence the person
    reads (code 2 for a usage error).

    `said` is the person's own line instead of `when` and `text` (the messaging bridge passes it, package NR-1; no shell of the table does): it is read with the
    clock by runtime/natural.py, `how` says as what ("trigger": it starts with a remind word, "bare": it may be a note or an event, "command": the words after
    `/remind`), and `draft` is the question the previous line was asked, which `said` answers. The policy is asked before the line is read. What comes back
    is the reminder made (only for a draft the person confirmed: free text is never made at once, so a first line comes back as {"ask": ...} with the reading to show, after the checks of the grammar and the credential scan), or {"ask": the draft to keep}, or {"event": True} (the person chose the calendar), {"cancel": True} (the person gave it up),
    {"forget": [ids]} (the person said yes to cancelling those reminders: the bridge cancels them one by one, each under its own policy), or {"declined": True}
    (a line that does not answer the draft); a question stores nothing."""
    ctx = core.context(project)
    cfg = ctx["cfg"]
    ops_actor.guard(ctx, "remind", channel, sender)
    if channel == MESSAGING:
        if to is not None:
            raise _fail("A reminder made from a messaging app goes to your own chat.", 2)
        recipient = sender
        platform, ident = ops_actor.split(sender)
        if ident not in _listed(cfg, platform):
            raise _fail(rm.NOT_LISTED)
    elif channel == PAGE:      # the page never holds an id: `to` is a reference of `reminder_recipients`
        platform, ident = ops_actor.split(_of_ref(cfg, to))
    else:
        platform, ident = ops_actor.split(to)
        if not platform:
            raise _fail(rm.TERMINAL_USAGE, 2)
        recipient = to
        if ident not in _listed(cfg, platform):
            raise _fail(f"{to} is not a listed sender of this project: messaging.senders.{platform} in runtime.json lists the senders", 2)
        if not operations.permitted("remind", MESSAGING, cfg["channels"], None, recipient):
            raise _fail(f"{to} does not hold the group reminders: add it to the sender's profile in runtime.json and accept the file with "
                        "--widen (the group is in no default policy)", 1)
    too_long = person_text.refusal(said, cfg, "parts")
    if too_long:
        raise _fail(too_long, 2)
    if draft and draft.get("line") and person_text.problem(f"{draft['line']} {said}", person_text.limit_of(cfg)):
        return {"declined": True}      # an answer is read again with the line it completes, which would grow with no end: past the limit the question is dropped and the text is a line of its own
    clock = now()

    def check(when, text):
        """The words and the moment, under every check of the grammar and the credential scan: a moment that has passed, a day the calendar lacks, one more than 366 days ahead
        and a text that looks like a credential are refused with the sentence the person reads."""
        try:
            words = rm.clean_text(text)
            found = rm.resolve(when, clock, local_at, local_of)
        except ValueError as e:
            message = str(e)
            if said is not None and message == rm.PAST.format(now=clock.strftime("%Y-%m-%d %H:%M")):          # a person reads a day and a month, not an ISO date
                message = rm.PAST.format(now=clock.strftime("%d/%m/%Y %H:%M"))
            if channel == PAGE and message == rm.USAGE:
                message = rm.PAGE_TIME
            raise _fail(message, 2) from None
        labels = workcopy.credential_findings(words)
        if labels:
            raise _fail(rm.CREDENTIAL.format(labels=", ".join(sorted(set(labels)))), 2)
        return words, found
    if said is not None:
        understood = turn_gate.complete_reminder(draft, said, clock) if draft else natural.understand(said, clock, how)
        if understood is None:
            return {"declined": True}
        if understood.get("cancel"):
            return {"cancel": True, "kept": bool(understood.get("kept"))}
        if understood.get("event"):
            if draft and draft.get("readings"):          # the kind question was answered "event": the reading it showed and the words go to the write (package NR-5)
                return {"event": True, "reading": understood.get("reading") or draft["readings"][0], "text": draft.get("text") or "", "line": draft.get("line") or ""}
            return {"event": True}
        if understood.get("forget"):
            return {"forget": understood["forget"]}
        if "ask" in understood:
            shown = understood["ask"]
            if shown["need"] in ("confirm", "kind") and shown["readings"] and shown["text"]:
                check(shown["readings"][0]["when"], shown["text"])          # refused now, before the reading is shown: never offered to be confirmed
            return {"ask": shown}
        when, text = understood["when"], understood["text"]
    words, found = check(when, text)
    row = _add_row(ctx, cfg, clock, words, found["wall"], _iso(found["due"]), found["zone"], platform, ident, ops_actor.label(cfg, channel, sender) or "terminal")
    due_day = found["due"].date()
    human = {"date": due_day.isoformat(), "time": found["wall"][11:16], "zone": found["zone"], "rel": (due_day - clock.date()).days,
             "far": due_day.year != clock.date().year, "rolled": bool(rm.is_time_only(when)) and due_day > clock.date()}
    return {"reminder": _shown(row, cfg, True, channel), "reply": rm.SET.format(id=row["id"], wall=found["wall"].replace("T", " "), zone=found["zone"]), "human": human}


def _add_row(ctx: dict, cfg: dict, clock: datetime.datetime, words: str, wall: str, due_utc: str, zone: str, platform: str, ident: str, label: str) -> dict:
    """Write one reminder under the caps (the project's, the chat's, the day's); the caps' refusals are the sentences the person reads."""
    store = ctx["store"]
    try:
        return store.reminder_add(ctx["conn"], text=words, due_local=wall, due_utc=due_utc, zone=zone, platform=platform, chat=ident, created_by=label,
                                  max_open=rm.OPEN_MAX, max_day=rm.DAY_MAX, max_open_chat=rm.OPEN_CHAT_MAX, day_since=_iso(day_start(clock)), created_at=_iso(clock))
    except store.StoreError as e:
        if str(e) == store.REMINDER_OPEN_FULL:
            raise _fail(rm.OPEN_FULL.format(n=rm.OPEN_MAX)) from None
        if str(e) == store.REMINDER_CHAT_FULL:
            raise _fail(rm.CHAT_FULL.format(n=rm.OPEN_CHAT_MAX)) from None
        if str(e) == store.REMINDER_DAY_FULL:
            raise _fail(rm.DAY_FULL.format(n=rm.DAY_MAX)) from None
        raise _fail(str(e), e.code) from None


def reminders_read(project: str, channel: str | None = None, sender: str | None = None) -> dict:
    """The waiting reminders (soonest first) and the ones that went unsent in the last RECENT_DAYS days (`missed`, `dropped`; newest first), the clock
    now and the limits. From a messaging app only the reminders made for the sender who asks, and no text when the project's notices are `count`; the
    terminal and the page, which are the person's own, see them all with their text."""
    ctx = core.context(project)
    cfg = ctx["cfg"]
    ops_actor.guard(ctx, "reminders", channel, sender)
    store, clock = ctx["store"], now()
    platform = chat = None
    if channel == MESSAGING:
        platform, chat = ops_actor.split(sender)
    since = _iso(clock.astimezone(UTC) - datetime.timedelta(days=rm.RECENT_DAYS))
    waiting = core._stored(ctx, store.reminders_list, ("open", "sending"), platform, chat)
    gone = core._stored(ctx, store.reminders_list, ("missed", "dropped"), platform, chat, since, rm.RECENT_MAX)
    with_text = channel != MESSAGING or _notices_text(cfg)
    return {"now": clock.strftime("%Y-%m-%d %H:%M"), "zone": rm.zone_name(clock),
            "open": [_shown(r, cfg, with_text, channel) for r in waiting], "not_sent": [_shown(r, cfg, with_text, channel) for r in gone],
            "limits": {"open": rm.OPEN_MAX, "per_chat_per_day": rm.DAY_MAX, "text_characters": rm.TEXT_MAX, "late_window_hours": rm.LATE_WINDOW // 3600}}


def _forget_matching(project: str, words: list, channel, sender, at: str | None = None, preview: bool = False) -> dict:
    """Find, among the sender's waiting reminders, the one whose words hold every word of `words` (what the person said of it, folded) and, with `at` (the hour the
    person said: "the 9 o'clock one"), whose moment is that hour. Without `at` and exactly one match it is cancelled as `reminder-forget` by number does; with `at`
    it is only shown ({"preview": ...}: an hour is not a name, so the bridge confirms). {"choose": [the reminders that match]} when several do, {"none": True}
    when none does. With `preview` (CB-8: a line the interpreter or the router read, never the bridge's own forms) the one reminder that matches is only shown, as `reminder-forget` by number
    shows it ({"preview": ..., "human": ...}), whatever the words: the person's yes is what cancels it."""
    ctx = core.context(project)
    cfg = ctx["cfg"]
    ops_actor.guard(ctx, "reminder-forget", channel, sender)
    platform = chat = None
    if channel == MESSAGING:
        platform, chat = ops_actor.split(sender)
    keys = [w for w in words if isinstance(w, str) and w]
    times = set()
    if at is not None:
        parsed = natural.nt.parse(at, now())
        if parsed is not None and "when" in parsed:
            times = {parsed["reading"]["time"]}
        elif parsed is not None and "ask" in parsed:
            times = {r["time"] for r in parsed["ask"]}
    waiting = core._stored(ctx, ctx["store"].reminders_list, ("open",), platform, chat)

    found = [r for r in waiting if (keys or times) and rm.holds(r["text"], keys) and (not times or r["due_local"][11:16] in times)]          # whole words (runtime/reminders.py `holds`): "9" is not "9h", "dent" is not "dentist"
    if not found or (at is not None and not times):
        return {"none": True}
    with_text = channel != MESSAGING or _notices_text(cfg)
    if len(found) > 1:
        return {"choose": [_shown(r, cfg, with_text) for r in found]}
    if preview or at is not None or (keys and all(k.isdigit() for k in keys)):          # an hour, or nothing but numbers, is no name: shown and confirmed, never acted on
        return reminder_forget(project, found[0]["id"], channel, sender, preview=True)
    return reminder_forget(project, found[0]["id"], channel, sender)


def reminder_forget(project: str, reminder_id: int | None = None, channel: str | None = None, sender: str | None = None, matching: list | None = None,
                    at: str | None = None, preview: bool = False) -> dict:
    """Cancel a waiting reminder. From a messaging app only one made for the sender who asks (any other is answered as one that does not exist). `matching` is
    what the person said of it instead of its number, and `at` the hour they said (the messaging bridge passes them, package NR-1; no shell of the table does): see
    `_forget_matching`. With `preview` the reminder is checked and shown, not cancelled ({"preview": the reminder, "human": ...}): the bridge asks "cancel it?"."""
    if matching is not None or at is not None:
        return _forget_matching(project, matching or [], channel, sender, at, preview)
    if type(reminder_id) is not int or reminder_id < 1:
        raise _fail("a reminder is a whole number", 2)
    ctx = core.context(project)
    cfg = ctx["cfg"]
    ops_actor.guard(ctx, "reminder-forget", channel, sender)
    store = ctx["store"]
    try:
        row = store.reminder_get(ctx["conn"], reminder_id)
    except store.StoreError:
        raise _fail(rm.NO_SUCH.format(n=reminder_id)) from None
    _own(row, channel, sender)
    if row["status"] == "sending":
        raise _fail(rm.BEING_SENT.format(n=reminder_id))
    if row["status"] != "open":
        raise _fail(rm.NOT_WAITING.format(n=reminder_id, status=row["status"]))
    with_text = channel != MESSAGING or _notices_text(cfg)
    if preview:
        human = {**natural.info_of(row["due_local"][:10], row["due_local"][11:16], now().date()), "zone": row["zone"]}
        return {"preview": _shown(row, cfg, with_text), "human": human}
    try:
        done = store.reminder_end(ctx["conn"], reminder_id, "cancelled", at=_iso(now()))
    except store.StoreError:      # it was claimed between the read and the end: the bridge is sending it
        raise _fail(rm.BEING_SENT.format(n=reminder_id)) from None
    human = {**natural.info_of(done["due_local"][:10], done["due_local"][11:16], now().date()), "zone": done["zone"]}
    return {"reminder": _shown(done, cfg, with_text, channel), "reply": rm.FORGOT.format(id=reminder_id), "human": human}


def reminder_restore(project: str, reminder_id: int | None = None, channel: str | None = None, sender: str | None = None) -> dict:
    """Bring back a reminder that was cancelled in the last RESTORE_SECONDS: a NEW reminder with the same words, moment, zone and chat (the record of the cancelled
    one is never changed). From a messaging app: the last one the sender cancelled. From the terminal or the page: the one `reminder_id` names. {"none": True}
    when there is nothing to bring back; refused when its time is less than a minute away or it is already back."""
    ctx = core.context(project)
    cfg = ctx["cfg"]
    ops_actor.guard(ctx, "reminder-restore", channel, sender)
    store, clock = ctx["store"], now()
    platform = chat = None
    if channel == MESSAGING:
        platform, chat = ops_actor.split(sender)
    since = _iso(clock.astimezone(UTC) - datetime.timedelta(seconds=rm.RESTORE_SECONDS))
    rows = core._stored(ctx, store.reminders_list, ("cancelled",), platform, chat, since, rm.RECENT_MAX)
    if reminder_id is not None:
        rows = [r for r in rows if r["id"] == reminder_id]
    if not rows:
        return {"none": True}
    rows.sort(key=lambda r: (r["ended_at"] or "", r["id"]), reverse=True)          # the most recent first
    waiting = core._stored(ctx, store.reminders_list, ("open", "sending"), platform, chat)
    back = lambda r: any(w["text"] == r["text"] and w["due_utc"] == r["due_utc"] and (w["platform"], w["chat"]) == (r["platform"], r["chat"]) for w in waiting)      # noqa: E731
    fresh = [r for r in rows if not back(r)]          # the most recent one that is not already back: each has its own ten minutes
    if not fresh:
        raise _fail(rm.ALREADY_BACK.format(n=rows[0]["id"]))
    row = fresh[0]
    if (_moment(row["due_utc"]) - clock.astimezone(UTC)).total_seconds() < rm.MIN_AHEAD:
        raise _fail(rm.RESTORE_TOO_LATE.format(n=row["id"]))
    new = _add_row(ctx, cfg, clock, row["text"], row["due_local"], row["due_utc"], row["zone"], row["platform"], row["chat"],
                   ops_actor.label(cfg, channel, sender) or "terminal")
    with_text = channel != MESSAGING or _notices_text(cfg)
    human = {**natural.info_of(row["due_local"][:10], row["due_local"][11:16], clock.date()), "zone": row["zone"], "rolled": False}
    return {"reminder": _shown(new, cfg, with_text, channel), "reply": rm.BACK.format(old=row["id"], new=new["id"]), "restored": row["id"], "human": human}


# --- what the bridge asks of the store ----------------------------------------------------------------------------------------------


def reminders_due(project: str, platform: str, moment: datetime.datetime | None = None) -> dict:
    """The reminders of `platform` that go out now: {"send": [{"id", "chat", "late" (seconds), "due_local", "text" (only when the project's notices carry
    text)}], "missed": n, "dropped": n}, each of `send` claimed (`sending`) by this call, at most PER_TICK of them. One that is later than the late window
    ends `missed`. One whose sender is no longer listed for the platform, or whose profile no longer holds the group, ends `dropped`: nothing is sent to
    them. Both are read from the accepted configuration of this call. `moment` is for a test; the clock is `now()`."""
    ctx = core.context(project)
    cfg, store = ctx["cfg"], ctx["store"]
    clock = moment or now()
    core._stored(ctx, store.reminders_reclaim, _iso(clock.astimezone(UTC) - datetime.timedelta(seconds=rm.CLAIM_STALE)))
    with_text = _notices_text(cfg)
    listed = _listed(cfg, platform)
    out = {"send": [], "missed": 0, "dropped": 0}
    for row in core._stored(ctx, store.reminders_due, platform, _iso(clock)):
        word, late = rm.verdict(_moment(row["due_utc"]), clock)
        if word == "missed":
            core._stored(ctx, store.reminder_end, row["id"], "missed", why="late", at=_iso(clock))
            out["missed"] += 1
            continue
        why = None
        if row["chat"] not in listed:
            why = "sender removed"
        elif not operations.permitted("remind", MESSAGING, cfg["channels"], None, _key(platform, row["chat"])):
            why = "not permitted"
        if why:
            core._stored(ctx, store.reminder_end, row["id"], "dropped", why=why, at=_iso(clock))
            out["dropped"] += 1
            continue
        if len(out["send"]) >= rm.PER_TICK:
            break
        if not core._stored(ctx, store.reminder_claim, row["id"], _iso(clock)):
            continue
        item = {"id": row["id"], "chat": row["chat"], "late": late, "due_local": row["due_local"]}
        if with_text:
            item["text"] = row["text"]
        out["send"].append(item)
    return out


def reminders_sent(project: str, reminder_id: int) -> dict:
    """The line of a claimed reminder went out: it ends `sent`."""
    ctx = core.context(project)
    return {"id": core._stored(ctx, ctx["store"].reminder_end, reminder_id, "sent", at=_iso(now()))["id"]}


def reminders_retry(project: str, reminder_id: int) -> dict:
    """The line of a claimed reminder did not go out (a failed or deferred send): it is open again and is not offered before a pause that doubles with
    each failure (1, 2, 4, 8 ... minutes, `reminders.retry_delay`), until the late window ends it `missed`. Returns {"id", "open", "retry_after"}."""
    ctx = core.context(project)
    store = ctx["store"]
    failed = core._stored(ctx, store.reminder_get, reminder_id)["attempts"] + 1
    after = _iso(now().astimezone(UTC) + datetime.timedelta(seconds=rm.retry_delay(failed)))
    return {"id": reminder_id, "open": core._stored(ctx, store.reminder_release, reminder_id, after), "retry_after": after}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
