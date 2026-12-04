"""The monthly report of a shop."""


def monthly_totals(orders):
    totals = {}
    for order in orders:
        totals[order["month"]] = totals.get(order["month"], 0) + order["amount"]
    return totals
