# The state file

`library-state.json` is the memory of the library. This page is for the day on which somebody has to look into it.

```json
{
 "version": 3,
 "tools": {"T-001": {"name": "Cordless drill 18 V (A)", "category": "drilling", "owner": "own", "value_cents": 14000, "state": "ready"}},
 "members": {"M-003": {"name": "...", "email": "...", "kind": "personal", "joined": "2018-05-13", "paid_until": "2027-05-13"}},
 "loans": {"L-0412": {"member": "M-003", "tool": "T-001", "borrowed": "2026-11-03", "due": "2026-11-17", "renewed": 0, "returned": null, "days_late": 0, "pause_days": 0}},
 "charges": [{"member": "M-003", "loan": "L-0398", "kind": "late", "cents": 150, "day": "2026-10-20", "note": ""}],
 "payments": [{"member": "M-003", "cents": 150, "day": "2026-10-27", "towards": "late"}],
 "reservations": [{"member": "M-008", "tool": "T-001", "day": "2026-11-10"}],
 "bench": {}
}
```

## Good to know

- `days_late` of a loan is written when the tool comes back. While it is out, the program works it out.
- `pause_days` is written at the same moment, from the rule of that day. The last day of the pause is worked out from it and from `returned`.
- `charges` and `payments` are lists that only become longer. What is open is their difference, per purse. Purses are not stored; the kind of a charge decides (`toollib/charges.py`).
- `kind` of a charge: `late` is a fee for one of our tools from before 1 March 2027 and is not written any more, `partner` a fee for a machine of the Ring. The other kinds are `cleaning`, `part`, `lost` and `bench`.
- A lost tool closes its loan. The loan then has a day of return, which is the day on which we gave up.

## Fields that came later

| Field | Since | When it is missing |
|---|---|---|
| `owner` of a tool | 4.0 | was added to all tools with a value, by hand; do not do this again |
| `days_late` of a loan | 4.1 | counts as 0 |
| `note` of a charge | 4.2 | empty |
| `pause_days` of a loan | 5.0 | no pause: there was a fee then |

If you add a field: the program has to understand a file without it (decision 0007). Do not convert the file, and do not raise `version` for it. `version` is only for a change that an older program could not read.

## How large is it?

About 900 KB after six years. Reading and writing take a fiftieth of a second.
