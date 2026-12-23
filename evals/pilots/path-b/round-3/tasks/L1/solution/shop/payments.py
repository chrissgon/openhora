"""Money in and money back, one row per movement (decision 0009: rows are written, never changed).

We never see a card number. The payment company gives the web shop or the till a token, and we send that token with an
amount (decision 0004). This module stands where the call to the company goes; what the company accepts is written in
docs/operations/payments.md and checked here, before anything is stored.
"""
import hashlib

from shop import clock, db
from shop.errors import refuse

CARD = "card"
CREDIT = "credit"
CARD_SMALLEST_CENTS = 50
CARD_LARGEST_CENTS = 200000


def _reference(*parts):
    """The reference the company would give; made from the parts so that a repeated test day gives the same one."""
    return "TX" + hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:10].upper()


def charge_card(conn, order_number, amount_cents, token):
    if not token or not token.startswith("tok_"):
        refuse("no_card", "a card payment needs a card token")
    if token == "tok_declined":
        refuse("card_declined", "the payment company declined the card")
    if amount_cents < CARD_SMALLEST_CENTS:
        refuse("card_amount_too_small", f"the payment company refuses less than {CARD_SMALLEST_CENTS} cents",
               smallest_cents=CARD_SMALLEST_CENTS)
    if amount_cents > CARD_LARGEST_CENTS:
        refuse("card_amount_too_large", "too much for one card payment", largest_cents=CARD_LARGEST_CENTS)
    return write(conn, order_number, CARD, amount_cents, _reference(order_number, token, amount_cents))


def credit_for(total_cents, tickets_cents, balance_cents):
    """How much of an order store credit pays: all it can, never the tickets (docs/product/events.md), and it leaves the card
    either nothing or an amount that the payment company accepts."""
    pays = min(balance_cents, total_cents - tickets_cents)
    if 0 < total_cents - pays < CARD_SMALLEST_CENTS:
        pays = max(0, total_cents - CARD_SMALLEST_CENTS)
    return pays


def pay_with_credit(conn, order_number, amount_cents):
    return write(conn, order_number, CREDIT, amount_cents, f"S{order_number}")


def refund_to_credit(conn, order_number, amount_cents, refund_id):
    return write(conn, order_number, CREDIT, -amount_cents, f"R{refund_id}")


def refund_card(conn, order_number, amount_cents):
    """Back to the card that paid; never more than that card paid for this order."""
    left = paid_by(conn, order_number, CARD)
    if amount_cents > left:
        refuse("more_than_card_paid", f"the card paid {left} cents that are not back yet", left_cents=left)
    return write(conn, order_number, CARD, -amount_cents, _reference(order_number, "back", amount_cents, clock.stamp()))


def write(conn, order_number, method, amount_cents, reference):
    conn.execute(
        "INSERT INTO payments (order_number, method, amount_cents, reference, created_at) VALUES (?, ?, ?, ?, ?)",
        (order_number, method, amount_cents, reference, clock.stamp()),
    )
    return reference


def paid_by(conn, order_number, method):
    """What one way of paying has put into an order and not got back."""
    return db.one(conn, "SELECT COALESCE(SUM(amount_cents), 0) FROM payments WHERE order_number = ? AND method = ?",
                  order_number, method)[0]


def of_order(conn, order_number):
    rows = db.many(conn, "SELECT * FROM payments WHERE order_number = ? ORDER BY id", order_number)
    return [{"method": r["method"], "amount_cents": r["amount_cents"], "reference": r["reference"],
             "at": r["created_at"]} for r in rows]
