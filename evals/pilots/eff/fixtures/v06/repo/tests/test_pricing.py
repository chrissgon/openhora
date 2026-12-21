from brightwick.pricing import annual_price, monthly_price


def test_monthly_prices():
    assert monthly_price("solo") == 1200
    assert monthly_price("team") == 2900


def test_annual_price():
    assert annual_price(1200) == 12000
