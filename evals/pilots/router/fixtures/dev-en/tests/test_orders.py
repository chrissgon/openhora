from orders import total


def test_total_adds_tax():
    assert total([(10.0, 1)]) == 10.7
