# Project Explanation & Interview Guide

## 1. End-to-End Overview
This application compares grocery prices, discounts, delivery times, delivery fees, and stock availability across **Blinkit**, **Zepto**, and **Instamart**. The Next.js frontend (`page.js`) reads `NEXT_PUBLIC_API_URL` from the environment and queries the FastAPI backend (`main.py`), showing `"Waking up the server, this can take up to a minute..."` during the initial load, a **Retry** button on errors, and a **Refresh prices** button (`POST /api/refresh`). FastAPI queries the SQLAlchemy database (`models.py`) seeded on startup by `seed.py`, computes each product's discount %, lowest **in-stock** price (`Best price` badge), savings vs. the highest in-stock price (`"Save ₹X compared to the highest price"`), and fastest in-stock delivery (`Fastest` badge), and renders responsive cards (`ProductCard.js`). When **✨ Smart search** is enabled, `/api/ai-search` uses `ai_search.py` to convert natural language into Pydantic-validated JSON filters via Gemini and passes them into `search_products()`, falling back to keyword search if `AI_API_KEY` is missing or the call fails.

---

## 2. File-by-File Explanation

- **`.gitignore`**: Keeps secrets (`.env`, `.env.local`), SQLite databases (`*.db`), Python virtual environments/caches (`.venv/`, `__pycache__/`), and Node build artifacts (`node_modules/`, `.next/`) out of Git.
- **`backend/models.py`**: Connects SQLAlchemy to SQLite (or PostgreSQL via `DATABASE_URL`) and defines `Platform` (including `delivery_minutes` and `delivery_fee`), `Product`, and `ProductPrice`.
- **`backend/seed.py`**: Initializes tables and inserts 3 platforms (Blinkit 10 min / ₹15, Zepto 8 min / ₹19, Instamart 15 min / ₹10), 10 products, and 30 price rows when the database is empty.
- **`backend/scraper.py`**: Implements a 6-step extraction pipeline demo (`fetch()`, `parse_json()`, `parse_html()` with BeautifulSoup, `normalize()`, `match_products()`, `save_to_db()`) plus `refresh_prices()` to simulate live price updates.
- **`backend/ai_search.py`**: Implements `parse_search_query()`, calling Gemini REST API (`gemini-2.5-flash`), validating JSON with Pydantic `SearchFilters`, and falling back to keyword search on any failure.
- **`backend/main.py`**: Defines the FastAPI app, startup seeding (`lifespan`), deny-by-default middleware + `require_admin` dependency (`ADMIN_API_KEY`), fail-closed CORS using `FRONTEND_URL`, `search_products()`, `GET /`, `GET /api/products`, `POST /api/ai-search`, and admin-protected `POST /api/refresh`.
- **`backend/test_access_control.py`**: Regression test suite verifying unauthenticated/invalid requests are rejected (`401`/`403`), unlisted/admin routes are denied by default, and CORS rejects unconfigured origins.
- **`backend/requirements.txt` & `backend/.env.example`**: List exact backend dependencies (including `beautifulsoup4`) and placeholder env vars.
- **`frontend/app/layout.js` & `globals.css`**: Configure root HTML metadata and Tailwind CSS v4.
- **`frontend/app/page.js`**: Client page reading `NEXT_PUBLIC_API_URL`, handling search, **✨ Smart search**, platform/sort/in-stock filters, **Refresh prices**, cold-start loading text, empty state, and error + **Retry**.
- **`frontend/components/ProductCard.js`**: Displays product image, name, `"Save ₹X compared to the highest price"`, and per-platform rows with MRP strikethrough, discount %, `"Delivery in X min · ₹Y fee"`, `"Updated X min ago"`, green `"Best price"` badge (item price only), and `"Fastest"` badge.
- **`frontend/.env.example`**: Placeholder config for `NEXT_PUBLIC_API_URL`.

---

## 3. How the Lowest-Price, Savings & Delivery Logic Works

Inside `search_products()` in `backend/main.py`:
1. Filter `ProductPrice` rows by `platform` and `in_stock` (if selected).
2. Collect available rows: `in_stock_rows = [p for p in price_rows if p["in_stock"]]`.
3. **Best price** is based on item price only: `best_row = min(in_stock_rows, key=lambda p: p["price"])`. Out-of-stock cheaper listings (like Britannia Bread ₹47 on Zepto) are ignored.
4. **Savings** compares the highest in-stock price to `best_row["price"]` (`savings = round(max(...) - best_row["price"], 2)`), shown as `"Save ₹X compared to the highest price"` when `savings > 0`.
5. **Fastest** finds `fastest_minutes = min(p["delivery_minutes"] for p in in_stock_rows)` and `ProductCard.js` displays a `"Fastest"` badge on matching in-stock rows.

---

## 4. How the AI Search Works & Its Fallback

1. **Structured extraction**: `POST /api/ai-search` sends the query to `parse_search_query()` in `backend/ai_search.py`.
2. **Gemini API call**: Gemini extracts `keyword`, `max_price`, `sort`, and `in_stock_only` using `responseMimeType: "application/json"` and `temperature: 0`.
3. **Validation & reuse**: `SearchFilters.model_validate(...)` validates types and bounds before calling `search_products()`—the same engine used by `GET /api/products`.
4. **Fallback**: If `AI_API_KEY` is missing, invalid, times out, or returns bad JSON, `parse_search_query()` returns `(SearchFilters(keyword=query), False)` so search still returns `200 OK` without crashing.

---

## 5. Data Extraction Pipeline, Matching & Refresh Flow

- **Pipeline (`backend/scraper.py`)**: `fetch()` loads sample JSON/HTML (commented `requests.get` shows timeouts, `429` exponential backoff, and delays for permitted sources only—no CAPTCHA/anti-bot bypass). `parse_json()` and `parse_html()` (BeautifulSoup) extract raw fields; `normalize()` cleans text and turns `"₹32.00"` / `"Rs. 34"` into numbers; `match_products()` groups offers by canonical name+size; `save_to_db()` upserts into `products` and `product_prices`.
- **Refresh flow**: `refresh_prices()` updates prices by a small random delta (clamped `1.0 <= price <= mrp`) and sets `last_updated` to now. `POST /api/refresh` requires server-side `ADMIN_API_KEY` authentication (`Authorization: Bearer` or `X-Admin-Key`) so anonymous visitors cannot mutate shared prices.

---

## 6. Why SQL (and SQLite Here) Instead of MongoDB?

1. **Relational data**: Platforms (`platforms`), catalog items (`products`), and price snapshots (`product_prices`) form a clear many-to-many relationship. Foreign keys prevent orphaned prices and avoid repeating product names/images or platform delivery metadata on every price row.
2. **Zero-setup portability**: SQLite runs inside the Python process with zero external server setup locally or on Render. Because SQLAlchemy abstracts the queries, switching to PostgreSQL in production only requires changing `DATABASE_URL`, whereas MongoDB requires provisioning Atlas or running `mongod`.

---

## 7. Likely Interview Questions & Short Answers

1. **How do you match the same product across platforms?**
   `match_products()` normalizes titles to lowercase, strips punctuation and extra spaces, and converts equivalent units (`"0.5 l"` → `"500ml"`, `"1000 g"` → `"1kg"`) via `_canonical_name()`. That turns `"Amul Milk 500 ml"` and `"Amul Milk (0.5 L)"` into the same key `"amul milk 500ml"`, mapping all platform offers to one `products` row (or matching by barcode/EAN when available).

2. **How would you keep prices fresh?**
   Locally we trigger `POST /api/refresh` via the **Refresh prices** button, which updates `product_prices` and `last_updated`. In production, a cron job (e.g., Render Cron Job every 15 minutes) would run the permitted collector (`scraper.py`) or call `/api/refresh`—keeping scheduling outside the web server without extra libraries.

3. **Why is delivery time part of the price in quick commerce?**
   Shoppers choose between saving a few rupees and getting groceries in 8 minutes vs. 15 minutes—plus delivery fees affect total checkout cost. Showing `"Delivery in X min"`, the fee, a `"Fastest"` badge, and `"Best price"` on item price lets users trade off cost vs. speed transparently.

4. **Why SQL (and SQLite) instead of MongoDB?**
   Our schema is relational (`platforms` ↔ `product_prices` ↔ `products`), so foreign keys eliminate duplicated product/platform metadata. SQLite requires zero external DB setup for local dev and demos, while SQLAlchemy lets us move to PostgreSQL via `DATABASE_URL`.

5. **Why isn't `discount_percent` stored as a column in `product_prices`?**
   It is derived from `price` and `mrp`. Computing it on read guarantees it never drifts out of sync after a price refresh.

6. **How do you handle a product that is cheapest on a platform where it's out of stock?**
   `search_products()` filters to `in_stock == True` before picking `best_row`, `fastest_row`, and `savings`, so unavailable items never win `"Best price"` or `"Fastest"`.

7. **Why does `models.py` pass `check_same_thread=False` only for SQLite?**
   FastAPI handles requests across threads, and SQLite's driver blocks cross-thread connections by default. PostgreSQL drivers reject that argument, so we only pass it when `DATABASE_URL` starts with `sqlite`.

8. **How do you prevent the LLM from breaking your backend during AI search?**
   Gemini output is validated with Pydantic's `SearchFilters` (`Literal`, `gt=0`, `bool`). Any invalid output or failed HTTP call triggers the keyword fallback instead of a 500 error.

9. **What happens if `AI_API_KEY` is missing or Gemini fails in production?**
   `parse_search_query()` catches missing keys, network timeouts, and parsing errors and returns `used_ai=False` with a keyword filter so users still get results.

10. **Why do `/api/products` and `/api/ai-search` share `search_products()`?**
    To maintain one source of truth for filtering, discount math, delivery metadata, savings, best-price selection, and sorting.

11. **How do you handle Render's free-tier cold starts and URL config in production?**
    The frontend shows `"Waking up the server, this can take up to a minute..."` on the initial fetch plus a Retry button on failure, while `FRONTEND_URL` and `NEXT_PUBLIC_API_URL` strip trailing slashes automatically.

12. **Why did you normalize `last_updated` with UTC timezone in `main.py`?**
    SQLite strips timezone info on read; attaching `timezone.utc` before `.isoformat()` ensures JavaScript's `new Date()` calculates `"Updated X min ago"` accurately across timezones.

13. **How would you scale this to 50,000 SKUs across multiple cities?**
    Move collection to scheduled worker queues, switch `DATABASE_URL` to PostgreSQL with indexes on `(product_id, platform_id)` and `products.name`, add a `city_id` dimension, and cache popular queries in Redis.
