from shop.shipping import delivery_days, shipping_fee


def test_member_ships_free_on_small_order():
    assert shipping_fee(120, member=True) == 0


def test_big_order_ships_free():
    assert shipping_fee(800, member=False) == 0


def test_small_order_pays():
    assert shipping_fee(120, member=False) == 49


def test_delivery_days():
    assert delivery_days("638012") == 2 and delivery_days("110001") == 5
