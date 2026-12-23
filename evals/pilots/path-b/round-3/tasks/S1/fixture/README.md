# hall

The booking application of Sallowcrag Hall, Weir Lane 9, Vellmark. It runs on the tablet at the front desk.

```
python3 -m hall member-add --name "Nadja Holm" --born 1991-03-08 --kind guest
python3 -m hall waiver-sign --member M0001
python3 -m hall quote --member M0001 --items shoes,harness --start 2026-09-18 --days 2
python3 -m hall rent --member M0001 --items shoes,harness --start 2026-09-18 --days 2
python3 -m hall handover --rental R0001
python3 -m hall return --rental R0001
python3 -m hall receipt --reference R0001
python3 -m hall export-rentals --month 2026-09
```

Two options go before the command. `--store FILE` names the file with the records (`var/store.json` when it is not
given), and `--now 2026-09-18T18:30` acts as if it were that moment. Both are there for trying things out: copy the
store to another place, say which day it is, and look at what happens.

A command prints one JSON object. Receipts, mails and exports are printed as text. When a rule of the hall refuses an
action, the exit code is 2, nothing is saved, and the object has the fields `error` and `message`.

There is nothing to install: Python 3.11 is enough. The tests run in about a second:

```
python3 -m unittest discover -s tests -t .
```

Start reading at `AGENTS.md`. Who to ask: Teodor Blythe looks after the application, Hanne Sorby keeps the books,
Wilma Achterberg is the safety officer, Caspar Nwosu leads the front desk, Runa Feld runs the hall.
