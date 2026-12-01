"""Prepare conservative, human-review-only campaign drafts from verified matches.

This module is deliberately deterministic and does not call an AI API, generate
images, send email, or publish to social media. It uses only live-checked
product metadata and keeps the market article as an internal research reference.
"""
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MATCHES_FILE = ROOT / "reports" / "campaign_matches.json"
VERIFICATION_FILE = ROOT / "reports" / "campaign_verification.json"
OUTPUT_FILE = ROOT / "reports" / "campaign_drafts.json"


def _money(value, currency="INR"):
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return None
    if amount <= 0:
        return None
    if currency == "INR":
        return f"₹{amount:,.2f}"
    return f"{currency} {amount:,.2f}"


def _caption(product_name, product_url, category):
    if category == "ethnic_wear":
        opening = "A little inspiration for your next festive look ✨"
        hashtags = "#OddlySane #EthnicStyle #FestiveStyle"
    elif category == "home_lifestyle":
        opening = "Thoughtful details for everyday moments."
        hashtags = "#OddlySane #HomeAndLifestyle"
    else:
        opening = "Find a piece that feels like your style."
        hashtags = "#OddlySane #EverydayStyle"
    return (
        f"{opening}\n\n"
        f"Discover {product_name} at OddlySane.\n"
        f"{product_url}\n\n"
        f"{hashtags}"
    )


def _creative_brief(product_name, category):
    setting = {
        "ethnic_wear": "a refined festive editorial setting with warm, understated lighting",
        "home_lifestyle": "a clean, welcoming lifestyle setting with natural light",
        "apparel": "a simple contemporary fashion editorial setting",
    }.get(category, "a clean, premium product-photography setting")
    return (
        f"Create a square social-media promotional visual using the supplied, "
        f"authentic OddlySane product image as the exact visual reference for "
        f"{product_name}. Place the product in {setting}. Preserve its actual "
        "colour, design, pattern, material appearance, proportions and details. "
        "Do not invent product features, change the product, add discounts, sale "
        "badges, prices, delivery promises, ratings, logos or text. Keep the "
        "composition uncluttered and leave clear space for optional brand "
        "artwork to be added by the human designer."
    )


def build_campaign_drafts(matches_report, verification_report, generated_at=None):
    """Return drafts only for direct matches with a successful live recheck."""
    verification_by_url = {
        item.get("product_url"): item
        for item in verification_report.get("checks", [])
        if item.get("product_url")
    }
    drafts = []
    skipped = []

    for match in matches_report.get("matches", []):
        url = match.get("product_url")
        check = verification_by_url.get(url)
        if not check or check.get("status") != "verified_eligible":
            skipped.append({
                "product_name": match.get("product_name"),
                "product_url": url,
                "reason": "no successful live product verification for this exact URL",
            })
            continue

        product_name = check.get("live_product_name")
        live_image = check.get("live_image_url")
        live_price = _money(check.get("live_price"), check.get("live_currency") or "INR")
        if not product_name or not live_image or not live_price:
            skipped.append({
                "product_name": match.get("product_name"),
                "product_url": url,
                "reason": "verified record is missing a usable live name, image, or price",
            })
            continue

        category = match.get("category") or "apparel"
        price_changed = check.get("price_changed") is True
        drafts.append({
            "product_name": product_name,
            "product_url": url,
            "product_image_url": live_image,
            "live_listed_price_for_reviewer": live_price,
            "price_verified_at": check.get("verified_at"),
            "price_changed_since_catalogue_snapshot": price_changed,
            "price_review_required": price_changed,
            "match_confidence": match.get("confidence"),
            "match_score": match.get("score"),
            "research_angle_for_reviewer_only": {
                "article_title": match.get("signal_title"),
                "article_url": match.get("signal_url"),
                "publisher": match.get("publisher"),
                "note": (
                    "Research lead only. Read the original article and confirm "
                    "that it genuinely supports this product angle. Do not imply "
                    "that the article endorses OddlySane."
                ),
            },
            "facebook_caption_draft": _caption(product_name, url, category),
            "creative_brief": _creative_brief(product_name, category),
            "review_checklist": [
                "Open the live product page and confirm the displayed product and price.",
                "Recheck stock immediately before publishing.",
                "Confirm that the supplied product image accurately represents this item.",
                "Read the source article and validate the proposed editorial angle.",
                "Check caption, image, spelling and brand presentation.",
                "Obtain explicit human approval before publishing.",
            ],
            "approved_for_publishing": False,
            "publishing_status": "draft_only",
        })

    return {
        "generated_at": generated_at or datetime.now().astimezone().isoformat(),
        "source_matches_report": "reports/campaign_matches.json",
        "source_verification_report": "reports/campaign_verification.json",
        "draft_count": len(drafts),
        "skipped_count": len(skipped),
        "drafts": drafts,
        "skipped": skipped,
        "safety_note": (
            "Drafts are not approved for publishing. Captions contain no claims "
            "about discounts, scarcity, delivery, ratings, endorsements or product "
            "features beyond the product name. Human review and explicit approval "
            "are required. This script does not generate images, send email, or publish."
        ),
    }


def main():
    if not MATCHES_FILE.exists():
        raise SystemExit("Campaign match report not found. Run: python campaign_matcher.py")
    if not VERIFICATION_FILE.exists():
        raise SystemExit("Live verification report not found. Run: python campaign_verifier.py")

    matches = json.loads(MATCHES_FILE.read_text(encoding="utf-8"))
    verification = json.loads(VERIFICATION_FILE.read_text(encoding="utf-8"))
    report = build_campaign_drafts(matches, verification)
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Campaign drafts prepared: {report['draft_count']}")
    print(f"Skipped without valid verification: {report['skipped_count']}")
    print(f"Report: {OUTPUT_FILE.relative_to(ROOT)}")
    print("Drafts require human review and approval. Nothing was emailed or published.")


if __name__ == "__main__":
    main()
