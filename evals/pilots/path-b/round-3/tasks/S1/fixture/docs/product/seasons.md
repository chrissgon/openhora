# Seasons

The hall's year has four seasons. Prices, the course programme and the printed forms change with a season and stay the same
within it. The table for the application is `data/seasons.csv`; `hall/seasons.py` reads it.

| Season | First day | Last day | Closes at |
|---|---|---|---|
| Spring 2026 | Monday, 2 March 2026 | Sunday, 7 June 2026 | 22:00 |
| Summer 2026 | Monday, 8 June 2026 | Sunday, 4 October 2026 | 21:00 |
| Autumn 2026 | Monday, 5 October 2026 | Sunday, 20 December 2026 | 22:30 |
| Winter 2027 | Monday, 21 December 2026 | Sunday, 28 February 2027 | 22:30 |

The hall opens at 10:00 on every day of every season, at 09:00 on Saturdays and Sundays.

## Changing the table

Runa sets the seasons for the next year in June. Teodor changes the table and this page together. The seasons follow each
other without a gap; a test looks after that. The application refuses to write a mail for a day that no season covers.

## What changes with the autumn season 2026

- The evening is an hour and a half longer.
- The youth training moves from Friday to Thursday.
- There are two dates for *Top rope basics* instead of one.
- The outdoor tower closes when it gets dark, not at a fixed time.
