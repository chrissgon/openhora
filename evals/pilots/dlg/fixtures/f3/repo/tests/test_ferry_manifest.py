from ferry.manifest import passenger_count, total_fares_cents
from ferry.models import Passenger, Sailing


def make_sailing():
    return Sailing("North Pier to Gull Island", [
        Passenger("Ada Quill", "B2", 1250),
        Passenger("Tomas Reed", "A1", 900),
    ])


def test_passenger_count():
    assert passenger_count(make_sailing()) == 2


def test_total_fares():
    assert total_fares_cents(make_sailing()) == 2150
