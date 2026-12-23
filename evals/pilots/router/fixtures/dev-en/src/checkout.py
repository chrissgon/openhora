"""The page shown after a payment."""
from orders import total


def confirmation(order, mailer):
    """Sends the confirmation email and returns the page text."""
    mailer.send(order["email"], f"Thanks! You paid {total(order['lines'])}.")
    return "Your order is confirmed."
