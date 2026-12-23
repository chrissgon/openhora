# tarsk

The ticket office of the Tarsk Line, Wendle Quay 1, Wendle.

```
python3 -m tarsk sailings --date 2027-04-14
python3 -m tarsk book --sailing TARSK-OUT-20270414-0900 --name "Kit Lorrimer" --email kit@post.example --adults 2
python3 -m tarsk cancel-quote --booking TL00001
```

The bookings are in one file, `office.json`, or in the one that you name with `--store`. With `--now 2027-04-14T08:00` the program believes
that it is another time; this is for tests and for looking back.

## Who is who

| Name | What they do |
|---|---|
| Hedda Strand | owns the line, signs contracts |
| Joss Underhay | runs the office at Wendle Quay |
| Mirela Kosta | counter, telephone, mail |
| Anselm Pike | the pier at Tarsk, the machine there |
| Bram Oyelaran | master of the *Maid of Tarsk* |
| Sunniva Tait | master of the *Sandling* |
| Odile Ferrant | books, every Thursday |
| Ravi Menon | this program |

## The ships

*Maid of Tarsk*, 180 seats, 14 places for cars, 55 minutes to Tarsk. *Sandling*, 60 seats, no cars, 35 minutes to Little Orrin.
