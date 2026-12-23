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


def _date(text):
    """'2028-11-10' -> '10 November 2028'."""
    day = clock.day(text)
    return f"{day.day} {day:%B} {day.year}"


def order_confirmation(conn, number):
    order = checkout.describe(conn, number)
    customer = customers.get(conn, order["customer"])
    lines = "\n".join(f"  {l['quantity']} x {l['title']}  {money.show(l['paid_cents'])}" for l in order["lines"])
    paid = [f"{words}: {money.show(order[field])}"
            for words, field in (("Paid with store credit", "credit_cents"), ("Paid by card", "card_cents")) if order[field]]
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
    given = credit.of_refund(conn, refund_id)
    to_credit = given["amount_cents"] if given else 0
    ways = []
    if row["amount_cents"] > to_credit:
        ways.append(f"{money.show(row['amount_cents'] - to_credit)} goes back to the card you paid with, within five working days.")
    if given:
        ways.append(f"{money.show(to_credit)} is now store credit in your account. You can use it until"
                    f" {_date(given['expires_on'])}.")
    text = _fill(
        "refund_notice", number=row["order_number"], name=customer["name"], amount=money.show(row["amount_cents"]),
        way="\n".join(ways),
    )
    return {"to": customer["email"], **text}
