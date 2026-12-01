"""Conservative eligibility checks for products considered for marketing campaigns.

This evaluates the latest local catalogue snapshot only. It does not prove live
availability; selected products must be re-fetched immediately before a campaign
is approved or emailed.
"""
import sqlite3
from datetime import datetime, timedelta
from urllib.parse import urlparse

from config import settings


def _valid_http_url(value):
    if not value:
        return False
    parsed = urlparse(str(value).strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _is_in_stock(value):
    if not value:
        return False
    # Schema.org commonly supplies https://schema.org/InStock.
    return str(value).rstrip("/").rsplit("/", 1)[-1].casefold() == "instock"


def evaluate_product(product, now=None, max_age_hours=24):
    """Return (eligible: bool, reasons: list[str]) for one catalogue row."""
    item = dict(product)
    reasons = []

    if not item.get("product_name") or not str(item["product_name"]).strip():
        reasons.append("missing product name")

    if not _is_in_stock(item.get("availability")):
        reasons.append("not confirmed InStock")

    try:
        price = float(item.get("price"))
        if price <= 0:
            raise ValueError
    except (TypeError, ValueError):
        reasons.append("missing or invalid price")

    if not _valid_http_url(item.get("image_url")):
        reasons.append("missing or invalid image URL")

    if not _valid_http_url(item.get("product_url")):
        reasons.append("missing or invalid product URL")

    checked = item.get("last_checked")
    try:
        checked_at = datetime.fromisoformat(str(checked))
        current = now or datetime.now()
        if checked_at.tzinfo and current.tzinfo is None:
            current = current.replace(tzinfo=checked_at.tzinfo)
        elif current.tzinfo and checked_at.tzinfo is None:
            checked_at = checked_at.replace(tzinfo=current.tzinfo)
        age = current - checked_at
        if age < timedelta(minutes=-5):
            reasons.append("last_checked is unexpectedly in the future")
        elif age > timedelta(hours=max_age_hours):
            reasons.append(f"stock snapshot older than {max_age_hours} hours")
    except (TypeError, ValueError):
        reasons.append("missing or invalid last_checked timestamp")

    return (not reasons, reasons)


def audit_catalogue(database_path=None, max_age_hours=24):
    path = database_path or settings.database_path
    with sqlite3.connect(path) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT product_name, price, currency, availability, image_url,
                   product_url, last_checked
            FROM products
            ORDER BY product_name
        """).fetchall()

    eligible = []
    rejected = []
    now = datetime.now()
    for row in rows:
        ok, reasons = evaluate_product(row, now=now, max_age_hours=max_age_hours)
        (eligible if ok else rejected).append((dict(row), reasons))
    return eligible, rejected


def main():
    eligible, rejected = audit_catalogue()
    print(f"Catalogue eligibility audit (snapshot freshness limit: 24 hours)")
    print(f"Eligible: {len(eligible)} | Rejected: {len(rejected)}")
    print("\nELIGIBLE PRODUCTS:")
    for item, _ in eligible:
        print(f"- ₹{item['price']} | {item['product_name']}")
    print("\nREJECTION REASONS (counts):")
    counts = {}
    for _, reasons in rejected:
        for reason in reasons:
            counts[reason] = counts.get(reason, 0) + 1
    for reason, count in sorted(counts.items()):
        print(f"- {reason}: {count}")
    print("\nNote: eligibility is based on the last crawl snapshot, not live stock.")
    print("Re-fetch and verify each chosen product before preparing the final campaign.")


if __name__ == "__main__":
    main()
