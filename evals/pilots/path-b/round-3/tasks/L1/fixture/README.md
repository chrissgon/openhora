# Thistledice

Thistledice sells board games, dice, card sleeves and puzzles from a shop in the Ropewalk in Vossendam and through its
own web shop. On Thursdays and Saturdays there are game evenings, and three local clubs sell their tournament tickets
through us.

This repository is the application that the counter, the web shop and the office share. The web shop and the till screen
are separate programs: they call the commands of this one and read the JSON it prints.

## Start

    python3 -m shop --db /tmp/shop.db init
    python3 -m shop --db /tmp/shop.db product show TD-0001
    python3 -m shop --db /tmp/shop.db checkout --customer C0001 --item TD-0001:1 --ship pickup --card tok_demo

`init` creates the database and loads the catalogue, the customers and the staff from `data/`. Running it a second time
changes nothing that is already there.

Every command takes `--db FILE` and, for tests and for repeating a day, `--now 2026-11-10T14:00`.

## Who is who

| Person | Does |
|---|---|
| Runa Vestergaard | owns the shop, decides |
| Callum Adeyemi | builds the till screen and the web shop |
| Sofie Lindqvist | runs the counter, writes the help pages |
| Bram Tessler | looks after this application |
| Nadia Ferreira | keeps the books, two mornings a week |

More: `docs/product/overview.md` for the rules, `docs/development/cli.md` for the commands.
