"""The end-of-day summary."""


def _as_currency(cents):
    if cents < 0:
        return "-" + _as_currency(-cents)
    dollars = cents // 100
    return "$" + format(dollars, ",") + "." + str(cents % 100).zfill(2)


def daily_summary(day, sales_cents, refunds_cents):
    """The summary line of a day: sales, refunds and net, in dollars."""
    sales, refunds = sum(sales_cents), sum(refunds_cents)
    return "%s  sales %s  refunds %s  net %s" % (
        day, _as_currency(sales), _as_currency(refunds), _as_currency(sales - refunds))
