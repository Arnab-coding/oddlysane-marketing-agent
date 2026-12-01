import json
from urllib.parse import urljoin
from bs4 import BeautifulSoup

def _walk(node):
    if isinstance(node, list):
        for x in node:
            yield from _walk(x)
    elif isinstance(node, dict):
        types = node.get("@type", [])
        types = types if isinstance(types, list) else [types]
        if any(str(t).lower().split("/")[-1] == "product" for t in types):
            yield node
        for value in node.values():
            if isinstance(value, (dict, list)):
                yield from _walk(value)

def _image(value):
    if isinstance(value, str): return value
    if isinstance(value, list): return _image(value[0]) if value else None
    if isinstance(value, dict): return value.get("url") or value.get("contentUrl")
    return None

def parse_product(html, page_url):
    soup = BeautifulSoup(html, "lxml")
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or script.get_text())
        except (ValueError, TypeError):
            continue
        for p in _walk(data):
            offers = p.get("offers") or {}
            if isinstance(offers, list): offers = offers[0] if offers else {}
            if not isinstance(offers, dict): offers = {}
            brand = p.get("brand")
            if isinstance(brand, dict): brand = brand.get("name")
            img = _image(p.get("image"))
            return {"product_name": p.get("name"), "description": p.get("description"),
                    "sku": p.get("sku") or p.get("mpn"), "brand": brand,
                    "image_url": urljoin(page_url, img) if img else None,
                    "price": offers.get("price") or offers.get("lowPrice"),
                    "currency": offers.get("priceCurrency"),
                    "availability": offers.get("availability"),
                    "product_url": p.get("url") or page_url, "source": "JSON-LD"}
    def meta(*keys):
        for key in keys:
            tag = soup.find("meta", attrs={"property": key}) or soup.find("meta", attrs={"name": key})
            if tag and tag.get("content"): return tag["content"]
        return None
    title = meta("og:title") or (soup.title.get_text(" ", strip=True) if soup.title else None)
    price = meta("product:price:amount", "og:price:amount")
    if not price and (meta("og:type") or "").lower() != "product":
        return None
    image = meta("og:image")
    return {"product_name": title, "description": meta("og:description", "description"),
            "sku": None, "brand": None, "image_url": urljoin(page_url, image) if image else None,
            "price": price, "currency": meta("product:price:currency", "og:price:currency"),
            "availability": meta("product:availability"), "product_url": page_url,
            "source": "OpenGraph fallback"}
