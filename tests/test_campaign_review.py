from campaign_review import build_review_html


def test_review_page_contains_product_and_manual_approval_controls():
    report = {
        "drafts": [{
            "product_name": "Pink Saree",
            "product_url": "https://oddlysane.org/product/pink-saree",
            "product_image_url": "https://cdn.example/saree.jpg",
            "live_listed_price_for_reviewer": "₹2,500.00",
            "price_verified_at": "2026-12-02T09:00:00+05:30",
            "facebook_caption_draft": "A festive look",
            "creative_brief": "Keep the product unchanged",
            "review_checklist": ["Check live price", "Read source article"],
            "approved_for_publishing": False,
            "research_angle_for_reviewer_only": {
                "article_title": "Festive wear report",
                "article_url": "https://news.example/story",
                "publisher": "Example News",
            },
        }]
    }
    html = build_review_html(report)
    assert "Pink Saree" in html
    assert "Price found in product page data" in html
    assert "not a guaranteed checkout total" in html
    assert "Tax, shipping, offers or checkout adjustments" in html
    assert "Check live price" in html
    assert "Export reviewed campaign JSON" in html
    assert "publishing_performed:false" in html
    assert "does not publish it" in html


def test_review_page_escapes_script_terminators_in_product_data():
    report = {"drafts": [{"product_name": "</script><script>alert(1)</script>"}]}
    html = build_review_html(report)
    assert "</script><script>alert(1)</script>" not in html
    assert "\\u003c/script\\u003e" in html
