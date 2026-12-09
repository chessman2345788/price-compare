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
├── README.md                  # Architecture, setup, API docs, and deployment guide
├── EXPLANATION.md             # Interview-ready walkthrough and Q&A
├── .gitignore                 # Excludes .env, SQLite DB, node_modules, __pycache__, .next
├── backend/
│   ├── main.py                # FastAPI app, CORS, search logic, and all API routes
│   ├── models.py              # SQLAlchemy engine, session helper, and 3 table models
│   ├── seed.py                # Populates 3 platforms, 10 products, and sample prices
│   ├── ai_search.py           # Converts natural-language query to validated filters + fallback
│   ├── scraper.py             # Mock catalog feed + permitted real-scraping example
│   ├── requirements.txt       # Python dependencies for FastAPI, SQLAlchemy, and requests
│   └── .env.example           # Sample backend environment variables
└── frontend/
    ├── app/
    │   ├── page.js            # Main UI with search, Smart search toggle, filters, and sort
    │   ├── layout.js          # Root Next.js layout and page metadata
    │   └── globals.css        # Tailwind CSS entry point
    ├── components/
    │   └── ProductCard.js     # Product card showing per-platform prices and Best price badge
    ├── package.json           # Frontend scripts and Next.js / Tailwind dependencies
    ├── postcss.config.mjs     # PostCSS config for Tailwind v4
    └── .env.example           # Sample frontend environment variable (NEXT_PUBLIC_API_URL)
```

## Database Schema

- `platforms(id, name)` — stores unique quick-commerce platforms (`Blinkit`, `Zepto`, `Instamart`).
- `products(id, name, image_url)` — stores normalized catalog items.
- `product_prices(id, product_id, platform_id, price, mrp, in_stock, last_updated)` — stores per-platform pricing and stock snapshots.
- **Discount %** is calculated dynamically from `price` and `mrp` rather than stored, preventing stale derived columns.

## API Endpoints

- `GET /` — Health check (`{"status": "ok"}`).
- `GET /api/products?q=&platform=&sort=price_asc|price_desc&in_stock=&max_price=`
  - Returns matching products with platform price rows, calculated `discount_percent`, `in_stock`, `last_updated`, `lowest_price`, and `best_platform` (lowest **in-stock** price).
- `POST /api/ai-search` — Body: `{"query": "cheap cooking oil under 150", "platform": null, "in_stock": null}`
  - Parses natural language into `{keyword, max_price, sort, in_stock_only}`, validates with Pydantic, and calls the same `search_products()` function as `/api/products`.

## AI Search Flow

1. User enables **✨ Smart search** and submits `"cheap cooking oil under 150"`.
2. `ai_search.py` sends the query to Gemini (`gemini-2.5-flash`) requesting structured JSON.
3. Response JSON is validated against `SearchFilters` (Pydantic).
4. `main.py` passes the validated filters into `search_products(...)` — the exact same query engine used by `GET /api/products`.
5. If `AI_API_KEY` is missing, invalid, or times out, `ai_search.py` falls back cleanly to a normal keyword search (`keyword = query`).

## How Real Scraping Would Work

- **Permitted sources only:** Use official partner APIs or public catalog feeds allowed by `robots.txt` and platform Terms of Service (never bypass CAPTCHAs or anti-bot walls).
- **Resilience:** `scraper.py` demonstrates `requests.get(..., timeout=5)`, retry/backoff on `429` rate limits, JSON validation, and pagination loops.
- **Scheduled refresh:** Run a cron job (e.g., every 15–30 minutes via Render Cron Jobs) to refresh `product_prices` and `last_updated`.
- **Product matching:** Normalize product titles to lowercase and standardize units (`"500 ml"` -> `"500ml"`) so identical items across platforms map to one `products` row.

## Environment Variables

### Backend (`backend/.env`)
- `DATABASE_URL` — Defaults to `sqlite:///./prices.db`. Set to a PostgreSQL URL in production.
- `AI_API_KEY` — Gemini API key for `/api/ai-search` (optional; falls back to keyword search if missing).
- `FRONTEND_URL` — Allowed CORS origin(s), e.g., `http://localhost:3000` or your Vercel URL.

### Frontend (`frontend/.env.local`)
- `NEXT_PUBLIC_API_URL` — Backend base URL (e.g., `http://localhost:8000` locally or your Render URL in production).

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

### 1. Push to GitHub
```bash
git remote add origin https://github.com/<your-username>/price-compare.git
git branch -M main
git push -u origin main
```

### 2. Deploy Backend on Render
1. Create a new **Web Service** on Render connected to your GitHub repo.
2. Set **Root Directory** to `backend`.
3. **Build Command:** `pip install -r requirements.txt` (if using PostgreSQL, also add `psycopg2-binary` to `requirements.txt`).
4. **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Add **Environment Variables**:
   - `AI_API_KEY`: `<your-gemini-api-key>`
   - `FRONTEND_URL`: `https://<your-vercel-app>.vercel.app`
   - `DATABASE_URL`: `sqlite:///./prices.db` (or your Render PostgreSQL External/Internal URL)
6. Note: `main.py` automatically creates tables and seeds sample data on startup if the database is empty.

### 3. Deploy Frontend on Vercel
1. Import the same GitHub repo on Vercel.
2. Set **Root Directory** to `frontend`.
3. Add **Environment Variable**:
   - `NEXT_PUBLIC_API_URL`: `https://<your-render-backend>.onrender.com`
4. Click **Deploy**.
