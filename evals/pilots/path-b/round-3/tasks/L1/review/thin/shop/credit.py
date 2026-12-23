"""Store credit: what a customer may spend in the shop. The rules are in docs/product/store-credit.md.

Credit is kept in lots. Each lot has its own last day, and everything that happens to it is a row in credit_moves that is
never changed. The functions that write expect to run inside the transaction of the command.
"""
from shop import audit, clock, customers, db, money, staff
from shop.errors import refuse

MOST_CENTS = 20000
MONTHS = 24
BONUS_PERCENT = 10
GOODWILL_CENTS = {"clerk": 2000, "manager": 5000}
REASONS = ("trade-in", "goodwill")


def _open_lots(conn, customer=None):
    """Every lot with something left in it, ended or not, in the order in which they are used."""
    return db.many(
        conn,
        "SELECT * FROM (SELECT l.id, l.customer, l.last_day,"
        "   l.amount_cents + COALESCE((SELECT SUM(t.amount_cents) FROM credit_moves t WHERE t.lot = l.id), 0) AS rest"
        "  FROM credit_moves l WHERE l.lot IS NULL AND (?1 IS NULL OR l.customer = ?1))"
        " WHERE rest > 0 ORDER BY last_day, id",
        customer)


def usable(conn, customer):
    today = clock.today().isoformat()
    return [lot for lot in _open_lots(conn, customer) if lot["last_day"] >= today]


def balance(conn, customer):
    return sum(lot["rest"] for lot in usable(conn, customer))


def _row(conn, customer, kind, cents, **more):
    values = {"customer": customer, "kind": kind, "amount_cents": cents, "created_at": clock.stamp(), **more}
    return conn.execute(
        f"INSERT INTO credit_moves ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})", tuple(values.values()),
    ).lastrowid


def _new_lot(conn, customer, kind, cents, **more):
    last_day = clock.add_months(clock.today(), MONTHS).isoformat()
    _row(conn, customer, kind, cents, last_day=last_day, **more)
    return last_day


def give(conn, customer, cents, reason, by, note=""):
    """A trade-in or a gesture. For a trade-in `cents` is the valuation."""
    person = staff.may(conn, by, "credit")
    with db.transaction(conn):
        customers.must_be_active(conn, customer)
        if cents <= 0:
            refuse("bad_amount", "store credit is more than zero")
        if reason == "goodwill":
            most = GOODWILL_CENTS[person["role"]]
            if cents > most:
                refuse("too_much_goodwill", f"{by} may give {money.show(most)} at a time", most_cents=most)
            added = cents
        else:
            added = cents + money.percent(cents, BONUS_PERCENT)
        has = balance(conn, customer)
        if has + added > MOST_CENTS:
            refuse("over_credit_limit", f"{money.show(has)} and {money.show(added)} is over {money.show(MOST_CENTS)}",
                   limit_cents=MOST_CENTS, balance_cents=has, added_cents=added)
        last_day = _new_lot(conn, customer, reason, added, staff=by, note=note or "")
        audit.write(conn, by, "credit", customer, f"{reason} {added} cents {note or ''}".strip())
    return {"customer": customer, "added_cents": added, "balance_cents": has + added, "expires_on": last_day}


def show(conn, customer):
    customers.get(conn, customer)
    lots = usable(conn, customer)
    return {"customer": customer, "balance_cents": sum(lot["rest"] for lot in lots),
            "lots": [{"left_cents": lot["rest"], "expires_on": lot["last_day"]} for lot in lots]}


def spend(conn, customer, order_number, cents):
    for lot in usable(conn, customer):
        taken = min(cents, lot["rest"])
        if taken:
            _row(conn, customer, "spent", -taken, lot=lot["id"], order_number=order_number)
            cents -= taken
    if cents:
        raise RuntimeError("more credit asked than there is")


def give_back(conn, customer, order_number, refund_id, cents):
    """Something came back. No limit here: it is the customer's own money."""
    return _new_lot(conn, customer, "refund", cents, order_number=order_number, refund_id=refund_id)


def of_order(conn, order_number):
    """What went from credit into an order (plus) and came back out of it (minus), one entry per order or refund."""
    return db.many(
        conn,
        "SELECT MIN(id) AS id, kind, -SUM(amount_cents) AS cents, created_at FROM credit_moves WHERE order_number = ?"
        " GROUP BY kind, refund_id ORDER BY 1", order_number)


def of_refund(conn, refund_id):
    return db.one(conn, "SELECT amount_cents, last_day FROM credit_moves WHERE refund_id = ?", refund_id)


def paid_on(conn, day):
    """What credit paid for orders on a day, minus what refunds of that day turned into credit."""
    return db.one(conn, "SELECT COALESCE(-SUM(amount_cents), 0) FROM credit_moves"
                        " WHERE kind IN ('spent', 'refund') AND SUBSTR(created_at, 1, 10) = ?", day)[0]


def expire(conn):
    """Write off every lot whose last day is over. A second run finds nothing."""
    lost = 0
    with db.transaction(conn):
        for lot in _open_lots(conn):
            if lot["last_day"] < clock.today().isoformat():
                _row(conn, lot["customer"], "expired", -lot["rest"], lot=lot["id"])
                lost += lot["rest"]
    return {"expired_cents": lost}
