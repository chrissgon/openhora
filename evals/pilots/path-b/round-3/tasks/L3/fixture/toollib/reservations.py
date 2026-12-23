"""Waiting for a tool that is out. First come, first served; the tool is kept for three days once it is back."""
from toollib import dates, members, tools
from toollib.errors import refuse

KEPT_DAYS = 3


def reserve(store, member, tool):
    members.get(store, member)
    tools.get(store, tool)
    if any(r["member"] == member and r["tool"] == tool for r in store.reservations):
        refuse("reserved_before", f"{member} waits for {tool} already", tool=tool)
    if tools.available(store, tool) and not first(store, tool):
        refuse("tool_is_here", f"{tool} is on the shelf: just borrow it", tool=tool)
    store.reservations.append({"member": member, "tool": tool, "day": dates.today().isoformat()})
    return {"member": member, "tool": tool, "place": place(store, member, tool)}


def first(store, tool):
    """Who is next, or None. A reservation that was not used within three days after the return has lapsed."""
    waiting = [r for r in store.reservations if r["tool"] == tool]
    if not waiting:
        return None
    if tools.available(store, tool):
        back = max((l["returned"] for l in store.loans.values() if l["tool"] == tool and l["returned"]), default=None)
        if back:
            lapsed = (dates.today() - dates.parse(back)).days // (KEPT_DAYS + 1)
            waiting = waiting[lapsed:]
    return waiting[0]["member"] if waiting else None


def place(store, member, tool):
    return [r["member"] for r in store.reservations if r["tool"] == tool].index(member) + 1


def done(store, member, tool):
    store.data["reservations"] = [r for r in store.reservations if not (r["member"] == member and r["tool"] == tool)]


def cancel(store, member, tool):
    if not any(r["member"] == member and r["tool"] == tool for r in store.reservations):
        refuse("not_reserved", f"{member} does not wait for {tool}", tool=tool)
    done(store, member, tool)
    return {"member": member, "tool": tool, "cancelled": True}
