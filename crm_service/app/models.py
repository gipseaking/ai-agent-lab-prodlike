# ORM models for crm_service (database: crm-db). These classes describe tables;
# the real schema is created by Alembic migrations, not by Base.metadata.create_all().
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, Numeric, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


# Declarative base: a registry that collects each subclass's table definition into Base.metadata.
# Alembic's env.py reads this metadata to autogenerate migrations.
class Base(DeclarativeBase):
    pass


class Product(Base):
    __tablename__ = "products"

    # The SKU is a natural key used by the API and the agent, so it is the primary key
    # instead of a surrogate integer id. String(20) limits the length in the DB as well as in Python.
    sku: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # Indexed because catalog browsing filters by category (WHERE category = ...).
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    # Numeric(10, 2), not float: binary floats cannot represent 0.1 exactly, so sums of money drift.
    # Numeric stores exact decimals with up to 8 digits before the point and 2 after it.
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    # default=0 is applied by SQLAlchemy at INSERT time (Python side). A raw SQL INSERT skips it,
    # which is why the DB-level rules below matter too.
    stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (
        # CHECK constraints are enforced by Postgres for every writer, including raw SQL and buggy code.
        # This is the last line of defense that keeps stock from going negative.
        CheckConstraint("stock >= 0", name="ck_products_stock_non_negative"),
        CheckConstraint("price >= 0", name="ck_products_price_non_negative"),
        # GIN index with the gin_trgm_ops operator class (from pg_trgm) splits names into 3-character trigrams.
        # This lets the planner use the index for LIKE '%...%' and for the trigram operator <% (behind word_similarity).
        # The plain word_similarity() function call alone would still scan the table.
        Index(
            "ix_products_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
    )


class Order(Base):
    __tablename__ = "orders"

    # Surrogate key: orders have no natural unique key, and the DB assigns the id on INSERT.
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Indexed for lookups of orders by SKU.
    sku: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    customer_name: Mapped[str] = mapped_column(String(100), nullable=False)
    # The price is copied into the order at purchase time, so later changes to products.price do not alter past orders.
    total_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    # default="reserved" is a Python-side default: the value is set only when the ORM inserts the row.
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="reserved")
    # server_default=func.now() makes the DB clock fill the timestamp, so it does not depend on app server clocks.
    # timezone=True stores an absolute point in time (timestamptz), which avoids ambiguity across time zones.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_orders_quantity_positive"),
    )