from sqlalchemy import ColumnElement, exists, func, literal, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Order, Product


# Domain errors carry no HTTP meaning: the repository raises them, and main.py maps them to 404/409.
# This keeps the data layer reusable (e.g. by agent_service through a future adapter).
class ProductNotFoundError(Exception):
    pass


class InsufficientStockError(Exception):
    pass

# Thresholds for fuzzy search. Tune them with real queries, not in isolation.
# word_similarity is in [0, 1]; 0.4 accepts a query that matches a whole word-extent of the name.
WORD_SIMILARITY_THRESHOLD = 0.4
# Levenshtein distance: 2 means up to two edits (insert, delete, substitute) for a typo like "Nkie".
MAX_TYPO_DISTANCE = 2
# Distance 2 on a 2-3 letter query matches almost any short word, so typo checks start at 4 chars.
MIN_TYPO_QUERY_LENGTH = 4


def normalize_sku(sku: str) -> str:
    # SKUs are stored uppercase (see seed.py), so every lookup and insert normalizes the same way.
    return sku.strip().upper()


async def get_product_by_sku(session: AsyncSession, sku: str) -> Product | None:
    stmt = select(Product).where(Product.sku == normalize_sku(sku))
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


def _fuzzy_name_match(lowered: str, similarity: ColumnElement[float]) -> ColumnElement[bool]:
    # Whole-phrase match: the query appears as a word-extent inside the name (pg_trgm).
    # Typo match: at least one name word is within a small Levenshtein distance (fuzzystrmatch).
    # SKU match: the query is a substring of the article code.
    conditions: list[ColumnElement[bool]] = [
        similarity >= WORD_SIMILARITY_THRESHOLD,
        # ILIKE with %...% is a substring scan: it cannot use the B-tree index on sku.
        # Acceptable for a 20-row catalog; at scale this needs a trigram index on sku.
        Product.sku.ilike(f"%{lowered}%"),
    ]
    # Short queries (e.g. "nb") match too many words within distance 2, so typos are checked only for longer ones.
    if len(lowered) >= MIN_TYPO_QUERY_LENGTH:
        # regexp_split_to_table is a set-returning function: it yields one row per name word.
        # table_valued + render_derived turn it into a derived table the correlated EXISTS can scan.
        name_words = func.regexp_split_to_table(func.lower(Product.name), r"\s+").table_valued("word").render_derived()
        conditions.append(
            exists(
                select(literal(1))
                .select_from(name_words)
                .where(func.levenshtein(lowered, name_words.c.word) <= MAX_TYPO_DISTANCE)
            )
        )
    return or_(*conditions)


async def search_products(
    session: AsyncSession,
    query: str,
    category: str | None = None,
    limit: int = 10,
) -> list[Product]:
    lowered = query.strip().lower()
    similarity = func.word_similarity(lowered, func.lower(Product.name))
    stmt = select(Product).where(_fuzzy_name_match(lowered, similarity))
    if category is not None:
        stmt = stmt.where(Product.category == category)
    # Best match first; sku is a stable tie-breaker so equal scores keep the same order between calls.
    stmt = stmt.order_by(similarity.desc(), Product.sku).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def list_products(
    session: AsyncSession,
    category: str | None = None,
    in_stock_only: bool = False,
    limit: int = 10,
    offset: int = 0,
) -> list[Product]:
    stmt = select(Product)
    if category is not None:
        stmt = stmt.where(Product.category == category)
    if in_stock_only:
        stmt = stmt.where(Product.stock > 0)
    # OFFSET pagination rescans skipped rows; fine for a small catalog, keyset pagination scales better.
    # Ordering by a unique column (sku) is required, otherwise pages can overlap or skip rows.
    stmt = stmt.order_by(Product.sku).limit(limit).offset(offset)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def create_order(
    session: AsyncSession,
    sku: str,
    quantity: int,
    customer_name: str,
) -> Order:
    sku = normalize_sku(sku)
    # Atomic check-and-decrement: the row lock taken by UPDATE serializes concurrent orders.
    reserved = await session.execute(
        update(Product)
        .where(Product.sku == sku, Product.stock >= quantity)
        .values(stock=Product.stock - quantity)
        .returning(Product.price)
    )
    row = reserved.first()
    if row is None:
        # No row updated: either the SKU does not exist or stock is too low.
        if await get_product_by_sku(session, sku) is None:
            raise ProductNotFoundError(sku)
        raise InsufficientStockError(sku)

    order = Order(
        sku=sku,
        quantity=quantity,
        customer_name=customer_name,
        # The price is read from the same UPDATE, so the total matches the price at reservation time.
        total_price=row.price * quantity,
        status="reserved",
    )
    session.add(order)
    # flush assigns order.id inside the same transaction; commit is the caller's job.
    await session.flush()
    return order


async def get_order_by_id(session: AsyncSession, order_id: int) -> Order | None:
    # Primary-key lookup: the query returns at most one row, so scalar_one_or_none is safe.
    stmt = select(Order).where(Order.id == order_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()
