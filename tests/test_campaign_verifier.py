from datetime import datetime, timezone

from campaign_verifier import verify_match


class FakeResponse:
    def __init__(self, text="<html></html>"):
        self.text = text


class FakeClient:
    def __init__(self, response=None):
        self.response = response
        self.urls = []

    def get(self, url):
        self.urls.append(url)
        return self.response


def test_verifier_fails_closed_when_live_page_has_no_product_metadata(monkeypatch):
    import campaign_verifier

    client = FakeClient(FakeResponse())
    monkeypatch.setattr(campaign_verifier, "parse_product", lambda html, url: None)
    match = {"product": {
        "product_name": "Test Mug",
        "product_url": "https://oddlysane.org/product/test-mug",
        "price": "300",
        "last_checked": "2026-12-01T10:00:00"
    }}
    result = verify_match(match, client)
    assert result["status"] == "not_verified"
    assert "no supported live product metadata found" in result["reasons"]


def test_verifier_rejects_external_product_urls():
    client = FakeClient(FakeResponse())
    match = {"product": {
        "product_name": "Test Mug",
        "product_url": "https://example.com/product/test-mug",
        "price": "300"
    }}
    result = verify_match(match, client)
    assert result["status"] == "not_verified"
    assert not client.urls


def test_verifier_requires_explicit_live_in_stock(monkeypatch):
    import campaign_verifier

    client = FakeClient(FakeResponse())
    monkeypatch.setattr(campaign_verifier, "parse_product", lambda html, url: {
        "product_name": "Test Mug",
        "price": "300",
        "currency": "INR",
        "availability": None,
        "image_url": "https://cdn.example.com/test.jpg",
        "product_url": url
    })
    match = {"product": {
        "product_name": "Test Mug",
        "product_url": "https://oddlysane.org/product/test-mug",
        "price": "300"
    }}
    result = verify_match(match, client, now=datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert result["status"] == "not_verified"
    assert "not confirmed InStock" in result["reasons"]


def test_verifier_accepts_complete_live_in_stock_metadata(monkeypatch):
    import campaign_verifier

    client = FakeClient(FakeResponse())
    monkeypatch.setattr(campaign_verifier, "parse_product", lambda html, url: {
        "product_name": "Test Mug",
        "price": "325",
        "currency": "INR",
        "availability": "https://schema.org/InStock",
        "image_url": "https://cdn.example.com/test.jpg",
        "product_url": url
    })
    match = {"product": {
        "product_name": "Test Mug",
        "product_url": "https://oddlysane.org/product/test-mug",
        "price": "300"
    }}
    result = verify_match(match, client, now=datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert result["status"] == "verified_eligible"
    assert result["price_changed"] is True
    assert result["live_price"] == "325"
