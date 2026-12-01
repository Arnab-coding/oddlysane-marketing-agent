from urllib.parse import urljoin
from bs4 import BeautifulSoup
from config import settings
from crawler.http import SiteClient

COMMON = ("/sitemap.xml", "/sitemap_index.xml", "/sitemap-index.xml", "/wp-sitemap.xml")

def discover(client=None):
    client = client or SiteClient()
    result = {"base_url": settings.base_url, "homepage_status": None, "title": None,
              "generator": None, "sitemaps": [], "notes": []}
    response = client.get(settings.base_url)
    if response is None:
        result["notes"].append("Homepage blocked by robots policy or robots.txt could not be verified.")
        return result
    result["homepage_status"] = response.status_code
    soup = BeautifulSoup(response.text, "lxml")
    result["title"] = soup.title.get_text(" ", strip=True) if soup.title else None
    tag = soup.find("meta", attrs={"name": "generator"})
    result["generator"] = tag.get("content") if tag else None
    robots = client.get(urljoin(settings.base_url + "/", "robots.txt"), check_robots=False)
    if robots:
        for line in robots.text.splitlines():
            if line.lower().startswith("sitemap:"):
                result["sitemaps"].append(line.split(":", 1)[1].strip())
    for path in COMMON:
        url = urljoin(settings.base_url + "/", path.lstrip("/"))
        if url in result["sitemaps"]:
            continue
        try:
            r = client.get(url)
            if r and (b"<urlset" in r.content[:2000] or b"<sitemapindex" in r.content[:2000]):
                result["sitemaps"].append(url)
        except requests_error():
            pass
    result["sitemaps"] = list(dict.fromkeys(result["sitemaps"]))
    return result

def requests_error():
    import requests
    return requests.RequestException
