# The data file

One JSON file. `smallcoat/store.py` reads and writes it, and nobody else does.

## Versions

| Version | Since | What changed | The step |
|---|---|---|---|
| 1 | April 2023 | families, items, ledger | |
| 2 | June 2024 | the list `events` | an empty list, we know nothing about before |
| 3 | August 2025 | each family has a `room` | everybody is at Millgate |
| 4 | March 2026 | the list `wishes`, and `wish` in `next`; a piece can have the state `set aside` with `wish` and `until` | an empty list, the first wish is `w1` |

## Rules

1. **Whoever changes the shape changes the version.** A new list, a new field in an entry, a field that means something else: the number goes up by one, and there is a step in `UPGRADES` that leads from the old one to the new one.
2. **A program reads each older version.** The step runs when the file is read. There is no separate program for it. The laptops are updated on different days, and nobody runs anything by hand.
3. **A program refuses a newer version** and says so. An old program that writes a new file would lose what it does not know.
4. **A step does not lose anything.** If something is not known, it gets a value which says so, and never a guess that looks like a fact.
5. **A name of a field is never used again** for something else.
6. **Numbers are never given twice.** `next` holds the next one for each kind of thing. If you add something with numbers, it gets its own entry there.
7. Lists keep the order in which things came in. Whoever needs another order sorts when reading.

## Example

```json
{"version": 4,
 "families": [{"id": "F001", "name": "...", "room": "millgate", "mail": null, "joined": "2026-01-06",
               "children": [{"number": 1, "first_name": "...", "born": "2021-05", "size": 104}]}],
 "items": [{"id": "i1", "room": "millgate", "kind": "trousers", "size": 104, "season": "winter", "condition": "B",
            "worth": 3, "brought_by": "F001", "came": "2026-02-03", "state": "free"}],
 "ledger": [{"family": "F001", "buttons": 5, "reason": "welcome", "day": "2026-01-06"}],
 "events": [{"kind": "family-joined", "day": "2026-01-06", "family": "F001", "room": "millgate"}],
 "wishes": [{"id": "w1", "family": "F001", "child": 1, "kind": "jumper", "size": 110, "season": null, "condition": "B",
             "made": "2026-02-03", "since": "2026-02-03", "state": "open", "lapses": 0, "set_aside_on": []}],
 "next": {"family": 2, "item": 2, "wish": 2}}
```

## If something goes wrong

The server keeps a copy of each evening for 30 days. If a step has damaged something, we take yesterday's copy, repair the step, and type in the day again from the paper list at the desk. This has happened once (June 2024, 11 pieces).
