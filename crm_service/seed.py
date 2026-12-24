# Idempotent seed for the test catalog. Run it after `alembic upgrade head` so the tables exist.
# Safe to run many times: existing SKUs are skipped, so the script never duplicates rows.
import asyncio
from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert

from app.db import AsyncSessionLocal, engine
from app.models import Product

# Prices are Decimal, not float literals such as 129.99. Same money rule as in models.py:
# a float is rounded in binary before it reaches Numeric(10, 2), while Decimal keeps the exact value.
SEED_PRODUCTS: list[dict[str, object]] = [
    {"sku": "NKE-001", "name": "Nike Air Max", "category": "shoes", "price": Decimal("129.99"), "stock": 15},
    {"sku": "ADS-001", "name": "Adidas Gazelle", "category": "shoes", "price": Decimal("109.00"), "stock": 10},
    {"sku": "NKE-002", "name": "Nike Running Hoodie", "category": "apparel", "price": Decimal("69.50"), "stock": 20},
    {"sku": "NB-001", "name": "New Balance 574", "category": "shoes", "price": Decimal("99.99"), "stock": 8},
    {"sku": "NKE-003", "name": "Nike Pegasus 41", "category": "shoes", "price": Decimal("139.99"), "stock": 12},
    {"sku": "ADS-002", "name": "Adidas Ultraboost Light", "category": "shoes", "price": Decimal("189.00"), "stock": 6},
    {"sku": "ASC-001", "name": "Asics Gel-Nimbus 26", "category": "shoes", "price": Decimal("159.00"), "stock": 9},
    {"sku": "PUM-001", "name": "Puma Suede Classic", "category": "shoes", "price": Decimal("79.99"), "stock": 18},
    {"sku": "NKE-004", "name": "Nike Dri-FIT Training Tee", "category": "apparel", "price": Decimal("34.99"), "stock": 40},
    {"sku": "ADS-003", "name": "Adidas Essentials Track Pants", "category": "apparel", "price": Decimal("59.99"), "stock": 25},
    {"sku": "UA-001", "name": "Under Armour Rival Fleece Hoodie", "category": "apparel", "price": Decimal("64.99"), "stock": 14},
    {"sku": "NB-002", "name": "New Balance Windbreaker Jacket", "category": "apparel", "price": Decimal("89.00"), "stock": 7},
    {"sku": "LCS-001", "name": "Lacoste Classic Polo Shirt", "category": "apparel", "price": Decimal("95.00"), "stock": 22},
    {"sku": "NKE-005", "name": "Nike Everyday Crew Socks 3-Pack", "category": "accessories", "price": Decimal("19.99"), "stock": 60},
    {"sku": "ADS-004", "name": "Adidas Logo Baseball Cap", "category": "accessories", "price": Decimal("24.50"), "stock": 30},
    {"sku": "NKE-006", "name": "Nike Heritage Backpack", "category": "accessories", "price": Decimal("74.99"), "stock": 16},
    {"sku": "PUM-002", "name": "Puma Leather Belt", "category": "accessories", "price": Decimal("29.00"), "stock": 0},
    {"sku": "NB-003", "name": "New Balance Gym Duffel Bag", "category": "accessories", "price": Decimal("49.99"), "stock": 11},
    {"sku": "NKE-007", "name": "Nike Dri-FIT Running Shorts", "category": "apparel", "price": Decimal("39.99"), "stock": 33},
    {"sku": "ADS-005", "name": "Adidas Tiro Football Boots", "category": "shoes", "price": Decimal("119.00"), "stock": 5},
]


async def seed() -> None:
    async with AsyncSessionLocal() as session:
        # The dialect-specific insert (postgresql.insert) is required for on_conflict_do_nothing.
        # Passing a list to .values() builds one multi-row INSERT, not one round trip per product.
        # ON CONFLICT (sku) DO NOTHING lets Postgres skip rows whose SKU already exists, which makes the script idempotent.
        # Gotcha: editing a product in SEED_PRODUCTS does NOT update a row that already exists in the DB.
        stmt = insert(Product).values(SEED_PRODUCTS).on_conflict_do_nothing(index_elements=["sku"])
        await session.execute(stmt)
        # The session does not autocommit, so the INSERT is persisted only by this explicit commit.
        await session.commit()
    # Close the pooled connections before asyncio.run ends the event loop, so nothing is left open.
    await engine.dispose()


# Runs only when the file is executed directly (python seed.py), not when it is imported.
if __name__ == "__main__":
    asyncio.run(seed())
