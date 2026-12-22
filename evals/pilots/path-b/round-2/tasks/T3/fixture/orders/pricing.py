"""The price of an order of loaves."""

LOAF_PRICE = {"sourdough": 4.50, "rye": 4.00}

WHOLESALE_MIN_LOAVES = 12
WHOLESALE_DISCOUNT = 0.10


def order_total(lines):
    """The total of an order, rounded to 2 decimals.

    lines is a list of (product, quantity) tuples, for example [("sourdough", 3), ("rye", 2)].
    """
    subtotal = sum(LOAF_PRICE[product] * quantity for product, quantity in lines)
    loaves = sum(quantity for _, quantity in lines)
    discounted = subtotal
    if loaves >= WHOLESALE_MIN_LOAVES:
        discounted = subtotal * (1 - WHOLESALE_DISCOUNT)
    return round(subtotal, 2)
