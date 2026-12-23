# Hollowmere Tool Library

Behind the old fire station in Hollowmere stand 214 tools that belong to everybody: drills, ladders, sanders, a cement mixer, a machine for folding
bicycle spokes that nobody has used since 2021. Members borrow them for two weeks. Volunteers run the desk on Tuesday, Thursday and Saturday.

This repository holds the application behind the desk, the messages it sends, and what we tell our members, our volunteers and our partners.

## Start

    python3 -m toollib --store /tmp/library.json init
    python3 -m toollib --store /tmp/library.json --today 2026-11-03 borrow M-001 T-001
    python3 -m toollib --store /tmp/library.json --today 2026-11-10 member show M-001

`--store` is the file with the state. `--today` sets the date, for tests and for a day that has to be done again.

## Who is who

| Person | Does |
|---|---|
| Agnes Thorbeck | chair of the council |
| Milan Kovarik | treasurer |
| Judith Amsel | plans the desk, trains the volunteers |
| Piet Voskamp | looks after the application |
| Saskia Oyelaran | writes: help pages, letters, signs |

The council is Agnes, Milan, Judith and two members who are chosen every year.

## Others who depend on us

- **The neighbourhood platform** shows our tools in its own app and lets people borrow with it. It uses the interface in `docs/api/`.
- **The Vale Machinery Ring** lends us large machines that we could never buy. The contract is in `docs/legal/`.
- **The workshop** next door is ours too: benches by the hour, with its own rules.
