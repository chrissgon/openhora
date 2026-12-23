"""The e-mails a customer gets. This module writes the text; the web shop sends it.

What each e-mail must say is in docs/product/emails.md. The texts are in shop/templates/, with $names that are filled in
here. A name that is missing is a bug and stops the e-mail: better none than a wrong one.
"""
from pathlib import Path
from string import Template

from shop import checkout, clock, credit, customers, db, money
from shop.errors import refuse

TEMPLATES = Path(__file__).parent / "templates"


def _fill(template, **values):
    subject, _, body = (TEMPLATES / f"{template}.txt").read_text(encoding="utf-8").partition("\n\n")
    return {"subject": Template(subject).substitute(values), "body": Template(body).substitute(values)}


def order_confirmation(conn, number):
    order = checkout.describe(conn, number)
    customer = customers.get(conn, order["customer"])
    lines = "\n".join(f"  {l['quantity']} x {l['title']}  {money.show(l['paid_cents'])}" for l in order["lines"])
    paid = [f"Paid {how}: {money.show(order[field])}"
            for how, field in (("with store credit", "credit_cents"), ("by card", "card_cents")) if order[field]]
    text = _fill(
        "order_confirmation", number=number, name=customer["name"], lines=lines,
        shipping=money.show(order["shipping_cents"]), total=money.show(order["total_cents"]),
        payment="\n".join(paid),
        ship="We send your order within two working days." if order["ship"] == "home"
        else "Your order is ready at the counter from tomorrow.",
    )
    return {"to": customer["email"], **text}


def refund_notice(conn, refund_id):
    row = db.one(conn, "SELECT * FROM refunds WHERE id = ?", refund_id)
    if row is None:
        refuse("no_such_refund", f"no refund {refund_id}")
    order = checkout.get(conn, row["order_number"])
    customer = customers.get(conn, order["customer"])
    lot = credit.of_refund(conn, refund_id)
    to_card = row["amount_cents"] - (lot["amount_cents"] if lot else 0)
    ways = []
    if lot:
        last = clock.day(lot["last_day"])
        ways.append(f"{money.show(lot['amount_cents'])} is now store credit in your account. The last day you can use it is"
                    f" {last.day} {last:%B %Y}.")
    if to_card:
        ways.append(f"{money.show(to_card)} goes back to the card you paid with, within five working days.")
    text = _fill(
        "refund_notice", number=row["order_number"], name=customer["name"], amount=money.show(row["amount_cents"]),
        way="\n".join(ways),
    )
    return {"to": customer["email"], **text}
