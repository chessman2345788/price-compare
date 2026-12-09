# Project Explanation & Interview Guide

## 1. End-to-End Overview
This application compares grocery prices, discounts, and stock availability across **Blinkit**, **Zepto**, and **Instamart**. The Next.js frontend (`page.js`) reads `NEXT_PUBLIC_API_URL` from the environment and queries the FastAPI backend (`main.py`), showing a cold-start message (`"Waking up the server, this can take up to a minute..."`) during the initial load and a **Retry** button if a request fails. FastAPI queries the SQLAlchemy database (`models.py`) seeded on startup by `seed.py` and `scraper.py`, computes each product's discount percentage and lowest **in-stock** price, and returns JSON rendered as responsive cards (`ProductCard.js`). When **✨ Smart search** is toggled on, `/api/ai-search` uses `ai_search.py` to convert natural language into Pydantic-validated JSON filters via Gemini and passes them into the same `search_products()` engine—falling back cleanly to keyword search if `AI_API_KEY` is missing or the call fails.

---

## 2. File-by-File Explanation

- **`.gitignore`**: Keeps secrets (`.env`, `.env.local`), generated SQLite databases (`*.db`), Python virtual environments/caches (`.venv/`, `__pycache__/`), and Node build artifacts (`node_modules/`, `.next/`) out of Git.
- **`backend/models.py`**: Connects SQLAlchemy to SQLite (or PostgreSQL via `DATABASE_URL`) and defines three tables: `Platform`, `Product`, and `ProductPrice`, plus `init_db()` and `get_db()`.
- **`backend/scraper.py`**: Provides `fetch_mock_data()` for normalized catalog rows, along with `normalize_product_key()` and `fetch_permitted_feed_example()` showing how permitted JSON feeds are fetched with timeouts, `429` retries, and pagination.
- **`backend/seed.py`**: Calls `init_db()` and inserts 3 platforms, 10 products, and 30 price rows with staggered timestamps when the database is empty.
- **`backend/ai_search.py`**: Implements `parse_search_query()`, calling Gemini REST API (`gemini-2.5-flash`), validating JSON with Pydantic `SearchFilters`, and falling back to keyword search on missing keys, HTTP errors, or invalid JSON/types.
- **`backend/main.py`**: Defines the FastAPI app, startup seeding (`lifespan`), CORS using `FRONTEND_URL` (trailing slashes stripped), `search_products()`, `GET /`, `GET /api/products`, and `POST /api/ai-search`.
- **`backend/requirements.txt` & `backend/.env.example`**: List only the packages imported by the backend and placeholder environment variables.
- **`frontend/app/layout.js` & `globals.css`**: Configure root HTML metadata and Tailwind CSS v4.
- **`frontend/app/page.js`**: Client page reading `NEXT_PUBLIC_API_URL` (no hardcoded localhost), managing search, **✨ Smart search** toggle, platform/sort/in-stock filters, `"Understood: ..."` banner, initial cold-start loading state, empty state, and error banner with **Retry**.
- **`frontend/components/ProductCard.js`**: Displays product image, name, and per-platform rows with MRP strikethrough, calculated discount %, stock badge, `"Updated X min ago"`, and green `"Best price"` highlight.
- **`frontend/.env.example`**: Placeholder config for `NEXT_PUBLIC_API_URL`.

---

## 3. How the Lowest-Price Logic Works

Inside `search_products()` in `backend/main.py`:
1. Each product's `ProductPrice` rows are filtered by `platform` and `in_stock` (if provided).
2. We collect only available listings: `in_stock_rows = [p for p in price_rows if p["in_stock"]]`.
3. `best_row = min(in_stock_rows, key=lambda p: p["price"])` sets `lowest_price` and `best_platform` (or `None` if all rows are out of stock).
4. Example: **Britannia Bread 400g** is ₹47 on Zepto (out of stock) and ₹49 on Instamart (in stock), so the backend skips Zepto and picks **Instamart (₹49)**.
5. `ProductCard.js` highlights every in-stock row matching `product.lowest_price`, which handles ties cleanly (like Maggi 70g at ₹14 on both Blinkit and Instamart).

---

## 4. How the AI Search Works & Its Fallback

1. **Structured extraction**: When **✨ Smart search** is enabled, `POST /api/ai-search` sends the query to `parse_search_query()` in `backend/ai_search.py`.
2. **Gemini API call**: Gemini receives a strict prompt with `responseMimeType: "application/json"` and `temperature: 0` to extract `keyword`, `max_price`, `sort`, and `in_stock_only`.
3. **Validation**: `SearchFilters.model_validate(...)` enforces valid types (`Literal["price_asc", "price_desc"]`, `max_price > 0`, `bool`).
4. **Reuse**: `main.py` passes the validated filters into `search_products()`—the same query engine used by `GET /api/products`.
5. **Fallback**: If `AI_API_KEY` is missing, invalid, times out (`timeout=8`), or returns malformed JSON, `parse_search_query()` catches the error and returns `(SearchFilters(keyword=query), False)`. The endpoint still returns `200 OK`, and the UI shows a `"Keyword fallback"` banner.

---

## 5. Collecting Real Data from Blinkit/Zepto (Permitted Methods)

- **Permitted sources only**: Use official partner/affiliate APIs or public feeds allowed by `robots.txt` and Terms of Service—never bypass CAPTCHAs or anti-bot walls.
- **Resilient fetching**: Use `requests` with explicit timeouts (`timeout=5`), exponential backoff on `429` rate limits, pagination loops, and short delays between pages.
- **Scheduling**: Run a scheduled job (e.g., Render Cron Job every 15–30 minutes) to upsert `ProductPrice` rows and update `last_updated`.
- **Product matching**: Match by barcode/EAN first; otherwise normalize names to lowercase without punctuation and standardize units (`"500 ml"` -> `"500ml"`) via `normalize_product_key()`.

---

## 6. Why the Database Is Designed This Way (and Why SQL + SQLite Here Instead of MongoDB?)

- **Why SQL (and SQLite here) instead of MongoDB?**
  1. **Relational structure**: Our data is inherently relational—many `product_prices` rows link a `product` to a `platform`. Foreign keys (`product_id`, `platform_id`) prevent orphaned records and avoid duplicating product names, images, and platform names in every price snapshot.
  2. **Zero-setup portability**: SQLite runs inside the Python process with zero external database server, making local setup and Render demo deployment effortless. Because SQLAlchemy abstracts the database layer, switching to PostgreSQL in production is a single `DATABASE_URL` env var change, whereas MongoDB would require provisioning an Atlas cluster or running `mongod` separately.
- **Discount % is calculated, not stored**: Computing `discount_percent` on read from `price` and `mrp` prevents stale data if prices update.

---

## 7. 10 Likely Interview Questions & Short Answers

1. **Why SQL (and SQLite) instead of MongoDB?**
   Our data is strictly relational (`platforms` ↔ `product_prices` ↔ `products`), so foreign keys prevent duplicate product metadata and keep price comparisons clean. SQLite needs zero external server setup locally or on Render, and SQLAlchemy lets us switch to PostgreSQL via `DATABASE_URL` with no code changes.

2. **Why isn't `discount_percent` stored as a column in `product_prices`?**
   It is derived from `price` and `mrp`. Calculating it dynamically guarantees it never drifts out of sync when a price changes.

3. **How do you handle a product that is cheapest on a platform where it's out of stock?**
   `search_products()` filters to `in_stock == True` before calling `min(..., key=price)`, so out-of-stock prices are never highlighted as `best_platform`.

4. **Why does `models.py` pass `check_same_thread=False` only for SQLite?**
   FastAPI handles requests across threads, and SQLite's driver blocks cross-thread connections by default. PostgreSQL drivers don't accept that argument, so we apply it conditionally when `DATABASE_URL` starts with `sqlite`.

5. **How do you prevent the LLM from breaking your backend during AI search?**
   Gemini output is validated against Pydantic's `SearchFilters` model (`Literal`, `gt=0`, `bool`). Any invalid shape or value triggers the keyword fallback instead of a server error.

6. **What happens if `AI_API_KEY` is missing or Gemini fails in production?**
   `parse_search_query()` catches missing keys, network errors, timeouts, and validation failures, returning `used_ai=False` with a keyword filter so search still works.

7. **Why do `/api/products` and `/api/ai-search` share `search_products()`?**
   To keep one source of truth for filtering, discount math, best-price selection, and sorting without duplicating query logic.

8. **How would you handle Render's free-tier cold starts and CORS in production?**
   The frontend shows `"Waking up the server, this can take up to a minute..."` on the initial fetch plus a Retry button on failure, while both `FRONTEND_URL` and `NEXT_PUBLIC_API_URL` strip trailing slashes to prevent CORS or double-slash 404 bugs.

9. **Why did you normalize `last_updated` with UTC timezone in `main.py`?**
   SQLite strips timezone info on read; attaching `timezone.utc` before `.isoformat()` ensures JavaScript's `new Date()` calculates `"Updated X min ago"` accurately in every timezone.

10. **How would you scale price updates to 50,000 products?**
    Move collection to scheduled/async workers, switch `DATABASE_URL` to PostgreSQL with indexes on `(product_id, platform_id)` and `products.name`, batch upserts, and cache hot queries in Redis.
