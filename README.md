# Quick-Commerce Price Comparison

Compare grocery prices, discounts, and stock availability across **Blinkit**, **Zepto**, and **Instamart**, with an optional **✨ Smart search** powered by Gemini.

## Architecture

```
+---------------------------+        HTTP / JSON         +------------------------------+
|  Frontend (Next.js App)   | -------------------------> |   Backend (FastAPI API)      |
|  - page.js (search/sort)  | <------------------------- |   - GET  /api/products       |
|  - ProductCard.js         |                            |   - POST /api/ai-search      |
+---------------------------+                            +--------------+---------------+
                                                                        |
                                                +-----------------------+-----------------------+
                                                |                                               |
                                                v                                               v
                                  +---------------------------+                   +---------------------------+
                                  |  SQLAlchemy + SQLite/PG   |                   |  ai_search.py (Gemini)    |
                                  |  - platforms              |                   |  - NL query -> JSON       |
                                  |  - products               |                   |  - Pydantic validation    |
                                  |  - product_prices         |                   |  - Keyword fallback       |
                                  +---------------------------+                   +---------------------------+
```

## File Structure

```
price-compare/
├── README.md                  # Architecture, setup, API docs, data approach, and deployment guide
├── EXPLANATION.md             # Interview-ready walkthrough, SQL vs MongoDB rationale, and Q&A
├── .gitignore                 # Excludes .env, .env.local, SQLite DB, .venv, node_modules, .next
├── backend/
│   ├── main.py                # FastAPI app, CORS, search logic, startup seeding, and API routes
│   ├── models.py              # SQLAlchemy engine, session helper, and 3 relational table models
│   ├── seed.py                # Populates 3 platforms, 10 products, and 30 sample price rows
│   ├── ai_search.py           # Converts natural-language query to validated filters + fallback
│   ├── scraper.py             # Mock catalog feed + permitted real-data collection example
│   ├── requirements.txt       # Python packages used by the backend (FastAPI, SQLAlchemy, etc.)
│   └── .env.example           # Placeholder backend environment variables
└── frontend/
    ├── app/
    │   ├── page.js            # Main UI: search, Smart search toggle, filters, sort, cold-start/retry states
    │   ├── layout.js          # Root Next.js layout and metadata
    │   └── globals.css        # Tailwind CSS entry point
    ├── components/
    │   └── ProductCard.js     # Product card with per-platform rows, discount %, and Best price badge
    ├── package.json           # Frontend scripts and Next.js / React / Tailwind dependencies
    ├── postcss.config.mjs     # PostCSS configuration for Tailwind CSS v4
    └── .env.example           # Placeholder frontend environment variable (NEXT_PUBLIC_API_URL)
```

## Database Schema

- `platforms(id, name)` — unique quick-commerce platforms (`Blinkit`, `Zepto`, `Instamart`).
- `products(id, name, image_url)` — normalized product catalog.
- `product_prices(id, product_id, platform_id, price, mrp, in_stock, last_updated)` — per-platform pricing and stock snapshots.
- **Discount %** is calculated on read from `price` and `mrp` (`round((mrp - price) / mrp * 100)`), not stored.

## API List

- `GET /` — Health check (`{"status": "ok"}`).
- `GET /api/products?q=&platform=&sort=price_asc|price_desc&in_stock=&max_price=`
  - Returns matching products with platform price rows, `discount_percent`, `in_stock`, UTC `last_updated`, `lowest_price`, and `best_platform` (lowest **in-stock** price).
- `POST /api/ai-search` — Body: `{"query": "cheap cooking oil under 150", "platform": null, "in_stock": null}`
  - Uses `ai_search.py` to parse natural language into `{keyword, max_price, sort, in_stock_only}`, validates with Pydantic, and reuses `search_products()`. Falls back to keyword search if `AI_API_KEY` is missing or the call fails.

## Data Extraction Approach

- **Permitted sources only:** Collect data exclusively via official partner/affiliate APIs or public feeds permitted by `robots.txt` and Terms of Service (no CAPTCHA or anti-bot bypasses).
- **Retries & rate limits:** `scraper.py` uses `requests.get(..., timeout=5)`, exponential backoff on `429` responses, error handling (`raise_for_status()`), and polite delays between paginated requests.
- **Scheduled refresh:** Run a cron job (e.g., Render Cron Job every 15–30 minutes) to refresh `product_prices` and `last_updated`.
- **Product matching:** Match identical items across platforms by EAN/barcode when available, or by `normalize_product_key()` (lowercasing, stripping punctuation, and standardizing units like `"500 ml"` -> `"500ml"`).

## Environment Variables

### Backend (`backend/.env`)
- `DATABASE_URL` — Defaults to `sqlite:///./prices.db` (or set a PostgreSQL URL).
- `AI_API_KEY` — Gemini API key (`AIza...`) for `/api/ai-search` (optional; falls back to keyword search if missing/invalid).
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
   - `FRONTEND_URL`: `https://<your-vercel-app>.vercel.app`
6. On startup, `main.py` automatically creates tables and seeds sample data if the database is empty.

### 2. Deploy Frontend on Vercel
1. Import the same GitHub repo on Vercel.
2. Set **Root Directory** to `frontend`.
3. Add **Environment Variable**:
   - `NEXT_PUBLIC_API_URL`: `https://<your-render-backend>.onrender.com`
4. Click **Deploy**.
