from datetime import datetime, timezone
from research.trend_research import parse_feed, build_feed_url


def test_build_feed_url_encodes_query():
    url = build_feed_url("India fashion trends")
    assert "news.google.com/rss/search" in url
    assert "India+fashion+trends" in url


def test_parse_feed_extracts_recent_signal():
    xml = b"""<?xml version="1.0"?>
    <rss version="2.0"><channel><item>
      <title>Indian apparel retail update</title>
      <link>https://example.com/story</link>
      <pubDate>Tue, 01 Dec 2026 10:00:00 GMT</pubDate>
      <source url="https://example.com">Example News</source>
    </item></channel></rss>"""
    source = {"id":"test", "label":"Test feed", "category":"apparel"}
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    results = parse_feed(xml, source, now=now, max_age_days=30)
    assert len(results) == 1
    assert results[0]["title"] == "Indian apparel retail update"
    assert results[0]["publisher"] == "Example News"
    assert results[0]["category"] == "apparel"


def test_parse_feed_discards_old_and_future_articles():
    xml = b"""<rss><channel>
    <item><title>Old</title><link>https://example.com/old</link>
      <pubDate>Mon, 01 Jan 2024 10:00:00 GMT</pubDate></item>
    <item><title>Future</title><link>https://example.com/future</link>
      <pubDate>Wed, 02 Dec 2026 10:00:00 GMT</pubDate></item>
    </channel></rss>"""
    source = {"id":"test", "label":"Test feed", "category":"apparel"}
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    assert parse_feed(xml, source, now=now, max_age_days=30) == []
