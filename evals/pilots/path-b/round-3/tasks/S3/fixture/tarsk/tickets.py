"""The paper that people hold in their hands."""

from tarsk import clock, config, fares, messages, money


def ticket(booking):
    """The ticket for one sailing."""
    return messages.fill("ticket", check_in=messages.check_in(booking), terms=messages.terms_text(booking), **messages.common(booking))


def day_ticket(moment, adults, children):
    """The 24-hour ticket. It begins with the first check-in and not with the purchase."""
    return messages.fill(
        "day-ticket",
        adults=adults,
        children=children,
        total=money.text(fares.day_ticket(adults, children)),
        bought=clock.in_words(moment),
        valid=config.rules()["day_ticket"]["valid_hours"],
    )


def receipt(booking):
    """What was paid, and what went back. VAT is not listed: trips to the islands are free of it."""
    rows = [f"{line['number']:>3} x {line['what']:<8}{money.text(line['each_cents']):>10}{money.text(line['cents']):>12}" for line in booking["lines"]]
    rows.append(f"{'Total':<24}{money.text(booking['total_cents']):>13}")
    done = booking["cancellation"]
    if done:
        rows.append(f"{'Paid back':<24}{money.text(done['refund_cents']):>13}")
        rows.append(f"{'Kept':<24}{money.text(done['kept_cents']):>13}")
    return messages.fill("receipt", rows="\n".join(rows), **messages.common(booking))
