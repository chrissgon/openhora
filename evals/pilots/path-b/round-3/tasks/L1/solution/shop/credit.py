"""Store credit: an amount that belongs to a customer. The rules are in docs/product/store-credit.md.

Every movement is a row that is never changed. What gives credit has its own last day; what takes credit says from which
grants it took. Nothing here is a stored balance.
"""
from shop import audit, clock, customers, db, money, staff
from shop.errors import refuse

LIMIT_CENTS = 25000
VALID_MONTHS = 24
TRADE_IN_BONUS_PERCENT = 10
GOODWILL_CENTS = {"clerk": 2000, "manager": 5000}
REASONS = ("trade-in", "goodwill")


def grants(conn, customer=None, ended=False):
    """The grants with something left: those that can be used today, or those that have ended. The first to end comes first."""
    sql = (
        "SELECT g.id, g.customer, g.expires_on, g.amount_cents - COALESCE((SELECT SUM(u.amount_cents) FROM credit_uses u"
        " WHERE u.grant_id = g.id), 0) AS left_cents FROM credit_movements g"
        f" WHERE g.amount_cents > 0 AND g.expires_on {'<' if ended else '>='} ?"
    )
    values = [clock.today().isoformat()]
    if customer:
        sql += " AND g.customer = ?"
        values.append(customer)
    rows = conn.execute(sql + " ORDER BY g.expires_on, g.id", values).fetchall()
    return [r for r in rows if r["left_cents"] > 0]


def balance(conn, customer):
    return sum(g["left_cents"] for g in grants(conn, customer))


def show(conn, customer):
    customers.get(conn, customer)
    lots = grants(conn, customer)
    return {
        "customer": customer,
        "balance_cents": sum(g["left_cents"] for g in lots),
        "lots": [{"left_cents": g["left_cents"], "expires_on": g["expires_on"]} for g in lots],
    }


def _write(conn, customer, kind, amount_cents, expires_on=None, order=None, refund=None, by=None, note=""):
    return conn.execute(
        "INSERT INTO credit_movements (customer, kind, amount_cents, expires_on, order_number, refund_id, staff, note,"
        " created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (customer, kind, amount_cents, expires_on, order, refund, by, note, clock.stamp()),
    ).lastrowid


def _last_day():
    return clock.add_months(clock.today(), VALID_MONTHS).isoformat()


def add(conn, customer, amount_cents, reason, by, note=""):
    """Give credit for used games or as a gesture. For used games the amount is the valuation; the bonus comes on top."""
    if reason not in REASONS:
        refuse("bad_reason", f"credit is given for {' or '.join(REASONS)}")
    person = staff.may(conn, by, "credit")
    customers.must_be_active(conn, customer)
    if amount_cents <= 0:
        refuse("bad_amount", "credit is more than zero")
    if reason == "goodwill":
        most = GOODWILL_CENTS[person["role"]]
        if amount_cents > most:
            refuse("not_allowed", f"{by} ({person['role']}) may give {money.show(most)} at a time", staff=by, right="goodwill",
                   most_cents=most)
    else:
        amount_cents += money.percent(amount_cents, TRADE_IN_BONUS_PERCENT)
    with db.transaction(conn):
        has = balance(conn, customer)
        if has + amount_cents > LIMIT_CENTS:
            refuse("credit_limit", f"{money.show(has)} and {money.show(amount_cents)} is more than {money.show(LIMIT_CENTS)}",
                   customer=customer, balance_cents=has, limit_cents=LIMIT_CENTS)
        last_day = _last_day()
        _write(conn, customer, reason, amount_cents, last_day, by=by, note=note)
        audit.write(conn, by, f"credit {reason}", customer, f"{amount_cents} cents {note}".strip())
    return {"customer": customer, "added_cents": amount_cents, "balance_cents": has + amount_cents, "expires_on": last_day}


def give_back(conn, customer, amount_cents, order, refund, by):
    """Credit for goods that came back. The limit does not count: it is the customer's own money (decision 0012)."""
    return _write(conn, customer, "refund", amount_cents, _last_day(), order=order, refund=refund, by=by)


def _take(conn, movement, wanted, lots):
    for lot in lots:
        part = min(wanted, lot["left_cents"])
        if part:
            conn.execute("INSERT INTO credit_uses VALUES (?, ?, ?)", (movement, lot["id"], part))
            wanted -= part
    if wanted:
        raise RuntimeError("more credit taken than there is")


def spend(conn, customer, order, amount_cents):
    """Pay a part of an order, with the credit that ends first. Runs inside the transaction of the order."""
    movement = _write(conn, customer, "spent", -amount_cents, order=order)
    _take(conn, movement, amount_cents, grants(conn, customer))


def expire(conn):
    """The job of the night: write off what has ended. A second run finds nothing."""
    with db.transaction(conn):
        ended = grants(conn, ended=True)
        for lot in ended:
            movement = _write(conn, lot["customer"], "expired", -lot["left_cents"])
            _take(conn, movement, lot["left_cents"], [lot])
    return {"expired_cents": sum(g["left_cents"] for g in ended), "customers": len({g["customer"] for g in ended})}


def of_refund(conn, refund_id):
    """What a refund put into store credit, or None."""
    return db.one(conn, "SELECT * FROM credit_movements WHERE refund_id = ?", refund_id)
