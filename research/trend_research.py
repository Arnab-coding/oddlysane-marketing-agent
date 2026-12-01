"""Discover recent Indian retail and competitor signals from public RSS search feeds.

This is a low-cost discovery layer, not a trend-verification engine. Always open
and assess the original article before using a signal in customer-facing copy.
"""
import argparse
import json
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote_plus
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SOURCE_FILE = ROOT / "research" / "sources.json"
OUTPUT_FILE = ROOT / "reports" / "trend_signals.json"
USER_AGENT = "OddlySaneMarketResearchBot/1.0 (public RSS discovery)"


def build_feed_url(query):
    encoded = quote_plus(query)
    return (
        "https://news.google.com/rss/search?q=" + encoded
        + "&hl=en-IN&gl=IN&ceid=IN:en"
    )


def parse_feed(xml_bytes, source, now=None, max_age_days=30):
    now = now or datetime.now(timezone.utc)
    root = ET.fromstring(xml_bytes)
    items = []
    for node in root.findall(".//item"):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        pub_raw = (node.findtext("pubDate") or "").strip()
        if not title or not link:
            continue
        published = None
        if pub_raw:
            try:
                published = parsedate_to_datetime(pub_raw)
                if published.tzinfo is None:
                    published = published.replace(tzinfo=timezone.utc)
                published = published.astimezone(timezone.utc)
            except (TypeError, ValueError, OverflowError):
                published = None
        if published and (published > now + timedelta(minutes=5)
                          or published < now - timedelta(days=max_age_days)):
            continue
        publisher_node = node.find("source")
        publisher = (publisher_node.text or "").strip() if publisher_node is not None else ""
        items.append({
            "title": title,
            "url": link,
            "published_at": published.isoformat() if published else None,
            "publisher": publisher,
            "feed_id": source["id"],
            "feed_label": source["label"],
            "category": source["category"],
            "competitor": source.get("competitor"),
            "discovered_at": now.isoformat()
        })
    return items


def collect_signals(sources=None, now=None, max_age_days=30, timeout=15):
    if sources is None:
        sources = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))["feeds"]
    now = now or datetime.now(timezone.utc)
    collected, errors, seen = [], [], set()
    for source in sources:
        url = build_feed_url(source["query"])
        try:
            request = Request(url, headers={"User-Agent": USER_AGENT})
            with urlopen(request, timeout=timeout) as response:
                items = parse_feed(response.read(), source, now, max_age_days)
            for item in items:
                key = item["url"] or item["title"].casefold()
                if key not in seen:
                    seen.add(key)
                    collected.append(item)
        except Exception as exc:
            errors.append({"feed_id": source["id"], "error": f"{type(exc).__name__}: {exc}"})
        time.sleep(1.0)
    collected.sort(key=lambda x: x.get("published_at") or "", reverse=True)
    return collected, errors


def main():
    parser = argparse.ArgumentParser(description="Discover recent Indian retail signals.")
    parser.add_argument("--days", type=int, default=30, help="Maximum article age in days (default: 30)")
    args = parser.parse_args()
    if args.days < 1 or args.days > 90:
        parser.error("--days must be between 1 and 90")
    signals, errors = collect_signals(max_age_days=args.days)
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "discovery_method": "Google News public RSS search feeds",
        "max_age_days": args.days,
        "signal_count": len(signals),
        "signals": signals,
        "feed_errors": errors,
        "limitations": [
            "Search headlines are discovery leads, not proof of a market-wide trend.",
            "Open original articles and verify dates, evidence and context before campaign use.",
            "Competitor feeds track publicly indexed coverage, not complete competitor advertising activity.",
            "No competitor site is scraped and no login or access control is bypassed."
        ]
    }
    OUTPUT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Signals discovered: {len(signals)}")
    print(f"Feed errors: {len(errors)}")
    print(f"Report: {OUTPUT_FILE.relative_to(ROOT)}")
    for item in signals[:12]:
        date = (item.get("published_at") or "date unavailable")[:10]
        who = f" [{item['competitor']}]" if item.get("competitor") else ""
        print(f"- {date} | {item['category']}{who} | {item['title']}")
    if errors:
        print("Some feeds failed; inspect feed_errors in the report.")


if __name__ == "__main__":
    main()
