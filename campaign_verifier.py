"""Re-fetch matched product pages and verify live campaign eligibility.

This is a read-only check. It does not update the catalogue, send email, or
publish to Facebook. Unknown or missing live stock metadata fails closed.
"""
import json
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from campaign_eligibility import evaluate_product
from config import settings
from crawler.http import SiteClient
from crawler.product_parser import parse_product

ROOT = Path(__file__).resolve().parent
INPUT_FILE = ROOT / "reports" / "campaign_matches.json"
OUTPUT_FILE = ROOT / "reports" / "campaign_verification.json"


def _same_site(url):
    parsed = urlparse(str(url or ""))
    base = urlparse(settings.base_url)
    return (
        parsed.scheme in {"http", "https"}
        and bool(parsed.netloc)
        and parsed.netloc.casefold() == base.netloc.casefold()
    )


def verify_match(match, client, now=None):
    """Return a verification record for one match; never infer missing stock."""
    product = match.get("product") or {}
    url = product.get("product_url")
    result = {
        "product_name": product.get("product_name"),
        "product_url": url,
        "snapshot_price": product.get("price"),
        "snapshot_last_checked": product.get("last_checked"),
        "status": "not_verified",
        "reasons": [],
    }

    if not _same_site(url):
        result["reasons"].append("product URL is not on the configured OddlySane host")
        return result

    try:
        response = client.get(url)
        if response is None:
            result["reasons"].append("page was disallowed by robots policy or could not be fetched")
            return result
        live = parse_product(response.text, url)
        if not live:
            result["reasons"].append("no supported live product metadata found")
            return result
        live["product_url"] = url
        checked_at = now or datetime.now().astimezone()
        live["last_checked"] = checked_at.isoformat()

        eligible, reasons = evaluate_product(live, now=checked_at)
        result["live_product_name"] = live.get("product_name")
        result["live_price"] = live.get("price")
        result["live_currency"] = live.get("currency")
        result["live_availability"] = live.get("availability")
        result["live_image_url"] = live.get("image_url")
        result["verified_at"] = checked_at.isoformat()
        result["reasons"].extend(reasons)

        try:
            old_price = float(product.get("price"))
            new_price = float(live.get("price"))
            result["price_changed"] = old_price != new_price
        except (TypeError, ValueError):
            result["price_changed"] = None

        result["status"] = "verified_eligible" if eligible else "not_verified"
        if eligible and result["price_changed"]:
            result["reasons"].append("live price differs from the catalogue snapshot")
        return result
    except Exception as exc:
        result["reasons"].append(f"fetch or parse error: {type(exc).__name__}: {exc}")
        return result


def main():
    if not INPUT_FILE.exists():
        raise SystemExit("Campaign match report not found. Run: python campaign_matcher.py")

    report = json.loads(INPUT_FILE.read_text(encoding="utf-8"))
    client = SiteClient()
    checks = []
    for index, match in enumerate(report.get("matches", []), start=1):
        product = {
            "product_name": match.get("product_name"),
            "product_url": match.get("product_url"),
            "price": match.get("price"),
            "last_checked": match.get("last_checked"),
        }
        print(f"[{index}/{len(report.get('matches', []))}] Rechecking {product['product_name']}", flush=True)
        checks.append(verify_match({"product": product}, client))

    verified = sum(1 for item in checks if item["status"] == "verified_eligible")
    output = {
        "generated_at": datetime.now().astimezone().isoformat(),
        "source_report": "reports/campaign_matches.json",
        "checked_count": len(checks),
        "verified_eligible_count": verified,
        "not_verified_count": len(checks) - verified,
        "checks": checks,
        "safety_note": (
            "A verified result means the page currently exposes valid product metadata "
            "and Schema.org InStock. It is not a reservation of inventory or a guarantee "
            "that checkout will succeed. Review the page and price manually before approval."
        )
    }
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Live checks completed: {len(checks)}")
    print(f"Verified eligible: {verified} | Not verified: {len(checks) - verified}")
    print(f"Report: {OUTPUT_FILE.relative_to(ROOT)}")
    print("No catalogue records were changed and no campaign was published or emailed.")


if __name__ == "__main__":
    main()
