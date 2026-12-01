"""Match discovered market signals to currently eligible OddlySane products.

The ranking is a transparent heuristic shortlist, not an AI claim that a trend
is proven. Human review and a fresh product re-fetch remain mandatory.
"""
import json
import re
import sqlite3
from collections import Counter
from pathlib import Path

from campaign_eligibility import audit_catalogue
from config import settings

ROOT = Path(__file__).resolve().parent
SIGNALS_FILE = ROOT / "reports" / "trend_signals.json"
OUTPUT_FILE = ROOT / "reports" / "campaign_matches.json"

CATEGORY_RULES = {
    "apparel": {
        "product_terms": ("t shirt", "tshirt", "polo", "shirt", "top", "crop", "jogger", "trouser", "pant", "gown", "dress", "hoodie", "kurta", "clothing", "apparel"),
        "signal_terms": ("fashion", "apparel", "clothing", "garment", "wardrobe", "streetwear", "casualwear", "sustainable fashion", "fast fashion"),
    },
    "ethnic_wear": {
        "product_terms": ("saree", "sari", "paithani", "ethnic", "embroidered", "dupatta", "lehenga", "kurti"),
        "signal_terms": ("ethnic", "saree", "sari", "wedding", "festive", "occasion wear", "traditional wear", "jewellery"),
    },
    "home_lifestyle": {
        "product_terms": ("mug", "cup", "vacuum", "bottle", "home", "decor", "tea", "chai", "husk", "umbrella", "gift"),
        "signal_terms": ("home", "lifestyle", "gifting", "gift", "tea", "fragrance", "decor", "kitchen", "drinkware", "holiday"),
    },
}

STOP_WORDS = {
    "and", "with", "for", "the", "of", "in", "on", "a", "an", "to",
    "mens", "mens", "women", "womens", "kids", "boys", "girls",
    "premium", "regular", "piece", "pieces", "gsm", "half", "sleeve",
    "short", "long", "neck", "collar", "copy"
}


def normalise(text):
    text = re.sub(r"\(copy\)", " ", str(text or ""), flags=re.I)
    text = re.sub(r"[^a-z0-9]+", " ", text.casefold())
    return " ".join(text.split())


def product_category(name):
    text = normalise(name)
    matches = []
    for category, rules in CATEGORY_RULES.items():
        hits = [term for term in rules["product_terms"] if term in text]
        if hits:
            matches.append((category, len(hits), hits))
    if not matches:
        return None, []
    matches.sort(key=lambda x: x[1], reverse=True)
    return matches[0][0], matches[0][2]


def product_family(name):
    """Remove common colour/variant words to reduce repetitive campaign picks."""
    tokens = normalise(name).split()
    colour_words = {
        "black", "white", "red", "blue", "navy", "sky", "green", "bottle",
        "rama", "cream", "beige", "pink", "blush", "coral", "orange", "maroon",
        "teal", "grey", "gray", "charcoal", "brown", "coffee", "cocoa",
        "gold", "antique", "plum", "purple", "mauve", "dusky", "light",
        "dark", "natural", "husk"
    }
    kept = [t for t in tokens if t not in colour_words and t not in STOP_WORDS]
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
    category = signal.get("category")
    if category in CATEGORY_RULES:
        return category
    title = normalise(signal.get("title", ""))
    scored = []
    for candidate, rules in CATEGORY_RULES.items():
        score = sum(1 for term in rules["signal_terms"] if normalise(term) in title)
        if score:
            scored.append((candidate, score))
    if not scored:
        return None
    return sorted(scored, key=lambda x: x[1], reverse=True)[0][0]


def score_match(signal, product):
    category, product_hits = product_category(product.get("product_name"))
    expected = signal_category(signal)
    if not category or not expected or category != expected:
        return None

    title = normalise(signal.get("title", ""))
    matched_terms = [
        term for term in CATEGORY_RULES[category]["signal_terms"]
        if normalise(term) in title
    ]
    # Product-specific lexical overlap adds relevance beyond the broad feed tag.
    title_tokens = set(title.split())
    product_tokens = {
        token for token in normalise(product.get("product_name")).split()
        if len(token) > 2 and token not in STOP_WORDS
    }
    overlap = sorted(title_tokens & product_tokens)
    score = 45 + min(25, len(matched_terms) * 8) + min(20, len(overlap) * 10)
    score = min(score, 90)
    if not signal.get("published_at"):
        score -= 10
    if not signal.get("publisher"):
        score -= 5
    return {
        "score": max(score, 0),
        "confidence": "medium" if score >= 65 else "low",
        "category": category,
        "matched_signal_terms": matched_terms,
        "product_title_overlap": overlap,
        "product_category_terms": product_hits,
    }


def build_matches(signals, products, limit=3):
    candidates = []
    for signal in signals:
        category = signal_category(signal)
        if not category:
            continue
        for product in products:
            result = score_match(signal, product)
            if not result:
                continue
            candidates.append({
                "signal": signal,
                "product": product,
                "match": result
            })
    candidates.sort(
        key=lambda row: (
            row["match"]["score"],
            row["signal"].get("published_at") or ""
        ),
        reverse=True
    )

    # Keep the shortlist varied: one product family and one signal per result.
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

    # Eligibility audit is the authoritative filter for the current local snapshot.
    matches = build_matches(signals, eligible_products, limit=10)
    report = {
        "generated_at": signals_doc.get("generated_at"),
        "eligible_product_count": len(eligible_products),
        "rejected_product_count": len(rejected),
        "signal_count": len(signals),
        "match_count": len(matches),
        "matches": [
            {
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
                "review_note": "Heuristic relevance only. Verify the original article and re-fetch product stock and price before campaign approval."
            }
            for item in matches
        ],
        "limitations": [
            "A feed category is a broad topical label, not evidence of consumer demand.",
            "Scores rank topical fit only; they are not trend-strength or sales predictions.",
            "Competitor feed headlines are not a complete record of competitor activity.",
            "Only products passing the local eligibility audit are considered; this is not live stock verification."
        ]
    }
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Eligible products considered: {len(eligible_products)}")
    print(f"Research signals considered: {len(signals)}")
    print(f"Product-signal matches: {len(matches)}")
    print(f"Report: {OUTPUT_FILE.relative_to(ROOT)}")
    for i, item in enumerate(matches, 1):
        print(
            f"{i}. [{item['match']['confidence']}; score {item['match']['score']}] "
            f"{item['product']['product_name']} | ₹{item['product']['price']} "
            f"<-> {item['signal'].get('title')}"
        )
    if not matches:
        print("No sufficiently relevant matches. Do not force a campaign; inspect signal and catalogue coverage.")


if __name__ == "__main__":
    main()
