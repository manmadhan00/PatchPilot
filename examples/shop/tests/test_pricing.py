from shop.pricing import discount_percent, price_after_discount, with_gst


def test_no_discount_below_500():
    assert discount_percent(499) == 0


def test_five_percent_from_500():
    assert discount_percent(500) == 5
    assert discount_percent(999) == 5


def test_ten_percent_at_exactly_1000():
    assert discount_percent(1000) == 10


def test_ten_percent_above_1000():
    assert discount_percent(2500) == 10


def test_price_after_discount():
    assert price_after_discount(2000) == 1800.0


def test_gst():
    assert with_gst(100) == 118.0
