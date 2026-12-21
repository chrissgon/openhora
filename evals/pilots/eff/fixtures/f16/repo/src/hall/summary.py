"""The yearly summary of donations, printed for the hall's notice board."""

from hall.money import format_cents


def donor_totals(donations, year):
    """{donor: total cents} of the donations of that year."""
    totals = {}
    for donation in donations:
        if donation.day.year == year:
            totals[donation.donor] = totals.get(donation.donor, 0) + donation.cents
    return totals


def summary_lines(donations, year):
    """One line per donor of that year, by name: `<donor>  <total>`."""
    totals = donor_totals(donations, year)
    return ["%s  %s" % (donor, format_cents(totals[donor])) for donor in sorted(totals)]
