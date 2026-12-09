# Project Explanation & Interview Guide

## 1. End-to-End Overview
This application lets users compare grocery prices, discounts, and stock status across **Blinkit**, **Zepto**, and **Instamart** from one screen. When the Next.js frontend (`page.js`) loads or the user applies search, platform, sort, or stock filters, it calls the FastAPI backend (`main.py`), which queries the SQLAlchemy database (`models.py`) populated by `seed.py` and `scraper.py`, computes each product's discount percentage and lowest **in-stock** price, and returns clean JSON rendered as responsive cards (`ProductCard.js`). If the user toggles **✨ Smart search**, the query goes to `/api/ai-search`, where `ai_search.py` asks Gemini to turn natural language (like `"cheap cooking oil under 150"`) into structured JSON filters, validates them with Pydantic, and reuses the exact same search function—falling back safely to keyword search if the API key is missing or the request fails.

---

## 2. File-by-File Explanation

- **`.gitignore`**: Keeps secrets (`.env`), generated SQLite databases (`*.db`), Python virtual environments/caches (`.venv/`, `__pycache__/`), and Node build folders (`node_modules/`, `.next/`) out of Git.
- **`backend/models.py`**: Connects SQLAlchemy to SQLite (or PostgreSQL if `DATABASE_URL` is set) and defines three tables: `Platform`, `Product`, and `ProductPrice`, plus `init_db()` and `get_db()`.
- **`backend/scraper.py`**: Holds `fetch_mock_data()`, which supplies normalized product price snapshots, along with `normalize_product_key()` and `fetch_permitted_feed_example()` showing how real permitted JSON feeds would be fetched with timeouts, rate-limit backoff, and pagination.
- **`backend/seed.py`**: Reads `fetch_mock_data()` and inserts the 3 platforms, 10 products, and 30 price rows with staggered `last_updated` timestamps when the database is empty.
- **`backend/ai_search.py`**: Contains `parse_search_query()`, which sends the user's natural-language query to Gemini, validates the returned JSON against the `SearchFilters` Pydantic schema, and falls back to keyword search on any failure.
- **`backend/main.py`**: Defines the FastAPI app, CORS rules, startup seeding, `search_products()` query engine, `GET /api/products`, and `POST /api/ai-search`.
- **`backend/requirements.txt` & `backend/.env.example`**: Pin the Python packages and document required backend environment variables.
- **`frontend/app/layout.js` & `globals.css`**: Set up the root HTML shell, metadata, and Tailwind CSS styles.
- **`frontend/app/page.js`**: Main client page managing search input, the **✨ Smart search** toggle, platform/sort/in-stock controls, loading/empty states, and the `"Understood: ..."` AI summary banner.
- **`frontend/components/ProductCard.js`**: Displays a single product's image, name, and per-platform rows with MRP strikethrough, calculated discount %, stock status, `"Updated X min ago"`, and green `"Best price"` highlighting.
- **`frontend/.env.example`**: Documents `NEXT_PUBLIC_API_URL` so the frontend knows where the FastAPI backend lives.

---

## 3. How the Lowest-Price Logic Works

Inside `search_products()` in `backend/main.py`:
1. Each product's `ProductPrice` rows are filtered by `platform` and `in_stock` (if selected).
2. Next, we collect only available options: `in_stock_rows = [p for p in price_rows if p["in_stock"]]`.
3. We pick `best_row = min(in_stock_rows, key=lambda p: p["price"])` if `in_stock_rows` is non-empty; otherwise `lowest_price` and `best_platform` are `None`.
4. Why in-stock only? In our seed data, **Britannia Bread 400g** is ₹47 on Zepto (out of stock) and ₹49 on Instamart (in stock). Highlighting ₹47 would mislead the shopper, so the backend marks **Instamart (₹49)** as `best_platform`.
5. In `ProductCard.js`, any row with `row.in_stock && row.price === product.lowest_price` gets the green background and `"Best price"` badge—which also handles ties cleanly (like Maggi 70g at ₹14 on both Blinkit and Instamart).

---

## 4. How the AI Search Works & Its Fallback

1. **Structured extraction**: When Smart search is enabled, `POST /api/ai-search` passes the query string to `parse_search_query()` in `backend/ai_search.py`.
2. **Gemini API call**: It calls Gemini (`gemini-2.5-flash`) with `responseMimeType: "application/json"` and `temperature: 0`, asking for four fields: `keyword`, `max_price`, `sort` (`price_asc` or `price_desc`), and `in_stock_only`.
3. **Validation**: The JSON is validated using Pydantic (`SearchFilters`). Invalid types or negative `max_price` values raise a `ValidationError` instead of reaching the database query.
4. **Reuse**: `main.py` feeds the validated filters into the exact same `search_products()` helper used by `/api/products`, avoiding duplicate filtering code.
5. **Fallback**: If `AI_API_KEY` is missing, the network call times out (`timeout=8`), or Gemini returns malformed JSON, `parse_search_query()` catches the error and returns `(SearchFilters(keyword=query), False)`. The API still succeeds with `200 OK`, and the UI shows a `"Keyword fallback"` banner instead of crashing.

---

## 5. Collecting Real Data from Blinkit/Zepto (Permitted Methods)

- **Permitted sources only**: Use official partner/affiliate APIs, merchant feeds, or publicly accessible endpoints permitted by `robots.txt` and Terms of Service. Never bypass CAPTCHAs or anti-bot protections.
- **Reliable HTTP fetching**: Use `requests` with explicit timeouts (`timeout=5`), retries with exponential backoff on `429 Too Many Requests`, pagination loops, and polite delays (`time.sleep`) between pages.
- **Scheduling**: Run a scheduled worker (e.g., Render Cron Job or Linux `cron` every 15–30 minutes) that upserts fresh `ProductPrice` rows and updates `last_updated`.
- **Product matching**: Platforms format names differently (e.g., `"Amul Taaza Milk 500 ml"` vs `"Amul Milk - 500ml"`). `normalize_product_key()` lowercases text, strips punctuation, and standardizes units (`"500 ml"` -> `"500ml"`) so prices from all platforms attach to the same `Product` row.

---

## 6. Why the Database Is Designed This Way

- **Three normalized tables (`platforms`, `products`, `product_prices`)**: Storing platform names in `platforms` and product info in `products` avoids repeating `"Amul Milk 500ml"` or image URLs across every price snapshot, and makes adding a 4th platform (like BigBasket) zero-schema-change.
- **Discount % is calculated, not stored**: Storing `discount_percent` alongside `price` and `mrp` creates duplicate truth—if `price` changes and `discount_percent` isn't updated, data becomes inconsistent. Computing it on read keeps the data consistent.
- **SQLAlchemy abstraction**: Developing locally on SQLite requires zero setup, and switching to PostgreSQL in production only requires setting `DATABASE_URL`.

---

## 7. 10 Likely Interview Questions & Short Answers

1. **Why did you separate `platforms`, `products`, and `product_prices` instead of using one flat table?**
   A single table duplicates product names, images, and platform names on every row and risks update anomalies. Normalizing into three tables keeps product metadata in one place and lets us add new platforms without changing the schema.

2. **Why isn't `discount_percent` stored as a column in `product_prices`?**
   Because it is strictly derived from `price` and `mrp`. Calculating it on the fly guarantees it can never go out of sync with the price.

3. **How do you handle a product that is cheapest on a platform where it's out of stock?**
   `search_products()` filters to `in_stock == True` before running `min(..., key=price)`. So an out-of-stock ₹47 listing is ignored, and the lowest available price (e.g., ₹49) wins `best_platform`.

4. **Why does `models.py` pass `check_same_thread=False` only for SQLite?**
   FastAPI handles requests across worker threads, and SQLite's default driver blocks cross-thread connection use. PostgreSQL drivers don't need or accept that flag, so we apply it conditionally when `DATABASE_URL` starts with `sqlite`.

5. **How do you prevent the LLM from breaking your backend during AI search?**
   By enforcing JSON output from Gemini and validating it with a strict Pydantic `SearchFilters` model (`Literal["price_asc", "price_desc"]`, `max_price > 0`, `bool`). Any invalid output triggers the keyword fallback instead of a 500 error.

6. **What happens if `AI_API_KEY` is missing or Gemini goes down in production?**
   `parse_search_query()` catches missing keys, timeouts, and parsing errors and returns `used_ai=False` with a simple keyword filter, so users still get search results.

7. **Why did both `/api/products` and `/api/ai-search` call the same `search_products()` function?**
   To keep a single source of truth for filtering, discount calculation, best-price selection, and sorting—avoiding duplicated logic or mismatched behavior between normal and smart search.

8. **How would you scale price updates if you tracked 50,000 products across 5 cities?**
   Move price collection to an async background worker/cron queue, batch upserts in PostgreSQL, index `(product_id, platform_id)` and `product.name`, and cache popular queries in Redis for a few minutes.

9. **Why did you normalize `last_updated` with UTC timezone in `main.py`?**
   SQLite strips timezone info on read, which would cause JavaScript's `new Date()` to treat UTC timestamps as local time and miscalculate `"Updated X min ago"`. Attaching `timezone.utc` before `.isoformat()` ensures consistent timestamps across timezones.

10. **How would you match the same item across Blinkit and Zepto in a real scraper?**
    First match on barcode/EAN if available; otherwise normalize titles using lowercase, punctuation removal, and unit standardization (`"500 ml"` -> `"500ml"`), as shown in `normalize_product_key()` in `scraper.py`.
