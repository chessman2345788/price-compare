from datetime import datetime, timedelta, timezone

from models import Platform, Product, ProductPrice, SessionLocal, init_db
from scraper import fetch_mock_data


def seed_database(force: bool = False):
    """Populate the database with sample platforms, products, and prices."""
    init_db()
    db = SessionLocal()
    try:
        if db.query(Product).count() > 0:
            if not force:
                return
            db.query(ProductPrice).delete()
            db.query(Product).delete()
            db.query(Platform).delete()
            db.commit()

        now = datetime.now(timezone.utc)
        rows = fetch_mock_data()

        platforms_by_name = {}
        products_by_name = {}

        for row in rows:
            platform_name = row["platform"]
            if platform_name not in platforms_by_name:
                platform = Platform(name=platform_name)
                db.add(platform)
                db.flush()
                platforms_by_name[platform_name] = platform

            product_name = row["name"]
            if product_name not in products_by_name:
                product = Product(name=product_name, image_url=row["image_url"])
                db.add(product)
                db.flush()
                products_by_name[product_name] = product

            price_entry = ProductPrice(
                product_id=products_by_name[product_name].id,
                platform_id=platforms_by_name[platform_name].id,
                price=row["price"],
                mrp=row["mrp"],
                in_stock=row["in_stock"],
                last_updated=now - timedelta(minutes=row["minutes_ago"]),
            )
            db.add(price_entry)

        db.commit()
        print(f"Seeded {len(platforms_by_name)} platforms, {len(products_by_name)} products, and {len(rows)} prices.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database(force=True)
