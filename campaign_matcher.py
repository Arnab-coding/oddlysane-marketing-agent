"""Match public market signals to currently eligible OddlySane products.

This is a conservative topical-fit shortlist, not a trend or sales predictor.
A broad RSS feed category is never sufficient by itself: the article headline
must contain a product-relevant topic. Human review and a fresh product re-fetch
remain mandatory.
"""
import json
import re
import sqlite3
from pathlib import Path

from campaign_eligibility import audit_catalogue
from config import settings

ROOT = Path(__file__).resolve().parent
SIGNALS_FILE = ROOT / "reports" / "trend_signals.json"
OUTPUT_FILE = ROOT / "reports" / "campaign_matches.json"

# Product families are intentionally narrower than the RSS feed categories.
PRODUCT_INTENTS = {
    "ethnic_occasion": (
        "saree", "sari", "paithani", "ethnic wear", "occasion wear",
        "wedding wear", "festive wear", "traditional wear", "lehenga",
        "kurti", "embroidered gown", "dupatta set"
    ),
    "casual_apparel": (
        "t shirt", "tshirt", "polo", "crop top", "streetwear",
        "casualwear", "athleisure", "everyday wear", "apparel basics"
    ),
    "drinkware_gifting": (
        "mug", "mugs", "cup", "cups", "drinkware", "tea set",
        "chai cups", "kitchenware", "drinkware gifts"
    ),
    "umbrella_weather": (
        "umbrella", "umbrellas", "monsoon", "rainy season", "rainwear"
    ),
}

# Terms that indicate an article is generic/editorial rather than a useful
# product-demand signal. They are not automatically rejected if a direct
# product-intent phrase is also present.
GENERIC_ONLY_TERMS = (
    "top 10", "best brands", "market size", "share", "forecast report",
    "state of fashion", "tech gifts", "fast fashion", "sustainable fashion"
)

STOP_WORDS = {
    "and", "with", "for", "the", "of", "in", "on", "a", "an", "to",
    "mens", "men", "women", "womens", "kids", "boys", "girls",
    "premium", "regular", "piece", "pieces", "gsm", "half", "sleeve",
    "short", "long", "neck", "collar", "copy"
}

COLOUR_WORDS = {
    "black", "white", "red", "blue", "navy", "sky", "green", "bottle",
    "rama", "cream", "beige", "pink", "blush", "coral", "orange", "maroon",
    "teal", "grey", "gray", "charcoal", "brown", "coffee", "cocoa",
    "gold", "antique", "plum", "purple", "mauve", "dusky", "light",
    "dark", "natural"
}


def normalise(text):
    text = re.sub(r"\(copy\)", " ", str(text or ""), flags=re.I)
    text = re.sub(r"[^a-z0-9]+", " ", text.casefold())
    return " ".join(text.split())


def product_category(name):
    text = normalise(name)
    if any(term in text for term in ("saree", "sari", "paithani", "lehenga", "ethnic", "dupatta", "kurti")):
        return "ethnic_wear", ["ethnic/occasion garment"]
    if any(term in text for term in ("mug", "cup", "vacuum", "bottle", "tea", "chai", "husk", "drinkware")):
        return "home_lifestyle", ["drinkware/lifestyle item"]
    if "umbrella" in text:
        return "home_lifestyle", ["umbrella"]
    if any(term in text for term in ("t shirt", "tshirt", "polo", "shirt", "top", "crop", "jogger", "trouser", "pant", "gown", "dress", "hoodie", "kurta", "clothing", "apparel")):
        return "apparel", ["apparel"]
    return None, []


def product_intents(name):
    text = normalise(name)
    intents = []
    if any(term in text for term in ("saree", "sari", "paithani", "lehenga", "ethnic", "dupatta", "kurti")):
        intents.append("ethnic_occasion")
    if any(term in text for term in ("t shirt", "tshirt", "polo", "crop top", "shirt", "jogger", "trouser", "pant", "hoodie", "kurta")):
        intents.append("casual_apparel")
    if any(term in text for term in ("mug", "cup", "vacuum", "bottle", "tea", "chai", "husk", "drinkware")):
        intents.append("drinkware_gifting")
    if "umbrella" in text:
        intents.append("umbrella_weather")
    return intents


def product_family(name):
    """Remove common colour/variant words while retaining meaningful size/type terms."""
    tokens = normalise(name).split()
    kept = [token for token in tokens if token not in COLOUR_WORDS and token not in STOP_WORDS]
    return " ".join(kept) or " ".join(tokens)


def load_catalogue_rows():
    with sqlite3.connect(settings.database_path) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT product_name, price, currency, availability, image_url,
                   product_url, last_checked
            FROM products
        """).fetchall()
    return [dict(row) for row in rows]


def signal_category(signal):
    """Return the broad feed category for diagnostics only, never as proof of fit."""
    category = signal.get("category")
    return category if category in {"apparel", "ethnic_wear", "home_lifestyle"} else None


def signal_intents(signal):
    title = normalise(signal.get("title", ""))
    # Do not let broad "gift" language turn technology/gadget roundups into
    # relevance for unrelated drinkware.
    if any(term in title for term in ("tech gifts", "technology gifts", "gadgets", "consumer electronics")):
        return []
    found = []
    for intent, terms in PRODUCT_INTENTS.items():
        if any(normalise(term) in title for term in terms):
            found.append(intent)
    # General gifting can support drinkware as a weak use-case, but cannot
    # support unrelated lifestyle items such as umbrellas.
    if not found and any(term in title for term in ("gifting", "gifts", "gift ideas", "gift guide")):
        found.append("generic_gifting")
    return found


def score_match(signal, product):
    category, product_hits = product_category(product.get("product_name"))
    intents = product_intents(product.get("product_name"))
    article_intents = signal_intents(signal)
    if not category or not intents or not article_intents:
        return None

    direct = sorted(set(intents) & set(article_intents))
    generic_gift_fit = "drinkware_gifting" in intents and "generic_gifting" in article_intents
    if not direct and not generic_gift_fit:
        return None

    title = normalise(signal.get("title", ""))
    product_tokens = {
        token for token in normalise(product.get("product_name")).split()
        if len(token) > 2 and token not in STOP_WORDS and token not in COLOUR_WORDS
    }
    overlap = sorted(set(title.split()) & product_tokens)

    # Direct subcategory relevance earns the base score. Generic gifting is
    # deliberately capped at low confidence and cannot be promoted by overlap.
    if direct:
        score = 58 + min(18, len(direct) * 8) + min(12, len(overlap) * 4)
        reasons = ["article headline contains a matching product-use/category signal"]
        if overlap:
            reasons.append("shared product/article terms: " + ", ".join(overlap))
    else:
        score = 48
        reasons = ["generic gifting context only; no direct product-category demand signal"]

    if not signal.get("published_at"):
        score -= 8
        reasons.append("publication date unavailable; verify manually")
    if not signal.get("publisher"):
        score -= 3
        reasons.append("publisher unavailable")
    if any(term in title for term in GENERIC_ONLY_TERMS) and not direct:
        score = min(score, 48)

    score = max(0, min(score, 88))
    confidence = "high" if direct and score >= 76 else "medium" if direct and score >= 65 else "low"
    return {
        "score": score,
        "confidence": confidence,
        "category": category,
        "product_intents": intents,
        "signal_intents": article_intents,
        "direct_intent_match": bool(direct),
        "matched_intents": direct,
        "product_title_overlap": overlap,
        "product_category_terms": product_hits,
        "reasons": reasons,
    }


def build_matches(signals, products, limit=3, include_generic_gifting=False):
    """Build a direct-relevance shortlist; generic gifting is opt-in for a separate watchlist."""
    candidates = []
    for signal in signals:
        for product in products:
            result = score_match(signal, product)
            if not result:
                continue
            if not result["direct_intent_match"] and not include_generic_gifting:
                continue
            candidates.append({"signal": signal, "product": product, "match": result})

    candidates.sort(
        key=lambda row: (
            row["match"]["score"],
            row["signal"].get("published_at") or ""
        ),
        reverse=True
    )

    selected, used_families, used_signals = [], set(), set()
    for candidate in candidates:
        family = product_family(candidate["product"]["product_name"])
        signal_id = candidate["signal"].get("url") or candidate["signal"].get("title")
        if family in used_families or signal_id in used_signals:
            continue
        selected.append(candidate)
        used_families.add(family)
        used_signals.add(signal_id)
        if len(selected) >= limit:
            break
    return selected


def main():
    if not SIGNALS_FILE.exists():
        raise SystemExit("Trend report not found. Run: python -m research.trend_research")
    signals_doc = json.loads(SIGNALS_FILE.read_text(encoding="utf-8"))
    signals = signals_doc.get("signals", [])
    eligible, rejected = audit_catalogue()
    eligible_products = [item for item, _ in eligible]

    # Campaign candidates require direct product-category relevance.
    matches = build_matches(signals, eligible_products, limit=10)
    # Generic gift roundups are retained separately for human inspiration only.
    watchlist = [
        item for item in build_matches(
            signals, eligible_products, limit=100, include_generic_gifting=True
        )
        if not item["match"]["direct_intent_match"]
    ]

    def serialise(item):
        return {
            "score": item["match"]["score"],
            "confidence": item["match"]["confidence"],
            "category": item["match"]["category"],
            "signal_title": item["signal"].get("title"),
            "signal_url": item["signal"].get("url"),
            "publisher": item["signal"].get("publisher"),
            "published_at": item["signal"].get("published_at"),
            "product_name": item["product"].get("product_name"),
            "price": item["product"].get("price"),
            "currency": item["product"].get("currency"),
            "product_url": item["product"].get("product_url"),
            "image_url": item["product"].get("image_url"),
            "last_checked": item["product"].get("last_checked"),
            "match_reasons": item["match"],
            "review_note": (
                "Topical fit only. Read the original article and re-fetch live "
                "product stock and price before campaign approval."
            )
        }

    report = {
        "generated_at": signals_doc.get("generated_at"),
        "eligible_product_count": len(eligible_products),
        "rejected_product_count": len(rejected),
        "signal_count": len(signals),
        "match_count": len(matches),
        "generic_gifting_watchlist_count": len(watchlist),
        "matches": [serialise(item) for item in matches],
        "generic_gifting_watchlist": [serialise(item) for item in watchlist],
        "generic_gifting_watchlist_note": (
            "Inspiration only. These products are not campaign candidates because "
            "the article headline does not contain a direct product-category signal."
        ),
        "limitations": [
            "Broad RSS feed categories are diagnostic labels only and cannot create a match.",
            "A headline must contain a matching product subcategory or use-case signal.",
            "Generic gifting matches are separated into a watchlist and excluded from campaign candidates.",
            "Scores are topical-fit heuristics, not trend-strength or sales predictions.",
            "Only products passing the local snapshot audit are considered; this is not live stock verification."
        ]
    }
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Eligible products considered: {len(eligible_products)}")
    print(f"Research signals considered: {len(signals)}")
    print(f"Direct product-signal campaign matches: {len(matches)}")
    print(f"Generic gifting watchlist suggestions (not campaign-ready): {len(watchlist)}")
    print(f"Report: {OUTPUT_FILE.relative_to(ROOT)}")
    for i, item in enumerate(matches, 1):
        print(
            f"{i}. [{item['match']['confidence']}; score {item['match']['score']}] "
            f"{item['product']['product_name']} | ₹{item['product']['price']} "
            f"<-> {item['signal'].get('title')}"
        )
    if not matches:
        print("No direct-relevance campaign matches. Do not force a campaign; inspect signal and catalogue coverage.")
    if watchlist:
        print("Generic gifting suggestions are saved separately and must not enter the campaign queue.")


if __name__ == "__main__":
    main()
