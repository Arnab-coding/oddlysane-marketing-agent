from datetime import datetime, timedelta

from campaign_eligibility import evaluate_product


def product(**overrides):
    item = {
        "product_name": "Demo Polo T-Shirt",
        "price": "445.00",
        "availability": "https://schema.org/InStock",
        "image_url": "https://cdn.example.com/demo.webp",
        "product_url": "https://oddlysane.org/product/demo",
        "last_checked": datetime(2026, 12, 1, 16, 0, 0).isoformat(),
    }
    item.update(overrides)
    return item


def test_fresh_in_stock_product_is_eligible():
    ok, reasons = evaluate_product(
        product(), now=datetime(2026, 12, 1, 17, 0, 0)
    )
    assert ok is True
    assert reasons == []


def test_out_of_stock_product_is_rejected():
    ok, reasons = evaluate_product(
        product(availability="https://schema.org/OutOfStock"),
        now=datetime(2026, 12, 1, 17, 0, 0),
    )
    assert ok is False
    assert "not confirmed InStock" in reasons


def test_stale_stock_snapshot_is_rejected():
    ok, reasons = evaluate_product(
        product(), now=datetime(2026, 12, 2, 18, 0, 0), max_age_hours=24
    )
    assert ok is False
    assert "stock snapshot older than 24 hours" in reasons


def test_missing_stock_is_not_treated_as_in_stock():
    ok, reasons = evaluate_product(
        product(availability=None), now=datetime(2026, 12, 1, 17, 0, 0)
    )
    assert ok is False
    assert "not confirmed InStock" in reasons


def test_invalid_price_and_image_are_rejected():
    ok, reasons = evaluate_product(
        product(price="", image_url="not-a-url"),
        now=datetime(2026, 12, 1, 17, 0, 0),
    )
    assert ok is False
    assert "missing or invalid price" in reasons
    assert "missing or invalid image URL" in reasons
