import re
import time
import requests

# ---------------------------------------------------------------------------
# HOW REAL PRICE COLLECTION WOULD WORK (Permitted Sources Only)
# ---------------------------------------------------------------------------
# 1. Permitted sources: Use official partner APIs, public catalog feeds, or
#    endpoints allowed by the platform's Terms of Service and robots.txt.
#    Never bypass CAPTCHAs, login walls, or anti-bot protections.
# 2. Scheduled refresh: Run a cron job (e.g., Render Cron Job or Linux cron
#    every 15-30 minutes: `*/15 * * * * python seed.py`) to upsert fresh prices.
# 3. Cross-platform matching: Platforms name items slightly differently
#    (e.g., "Amul Taaza Milk 500 ml" vs "Amul Milk - 500ml"). Normalize text
#    to lowercase, strip extra punctuation, standardize units ("500 ml" ->
#    "500ml"), and match on (normalized_name + size) or EAN/barcode if given.
# ---------------------------------------------------------------------------


def normalize_product_key(name: str) -> str:
    """Create a normalized 'name + size' key to match products across platforms."""
    text = name.lower().strip()
    text = re.sub(r"(\d+)\s+(ml|g|kg|l)\b", r"\1\2", text)
    text = re.sub(r"[^a-z0-9\s]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def fetch_mock_data():
    """Return normalized mock catalog rows: (name, price, mrp, in_stock) + platform."""
    return [
        # 1. Amul Milk 500ml
        {"platform": "Blinkit", "name": "Amul Milk 500ml", "image_url": "https://placehold.co/240x180/eef2ff/1e293b?text=Amul+Milk+500ml", "price": 34, "mrp": 35, "in_stock": True, "minutes_ago": 4},
        {"platform": "Zepto", "name": "Amul Milk 500ml", "image_url": "https://placehold.co/240x180/eef2ff/1e293b?text=Amul+Milk+500ml", "price": 32, "mrp": 35, "in_stock": True, "minutes_ago": 7},
        {"platform": "Instamart", "name": "Amul Milk 500ml", "image_url": "https://placehold.co/240x180/eef2ff/1e293b?text=Amul+Milk+500ml", "price": 33, "mrp": 35, "in_stock": True, "minutes_ago": 11},

        # 2. Tata Salt 1kg
        {"platform": "Blinkit", "name": "Tata Salt 1kg", "image_url": "https://placehold.co/240x180/ecfeff/1e293b?text=Tata+Salt+1kg", "price": 28, "mrp": 30, "in_stock": True, "minutes_ago": 6},
        {"platform": "Zepto", "name": "Tata Salt 1kg", "image_url": "https://placehold.co/240x180/ecfeff/1e293b?text=Tata+Salt+1kg", "price": 26, "mrp": 30, "in_stock": True, "minutes_ago": 9},
        {"platform": "Instamart", "name": "Tata Salt 1kg", "image_url": "https://placehold.co/240x180/ecfeff/1e293b?text=Tata+Salt+1kg", "price": 27, "mrp": 30, "in_stock": True, "minutes_ago": 15},

        # 3. Aashirvaad Atta 5kg
        {"platform": "Blinkit", "name": "Aashirvaad Atta 5kg", "image_url": "https://placehold.co/240x180/fef3c7/1e293b?text=Aashirvaad+Atta+5kg", "price": 265, "mrp": 295, "in_stock": True, "minutes_ago": 8},
        {"platform": "Zepto", "name": "Aashirvaad Atta 5kg", "image_url": "https://placehold.co/240x180/fef3c7/1e293b?text=Aashirvaad+Atta+5kg", "price": 259, "mrp": 295, "in_stock": True, "minutes_ago": 5},
        {"platform": "Instamart", "name": "Aashirvaad Atta 5kg", "image_url": "https://placehold.co/240x180/fef3c7/1e293b?text=Aashirvaad+Atta+5kg", "price": 269, "mrp": 295, "in_stock": True, "minutes_ago": 18},

        # 4. Fortune Oil 1L
        {"platform": "Blinkit", "name": "Fortune Oil 1L", "image_url": "https://placehold.co/240x180/fef9c3/1e293b?text=Fortune+Oil+1L", "price": 145, "mrp": 175, "in_stock": True, "minutes_ago": 3},
        {"platform": "Zepto", "name": "Fortune Oil 1L", "image_url": "https://placehold.co/240x180/fef9c3/1e293b?text=Fortune+Oil+1L", "price": 149, "mrp": 175, "in_stock": True, "minutes_ago": 12},
        {"platform": "Instamart", "name": "Fortune Oil 1L", "image_url": "https://placehold.co/240x180/fef9c3/1e293b?text=Fortune+Oil+1L", "price": 142, "mrp": 175, "in_stock": True, "minutes_ago": 10},

        # 5. Maggi 70g
        {"platform": "Blinkit", "name": "Maggi 70g", "image_url": "https://placehold.co/240x180/fee2e2/1e293b?text=Maggi+70g", "price": 14, "mrp": 15, "in_stock": True, "minutes_ago": 2},
        {"platform": "Zepto", "name": "Maggi 70g", "image_url": "https://placehold.co/240x180/fee2e2/1e293b?text=Maggi+70g", "price": 15, "mrp": 15, "in_stock": True, "minutes_ago": 14},
        {"platform": "Instamart", "name": "Maggi 70g", "image_url": "https://placehold.co/240x180/fee2e2/1e293b?text=Maggi+70g", "price": 14, "mrp": 15, "in_stock": True, "minutes_ago": 9},

        # 6. Amul Butter 100g (out of stock on Instamart)
        {"platform": "Blinkit", "name": "Amul Butter 100g", "image_url": "https://placehold.co/240x180/fef08a/1e293b?text=Amul+Butter+100g", "price": 58, "mrp": 60, "in_stock": True, "minutes_ago": 5},
        {"platform": "Zepto", "name": "Amul Butter 100g", "image_url": "https://placehold.co/240x180/fef08a/1e293b?text=Amul+Butter+100g", "price": 56, "mrp": 60, "in_stock": True, "minutes_ago": 16},
        {"platform": "Instamart", "name": "Amul Butter 100g", "image_url": "https://placehold.co/240x180/fef08a/1e293b?text=Amul+Butter+100g", "price": 55, "mrp": 60, "in_stock": False, "minutes_ago": 22},

        # 7. Britannia Bread 400g (cheapest on Zepto, but out of stock)
        {"platform": "Blinkit", "name": "Britannia Bread 400g", "image_url": "https://placehold.co/240x180/ffedd5/1e293b?text=Britannia+Bread+400g", "price": 50, "mrp": 55, "in_stock": True, "minutes_ago": 7},
        {"platform": "Zepto", "name": "Britannia Bread 400g", "image_url": "https://placehold.co/240x180/ffedd5/1e293b?text=Britannia+Bread+400g", "price": 47, "mrp": 55, "in_stock": False, "minutes_ago": 25},
        {"platform": "Instamart", "name": "Britannia Bread 400g", "image_url": "https://placehold.co/240x180/ffedd5/1e293b?text=Britannia+Bread+400g", "price": 49, "mrp": 55, "in_stock": True, "minutes_ago": 13},

        # 8. Mother Dairy Curd 400g
        {"platform": "Blinkit", "name": "Mother Dairy Curd 400g", "image_url": "https://placehold.co/240x180/e0f2fe/1e293b?text=Mother+Dairy+Curd", "price": 35, "mrp": 40, "in_stock": True, "minutes_ago": 6},
        {"platform": "Zepto", "name": "Mother Dairy Curd 400g", "image_url": "https://placehold.co/240x180/e0f2fe/1e293b?text=Mother+Dairy+Curd", "price": 34, "mrp": 40, "in_stock": True, "minutes_ago": 11},
        {"platform": "Instamart", "name": "Mother Dairy Curd 400g", "image_url": "https://placehold.co/240x180/e0f2fe/1e293b?text=Mother+Dairy+Curd", "price": 36, "mrp": 40, "in_stock": True, "minutes_ago": 19},

        # 9. Tata Tea Gold 250g (out of stock on Instamart)
        {"platform": "Blinkit", "name": "Tata Tea Gold 250g", "image_url": "https://placehold.co/240x180/dcfce7/1e293b?text=Tata+Tea+Gold+250g", "price": 148, "mrp": 165, "in_stock": True, "minutes_ago": 9},
        {"platform": "Zepto", "name": "Tata Tea Gold 250g", "image_url": "https://placehold.co/240x180/dcfce7/1e293b?text=Tata+Tea+Gold+250g", "price": 144, "mrp": 165, "in_stock": True, "minutes_ago": 4},
        {"platform": "Instamart", "name": "Tata Tea Gold 250g", "image_url": "https://placehold.co/240x180/dcfce7/1e293b?text=Tata+Tea+Gold+250g", "price": 142, "mrp": 165, "in_stock": False, "minutes_ago": 30},

        # 10. India Gate Rice 1kg (out of stock on Blinkit)
        {"platform": "Blinkit", "name": "India Gate Rice 1kg", "image_url": "https://placehold.co/240x180/f3e8ff/1e293b?text=Basmati+Rice+1kg", "price": 115, "mrp": 140, "in_stock": False, "minutes_ago": 20},
        {"platform": "Zepto", "name": "India Gate Rice 1kg", "image_url": "https://placehold.co/240x180/f3e8ff/1e293b?text=Basmati+Rice+1kg", "price": 122, "mrp": 140, "in_stock": True, "minutes_ago": 8},
        {"platform": "Instamart", "name": "India Gate Rice 1kg", "image_url": "https://placehold.co/240x180/f3e8ff/1e293b?text=Basmati+Rice+1kg", "price": 119, "mrp": 140, "in_stock": True, "minutes_ago": 12},
    ]


def fetch_permitted_feed_example(base_url: str, max_pages: int = 3):
    """
    Example collector for a permitted JSON partner/public feed.
    Demonstrates timeouts, retries, rate limiting, pagination, and normalization.
    """
    results = []

    for page in range(1, max_pages + 1):
        data = None
        for attempt in range(3):
            try:
                resp = requests.get(base_url, params={"page": page}, timeout=5)
                if resp.status_code == 429:
                    # Respect rate limits by backing off before retrying
                    time.sleep(2 ** attempt)
                    continue
                resp.raise_for_status()
                data = resp.json()
                break
            except (requests.RequestException, ValueError):
                time.sleep(1 + attempt)

        if not data or not data.get("items"):
            break

        for item in data["items"]:
            results.append({
                "key": normalize_product_key(item["name"]),
                "name": item["name"],
                "price": float(item["price"]),
                "mrp": float(item.get("mrp", item["price"])),
                "in_stock": bool(item.get("in_stock", True)),
            })

        # Polite delay between paginated requests
        time.sleep(0.5)

    return results
