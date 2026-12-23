"""The short mails that the application sends by itself. Longer pieces are written by people."""

from datetime import timedelta

from . import plans

#: Days after the start of a trial on which we write (decision 0006).
TRIAL_MAILS = (3, 24)

SIGN_OFF = "Stavewell\nhelp@stavewell.example"


def trial_mail(leader, started, day):
    """The two mails during the trial."""
    if day not in TRIAL_MAILS:
        raise ValueError("no mail on this day")
    ends = started + timedelta(days=plans.TRIAL_DAYS)
    if day == TRIAL_MAILS[0]:
        body = (
            "Are all your singers on the list? That is the slowest step, and it is the only slow one.\n"
            "You can paste a list from a spreadsheet: one name on each line, the part behind a comma."
        )
    else:
        body = (
            f"Your trial ends on {ends.day} {ends:%B %Y}. If you want to go on, choose a plan under 'Plan'.\n"
            "If not, you need to do nothing. We keep your lists for 30 more days and then delete them."
        )
    return f"Dear {leader},\n\n{body}\n\n{SIGN_OFF}"


def absence_mail(leader, rehearsal, names):
    """The evening before: who has said that they cannot come."""
    when = f"{rehearsal.starts.day} {rehearsal.starts:%B, %H:%M}"
    if not names:
        body = f"Nobody has excused themselves for the rehearsal on {when}."
    else:
        body = f"Excused for the rehearsal on {when}:\n" + "\n".join(f"- {name}" for name in names)
    return f"Dear {leader},\n\n{body}\n\n{SIGN_OFF}"


def copies_mail(member, pieces, due):
    """After the concert: the copies that somebody still has at home."""
    listed = "\n".join(f"- {title}, copy {number}" for title, number in pieces)
    return (
        f"Dear {member.first_name},\n\nthese copies are still with you:\n{listed}\n\n"
        f"Please bring them by {due.day} {due:%B}.\n\n{SIGN_OFF}"
    )
