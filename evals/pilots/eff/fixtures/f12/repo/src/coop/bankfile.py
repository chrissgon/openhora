"""The bank's statement file: one payment per line, `YYYY-MM-DD;payer;amount`."""

from datetime import date

from coop.models import Payment


def _cents(text):
    whole, _, frac = text.strip().partition(".")
    return int(whole) * 100 + int(frac or "0")


def read_bank(text):
    """The payments of a bank statement file's text; blank lines are skipped."""
    payments = []
    for line in text.splitlines():
        if not line.strip():
            continue
        day, payer, amount = line.split(";")
        payments.append(Payment(date.fromisoformat(day), payer.strip(), _cents(amount), "bank"))
    return payments
