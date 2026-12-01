from campaign_drafter import build_campaign_drafts


def sample_match(**overrides):
    match = {
        "product_name": "Pink Tissue Saree",
        "product_url": "https://oddlysane.org/product/pink-saree",
        "category": "ethnic_wear",
        "confidence": "medium",
        "score": 70,
        "signal_title": "Festive ethnic wear trends",
        "signal_url": "https://news.example/article",
        "publisher": "Example News",
    }
    match.update(overrides)
    return match


def sample_check(**overrides):
    check = {
        "product_name": "Pink Tissue Saree",
        "product_url": "https://oddlysane.org/product/pink-saree",
        "status": "verified_eligible",
        "live_product_name": "Pink Tissue Saree",
        "live_price": "2819",
        "live_currency": "INR",
        "live_image_url": "https://cdn.example.com/saree.jpg",
        "price_changed": False,\n        "verified_at": "2026-12-02T09:00:00+05:30",
    }
    check.update(overrides)
    return check


def test_only_exact_url_with_successful_live_verification_gets_a_draft():
    report = build_campaign_drafts(
        {"matches": [sample_match()]},
        {"checks": [sample_check(product_url="https://oddlysane.org/product/other")]},
    )
    assert report["draft_count"] == 0
    assert report["skipped_count"] == 1


def test_unverified_match_is_skipped():
    report = build_campaign_drafts(
        {"matches": [sample_match()]},
        {"checks": [sample_check(status="not_verified")]},
    )
    assert report["draft_count"] == 0


def test_draft_uses_live_product_details_and_requires_human_approval():
    report = build_campaign_drafts(
        {"matches": [sample_match()]},
        {"checks": [sample_check(live_product_name="Live Saree Name", live_price="2999")]},
    )
    draft = report["drafts"][0]
    assert draft["product_name"] == "Live Saree Name"
    assert draft["live_listed_price_for_reviewer"] == "₹2,999.00"\n    assert draft["price_verified_at"] == "2026-12-02T09:00:00+05:30"
    assert draft["publishing_status"] == "draft_only"
    assert draft["approved_for_publishing"] is False
    assert "2999" not in draft["facebook_caption_draft"]


def test_price_change_is_flagged_for_manual_review():
    report = build_campaign_drafts(
        {"matches": [sample_match()]},
        {"checks": [sample_check(price_changed=True)]},
    )
    assert report["drafts"][0]["price_review_required"] is True


def test_missing_live_image_or_price_is_skipped():
    report = build_campaign_drafts(
        {"matches": [sample_match()]},
        {"checks": [sample_check(live_image_url=None)]},
    )
    assert report["draft_count"] == 0


def test_caption_does_not_make_discount_or_stock_claims():
    report = build_campaign_drafts(
        {"matches": [sample_match()]},
        {"checks": [sample_check()]},
    )
    caption = report["drafts"][0]["facebook_caption_draft"].lower()
    assert "discount" not in caption
    assert "limited stock" not in caption
    assert "free delivery" not in caption
