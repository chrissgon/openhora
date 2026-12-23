"""What the telephone says. The texts are in config/phone-menu.json and are read out word for word by the machine."""

from tarsk import config
from tarsk.errors import NotFound


def say(key="welcome"):
    menu = config.load("phone-menu")
    if key not in menu:
        raise NotFound("This key has no text.")
    return menu[key]
