"""Notices to plot holders, printed for the notice board."""


def _plot_label(plot):
    """The code of a plot, as printed."""
    section = plot.section.strip().upper()
    if not section.isalpha() or len(section) != 1:
        raise ValueError("a section is one letter: %r" % plot.section)
    return "%s-%d" % (section, plot.number)


def notice_heading(plot):
    """The first line of a notice: `Plot B-7 (Ada Quill)`."""
    return "Plot %s (%s)" % (_plot_label(plot), plot.holder)


def board_lines(plots):
    """One line per plot for the notice board, by section, then number."""
    ordered = sorted(plots, key=lambda p: (p.section.strip().upper(), p.number))
    return ["%s  %s" % (_plot_label(p), p.holder) for p in ordered]
