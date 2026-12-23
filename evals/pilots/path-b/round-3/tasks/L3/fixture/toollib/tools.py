"""The tools on our shelves, and the large machines that belong to the Vale Machinery Ring."""
import csv

from toollib.errors import refuse

STATES = ("ready", "repair", "gone")
OWN = "own"


def load(store, path):
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            store.tools.setdefault(row["id"], {
                "name": row["name"], "category": row["category"], "owner": row["owner"],
                "value_cents": int(row["value_cents"]), "state": row["state"],
            })
    return len(store.tools)


def get(store, tool):
    if tool not in store.tools:
        refuse("no_such_tool", f"no tool {tool}", tool=tool)
    return store.tools[tool]


def is_partner(tool):
    """True for a machine that belongs to somebody else. Its rules come from a contract (docs/policy/partner-tools.md)."""
    return tool["owner"] != OWN


def loan_of(store, tool):
    """The open loan of a tool, or None."""
    for number, loan in store.loans.items():
        if loan["tool"] == tool and loan["returned"] is None:
            return number
    return None


def available(store, tool):
    return get(store, tool)["state"] == "ready" and loan_of(store, tool) is None


def find(store, words, category=None):
    found = []
    for number, tool in sorted(store.tools.items()):
        if category and tool["category"] != category:
            continue
        if tool["state"] != "gone" and all(w.lower() in tool["name"].lower() for w in words):
            found.append(describe(store, number))
    return found


def set_state(store, tool, state):
    if state not in STATES:
        refuse("bad_state", f"a tool is {', '.join(STATES)}")
    if loan_of(store, tool):
        refuse("tool_is_out", f"{tool} is with a member", tool=tool)
    get(store, tool)["state"] = state


def describe(store, number):
    tool = get(store, number)
    return {"tool": number, "name": tool["name"], "category": tool["category"], "owner": tool["owner"],
            "state": tool["state"], "available": available(store, number)}
