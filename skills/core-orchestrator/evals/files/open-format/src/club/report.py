def visit_counts(visits, month):
    counts = {}
    for visit in visits:
        if (visit.day.year, visit.day.month) == month:
            counts[visit.member] = counts.get(visit.member, 0) + 1
    return counts


def report_lines(visits, month):
    counts = visit_counts(visits, month)
    return ["%s  %d" % (member, counts[member]) for member in sorted(counts)]
