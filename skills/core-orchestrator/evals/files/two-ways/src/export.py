def monthly_report(shifts, month):
    """Return one line per person with the hours worked in the month."""
    hours = {}
    for shift in shifts:
        if shift["month"] == month:
            hours[shift["person"]] = hours.get(shift["person"], 0) + shift["hours"]
    return [f"{person}  {total}" for person, total in sorted(hours.items())]
