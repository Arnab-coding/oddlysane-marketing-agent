# OddlySane Marketing Agent

Daily AI-assisted marketing preparation for [oddlysane.org](https://oddlysane.org).

**Workflow goal:** inspect OddlySane's own catalogue, research relevant Indian market/competitor signals, select an eligible product, prepare a creative and Facebook caption, then email a review pack to the owner at **8:00 AM Asia/Kolkata**. Facebook publishing remains manual and requires human approval.

## Phase 1 — product catalogue discovery

This initial Python crawler discovers public sitemap locations, obeys the site's robots policy, expands same-host sitemap URLs, extracts Schema.org Product JSON-LD (with a cautious Open Graph fallback), and stores product snapshots in SQLite.

### Setup (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python main.py
pytest -q
```

Review `reports/discovery.json`, `logs/crawler.log`, and `data/oddlysane.db`.

### Important limitations

- The website's technology and product-data interface have not yet been verified from this environment. Do not assume a CMS, API, or URL pattern.
- Run from a machine that can reach the site and compare extracted rows with actual product pages before relying on the catalogue.
- Missing price or stock data means **unknown**; it must never be interpreted as in-stock.
- The crawler does not log in, bypass CAPTCHA, defeat access controls, or crawl URLs disallowed by robots.txt.
- It does not call undocumented APIs automatically.
- No marketing image generation, competitor agent, Gmail delivery, or scheduled job is active yet.

## Planned phases

1. Catalogue discovery and validation (current).
2. Indian competitor and trend intelligence using permitted public sources.
3. Product-to-trend matching with eligibility/stock checks.
4. Campaign copy and image preparation.
5. Gmail review email via user-authorized OAuth.
6. 8:00 AM Asia/Kolkata scheduling after manual testing.

Never commit credentials, OAuth tokens, cookies, customer data, or `.env`.
