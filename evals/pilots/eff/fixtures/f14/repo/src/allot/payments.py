"""Bank transfers matched to plots. Holders write the code of their invoice in the transfer's text."""

import re

CODE = re.compile(r"\b([A-Z])-(\d{3})\b")


def match_transfer(text, plots):
    """The plot whose code the transfer's text holds, or None."""
    found = CODE.search(text.upper())
    if not found:
        return None
    section, number = found.group(1), int(found.group(2))
    for plot in plots:
        if plot.section.strip().upper() == section and plot.number == number:
            return plot
    return None
