"""Order totals for the Fernleaf shop."""

TAX = 0.07


def total(lines):
    """lines is a list of (price, quantity) pairs, prices in dollars."""
    subtotal = sum(price * quantity for price, quantity in lines)
    return round(subtotal * (1 + TAX), 2)
