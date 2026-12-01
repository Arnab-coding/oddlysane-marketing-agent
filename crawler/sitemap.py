from urllib.parse import urlparse
from lxml import etree
from config import settings
from crawler.http import SiteClient

NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}

def scan(url, client=None, visited=None):
    client = client or SiteClient()
    visited = visited if visited is not None else set()
    if url in visited or len(visited) >= settings.max_pages:
        return []
    visited.add(url)
    response = client.get(url)
    if response is None:
        return []
    try:
        root = etree.fromstring(response.content)
    except etree.XMLSyntaxError:
        return []
    found = []
    for child in root.xpath("//sm:sitemap/sm:loc/text()", namespaces=NS):
        found.extend(scan(child.strip(), client, visited))
    host = urlparse(settings.base_url).netloc.lower()
    for loc in root.xpath("//sm:url/sm:loc/text()", namespaces=NS):
        loc = loc.strip()
        p = urlparse(loc)
        if p.scheme in ("http", "https") and p.netloc.lower() == host:
            found.append(loc)
    return list(dict.fromkeys(found))[:settings.max_pages]
