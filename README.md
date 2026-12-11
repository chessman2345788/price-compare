# Quick-Commerce Price Comparison

> Hosted on a free tier. If the first load takes up to a minute, the server is waking up.

Compare grocery prices, discounts, delivery time, delivery fees, and stock availability across **Blinkit**, **Zepto**, and **Instamart**, with **✨ Smart search** powered by Gemini and live price refresh.

## Architecture

```
+---------------------------+        HTTP / JSON         +------------------------------+
|  Frontend (Next.js App)   | -------------------------> |   Backend (FastAPI API)      |
|  - page.js (search/sort)  | <------------------------- |   - GET  /health             |
|  - ProductCard.js         |                            |   - GET  /api/products       |
+---------------------------+                            |   - POST /api/ai-search      |
                                                         |   - POST /api/refresh        |
                                                         +--------------+---------------+
                                                                        |
                                                +-----------------------+-----------------------+
                                                |                                               |
                                                v                                               v
                                  +---------------------------+                   +---------------------------+
                                  |  SQLAlchemy + SQLite/PG   |                   |  ai_search.py (Gemini)    |
                                  |  - platforms (+delivery)  |                   |  - NL query -> JSON       |
                                  |  - products               |                   |  - Pydantic validation    |
                                  |  - product_prices         |                   |  - Keyword fallback       |
                                  +---------------------------+                   +---------------------------+
```

## File Structure

```
price-compare/
├── README.md                  # Architecture, setup, API docs, extraction pipeline, and deployment
├── EXPLANATION.md             # Interview walkthrough, SQL vs MongoDB rationale, and 13 Q&As
├── .gitignore                 # Excludes .env, .env.local, SQLite DB, .venv, node_modules, .next
├── backend/
│   ├── main.py                # FastAPI app, deny-by-default auth, CORS, search logic, API routes
│   ├── models.py              # SQLAlchemy engine, session helper, and 3 relational table models
│   ├── seed.py                # Populates 3 platforms (with delivery time/fee), 10 products, 30 prices
│   ├── ai_search.py           # Converts natural-language query to validated filters + fallback
│   ├── scraper.py             # Runnable extraction/matching pipeline demo + refresh_prices()
│   ├── test_access_control.py # Regression tests for deny-by-default auth and CORS enforcement
│   ├── requirements.txt       # Python packages used by the backend (FastAPI, SQLAlchemy, BS4, etc.)
│   └── .env.example           # Placeholder backend environment variables
└── frontend/
    ├── app/
    │   ├── page.js            # Main UI: search, Smart search, filters, sort, Refresh prices button
    │   ├── layout.js          # Root Next.js layout and metadata
    │   └── globals.css        # Tailwind CSS entry point
    ├── components/
    │   └── ProductCard.js     # Card with prices, discount %, delivery time/fee, Best price & Fastest badges
    ├── package.json           # Frontend scripts and Next.js / React / Tailwind dependencies
    ├── postcss.config.mjs     # PostCSS configuration for Tailwind CSS v4
    └── .env.example           # Placeholder frontend environment variable (NEXT_PUBLIC_API_URL)
```

## Database Schema

- `platforms(id, name, delivery_minutes, delivery_fee)` — platforms (`Blinkit` 10 min / ₹15, `Zepto` 8 min / ₹19, `Instamart` 15 min / ₹10).
- `products(id, name, image_url)` — normalized product catalog.
- `product_prices(id, product_id, platform_id, price, mrp, in_stock, last_updated)` — per-platform pricing and stock snapshots.
- **Discount %** is calculated on read from `price` and `mrp` (`round((mrp - price) / mrp * 100)`), not stored.

## API List

- `GET /` and `GET /health` — Health check (`{"status": "ok"}`, does not touch the database).
- `GET /api/products?q=&platform=&sort=price_asc|price_desc&in_stock=&max_price=`
  - Returns matching products with platform prices, `delivery_minutes`, `delivery_fee`, `discount_percent`, `in_stock`, UTC `last_updated`, `lowest_price`, `best_platform`, `fastest_minutes`, and `savings`.
- `POST /api/ai-search` — Body: `{"query": "cheap cooking oil under 150", "platform": null, "in_stock": null}`
  - Uses `ai_search.py` to parse natural language into `{keyword, max_price, sort, in_stock_only}`, validates with Pydantic, and reuses `search_products()`. Falls back to keyword search if `AI_API_KEY` is missing or the call fails.
- `POST /api/refresh` — **Admin-protected** (`Authorization: Bearer <ADMIN_API_KEY>` or `X-Admin-Key`). Calls `refresh_prices()` in `scraper.py` to apply small realistic price updates and set `last_updated` to now, then returns `{"status": "ok", "updated": 30}`.

## Security & Access Control

- **Deny-by-default middleware**: Only `GET /`, `GET /health`, `GET /api/products`, `POST /api/ai-search`, and `OPTIONS` preflight are public; all other endpoints (including `POST /api/refresh`, `/docs`, and unlisted paths) require valid server-side `ADMIN_API_KEY` verification via `hmac.compare_digest` and fail closed (`403`) if `ADMIN_API_KEY` is unconfigured.
- **Fail-closed CORS**: Cross-origin browser access is denied unless `FRONTEND_URL` is explicitly configured.
- **Regression tests**: Run `python -m unittest test_access_control.py -v` in `backend/`.

## Data Extraction Approach & Matching Pipeline (`backend/scraper.py`)

`python scraper.py` runs a 6-step extraction pipeline demo:
1. `fetch()` — Returns sample JSON and HTML payloads (plus a commented permitted `requests.get` loop with `timeout`, retries on `429`, and polite delays; real use requires permission, ToS, and `robots.txt` compliance—no CAPTCHA/anti-bot bypass).
2. `parse_json()` — Extracts `name`, `price`, `mrp`, `in_stock` from JSON.
3. `parse_html()` — Extracts the same fields from HTML using `BeautifulSoup`.
4. `normalize()` — Cleans names/sizes and converts price strings (`"₹32.00"`, `"Rs. 34"`) to floats.
5. `match_products()` — Normalizes names (lowercase, remove punctuation/extra spaces, convert `"0.5 l"` → `"500ml"`, `"1000 g"` → `"1kg"`) so `"Amul Milk 500 ml"`, `"Amul Milk (0.5 L)"`, and `"Amul Milk 500ml"` map to one product row.
6. `save_to_db()` — Upserts matched products and platform prices with fresh `last_updated` timestamps.

### Scheduled Price Refresh
- Locally/in the UI, entering `ADMIN_API_KEY` and clicking **Refresh prices** calls `POST /api/refresh`.
- In production, keep prices fresh without a scheduler library by configuring a **cron job** (e.g., Render Cron Job or system `crontab`: `*/15 * * * * curl -X POST -H "Authorization: Bearer $ADMIN_API_KEY" https://<your-api>/api/refresh` or running `python scraper.py` every 15 minutes).

## Environment Variables

### Backend (`backend/.env`)
- `DATABASE_URL` — Defaults to `sqlite:///./prices.db` (or set a PostgreSQL URL).
- `AI_API_KEY` — Gemini API key (`AIza...`) for `/api/ai-search` (optional; falls back to keyword search if missing/invalid).
- `ADMIN_API_KEY` — Server-side secret required for `POST /api/refresh` and protected routes (fail-closed if unset).
- `FRONTEND_URL` — Allowed CORS origin(s), comma-separated (trailing slashes stripped automatically).

### Frontend (`frontend/.env.local`)
- `NEXT_PUBLIC_API_URL` — Backend base URL (trailing slashes stripped automatically). Required; no localhost URL is hardcoded in frontend source.

## How to Run Locally

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python seed.py
python scraper.py   # optional: runs the extraction + matching demo
uvicorn main:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```
Open `http://localhost:3000`.

## Deployment Steps

> **Note on Render Free Tier:** Free Render services sleep after 15 minutes of inactivity and need **about a minute to wake up** on the first request. The frontend displays `"Waking up the server, this can take up to a minute..."` during the initial load and offers a **Retry** button if a request fails.

### 1. Deploy Backend on Render
1. Create a **Web Service** on Render from your GitHub repo.
2. Set **Root Directory** to `backend`.
3. **Build Command:** `pip install -r requirements.txt`
4. **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Add **Environment Variables**:
   - `DATABASE_URL`: `sqlite:///./prices.db`
   - `AI_API_KEY`: `<your-gemini-api-key>`
   - `ADMIN_API_KEY`: `<your-strong-admin-secret>`
   - `FRONTEND_URL`: `https://<your-vercel-app>.vercel.app`
6. On startup, `main.py` automatically creates tables and seeds sample data if the database is empty.

### 2. Deploy Frontend on Vercel
1. Import the same GitHub repo on Vercel.
2. Set **Root Directory** to `frontend`.
3. Add **Environment Variable**:
   - `NEXT_PUBLIC_API_URL`: `https://<your-render-backend>.onrender.com`
4. Click **Deploy**.
