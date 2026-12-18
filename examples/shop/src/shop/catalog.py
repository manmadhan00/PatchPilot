"""Product catalogue helpers."""


def paginate(items: list, page: int, size: int) -> list:
    """Return page `page` (1-based) with `size` items."""
    start = (page - 1) * size
    end = start + size - 1
    return items[start:end]


def search(items: list[dict], text: str) -> list[dict]:
    text = text.lower()
    return [p for p in items if text in p["name"].lower()]


def in_stock(items: list[dict]) -> list[dict]:
    return [p for p in items if p["qty"] > 0]
