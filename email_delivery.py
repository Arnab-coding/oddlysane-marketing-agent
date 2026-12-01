"""Send the daily OddlySane campaign review pack through Gmail OAuth.

Sending is disabled by default. Use --send only after configuring and authorizing
the owner's Gmail account. This module never publishes to Facebook.
"""
import argparse
import base64
import os
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
DRAFTS_FILE = ROOT / "reports" / "campaign_drafts.json"
REVIEW_FILE = ROOT / "reports" / "campaign_review.html"
GMAIL_SEND_SCOPE = ["https://www.googleapis.com/auth/gmail.send"]


def build_email(report, recipient, review_html=None, today=None):
    """Build a review email and attach the local HTML review board when available."""
    drafts = report.get("drafts", [])
    date_label = (today or datetime.now()).strftime("%d %b %Y")
    message = EmailMessage()
    message["To"] = recipient
    message["Subject"] = f"OddlySane daily campaign review — {date_label}"
    lines = [
        "Your OddlySane campaign preparation is ready for review.",
        "",
        f"Campaign candidates: {len(drafts)}",
        "",
        "Nothing has been published to Facebook. Please review each product page,",
        "customer-facing price, research source, product image and caption manually.",
        "Tax, shipping, offers or checkout adjustments may make the final customer",
        "price differ from the product-page data captured by the crawler.",
        "",
    ]
    if not drafts:
        lines.extend([
            "No direct product-to-market matches passed today's preparation checks.",
            "No campaign is being recommended today; the system has not forced a match.",
        ])
    for index, draft in enumerate(drafts, start=1):
        source = draft.get("research_angle_for_reviewer_only") or {}
        lines.extend([
            f"{index}. {draft.get('product_name', 'Product name unavailable')}",
            f"Product page: {draft.get('product_url', 'Not supplied')}",
            f"Price reference: {draft.get('live_listed_price_for_reviewer', 'Not supplied')}",
            f"Price check: {draft.get('price_verified_at', 'Timestamp unavailable')}",
            f"Research lead: {source.get('article_title', 'Not supplied')}",
            f"Source: {source.get('article_url', 'Not supplied')}",
            "",
            "Draft caption:",
            draft.get("facebook_caption_draft", "Not supplied"),
            "",
        ])
    lines.extend([
        "The attached local review page contains the editable caption, creative brief",
        "and manual review checklist. Open it in a browser, complete the checks and",
        "export your review decisions. Approval does not publish anything.",
        "",
        "OddlySane Marketing Agent",
    ])
    message.set_content("\n".join(lines))
    if review_html is not None:
        html_bytes = Path(review_html).read_bytes()
        message.add_attachment(
            html_bytes,
            maintype="text",
            subtype="html",
            filename="OddlySane_Campaign_Review.html",
        )
    return message


def gmail_service(credentials_path, token_path):
    """Create a Gmail API service using a local OAuth desktop-app credential."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError(
            "Gmail dependencies are missing. Run: python -m pip install -r requirements.txt"
        ) from exc

    credentials_path = Path(credentials_path)
    token_path = Path(token_path)
    if not credentials_path.is_file():
        raise FileNotFoundError(
            f"OAuth client file not found: {credentials_path}. "
            "Download a Google OAuth Desktop app client JSON and keep it local."
        )
    creds = None
    if token_path.is_file():
        creds = Credentials.from_authorized_user_file(str(token_path), GMAIL_SEND_SCOPE)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(credentials_path), GMAIL_SEND_SCOPE
            )
            creds = flow.run_local_server(port=0)
        token_path.parent.mkdir(parents=True, exist_ok=True)
        token_path.write_text(creds.to_json(), encoding="utf-8")
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def send_campaign_email(message, service):
    """Send one prepared message through the authenticated Gmail account."""
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    result = service.users().messages().send(
        userId="me", body={"raw": raw}
    ).execute()
    return result.get("id")


def main(argv=None):
    load_dotenv()
    parser = argparse.ArgumentParser(description="Email the OddlySane campaign review pack.")
    parser.add_argument(
        "--send", action="store_true",
        help="Actually send the email. Without this flag, only perform a dry run.",
    )
    args = parser.parse_args(argv)

    if not DRAFTS_FILE.is_file():
        raise SystemExit("Campaign drafts not found. Run: python daily_pipeline.py")
    import json
    report = json.loads(DRAFTS_FILE.read_text(encoding="utf-8"))
    recipient = os.getenv("CAMPAIGN_EMAIL_TO", "").strip()
    if not recipient:
        raise SystemExit("Set CAMPAIGN_EMAIL_TO in your local .env file first.")

    # Rebuild the attached review page from this exact draft report so the
    # email cannot accidentally carry yesterday's review board.
    from campaign_review import build_review_html
    REVIEW_FILE.parent.mkdir(parents=True, exist_ok=True)
    REVIEW_FILE.write_text(build_review_html(report), encoding="utf-8")
    message = build_email(report, recipient, review_html=REVIEW_FILE)
    print(f"Prepared review email for {recipient}")
    print(f"Campaign candidates: {len(report.get('drafts', []))}")
    print(f"HTML review attachment: {'yes' if REVIEW_FILE.is_file() else 'no'}")
    if not args.send:
        print("DRY RUN ONLY. Nothing was sent. Add --send after Gmail OAuth setup.")
        return

    service = gmail_service(
        os.getenv("GMAIL_CREDENTIALS_FILE", "credentials.json"),
        os.getenv("GMAIL_TOKEN_FILE", "token.json"),
    )
    message_id = send_campaign_email(message, service)
    print(f"Campaign review email sent. Gmail message ID: {message_id}")


if __name__ == "__main__":
    main()
