from campaign_matcher import product_category, product_family, score_match, build_matches


def test_product_category_detects_apparel_and_ethnic_and_lifestyle():
    assert product_category("Black Mens Premium Cotton Polo T Shirt")[0] == "apparel"
    assert product_category("Coral Orange Womens Premium Tissue Brocade Saree")[0] == "ethnic_wear"
    assert product_category("Blue Mini Stainless Steel Vacuum Mug")[0] == "home_lifestyle"


def test_product_family_groups_colour_variants():
    a = "Black Mens Premium Cotton 270 GSM Half Sleeve Polo T Shirt"
    b = "Bottle Green Mens Premium Cotton 270 GSM Half Sleeve Polo T Shirt"
    assert product_family(a) == product_family(b)


def test_signal_product_match_requires_same_category():
    signal = {
        "category": "ethnic_wear",
        "title": "Indian wedding ethnic wear trends",
        "published_at": "2026-12-01T10:00:00+00:00",
        "publisher": "Example News"
    }
    saree = {"product_name": "Coral Orange Premium Tissue Brocade Saree"}
    mug = {"product_name": "Blue Mini Stainless Steel Vacuum Mug"}
    assert score_match(signal, saree) is not None
    assert score_match(signal, mug) is None


def test_build_matches_avoids_duplicate_families():
    signals = [
        {"category":"apparel", "title":"India apparel fashion trends", "url":"https://example.com/1",
         "published_at":"2026-12-01T10:00:00+00:00", "publisher":"Example"},
        {"category":"apparel", "title":"India clothing fashion update", "url":"https://example.com/2",
         "published_at":"2026-12-01T09:00:00+00:00", "publisher":"Example"},
    ]
    products = [
        {"product_name":"Black Mens Premium Cotton Polo T Shirt", "price":"445"},
        {"product_name":"Bottle Green Mens Premium Cotton Polo T Shirt", "price":"445"},
    ]
    matches = build_matches(signals, products, limit=5)
    assert len(matches) == 1
