from campaign_matcher import (
    normalise, product_category, product_family, product_intents, score_match, build_matches
)


def test_product_category_detects_apparel_and_ethnic_and_lifestyle():
    assert product_category("Black Mens Premium Cotton Polo T Shirt")[0] == "apparel"
    assert product_category("Coral Orange Womens Premium Tissue Brocade Saree")[0] == "ethnic_wear"
    assert product_category("Blue Mini Stainless Steel Vacuum Mug")[0] == "home_lifestyle"


def test_product_family_groups_colour_variants_but_keeps_product_type():
    a = "Black Mens Premium Cotton 270 GSM Half Sleeve Polo T Shirt"
    b = "Bottle Green Mens Premium Cotton 270 GSM Half Sleeve Polo T Shirt"
    assert product_family(a) == product_family(b)
    assert product_family("Charcoal Husk Chai 4 Piece Cups 140ml") != product_family(
        "Charcoal Husk Chai 4 Piece Cups 85ml"
    )


def test_product_intents_separate_umbrellas_from_drinkware():
    assert "umbrella_weather" in product_intents("Black Portable 3 Fold Umbrella")
    assert "drinkware_gifting" in product_intents("Blue Mini Stainless Steel Vacuum Mug")


def test_signal_product_match_requires_direct_subcategory_relevance():
    signal = {
        "category": "ethnic_wear",
        "title": "The Festive Season Bling Boosts India's Ethnic Wear Demands",
        "published_at": "2026-12-01T10:00:00+00:00",
        "publisher": "Example News"
    }
    gown = {"product_name": "Dusky Mauve Pink Embroidered Maxi Gown and Dupatta Set"}
    mug = {"product_name": "Blue Mini Stainless Steel Vacuum Mug"}
    assert score_match(signal, gown) is not None
    assert score_match(signal, mug) is None


def test_feed_category_alone_does_not_create_a_match():
    signal = {
        "category": "home_lifestyle",
        "title": "Indian Fragrance, Tea, Jewelry and Home Brands Join Walmart's Holiday Lineup",
        "published_at": "2026-12-01T10:00:00+00:00",
        "publisher": "Example News"
    }
    umbrella = {"product_name": "Black Portable 3 Fold Umbrella"}
    assert score_match(signal, umbrella) is None


def test_generic_fashion_and_sustainability_headlines_do_not_match_specific_tops():
    product = {"product_name": "White Womens Crop Top Shirt"}
    generic_brand_list = {
        "category": "apparel",
        "title": "Top 10 Best Clothing Brands In India In 2027",
        "published_at": "2026-12-01T10:00:00+00:00",
        "publisher": "Example News"
    }
    sustainability = {
        "category": "apparel",
        "title": "Sustainable Fashion Market Size Share Forecast Report",
        "published_at": "2026-12-01T10:00:00+00:00",
        "publisher": "Example News"
    }
    assert score_match(generic_brand_list, product) is None
    assert score_match(sustainability, product) is None


def test_generic_gifting_is_low_confidence_and_limited_to_giftable_drinkware():
    signal = {
        "category": "home_lifestyle",
        "title": "Top Employee Gifting Platforms in India",
        "published_at": "2026-12-01T10:00:00+00:00",
        "publisher": "Example News"
    }
    mug = {"product_name": "Charcoal Arbor Craft 4 Piece Mugs 440ml"}
    umbrella = {"product_name": "Black Portable 3 Fold Umbrella"}
    match = score_match(signal, mug)
    assert match is not None
    assert match["confidence"] == "low"
    assert match["score"] <= 48
    assert score_match(signal, umbrella) is None


def test_build_matches_avoids_duplicate_families_and_signals():
    signals = [
        {"category":"apparel", "title":"India polo t shirt fashion trends", "url":"https://example.com/1",
         "published_at":"2026-12-01T10:00:00+00:00", "publisher":"Example"},
        {"category":"apparel", "title":"India casualwear polo update", "url":"https://example.com/2",
         "published_at":"2026-12-01T09:00:00+00:00", "publisher":"Example"},
    ]
    products = [
        {"product_name":"Black Mens Premium Cotton Polo T Shirt", "price":"445"},
        {"product_name":"Bottle Green Mens Premium Cotton Polo T Shirt", "price":"445"},
    ]
    matches = build_matches(signals, products, limit=5)
    assert len(matches) == 1


def test_normalise_removes_copy_suffix_cleanly():
    assert normalise("Dusky Mauve Embroidered Gown (Copy)") == "dusky mauve embroidered gown"


def test_embroidered_western_crop_top_is_not_assumed_ethnic_wear():
    assert product_category("Beige Western Women Diamond Embroidered CropTop")[0] == "apparel"
    assert "ethnic_occasion" not in product_intents("Beige Western Women Diamond Embroidered CropTop")


def test_technology_gift_roundup_does_not_match_drinkware():
    tech_gifts = {
        "category": "home_lifestyle",
        "title": "The 40 Hottest Tech Gifts of 2026",
        "published_at": "2026-12-01T10:00:00+00:00",
        "publisher": "Example Magazine"
    }
    mug = {"product_name": "Charcoal Husk Chai 4 Piece Cups 140ml"}
    assert score_match(tech_gifts, mug) is None


def test_generic_gifting_is_excluded_from_campaign_shortlist_but_available_as_watchlist():
    signal = {
        "category": "home_lifestyle",
        "title": "Top Employee Gifting Platforms in India",
        "url": "https://example.com/gifting",
        "published_at": "2026-12-01T10:00:00+00:00",
        "publisher": "Example News"
    }
    mug = {"product_name": "Charcoal Arbor Craft 4 Piece Mugs 440ml"}
    assert build_matches([signal], [mug], limit=5) == []
    watchlist = build_matches(
        [signal], [mug], limit=5, include_generic_gifting=True
    )
    assert len(watchlist) == 1
    assert watchlist[0]["match"]["direct_intent_match"] is False
