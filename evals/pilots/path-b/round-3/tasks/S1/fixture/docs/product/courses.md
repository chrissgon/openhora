# Courses

The programme is the table `data/courses.csv`. The code is in `hall/courses.py`, `hall/course_bookings.py` and
`hall/waiting.py`.

## The price is the whole price

The price of a course holds the entry on the course evenings, the instructor and the gear that the course needs. The gear
stands in the last column of the table.

Whoever has paid for a course has paid for that evening. The desk asks for nothing on top when it hands over course gear:
no fee, nothing as security, nothing for the locker. The instructor collects the gear at the end of the evening, so it does
not leave the building.

The desk still makes a rental for it, with the number of the course booking. This way the pieces are counted and somebody
notices when one is missing. Such a rental lasts one day. Whoever keeps course gear longer pays the late fee like everybody.

Gear that is not on the list of the course (a crash pad for the weekend) is an ordinary rental with ordinary rules.

## Booking a place

- A course has a fixed number of places and a lowest age, which has to be reached on the first evening.
- One place for each member and course.
- The price is paid at the booking. A voucher cannot pay for a course.
- Booking is possible up to and including the first day.

## Cancelling a place

| Days before the first evening | What comes back |
|---|---|
| 14 or more | the whole price |
| 3 to 13 | half |
| fewer than 3 | nothing |

If the hall cancels an evening, everybody gets the share of that evening back or a place in another course. The desk uses
the refund by hand for this.

## Full courses

Whoever finds a course full can go on the waiting list. When a place becomes free, the desk phones the first on the list. If
nobody answers for a day, the desk goes on to the next one. Annual members have no better place on the list.

## Levels

`child` is for children with their own instructor, `first` needs no knowledge, `second` needs safe top rope climbing, `third`
needs the word of an instructor.
