from orchard.shipping import crate_weight_kg


def test_crate_weight():
    assert crate_weight_kg([500, 250]) == 3.25
