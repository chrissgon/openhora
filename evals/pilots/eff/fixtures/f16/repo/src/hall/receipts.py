"""The receipt a donor gets for one donation."""

from hall.money import format_cents


def receipt_text(donation):
    """`Received from Ada Quill on 2026-06-03: 45.00. Thank you.`"""
    return "Received from %s on %s: %s. Thank you." % (donation.donor, donation.day.isoformat(),
                                                       format_cents(donation.cents))
