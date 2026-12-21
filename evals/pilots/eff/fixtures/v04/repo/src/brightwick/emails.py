"""The emails Brightwick sends to parents."""

from brightwick.invoices import find_invoice
from brightwick.money import format_cents


def reminder_email(data_dir, invoice_id):
    """The text of the reminder for an unpaid invoice."""
    invoice = find_invoice(data_dir, invoice_id)
    return "\n".join([
        "To: %s" % invoice.parent_email,
        "Subject: Reminder: invoice %d is due on %s" % (invoice.id, invoice.due),
        "",
        "Dear %s family," % invoice.family,
        "",
        "This is a reminder that invoice %d for %s is due on %s." % (invoice.id, format_cents(invoice.cents), invoice.due),
        "",
        "Thank you,",
        "Brightwick",
    ])
