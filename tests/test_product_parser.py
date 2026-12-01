from crawler.product_parser import parse_product

def test_schema_product():
    html = '''<script type="application/ld+json">
    {"@context":"https://schema.org","@type":"Product","name":"Demo Mug",
    "image":["/mug.jpg"],"offers":{"price":"299","priceCurrency":"INR",
    "availability":"https://schema.org/InStock"}}</script>'''
    p = parse_product(html, "https://oddlysane.org/products/mug")
    assert p["product_name"] == "Demo Mug"
    assert p["price"] == "299"
    assert p["image_url"] == "https://oddlysane.org/mug.jpg"

def test_about_page_not_product():
    assert parse_product("<title>About OddlySane</title>", "https://oddlysane.org/about") is None
