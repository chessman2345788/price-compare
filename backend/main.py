import os
from contextlib import asynccontextmanager
from datetime import timezone
from typing import Literal, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from ai_search import parse_search_query
from models import Product, ProductPrice, get_db
from scraper import refresh_prices
from seed import seed_database

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_database()
    yield


app = FastAPI(title="Quick-Commerce Price Comparison API", lifespan=lifespan)

frontend_url = os.getenv("FRONTEND_URL", "")
allowed_origins = [u.strip().rstrip("/") for u in frontend_url.split(",") if u.strip()] or ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


def calculate_discount(price: float, mrp: float) -> int:
    if mrp <= 0 or price >= mrp:
        return 0
    return round(((mrp - price) / mrp) * 100)


def search_products(
    db: Session,
    q: Optional[str] = None,
    platform: Optional[str] = None,
    sort: Optional[Literal["price_asc", "price_desc"]] = None,
    in_stock: Optional[bool] = None,
    max_price: Optional[float] = None,
):
    products = (
        db.query(Product)
        .options(joinedload(Product.prices).joinedload(ProductPrice.platform))
        .all()
    )

    tokens = q.strip().lower().split() if q and q.strip() else []
    platform_filter = platform.strip().lower() if platform and platform.strip() else None

    results = []
    for product in products:
        if tokens and not all(tok in product.name.lower() for tok in tokens):
            continue

        price_rows = []
        for entry in product.prices:
            if platform_filter and entry.platform.name.lower() != platform_filter:
                continue
            if in_stock is True and not entry.in_stock:
                continue

            last_updated = entry.last_updated
            if last_updated.tzinfo is None:
                last_updated = last_updated.replace(tzinfo=timezone.utc)

            price_rows.append({
                "platform": entry.platform.name,
                "delivery_minutes": entry.platform.delivery_minutes,
                "delivery_fee": entry.platform.delivery_fee,
                "price": entry.price,
                "mrp": entry.mrp,
                "discount_percent": calculate_discount(entry.price, entry.mrp),
                "in_stock": entry.in_stock,
                "last_updated": last_updated.isoformat(),
            })

        if not price_rows:
            continue

        if max_price is not None:
            has_affordable_option = any(
                p["in_stock"] and p["price"] <= max_price for p in price_rows
            )
            if not has_affordable_option:
                continue

        # Sort platform rows inside each card by price for easier comparison
        price_rows.sort(key=lambda p: (not p["in_stock"], p["price"]))

        in_stock_rows = [p for p in price_rows if p["in_stock"]]
        best_row = min(in_stock_rows, key=lambda p: p["price"]) if in_stock_rows else None
        fastest_row = min(in_stock_rows, key=lambda p: p["delivery_minutes"]) if in_stock_rows else None
        highest_price = max(p["price"] for p in in_stock_rows) if in_stock_rows else None
        savings = (
            round(highest_price - best_row["price"], 2)
            if best_row is not None and highest_price is not None
            else 0
        )

        results.append({
            "id": product.id,
            "name": product.name,
            "image_url": product.image_url,
            "lowest_price": best_row["price"] if best_row else None,
            "best_platform": best_row["platform"] if best_row else None,
            "fastest_minutes": fastest_row["delivery_minutes"] if fastest_row else None,
            "savings": savings,
            "prices": price_rows,
        })

    if sort == "price_asc":
        results.sort(
            key=lambda item: (
                item["lowest_price"] is None,
                item["lowest_price"] if item["lowest_price"] is not None else float("inf"),
            )
        )
    elif sort == "price_desc":
        results.sort(
            key=lambda item: (
                item["lowest_price"] is None,
                -(item["lowest_price"] if item["lowest_price"] is not None else 0),
            )
        )

    return results


@app.get("/")
def health_check():
    return {"status": "ok"}


@app.get("/api/products")
def get_products(
    q: Optional[str] = Query(default=None, max_length=100),
    platform: Optional[str] = Query(default=None, max_length=50),
    sort: Optional[Literal["price_asc", "price_desc"]] = Query(default=None),
    in_stock: Optional[bool] = Query(default=None),
    max_price: Optional[float] = Query(default=None, gt=0),
    db: Session = Depends(get_db),
):
    try:
        items = search_products(
            db=db,
            q=q,
            platform=platform,
            sort=sort,
            in_stock=in_stock,
            max_price=max_price,
        )
        return {"products": items, "count": len(items)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch products: {exc}")


class AISearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=200)
    platform: Optional[str] = Field(default=None, max_length=50)
    in_stock: Optional[bool] = None


@app.post("/api/ai-search")
def ai_search(payload: AISearchRequest, db: Session = Depends(get_db)):
    query_text = payload.query.strip()
    if not query_text:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    filters, used_ai = parse_search_query(query_text)
    effective_in_stock = True if (filters.in_stock_only or payload.in_stock) else None

    try:
        items = search_products(
            db=db,
            q=filters.keyword,
            platform=payload.platform,
            sort=filters.sort,
            in_stock=effective_in_stock,
            max_price=filters.max_price,
        )
        return {
            "filters": filters.model_dump(),
            "used_ai": used_ai,
            "products": items,
            "count": len(items),
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"AI search failed: {exc}")


@app.post("/api/refresh")
def refresh_all_prices(db: Session = Depends(get_db)):
    try:
        updated = refresh_prices(db)
        return {"status": "ok", "updated": updated}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to refresh prices: {exc}")
