"""Promo codes: a percentage off the goods. Rules: docs/product/promo-codes.md."""
from shop import clock, db, money
from shop.errors import refuse


def get(conn, code):
    row = db.one(conn, "SELECT * FROM promos WHERE code = ?", code.strip().upper())
    if row is None:
        refuse("no_such_promo", f"no promo code {code!r}", promo=code)
    return row


def discount(conn, code, goods_cents):
    """The discount in cents on an amount of goods. Tickets are not goods: the caller leaves them out (decision 0005)."""
    row = get(conn, code)
    today = clock.today().isoformat()
    if not row["valid_from"] <= today <= row["valid_until"]:
        refuse("promo_not_valid_today", f"{row['code']} is valid from {row['valid_from']} until {row['valid_until']}",
               promo=row["code"])
    if goods_cents < row["minimum_cents"]:
        refuse("promo_minimum", f"{row['code']} needs goods for {money.show(row['minimum_cents'])}", promo=row["code"],
               minimum_cents=row["minimum_cents"])
    return money.percent(goods_cents, row["percent"])


def add(conn, code, percent, valid_from, valid_until, minimum_cents=0):
    code = code.strip().upper()
    if not 1 <= percent <= 50:
        refuse("bad_percent", "a promo code gives 1 to 50 per cent")
    if clock.day(valid_from) > clock.day(valid_until):
        refuse("bad_date", "a promo code ends after it starts")
    if db.one(conn, "SELECT 1 FROM promos WHERE code = ?", code):
        refuse("promo_exists", f"{code} is there already", promo=code)
    conn.execute("INSERT INTO promos VALUES (?, ?, ?, ?, ?)", (code, percent, valid_from, valid_until, minimum_cents))
    return code
