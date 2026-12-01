import json, logging
from pathlib import Path
from urllib.parse import urlparse
from config import settings
from crawler.http import SiteClient
from crawler.discovery import discover
from crawler.sitemap import scan
from crawler.product_parser import parse_product
from crawler.database import initialise, start_run, save_product, finish_run

Path("reports").mkdir(exist_ok=True)
Path("logs").mkdir(exist_ok=True)
logging.basicConfig(filename="logs/crawler.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

def is_product_candidate(url, item):
    if not item or not item.get("product_name"):
        return False
    if item.get("source") == "JSON-LD":
        return True
    path = urlparse(url).path.lower()
    return (any(part in path for part in ("/product/", "/products/", "/item/", "/shop/"))
            and bool(item.get("price")) and bool(item.get("image_url")))

def main():
    initialise()
    client = SiteClient()
    run_id = start_run()
    print(f"Starting OddlySane crawl: {settings.base_url}", flush=True)

    discovery = discover(client)
    Path("reports/discovery.json").write_text(json.dumps(discovery, indent=2), encoding="utf-8")
    if not discovery["sitemaps"]:
        finish_run(run_id, 0, 0, 0, 1, "needs_discovery")
        print("No accessible sitemap found. Inspect site routes/data before proceeding.", flush=True)
        return

    urls, errors, checked, products = [], 0, 0, 0
    for sitemap in discovery["sitemaps"]:
        try:
            print(f"Reading sitemap: {sitemap}", flush=True)
            urls.extend(scan(sitemap, client))
        except Exception:
            errors += 1
            log.exception("Sitemap error: %s", sitemap)

    urls = list(dict.fromkeys(urls))[:settings.max_pages]
    host = urlparse(settings.base_url).netloc.lower()
    product_urls = [
        url for url in urls
        if urlparse(url).netloc.lower() == host
        and urlparse(url).path.lower().startswith("/product/")
    ]

    print(f"Discovered {len(urls)} URLs; {len(product_urls)} are individual product pages.", flush=True)
    print("Non-product informational pages will be skipped in this catalogue pass.", flush=True)

    total = len(product_urls)
    for index, url in enumerate(product_urls, start=1):
        print(f"[{index}/{total}] Fetching {url}", flush=True)
        try:
            response = client.get(url)
            if response is None:
                log.info("Skipped by robots policy: %s", url)
                continue
            checked += 1
            item = parse_product(response.text, url)
            if is_product_candidate(url, item):
                item["product_url"] = url
                save_product(item)
                products += 1
                print(f"    Product saved: {item.get('product_name')}", flush=True)
            else:
                log.warning("No supported product metadata extracted: %s", url)
                print("    No supported product metadata found; see crawler.log", flush=True)
        except Exception as exc:
            errors += 1
            log.exception("Page error: %s", url)
            print(f"    ERROR: {type(exc).__name__}: {exc} (skipping)", flush=True)

    finish_run(run_id, len(urls), checked, products, errors)
    print("\nCrawl finished.", flush=True)
    print(f"URLs discovered: {len(urls)} | product pages: {total} | checked: {checked} | products saved: {products} | errors: {errors}", flush=True)
    print(f"SQLite catalogue: {settings.database_path}", flush=True)
    print("Detailed log: logs/crawler.log", flush=True)

if __name__ == "__main__":
    main()
