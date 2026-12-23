"""Numbers for the council and the treasurer."""
from toollib import charges, dates


def late_year(store, year):
    """How often tools came back late in a year, and what followed.

    `pauses` and `pause_days` count what we gave since 1 March 2027; `late_fees_cents` is what we charged for our own tools
    before that day. `partner_fees_cents` is not: Milan passes it on to the Vale Machinery Ring in January.
    """
    back = [l for l in store.loans.values() if l["returned"] and l["returned"].startswith(f"{year}-")]
    late = [l for l in back if l["days_late"]]
    pauses = [l["pause_days"] for l in back if l.get("pause_days")]
    cents = charges.of_year(store, year)
    return {
        "year": year,
        "returned": len(back),
        "late": len(late),
        "days_late": sum(l["days_late"] for l in late),
        "pauses": len(pauses),
        "pause_days": sum(pauses),
        "late_fees_cents": cents.get("late", 0),
        "partner_fees_cents": cents.get("partner", 0),
    }


def money_year(store, year):
    """All charges of a year by kind, and what was paid."""
    paid = sum(p["cents"] for p in store.payments if p["day"].startswith(f"{year}-"))
    return {"year": year, "charged": dict(sorted(charges.of_year(store, year).items())), "paid_cents": paid}


def open_amounts(store):
    """Who still owes something, the largest amount first."""
    rows = []
    for number, member in store.members.items():
        late, damage = charges.due(store, number, "late"), charges.due(store, number, "damage")
        if late or damage:
            rows.append({"member": number, "late_cents": late, "damage_cents": damage})
    return sorted(rows, key=lambda r: (-(r["late_cents"] + r["damage_cents"]), r["member"]))


def popular(store, year, limit=10):
    count = {}
    for loan in store.loans.values():
        if loan["borrowed"].startswith(f"{year}-"):
            count[loan["tool"]] = count.get(loan["tool"], 0) + 1
    rows = sorted(count.items(), key=lambda r: (-r[1], r[0]))[:limit]
    return [{"tool": t, "name": store.tools[t]["name"], "loans": n} for t, n in rows]


def quiet(store, months=12):
    """Tools that nobody borrowed for so long: candidates for the spring sale."""
    since = dates.months_later(dates.today(), -months).isoformat()
    busy = {l["tool"] for l in store.loans.values() if l["borrowed"] >= since}
    return [t for t, tool in sorted(store.tools.items()) if tool["state"] == "ready" and t not in busy]
