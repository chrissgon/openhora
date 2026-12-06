"""The yearly invoices of the plot holders."""

RATE_CENTS_PER_M2 = 45


def _plot_code(plot):
    """The code of a plot, as printed."""
    section = plot.section.strip().upper()
    if not section.isalpha() or len(section) != 1:
        raise ValueError("a section is one letter: %r" % plot.section)
    return "%s-%03d" % (section, plot.number)


def yearly_fee_cents(plot):
    """The fee of a plot for one year, by its size."""
    return plot.size_m2 * RATE_CENTS_PER_M2


def invoice_line(plot):
    """The line of a holder's invoice: plot code, holder, fee."""
    cents = yearly_fee_cents(plot)
    return "%s  %s  %d.%02d" % (_plot_code(plot), plot.holder, cents // 100, cents % 100)
