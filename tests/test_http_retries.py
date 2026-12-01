from unittest.mock import Mock

import pytest
import requests

from crawler.http import SiteClient


def response(status=200):
    item = Mock()
    item.status_code = status
    item.text = "User-agent: *\nAllow: /"
    item.raise_for_status.side_effect = (
        requests.HTTPError(f"HTTP {status}") if status >= 400 and status not in (404, 410) else None
    )
    return item


def test_retries_timeout_then_succeeds(monkeypatch):
    client = SiteClient()
    monkeypatch.setattr("crawler.http.time.sleep", lambda _seconds: None)
    client.session.get = Mock(side_effect=[requests.Timeout("slow"), response()])
    result = client._request("https://example.com/page")
    assert result.status_code == 200
    assert client.session.get.call_count == 2


def test_retries_transient_server_error_then_succeeds(monkeypatch):
    client = SiteClient()
    monkeypatch.setattr("crawler.http.time.sleep", lambda _seconds: None)
    client.session.get = Mock(side_effect=[response(503), response()])
    result = client._request("https://example.com/page")
    assert result.status_code == 200
    assert client.session.get.call_count == 2


def test_does_not_retry_permanent_client_error(monkeypatch):
    client = SiteClient()
    monkeypatch.setattr("crawler.http.time.sleep", lambda _seconds: None)
    client.session.get = Mock(return_value=response(404))
    with pytest.raises(requests.HTTPError):
        client._request("https://example.com/missing")
    assert client.session.get.call_count == 1


def test_robots_not_found_is_allowed(monkeypatch):
    client = SiteClient()
    monkeypatch.setattr("crawler.http.time.sleep", lambda _seconds: None)
    client.session.get = Mock(return_value=response(404))
    assert client.allowed("https://example.com/product") is True
    assert client.session.get.call_count == 1


def test_robots_failure_after_retries_fails_closed(monkeypatch):
    client = SiteClient()
    monkeypatch.setattr("crawler.http.time.sleep", lambda _seconds: None)
    client.session.get = Mock(side_effect=requests.Timeout("robots timeout"))
    assert client.allowed("https://example.com/product") is False
    assert client.session.get.call_count == 3
