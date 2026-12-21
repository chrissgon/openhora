"""Invoice reminders."""


def send_reminder(invoice, outbox):
    """Put the usual reminder email for an unpaid invoice in the outbox; the teacher presses Remind on the lessons page."""
    outbox.append({"to": invoice["parent_email"], "subject": "Reminder: invoice %s" % invoice["id"]})
