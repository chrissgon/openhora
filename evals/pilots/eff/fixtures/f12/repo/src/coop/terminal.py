"""The card terminal's export: one JSON object per line."""

import json
from datetime import datetime

from coop.models import Payment


def _minor_units(raw):
    units, _, rest = str(raw).partition(".")
    return int(units) * 100 + int(rest or 0)


def read_terminal(text):
    """The payments of a card terminal export's text; blank lines are skipped."""
    payments = []
    for line in text.splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        payments.append(Payment(datetime.fromisoformat(row["at"]).date(), row["card_holder"],
                                _minor_units(row["total"]), "card"))
    return payments
