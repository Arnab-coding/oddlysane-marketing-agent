# OddlySane Marketing Agent

Daily AI-assisted marketing preparation for [oddlysane.org](https://oddlysane.org).

**Workflow goal:** inspect OddlySane's own catalogue, research relevant Indian market/competitor signals, select an eligible product, prepare a creative and Facebook caption, then email a review pack to the owner at **8:00 AM Asia/Kolkata**. Facebook publishing remains manual and requires human approval.

## Phase 1 — product catalogue discovery

This initial Python crawler discovers public sitemap locations, obeys the site's robots policy, expands same-host sitemap URLs, extracts Schema.org Product JSON-LD (with a cautious Open Graph fallback), and stores product snapshots in SQLite.

### Setup (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python main.py
python -m pytest -q
```

Review `reports/discovery.json`, `logs/crawler.log`, and `data/oddlysane.db`.

## Phase 2 — Indian market and competitor signal discovery

The research module uses public Google News RSS search feeds. It does not require an API key or additional Python package.

```powershell
python -m research.trend_research
```

Optional: change the discovery window (1–90 days):

```powershell
python -m research.trend_research --days 14
```

Edit `research/sources.json` to change search queries, category tags, or competitor names. Results are saved to `reports/trend_signals.json`.

### Research safeguards

- RSS headlines are **discovery leads**, not proof of a market-wide trend.
- Open the original article and verify its publication date, evidence, geography and context before using it in a campaign.
- Competitor feeds capture publicly indexed coverage, not every competitor ad or promotion.
- This module does not scrape competitor product pages, log in, bypass CAPTCHA, defeat access controls, or call undocumented APIs.
- A signal with no reliable publication date is retained but should be manually verified before use.

## Phase 3 — trend-to-product matching

After refreshing the catalogue and generating the trend report, run:

```powershell
python campaign_matcher.py
```

The matcher:
- Considers only products passing the local stock/price/image/freshness eligibility audit.
- Groups colour variants while retaining meaningful product distinctions such as cup capacity.
- Requires the article headline to contain a product-relevant subcategory or use-case signal; a broad RSS feed category alone cannot create a match.
- Includes only direct product-category matches in the campaign shortlist.
- Separates generic gifting ideas into `generic_gifting_watchlist` in the same JSON report; these are inspiration only and are not sent to live verification or the campaign queue.
- Produces up to 10 direct candidate matches in `reports/campaign_matches.json`, with explicit match reasons and confidence.

The score is a **topical-fit heuristic**, not proof of trend strength, purchase intent, or likely sales. Direct product-intent matches are still only research leads: open the original article and product page, check whether the article actually supports the proposed angle, then re-fetch the selected product to verify current stock and price. Generic gifting suggestions are excluded from campaign candidates unless future research establishes a direct product connection. If no defensible match remains, skip that day's campaign rather than forcing a recommendation.

Before preparing any campaign creative, run the live product check:

```powershell
python campaign_verifier.py
```

This re-fetches only the shortlisted OddlySane product pages, respects the site's robots policy and request delay, and writes `reports/campaign_verification.json`. A product is marked `verified_eligible` only when the live page exposes a valid name, positive price, image, product URL, and explicit Schema.org `InStock` status. Missing or ambiguous stock metadata fails closed. Price changes are flagged for review. The check is read-only: it does not change the catalogue, email anyone, or publish to Facebook. A live metadata check is still not a guarantee that checkout inventory will remain available.

## Phase 4 — conservative campaign draft preparation

After the matcher and live verifier have completed successfully, run:

```powershell
python campaign_drafter.py
```

This creates `reports/campaign_drafts.json`. It:
- Drafts copy only for direct matches with a successful live verification for the exact product URL.
- Uses the live product name, image URL and listed price for the review pack.
- Keeps the price out of public caption copy and flags any price change for manual review.
- Keeps the research article as an internal review reference; it does not imply that the publisher endorses OddlySane.
- Produces a product-faithful image-generation brief, not an image.
- Marks every draft `draft_only` and `approved_for_publishing: false`.

The captions are deliberately conservative templates, not AI-generated marketing claims. Review the product page, source article, image and caption before use. This step does not generate images, send email, or publish to Facebook.

## Phase 5 — one-command daily preparation

Once the individual phases have been tested, run the complete preparation sequence with:

```powershell
python daily_pipeline.py
```

The runner executes the catalogue crawl, market research, product matching, live verification and draft preparation in order. It checks that each phase writes a fresh report, stops if a required phase fails, and records the outcome in `reports/daily_pipeline.json`. A day with no direct product matches is allowed; the system should not force a campaign. If market research returns no signals, or live verification cannot check the current shortlist, the run stops rather than relying on stale data.

This is a local preparation pipeline only. It does not email the campaign pack, generate the final promotional image, or publish to Facebook. Run it manually for now; Windows Task Scheduler and Gmail OAuth will be configured only after the pipeline is stable.

## Important catalogue limitations

- The website's technology and product-data interface have not been verified from this environment. Do not assume a CMS, API, or URL pattern.
- Run the crawler from a machine that can reach the site and compare extracted rows with actual product pages before relying on the catalogue.
- Missing price or stock data means **unknown**; it must never be interpreted as in-stock.
- Product eligibility is based on the latest local crawl snapshot, not a live stock guarantee. Re-fetch and verify a selected product before preparing the final campaign.

## Planned phases

1. Catalogue discovery and validation.
2. Indian competitor and trend intelligence using permitted public sources.
3. Product-to-trend matching with eligibility/stock checks.
4. Campaign copy and image preparation.
5. Gmail review email via user-authorized OAuth.
6. 8:00 AM Asia/Kolkata scheduling after manual testing.

Never commit credentials, OAuth tokens, cookies, customer data, or `.env`.


## Local campaign review board

To create or refresh the review page, run the command below. It first re-fetches the matched product pages, rebuilds the verification and draft reports, and then creates the review page. An internet connection is required:

```powershell
python campaign_review.py
```

Open `reports/campaign_review.html` in your browser. The page displays the authentic product image, live-listed price for review, product link, research source, editable Facebook caption and editable creative brief. Work through the checklist for each candidate. A campaign can be marked human-approved only after every checklist item is checked. Exporting creates `campaign_reviewed.json` in your browser's Downloads folder.

The review page runs locally in your browser; product images load from OddlySane's image CDN, so an internet connection is needed to display them. Your draft data is not uploaded. The page does not generate the final promotional image, send email, or publish to Facebook. Approval records permission for you to publish manually; it does not trigger publication. Keep the exported review file local and do not commit it to the public repository.



## Optional Gmail delivery (manual opt-in)

The pipeline can prepare a daily review email for your own inbox. Gmail sending is deliberately separate from the data pipeline and is **dry-run by default**. It rebuilds and attaches the HTML review board from the current draft report before sending, so it cannot accidentally attach an older review page; it does not publish to Facebook.

1. Copy `.env.example` to `.env` and set `CAMPAIGN_EMAIL_TO` to your own email address.
2. In Google Cloud Console, create an OAuth client for a **Desktop app**, enable the Gmail API, and download its client JSON as `credentials.json` into the project folder. Keep this file private; it is excluded from Git.
3. Install dependencies with `python -m pip install -r requirements.txt`.
4. Run `python email_delivery.py` to preview the recipient and campaign count. This does not send anything.
5. Only when ready, run `python email_delivery.py --send`. The first run opens Google's OAuth consent flow. The local token is saved as `token.json`, which is also excluded from Git.

The OAuth scope is limited to sending mail. Review the generated pack yourself; price references may differ from the final tax/shipping/offer-adjusted checkout amount. Do not schedule sending until the manual test is successful. Facebook publishing remains manual.
