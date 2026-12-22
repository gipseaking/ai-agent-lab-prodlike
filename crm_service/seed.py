import asyncio
from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert

from app.db import AsyncSessionLocal, engine
from app.models import Product

SEED_PRODUCTS: list[dict[str, object]] = [
    {"sku": "NKE-AM-001", "name": "Nike Air Max", "category": "shoes", "price": Decimal("129.99"), "stock": 15},
    {"sku": "ADS-GZL-001", "name": "Adidas Gazelle", "category": "shoes", "price": Decimal("109.00"), "stock": 10},
    {"sku": "NKE-RH-001", "name": "Nike Running Hoodie", "category": "apparel", "price": Decimal("69.50"), "stock": 20},
    {"sku": "NB-574-001", "name": "New Balance 574", "category": "shoes", "price": Decimal("99.99"), "stock": 8},
    {"sku": "NKE-PG-001", "name": "Nike Pegasus 41", "category": "shoes", "price": Decimal("139.99"), "stock": 12},
    {"sku": "ADS-UB-001", "name": "Adidas Ultraboost Light", "category": "shoes", "price": Decimal("189.00"), "stock": 6},
    {"sku": "ASC-GLX-001", "name": "Asics Gel-Nimbus 26", "category": "shoes", "price": Decimal("159.00"), "stock": 9},
    {"sku": "PUM-SKD-001", "name": "Puma Suede Classic", "category": "shoes", "price": Decimal("79.99"), "stock": 18},
    {"sku": "NKE-TEE-001", "name": "Nike Dri-FIT Training Tee", "category": "apparel", "price": Decimal("34.99"), "stock": 40},
    {"sku": "ADS-TRK-001", "name": "Adidas Essentials Track Pants", "category": "apparel", "price": Decimal("59.99"), "stock": 25},
    {"sku": "UA-HDY-001", "name": "Under Armour Rival Fleece Hoodie", "category": "apparel", "price": Decimal("64.99"), "stock": 14},
    {"sku": "NB-JKT-001", "name": "New Balance Windbreaker Jacket", "category": "apparel", "price": Decimal("89.00"), "stock": 7},
    {"sku": "LCS-SHR-001", "name": "Lacoste Classic Polo Shirt", "category": "apparel", "price": Decimal("95.00"), "stock": 22},
    {"sku": "NKE-SCK-001", "name": "Nike Everyday Crew Socks 3-Pack", "category": "accessories", "price": Decimal("19.99"), "stock": 60},
    {"sku": "ADS-CAP-001", "name": "Adidas Logo Baseball Cap", "category": "accessories", "price": Decimal("24.50"), "stock": 30},
    {"sku": "NKE-BKP-001", "name": "Nike Heritage Backpack", "category": "accessories", "price": Decimal("74.99"), "stock": 16},
    {"sku": "PUM-BLT-001", "name": "Puma Leather Belt", "category": "accessories", "price": Decimal("29.00"), "stock": 0},
    {"sku": "NB-BAG-001", "name": "New Balance Gym Duffel Bag", "category": "accessories", "price": Decimal("49.99"), "stock": 11},
    {"sku": "NKE-RUN-001", "name": "Nike Dri-FIT Running Shorts", "category": "apparel", "price": Decimal("39.99"), "stock": 33},
    {"sku": "ADS-SOC-001", "name": "Adidas Tiro Football Boots", "category": "shoes", "price": Decimal("119.00"), "stock": 5},
]


async def seed() -> None:
    async with AsyncSessionLocal() as session:
        stmt = insert(Product).values(SEED_PRODUCTS).on_conflict_do_nothing(index_elements=["sku"])
        await session.execute(stmt)
        await session.commit()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
