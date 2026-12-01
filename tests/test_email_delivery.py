from email import message_from_bytes

from email_delivery import build_email, send_campaign_email


def test_build_email_includes_candidates_sources_and_price_caveat():
    report = {
        "drafts": [{
            "product_name": "Pink Saree",
            "product_url": "https://oddlysane.org/product/pink-saree",
            "live_listed_price_for_reviewer": "₹2,500",
            "price_verified_at": "2026-12-02T09:00:00+05:30",
            "facebook_caption_draft": "A festive look",
            "research_angle_for_reviewer_only": {
                "article_title": "Festive fashion report",
                "article_url": "https://example.com/report",
            },
        }]
    }
    message = build_email(report, "owner@example.com", today=__import__("datetime").date(2026, 12, 2))
    body = message.get_body(preferencelist=("plain",)).get_content()
    assert message["To"] == "owner@example.com"
    assert "Pink Saree" in body
    assert "Tax, shipping, offers" in body
    assert "https://example.com/report" in body
    assert "Nothing has been published" in body


def test_review_html_is_attached(tmp_path):
    html = tmp_path / "review.html"
    html.write_text("<html>review</html>", encoding="utf-8")
    message = build_email({"drafts": []}, "owner@example.com", review_html=html)
    attachments = list(message.iter_attachments())
    assert len(attachments) == 1
    assert attachments[0].get_filename() == "OddlySane_Campaign_Review.html"
    assert attachments[0].get_content_type() == "text/html"


def test_send_uses_gmail_api_and_returns_message_id():
    class FakeRequest:
        def execute(self):
            return {"id": "gmail-message-123"}

    class FakeMessages:
        def send(self, userId, body):
            assert userId == "me"
            assert body["raw"]
            return FakeRequest()

    class FakeUsers:
        def messages(self):
            return FakeMessages()

    class FakeService:
        def users(self):
            return FakeUsers()

    message = build_email({"drafts": []}, "owner@example.com")
    assert send_campaign_email(message, FakeService()) == "gmail-message-123"
