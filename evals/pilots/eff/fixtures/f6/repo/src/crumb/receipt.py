"""The till receipt."""


def _fmt_price(cents):
    text = "{:,.2f}".format(abs(cents) / 100)
    return ("-$" if cents < 0 else "$") + text


def receipt_lines(items, paid_cents):
    """Receipt lines for (item, price in cents) pairs, then the total, the amount paid and the change."""
    total = sum(price for _, price in items)
    lines = ["%-12s %s" % (item, _fmt_price(price)) for item, price in items]
    lines.append("%-12s %s" % ("TOTAL", _fmt_price(total)))
    lines.append("%-12s %s" % ("PAID", _fmt_price(paid_cents)))
    lines.append("%-12s %s" % ("CHANGE", _fmt_price(paid_cents - total)))
    return lines
