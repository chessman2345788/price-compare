import json
import random
import re
from datetime import datetime, timezone

from bs4 import BeautifulSoup

from models import Platform, Product, ProductPrice, SessionLocal, init_db

# ---------------------------------------------------------------------------
# IMPORTANT: Real-world scraping requires explicit permission, Terms of
# Service compliance, and robots.txt adherence. Never bypass CAPTCHAs, login
# walls, or anti-bot protections. Use official partner/public APIs only.
# ---------------------------------------------------------------------------

SAMPLE_JSON = """
{
  "platform": "Zepto",
  "items": [
    {"title": "Amul Milk (0.5 L)", "selling_price": "₹32.00", "mrp": "₹35.00", "available": true},
    {"title": "Tata Salt - 1000 g", "selling_price": "₹26", "mrp": "₹30", "available": true}
  ]
}
"""

SAMPLE_HTML = """
<div class="catalog" data-platform="Blinkit">
  <div class="product-card">
    <h3 class="name">Amul Milk 500 ml</h3>
    <span class="price">Rs. 34</span>
    <span class="mrp">Rs. 35</span>
    <span class="stock">In Stock</span>
  </div>
  <div class="product-card">
    <h3 class="name">Tata Salt 1kg</h3>
    <span class="price">Rs. 28</span>
    <span class="mrp">Rs. 30</span>
    <span class="stock">In Stock</span>
  </div>
</div>
"""


def fetch():
    """Return sample JSON and HTML payloads (simulating permitted API/HTML feeds)."""
    # Example of how real permitted collection would work:
    # import time, requests
    # for attempt in range(3):
    #     try:
    #         resp = requests.get("https://partner.example.com/catalog?page=1", timeout=5)
    #         if resp.status_code == 429:
    #             time.sleep(2 ** attempt)
    #             continue
    #         resp.raise_for_status()
    #         time.sleep(0.5)  # polite delay between requests
    #         return resp.text
    #     except requests.RequestException:
    #         time.sleep(1 + attempt)
    return {"json_text": SAMPLE_JSON.strip(), "html_text": SAMPLE_HTML.strip()}


def parse_json(json_text: str):
    """Extract raw product fields from a JSON API response."""
    data = json.loads(json_text)
    platform = data.get("platform", "Zepto")
    rows = []
    for item in data.get("items", []):
        rows.append({
            "platform": platform,
            "name": item["title"],
            "price": item["selling_price"],
            "mrp": item["mrp"],
            "in_stock": bool(item.get("available", True)),
        })
    return rows


def parse_html(html_text: str):
    """Extract raw product fields from an HTML snippet using BeautifulSoup."""
    soup = BeautifulSoup(html_text, "html.parser")
    catalog = soup.select_one(".catalog")
    platform = catalog["data-platform"] if catalog and catalog.has_attr("data-platform") else "Blinkit"

    rows = []
    for card in soup.select(".product-card"):
        name = card.select_one(".name").get_text(strip=True)
        price = card.select_one(".price").get_text(strip=True)
        mrp = card.select_one(".mrp").get_text(strip=True)
        stock_text = card.select_one(".stock").get_text(strip=True).lower()
        rows.append({
            "platform": platform,
            "name": name,
            "price": price,
            "mrp": mrp,
            "in_stock": "in stock" in stock_text,
        })
    return rows


def _to_number(value) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    match = re.search(r"\d+(?:\.\d+)?", str(value))
    if not match:
        raise ValueError(f"Invalid price value: {value}")
    return float(match.group())


def _canonical_name(name: str) -> str:
    """Normalize name & units so '0.5 l', '500 ml', '500ml' and '1000 g', '1kg' match."""
    text = name.lower().strip()
    text = re.sub(r"[^a-z0-9.\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    # Convert common unit equivalents before collapsing unit spaces
    text = re.sub(r"\b0\.5\s*l\b", "500ml", text)
    text = re.sub(r"\b1000\s*g\b", "1kg", text)
    text = re.sub(r"\b1000\s*ml\b", "1l", text)
    text = re.sub(r"(\d+(?:\.\d+)?)\s+(ml|g|kg|l)\b", r"\1\2", text)
    return re.sub(r"\s+", " ", text).strip()


def normalize(raw_items):
    """Clean names/sizes and convert price strings into numbers."""
    normalized = []
    for item in raw_items:
        clean_name = re.sub(r"\s+", " ", item["name"]).strip()
        normalized.append({
            "platform": item["platform"],
            "name": clean_name,
            "match_key": _canonical_name(clean_name),
            "price": _to_number(item["price"]),
            "mrp": _to_number(item["mrp"]),
            "in_stock": bool(item["in_stock"]),
        })
    return normalized


def match_products(normalized_items):
    """Group offers across platforms into one product per normalized name + size."""
    grouped = {}
    for item in normalized_items:
        key = item["match_key"]
        if key not in grouped:
            # Prefer a clean display name without parentheses when first seen
            display_name = re.sub(r"[()\-]", " ", item["name"])
            display_name = re.sub(r"\s+", " ", display_name).strip()
            grouped[key] = {"match_key": key, "name": display_name, "offers": []}

        grouped[key]["offers"].append({
            "platform": item["platform"],
            "price": item["price"],
            "mrp": item["mrp"],
            "in_stock": item["in_stock"],
        })
    return list(grouped.values())


def save_to_db(matched_products):
    """Upsert matched products and platform prices into SQLite/PostgreSQL."""
    init_db()
    db = SessionLocal()
    now = datetime.now(timezone.utc)
    updated_count = 0

    try:
        existing_products = {_canonical_name(p.name): p for p in db.query(Product).all()}
        platforms_by_name = {p.name: p for p in db.query(Platform).all()}

        for group in matched_products:
            product = existing_products.get(group["match_key"])
            if not product:
                slug = re.sub(r"[^a-z0-9]+", "-", group["name"].lower()).strip("-")
                product = Product(
                    name=group["name"],
                    image_url=f"/products/{slug}.jpg",
                )
                db.add(product)
                db.flush()
                existing_products[group["match_key"]] = product

            for offer in group["offers"]:
                platform = platforms_by_name.get(offer["platform"])
                if not platform:
                    platform = Platform(name=offer["platform"], delivery_minutes=12, delivery_fee=15)
                    db.add(platform)
                    db.flush()
                    platforms_by_name[offer["platform"]] = platform

                price_row = (
                    db.query(ProductPrice)
                    .filter_by(product_id=product.id, platform_id=platform.id)
                    .first()
                )
                if price_row:
                    price_row.price = offer["price"]
                    price_row.mrp = offer["mrp"]
                    price_row.in_stock = offer["in_stock"]
                    price_row.last_updated = now
                else:
                    db.add(
                        ProductPrice(
                            product_id=product.id,
                            platform_id=platform.id,
                            price=offer["price"],
                            mrp=offer["mrp"],
                            in_stock=offer["in_stock"],
                            last_updated=now,
                        )
                    )
                updated_count += 1

        db.commit()
        return updated_count
    finally:
        db.close()


def refresh_prices(db=None) -> int:
    """Apply a small random price change to each row and update last_updated to now."""
    own_session = db is None
    if own_session:
        db = SessionLocal()

    try:
        now = datetime.now(timezone.utc)
        rows = db.query(ProductPrice).all()
        for row in rows:
            delta = random.choice([-2, -1, 1, 2])
            new_price = max(1.0, min(row.mrp, row.price + delta))
            row.price = round(new_price, 2)
            row.last_updated = now
        db.commit()
        return len(rows)
    finally:
        if own_session:
            db.close()


if __name__ == "__main__":
    print("=== 1. FETCH ===")
    payloads = fetch()
    print("Fetched JSON & HTML payloads.")

    print("\n=== 2. PARSE JSON & HTML ===")
    json_rows = parse_json(payloads["json_text"])
    html_rows = parse_html(payloads["html_text"])
    print("JSON rows:", json_rows)
    print("HTML rows:", html_rows)

    print("\n=== 3. NORMALIZE ===")
    normalized_rows = normalize(json_rows + html_rows)
    for row in normalized_rows:
        print(row)

    print("\n=== 4. MATCH PRODUCTS ===")
    matched = match_products(normalized_rows)
    for group in matched:
        print(group)

    print("\n--- Matching Examples ---")
    examples = [
        ("Amul Milk 500 ml", "Amul Milk 500ml"),
        ("Amul Milk (0.5 L)", "Amul Milk 500ml"),
        ("Tata Salt - 1000 g", "Tata Salt 1kg"),
    ]
    for a, b in examples:
        print(f"'{a}' == '{b}' -> {_canonical_name(a) == _canonical_name(b)} (key='{_canonical_name(a)}')")

    print("\n=== 5. SAVE TO DB ===")
    count = save_to_db(matched)
    print(f"Upserted {count} platform price rows into DB.")
