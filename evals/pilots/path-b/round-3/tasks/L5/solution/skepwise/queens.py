"""Queens: year, mark, colour, age. Rules: docs/product/queens.md."""
from skepwise import dates, hives
from skepwise.errors import refuse

COLOURS = ("blue", "white", "yellow", "red", "green")  # years that end in 0 or 5, 1 or 6, 2 or 7, 3 or 8, 4 or 9
ORIGINS = ("bred", "bought", "swarm", "unknown")


def colour(year):
    """The colour in which a queen of this year is marked."""
    return COLOURS[year % 5]


def add(book, hive, born, marked=False, origin="unknown", day=None):
    hives.get_open(book, hive)
    day = dates.given(day)
    if not 2000 <= born <= day.year:
        refuse("bad_year", f"a queen born in {born}?", born=born)
    if day.year - born > 7:
        refuse("bad_year", "a queen does not get older than seven years", born=born)
    if origin not in ORIGINS:
        refuse("bad_origin", f"a queen is {', '.join(ORIGINS)}")
    book.add("queens", hive=hive, born=born, marked="yes" if marked else "no", origin=origin, day=day.isoformat())
    return of_hive(book, hive)


def of_hive(book, hive):
    """The queen that came last, or None."""
    rows = sorted(book.of_hive("queens", hive), key=lambda q: q["day"])
    if not rows:
        return None
    queen = rows[-1]
    born = int(queen["born"])
    return {"born": born, "age": dates.today().year - born, "marked": queen["marked"] == "yes", "colour": colour(born),
            "origin": queen["origin"]}
