"""What a messaging app did not deliver, recorded and shown (CLOUD-FAILED): runtime/messaging_delivery.py, the two events of `ListenSession.take`, the state of
the bridge in the service (runtime/service_bridge.py). Offline; invented numbers.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging_delivery.py
"""
from __future__ import annotations

import json
import os
import stat
import time

import pytest

import standin_tree as st

delivery = st.load("messaging_delivery")
providers = st.load("messaging_provider")
service_bridge = st.load("service_bridge")

APP = "chirp"
START = 1_800_000_000.0


class Clock:
    now = START

    def __call__(self):
        return self.now


@pytest.fixture
def lab(tmp_path):
    class Lab:
        folder, clock, logs = str(tmp_path), Clock(), []

        def open(self):
            return delivery.Deliveries(self.folder, APP, self.logs.append, self.clock)

        def file(self):
            return json.loads((tmp_path / f"messaging-{APP}-delivery.json").read_text(encoding="utf-8"))
    Lab.logs = []
    return Lab()


def fail(code=7, cause="payment", **more):
    return {"event": "undelivered", "code": code, "cause": cause, **more}


def arrived(*still):
    return {"event": "delivered", "still": list(still)}


@pytest.mark.parametrize("cause", sorted(delivery.CAUSES))
def test_each_cause_is_in_the_record_and_in_the_state_with_a_plain_sentence(lab, cause):
    lab.open().take(fail(7, cause))
    [entry] = delivery.failing(lab.folder, APP)
    everyone, look = delivery.CAUSES[cause]
    text = lab.file()["entries"][0]["text"]
    assert entry["since"] == "2027-01-15T08:00:00Z" and entry["code"] == 7 and entry["count"] == 1
    assert "since 2027-01-15 08:00 UTC" in text and look in text and "Chirp gave the code 7." in text
    assert text.startswith("Chirp is not delivering messages" if everyone else "A message ") and "your computer" not in text
    assert ("to one person" in text) == (cause in delivery.ONE_PERSON) and lab.logs == [text]


def test_the_sentences_a_person_reads():
    entry = {"code": 131026, "cause": "person", "since": "2027-01-15T08:00:00Z", "count": 1}
    assert delivery.said("whatsapp-cloud", entry).startswith("A message to one person was not delivered since 2027-01-15 08:00 UTC. Check the person's number")
    assert delivery.said("whatsapp-cloud", {**entry, "count": 3}).startswith("3 messages to one person or more were not delivered since 2027-01-15 08:00 UTC.")
    assert delivery.said("whatsapp-cloud", {**entry, "code": 131042, "cause": "payment"}).startswith("WhatsApp is not delivering messages since 2027-01-15 08:00 UTC (1 so far).")
    assert "WhatsApp gave the code 999. Its meaning is in WhatsApp's own help." in delivery.said("whatsapp-cloud", {**entry, "code": 999, "cause": "unknown"})


def test_a_run_of_one_failure_is_one_entry_and_one_log_line_and_the_file_does_not_grow(lab):
    d = lab.open()
    for n in range(500):
        lab.clock.now = START + n
        d.take(fail())
    [entry] = lab.file()["entries"]
    assert entry["count"] == 500 and entry["since"] == delivery.stamp(START) and entry["last"] == delivery.stamp(START + 499) and len(lab.logs) == 1
    assert stat.S_IMODE(os.stat(delivery.path_of(lab.folder, APP)).st_mode) == 0o600 and len(os.listdir(lab.folder)) == 1


def test_the_first_message_that_arrives_ends_it_and_the_record_keeps_when(lab):
    d = lab.open()
    d.take(fail())
    lab.clock.now += 60
    d.take(arrived())
    assert delivery.failing(lab.folder, APP) == [] and lab.file()["entries"][0]["until"] == delivery.stamp(START + 60)
    assert "delivered again" in lab.logs[-1] and len(lab.logs) == 2
    d.take(arrived())
    assert len(lab.logs) == 2


def test_only_what_no_longer_fails_ends(lab):
    d = lab.open()
    d.take(fail(7))
    d.take(fail(8, "person"))
    d.take(arrived(8))
    assert [e["code"] for e in delivery.failing(lab.folder, APP)] == [8] and "not all" in lab.logs[-1]


def test_failures_that_come_and_go_or_differ_each_time_stay_bounded(lab):
    d = lab.open()
    for n in range(300):
        lab.clock.now = START + n
        d.take(fail())
        d.take(arrived())
    assert len(lab.file()["entries"]) == delivery.ENTRIES_MAX and len(lab.logs) == 2, "one start and one end within the hour"
    d.take(fail(1))
    for n in range(100, 100 + delivery.ENTRIES_MAX - 1):
        d.take(fail(n))
        d.take(arrived(1))
    assert delivery.failing(lab.folder, APP)[0]["code"] == 1, "what is over leaves before what goes on"


def test_a_failure_that_comes_back_within_the_hour_gets_its_line_after_it(lab):
    d = lab.open()
    d.take(fail())
    d.take(arrived())
    d.take(fail())
    assert "delivered again" in lab.logs[-1]
    for n in range(1, 50):
        lab.clock.now = START + n * 3600
        d.take(fail())
    assert len(lab.logs) == 3 and "is not delivering" in lab.logs[-1]


def test_the_record_survives_a_restart_and_the_run_goes_on(lab):
    lab.open().take(fail())
    lab.clock.now += 60
    lab.open().take(fail())
    [entry] = delivery.failing(lab.folder, APP)
    assert entry["count"] == 2 and entry["since"] == delivery.stamp(START)
    lab.open().take(arrived())
    assert delivery.failing(lab.folder, APP) == []


def test_nothing_else_of_an_event_is_kept_and_a_wrong_one_is_refused(lab):
    d = lab.open()
    assert d.take(fail(7, "a made-up cause", chat="5511900000000", reason="planted words", text="planted words"))
    said = json.dumps(lab.file()) + "".join(lab.logs)
    assert "5511900000000" not in said and "planted" not in said and "made-up" not in said and lab.file()["entries"][0]["cause"] == "unknown"
    for bad in (fail("7"), fail(True), fail(-1), fail(10 ** 12), {"event": "delivered"}, {"event": "delivered", "still": ["x"]}, {"event": "ready"}):
        assert d.take(bad) is False
    assert d.take(fail(None, ["x"])) and "gave no code" in lab.file()["entries"][-1]["text"]


@pytest.mark.parametrize("text", ["{", "[]", '{"version": 9, "entries": []}', '{"version": 1, "entries": [{"code": 7}]}', '{"version": 1, "entries": [{"cause": []}]}',
                                  '{"version": 1, "entries": [{"code": 7, "cause": [], "count": 1, "since": "", "last": "", "text": "", "until": null}]}',
                                  '{"version": 1, "entries": [{"code": 7, "cause": "person", "count": 1, "since": "", "last": "", "text": ""}]}'])
def test_a_record_that_cannot_be_read_starts_again_and_stops_nothing(lab, tmp_path, text):
    (tmp_path / f"messaging-{APP}-delivery.json").write_text(text, encoding="utf-8")
    assert delivery.failing(lab.folder, APP) == []
    d = lab.open()
    assert "could not be read" in lab.logs[0] and (tmp_path / f"messaging-{APP}-delivery.json.unreadable").read_text(encoding="utf-8") == text
    d.take(fail())
    assert len(delivery.failing(lab.folder, APP)) == 1


def test_a_record_that_cannot_be_written_is_said_once_and_the_failure_is_still_in_the_log(lab):
    d = delivery.Deliveries(os.path.join(lab.folder, "gone"), APP, lab.logs.append, lab.clock)
    for _ in range(5):
        d.take(fail())
    assert len(lab.logs) == 2 and "could not be written" in lab.logs[0] and "is not delivering" in lab.logs[1]


def test_an_end_that_could_not_be_written_is_written_later(lab, monkeypatch):
    d = delivery.Deliveries(lab.folder, APP, lab.logs.append, lab.clock, write_again=0.02)
    d.take(fail())
    real, full = os.replace, [1]

    def replace(a, b):
        if full:
            full.pop()
            raise OSError(28, "no space")
        return real(a, b)
    monkeypatch.setattr(delivery.os, "replace", replace)
    d.take(arrived())
    end = time.monotonic() + 5
    while delivery.failing(lab.folder, APP) and time.monotonic() < end:
        time.sleep(0.01)
    assert delivery.failing(lab.folder, APP) == [] and len(os.listdir(lab.folder)) == 1


# --- the provider's events and the state of the bridge -------------------------------------------------------------------------------------


def line(event) -> bytes:
    return json.dumps(event).encode()


def test_the_session_hands_the_events_over_and_they_are_not_the_state_of_the_run(lab):
    logs = []
    session = providers.ListenSession(None, APP, None, None, log=logs.append, deliveries=lab.open())
    run = providers.Run(None)
    session.take(run, line(fail()))
    assert len(delivery.failing(lab.folder, APP)) == 1 and (run.kind, run.reason) == (None, None) and logs == []
    session.take(run, line(arrived()))
    assert delivery.failing(lab.folder, APP) == []
    session.take(run, line(fail("x")))
    assert logs == ["an event that is not valid was dropped (undelivered)"]


def test_the_bridge_s_shell_gives_the_record_to_the_session_it_opens(lab, monkeypatch, tmp_path):
    messaging = st.load("messaging")
    opened, given = [], {}

    class Session:
        def __init__(self, *args, **options):
            given.update(options)
            self.inbox = []

        def start(self):
            opened.append(1)

        def close(self):
            pass
    messenger = messaging.providers.Messenger(APP)
    monkeypatch.setattr(messaging.providers, "ListenSession", Session)
    monkeypatch.setattr(messenger, "capabilities", lambda: {"listen": True})
    monkeypatch.setattr(messaging.shell_kit, "projects_of", lambda paths, ops, log=None: [{"id": "p", "name": "p", "path": lab.folder, "data_dir": lab.folder}])
    monkeypatch.setattr(messaging.messaging_stop.StopBridge, "serve_loop", lambda self, *a: None)
    assert messaging.serve([lab.folder], APP, messenger=messenger, log=lab.logs.append, state_dir=lab.folder, out=open(os.devnull, "w")) == 0
    assert opened and given["deliveries"].take(fail()) and len(delivery.failing(lab.folder, APP)) == 1


def test_a_record_that_fails_in_any_way_does_not_end_the_reading():
    class Broken:
        def take(self, event):
            raise KeyError("planted")
    logs = []
    session = providers.ListenSession(None, APP, None, None, log=logs.append, deliveries=Broken())
    session.take(providers.Run(None), line(fail()))
    assert logs == ["what became of a message could not be recorded (KeyError)"]


def test_a_session_with_no_record_says_it_once_in_the_log():
    logs = []
    session = providers.ListenSession(None, APP, None, None, log=logs.append)
    for event in (fail(), fail(), arrived()):
        session.take(providers.Run(None), line(event))
    assert len(logs) == 1 and "did not deliver" in logs[0]


def test_the_state_of_the_bridge_says_it_while_it_lasts(lab):
    child = service_bridge.Child(APP, ["/p"], {"OPENHORA_STATE_DIR": lab.folder}, lambda text: None)
    plain = {"platform": APP, "state": "stopped", "exit_code": None}
    assert child.state() == plain
    d = lab.open()
    d.take(fail())
    [entry] = child.state()["delivery"]
    assert set(entry) == {"code", "cause", "since", "last", "count"} and {k: child.state()[k] for k in plain} == plain
    d.take(arrived())
    assert child.state() == plain
