from sqlalchemy import ColumnElement, exists, func, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Product

WORD_SIMILARITY_THRESHOLD = 0.4
MAX_TYPO_DISTANCE = 2
MIN_TYPO_QUERY_LENGTH = 4


async def get_product_by_sku(session: AsyncSession, sku: str) -> Product | None:
    stmt = select(Product).where(Product.sku == sku)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


def _fuzzy_name_match(lowered: str, similarity: ColumnElement[float]) -> ColumnElement[bool]:
    # Whole-phrase match: the query appears as a word-extent inside the name (pg_trgm).
    # Typo match: at least one name word is within a small Levenshtein distance (fuzzystrmatch).
    # SKU match: the query is a substring of the article code.
    conditions: list[ColumnElement[bool]] = [
        similarity >= WORD_SIMILARITY_THRESHOLD,
        Product.sku.ilike(f"%{lowered}%"),
    ]
    # Short queries (e.g. "nb") match too many words within distance 2, so typos are checked only for longer ones.
    if len(lowered) >= MIN_TYPO_QUERY_LENGTH:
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
    stmt = stmt.order_by(similarity.desc(), Product.sku).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())
