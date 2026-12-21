"""The invoices a teacher sends to the parents of their pupils. They are numbered 1, 2, 3... in the order they were made."""

import json
import os
from dataclasses import dataclass


@dataclass
class Invoice:
    id: int
    family: str
    parent_email: str
    cents: int
    due: str


def load_invoices(data_dir):
    """Every invoice of the data folder, by id."""
    with open(os.path.join(data_dir, "invoices.json"), encoding="utf-8") as handle:
        rows = json.load(handle)
    return sorted((Invoice(row["id"], row["family"], row["parent_email"], row["cents"], row["due"]) for row in rows),
                  key=lambda invoice: invoice.id)


def find_invoice(data_dir, invoice_id):
    """The invoice with that id, or None."""
    for invoice in load_invoices(data_dir):
        if invoice.id == int(invoice_id):
            return invoice
    return None
