import json

INVOICES = [
    {"id": 1, "family": "Lindqvist", "parent_email": "karl.lindqvist@mail.example", "cents": 4500, "due": "2026-05-02"},
    {"id": 2, "family": "Moreau", "parent_email": "ines.moreau@mail.example", "cents": 3850, "due": "2026-05-02"},
    {"id": 3, "family": "Abara", "parent_email": "chidi.abara@mail.example", "cents": 6000, "due": "2026-05-09"},
]


def make_data_dir(tmp_path):
    """A data folder holding the three sample invoices."""
    (tmp_path / "invoices.json").write_text(json.dumps(INVOICES), encoding="utf-8")
    return str(tmp_path)
