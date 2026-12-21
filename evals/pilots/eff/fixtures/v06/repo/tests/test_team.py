from brightwick.team import team_price


def test_the_first_five_seats_are_in_the_price():
    assert team_price(3) == 2900
    assert team_price(5) == 2900


def test_each_seat_beyond_five_costs_400():
    assert team_price(8) == 4100
