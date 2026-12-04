"""The invoice of an order."""


def _money(cents):
    sign = "-" if cents < 0 else ""
    whole, rest = divmod(abs(cents), 100)
    return "%s$%s.%02d" % (sign, "{:,}".format(whole), rest)


def invoice_text(customer, lines):
    """The invoice: one line per (item, quantity, unit price in cents), then the total."""
    out = ["Invoice for %s" % customer]
    total = 0
    for item, quantity, unit_cents in lines:
        amount = quantity * unit_cents
        total += amount
        out.append("%s x%d  %s" % (item, quantity, _money(amount)))
    out.append("Total  %s" % _money(total))
    return "\n".join(out)
