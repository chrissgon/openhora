"""Where the application finds its files, and the few numbers that belong to no single module.

A number that comes from a product rule stands in the module of that rule, next to the name of the document. Here
are only paths and the hall's address data, which appear on receipts and in messages.
"""

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
TEMPLATES = os.path.join(ROOT, "hall", "templates")

#: Used when the command line gets no --store.
DEFAULT_STORE = os.path.join(ROOT, "var", "store.json")

HALL_NAME = "Sallowcrag Hall"
HALL_ADDRESS = "Weir Lane 9, Vellmark"
DESK_MAIL = "desk@sallowcrag.example"
HELP_URL = "https://help.sallowcrag.example"


def data_file(name):
    return os.path.join(DATA, name)


def template(name):
    with open(os.path.join(TEMPLATES, name), encoding="utf-8") as f:
        return f.read()
