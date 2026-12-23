"""The workshop: benches by the hour. Rules: docs/policy/workshop.md.

A bench is booked for whole hours. Who stays longer pays for every started ten minutes, because the next person is
standing there with a chair.
"""
from toollib import charges, dates, members
from toollib.errors import refuse
from toollib.settings import settings

BENCHES = ("1", "2", "3", "4")


def _minutes(clock):
    hours, _, minutes = clock.partition(":")
    if not (hours.isdigit() and minutes.isdigit() and int(hours) < 24 and int(minutes) < 60):
        refuse("bad_time", f"not a time: {clock!r}")
    return int(hours) * 60 + int(minutes)


def start(store, member, number, clock, hours):
    members.get(store, member)
    if number not in BENCHES:
        refuse("no_such_bench", f"we have benches {', '.join(BENCHES)}")
    if number in store.bench:
        refuse("bench_taken", f"bench {number} is taken", bench=number)
    if not 1 <= hours <= 4:
        refuse("bad_hours", "one to four hours")
    _minutes(clock)
    store.bench[number] = {"member": member, "day": dates.today().isoformat(), "start": clock, "hours": hours}
    return {"bench": number, "member": member, "from": clock, "hours": hours,
            "cents": hours * settings.bench.cents_per_hour}


def overstay(minutes_over):
    if minutes_over <= 0:
        return 0
    started = -(-minutes_over // settings.bench.overstay_per_minutes)
    return started * settings.bench.overstay_cents


def stop(store, number, clock):
    if number not in store.bench:
        refuse("bench_is_free", f"nobody is at bench {number}", bench=number)
    booked = store.bench.pop(number)
    over = _minutes(clock) - _minutes(booked["start"]) - booked["hours"] * 60
    price = booked["hours"] * settings.bench.cents_per_hour
    extra = overstay(over)
    charges.add(store, booked["member"], "bench", price + extra, note=f"bench {number}")
    return {"bench": number, "member": booked["member"], "cents": price + extra, "overstay_cents": extra}
