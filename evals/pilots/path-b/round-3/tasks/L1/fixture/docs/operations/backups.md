# Backups

Every night at 02:30 the office computer copies the database.

- It uses SQLite's own copy command and not a plain copy of the file, so a sale in the middle of the copy does no harm.
- The copy goes on the disk in the office, and from there to a second disk at Runa's home, over the line.
- We keep the last 14 nights, the first of each month for a year, and the first of each year for seven years.
- The copy is opened once, with `report day` for the day before. If the report cannot be made or its difference is not zero, Bram gets an
  e-mail.

## Before a release

A release with a migration starts with a copy by hand:

    sqlite3 /srv/shop/shop.db ".backup /srv/shop/before-VERSION.db"

It stays until the next release. The release note says so, in the part for the office.

## Getting something back

1. Stop the web shop: the switch is on Callum's page. Close the counter till.
2. Keep the broken file. Give it another name, do not delete it.
3. Copy the last good one to `/srv/shop/shop.db`.
4. Run `report day` for yesterday and compare it with the export of yesterday.
5. Type the orders of today again, from the statement of the payment company. The customers are known by their number.
6. Start the web shop.

## Trying it

Twice a year, on the counting days, we get last night's copy back on another computer and make a report with it. The last time was 3 August
2026. It took nine minutes, of which seven were looking for the cable.

## What is not in the backup

The tokens of the payment company (we do not keep them), the e-mails that were sent, and the addresses of parcels. The web shop keeps the last
two for thirty days.
