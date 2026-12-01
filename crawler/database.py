import sqlite3
from config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
 id INTEGER PRIMARY KEY, product_name TEXT, sku TEXT, brand TEXT, description TEXT,
 price TEXT, currency TEXT, availability TEXT, image_url TEXT,
 product_url TEXT UNIQUE NOT NULL, source TEXT, last_checked TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS crawl_runs (
 id INTEGER PRIMARY KEY, started_at TEXT DEFAULT CURRENT_TIMESTAMP,
 pages_discovered INTEGER DEFAULT 0, pages_checked INTEGER DEFAULT 0,
 products_found INTEGER DEFAULT 0, errors INTEGER DEFAULT 0, status TEXT DEFAULT 'running'
);
"""
def connect():
    db = sqlite3.connect(settings.database_path)
    db.row_factory = sqlite3.Row
    return db

def initialise():
    with connect() as db: db.executescript(SCHEMA)

def start_run():
    with connect() as db:
        cur = db.execute("INSERT INTO crawl_runs DEFAULT VALUES")
        return cur.lastrowid

def save_product(p):
    with connect() as db:
        db.execute("""INSERT INTO products
        (product_name,sku,brand,description,price,currency,availability,image_url,product_url,source,last_checked)
        VALUES (?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)
        ON CONFLICT(product_url) DO UPDATE SET product_name=excluded.product_name, sku=excluded.sku,
        brand=excluded.brand, description=excluded.description, price=excluded.price,
        currency=excluded.currency, availability=excluded.availability, image_url=excluded.image_url,
        source=excluded.source, last_checked=CURRENT_TIMESTAMP""",
        (p.get("product_name"),p.get("sku"),p.get("brand"),p.get("description"),
         str(p.get("price") or ""),p.get("currency"),p.get("availability"),p.get("image_url"),
         p["product_url"],p.get("source")))

def finish_run(run_id, discovered, checked, products, errors, status="completed"):
    with connect() as db:
        db.execute("UPDATE crawl_runs SET pages_discovered=?,pages_checked=?,products_found=?,errors=?,status=? WHERE id=?",
                   (discovered,checked,products,errors,status,run_id))
