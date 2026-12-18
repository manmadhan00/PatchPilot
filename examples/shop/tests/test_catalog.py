from shop.catalog import in_stock, paginate, search

ITEMS = list(range(1, 11))


def test_first_page_has_size_items():
    assert paginate(ITEMS, 1, 4) == [1, 2, 3, 4]


def test_last_partial_page():
    assert paginate(ITEMS, 3, 4) == [9, 10]


def test_search_is_case_insensitive():
    assert search([{"name": "USB Cable"}, {"name": "Mouse"}], "usb") == [{"name": "USB Cable"}]


def test_in_stock():
    assert in_stock([{"qty": 0}, {"qty": 3}]) == [{"qty": 3}]
