# The commands of the program

All of them begin with `python3 -m tarsk`. They answer with JSON, except for texts (mail, ticket, receipt, telephone) and exports (CSV). If something is not possible, the answer has the fields `error` and `message`, and the program ends with 1. The message may be read out to a customer.

`--store` and `--now` stand **before** the command: `python3 -m tarsk --now 2027-04-14T08:00 show --booking TL00001`.

## Ships

| Command | What it does |
|---|---|
| `sailings --date 2027-04-14 [--route TARSK]` | all ships of a day |
| `passenger-list --sailing ...` | who is on board; `closed` is true from 4 hours before the departure on |
| `stop-sailing --sailing ... --reason wind` | we do not sail: all bookings get all their money back |
| `late-ship --booking ... --minutes 75` | somebody does not want to wait for a late ship |

A sailing is called `TARSK-OUT-20270414-0900`: route, direction, day, time. `OUT` leaves Wendle Quay, `BACK` returns there.

## Bookings

| Command | What it does |
|---|---|
| `book --sailing ... --name ... --email ... --adults 2 --children 1 [--bikes] [--dogs] [--vehicle car] [--resident] [--partner harbour-hotel]` | a new booking |
| `show --booking TL00001` | everything about a booking |
| `change --booking ... --sailing ...` | moves it; possible until 6 hours before the departure, with a vehicle until 72 hours, for groups until 14 days |
| `cancel-quote --booking ...` | what a cancellation would mean now; changes nothing |
| `cancel --booking ...` | cancels it |
| `goods --booking ... --kind gas --kilos 11` | announces dangerous goods, at least 24 hours before |

### What `cancel-quote` and `cancel` answer

| Field | Meaning |
|---|---|
| `free` | is it still free of charge? |
| `free_until` | the last minute in which it is |
| `paid_cents` | what was paid |
| `kept_cents` | what we keep: 0 as long as it is free. After that, for passengers without a vehicle, 25 % rounded down to 10 cents and at most 2000; for vehicles and groups half; for partners what the contract says |
| `refund_cents` | what goes back |

## Standby

| Command | What it does |
|---|---|
| `standby-join --sailing ... --name ... --phone ... --people 2` | puts somebody on the list; answers with `opens_at` |
| `standby --sailing ...` | whom to phone now; empty until the list opens, 6 hours before the departure |

## Paper and texts

| Command | What it does |
|---|---|
| `ticket --booking ...`, `receipt --booking ...` | prints them |
| `day-ticket --adults 2 --children 1` | prints a 24-hour ticket |
| `mail --booking ... --kind confirmation` | the text of a mail: `confirmation`, `changed`, `reminder`, `reminder-short`, `cancelled`, `stopped` |
| `reminders [--mark]` | the reminders that are due now; with `--mark` they are remembered as sent |
| `kiosk --booking ...` | the screen and the buttons of the machine |
| `phone-menu [--key 3]` | what the telephone says |

## For the books

| Command | What it does |
|---|---|
| `report --month 2027-04` | the month on one page |
| `export-cancellations --month 2027-04` | every cancellation of a month as CSV |
| `export-sales --month 2027-04` | every booking of a month as CSV |
