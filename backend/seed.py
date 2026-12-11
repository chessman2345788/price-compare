from datetime import datetime, timedelta, timezone

from models import Base, Platform, Product, ProductPrice, SessionLocal, engine, init_db

PLATFORMS = {
    "Blinkit": {"delivery_minutes": 10, "delivery_fee": 15},
    "Zepto": {"delivery_minutes": 8, "delivery_fee": 19},
    "Instamart": {"delivery_minutes": 15, "delivery_fee": 10},
}

SEED_ITEMS = [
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


def seed_database(force: bool = False):
    """Populate the database with sample platforms, products, and prices."""
    if force:
        Base.metadata.drop_all(bind=engine)
    init_db()

    db = SessionLocal()
    try:
        # Single lightweight row check before seeding on startup
        if db.query(Product.id).first() is not None:
            return

        now = datetime.now(timezone.utc)
        platforms_by_name = {}
        products_by_name = {}

        for name, meta in PLATFORMS.items():
            platform = Platform(
                name=name,
                delivery_minutes=meta["delivery_minutes"],
                delivery_fee=meta["delivery_fee"],
            )
            db.add(platform)
            db.flush()
            platforms_by_name[name] = platform

        for row in SEED_ITEMS:
            product_name = row["name"]
            if product_name not in products_by_name:
                product = Product(name=product_name, image_url=row["image_url"])
                db.add(product)
                db.flush()
                products_by_name[product_name] = product

            db.add(
                ProductPrice(
                    product_id=products_by_name[product_name].id,
                    platform_id=platforms_by_name[row["platform"]].id,
                    price=row["price"],
                    mrp=row["mrp"],
                    in_stock=row["in_stock"],
                    last_updated=now - timedelta(minutes=row["minutes_ago"]),
                )
            )

        db.commit()
        print(f"Seeded {len(platforms_by_name)} platforms, {len(products_by_name)} products, and {len(SEED_ITEMS)} prices.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database(force=True)
