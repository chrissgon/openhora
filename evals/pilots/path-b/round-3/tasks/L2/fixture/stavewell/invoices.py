"""Invoices: the lines, the number and the text that a treasurer reads."""

from dataclasses import dataclass
from datetime import date
from typing import Tuple

from . import plans
from .billing import offer_applies

DAYS_TO_PAY = 14


@dataclass(frozen=True)
class Line:
    text: str
    cents: int


@dataclass(frozen=True)
class Invoice:
    number: str
    choir: str
    day: date
    lines: Tuple[Line, ...]

    @property
    def total(self):
        return sum(line.cents for line in self.lines)

    @property
    def due(self):
        return date.fromordinal(self.day.toordinal() + DAYS_TO_PAY)


def number(year, count):
    """SW-26-00042. It has no gaps: the tax office looks at that first."""
    return f"SW-{year % 100:02d}-{count:05d}"


def for_subscription(choir, subscription, day, count):
    """The invoice for the period that starts on `day`."""
    plan = subscription.plan
    months = plans.MONTHS_PAID_PER_YEAR if plan.yearly else 1
    period = "12 months" if plan.yearly else "1 month"
    lines = [Line(f"{plan.name}, {period}", plans.MONTHLY_PRICE[plan.key] * months)]
    if plan.add_on:
        if offer_applies(subscription, day):
            lines.append(Line("Practice tracks, free of charge", 0))
        else:
            lines.append(Line(f"Practice tracks, {period}", plans.ADD_ON_PRICE * months))
    return Invoice(number(day.year, count), choir, day, tuple(lines))


def as_text(invoice):
    width = max(len(line.text) for line in invoice.lines)
    out = [f"Invoice {invoice.number}", invoice.choir, f"{invoice.day.day} {invoice.day:%B %Y}", ""]
    out += [f"{line.text.ljust(width)}  {plans.euros(line.cents):>8}" for line in invoice.lines]
    out += ["", f"{'Total, tax included'.ljust(width)}  {plans.euros(invoice.total):>8}"]
    return "\n".join(out)
