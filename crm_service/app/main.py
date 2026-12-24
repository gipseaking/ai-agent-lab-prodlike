from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app import repository
from app.db import engine, get_db
from app.models import Order, Product
from app.repository import InsufficientStockError, ProductNotFoundError
from app.schemas import (
    HealthResponse,
    OrderCreateRequest,
    OrderResponse,
    ProductResponse,
)


# Annotated + Depends is FastAPI's dependency injection: FastAPI calls get_db per request
# and passes the session in. Routes never create sessions themselves.
SessionDep = Annotated[AsyncSession, Depends(get_db)]


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    # Code before yield runs on startup, code after it runs on shutdown.
    yield
    # Close pooled connections on shutdown so Postgres sees clean disconnects.
    await engine.dispose()


app = FastAPI(title="crm-service", version="0.1.0", lifespan=lifespan)


@app.get("/health", response_model=HealthResponse)
async def health(session: SessionDep) -> HealthResponse:
    try:
        await session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        # 503 tells load balancers and Docker that the service is up but not ready to serve.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="database unavailable",
        ) from exc
    return HealthResponse(status="ok", database="ok")


@app.get("/products", response_model=list[ProductResponse])
async def list_products(
    session: SessionDep,
    category: str | None = None,
    in_stock_only: bool = False,
    # Query bounds stop a client from asking for an unbounded page (limit=1000000).
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Product]:
    return await repository.list_products(
        session,
        category=category,
        in_stock_only=in_stock_only,
        limit=limit,
        offset=offset,
    )


# Declared before /products/{sku} so that "search" is not captured as a SKU.
# Starlette matches routes in declaration order, and {sku} would match the literal "search".
@app.get("/products/search", response_model=list[ProductResponse])
async def search_products(
    session: SessionDep,
    query: Annotated[str, Query(min_length=1, max_length=100)],
    category: str | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> list[Product]:
    return await repository.search_products(
        session,
        query=query,
        category=category,
        limit=limit,
    )


@app.get("/products/{sku}", response_model=ProductResponse)
async def get_product(sku: str, session: SessionDep) -> Product:
    product = await repository.get_product_by_sku(session, sku)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {sku} not found",
        )
    return product


@app.post(
    "/orders",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_order(payload: OrderCreateRequest, session: SessionDep) -> Order:
    try:
        order = await repository.create_order(
            session,
            sku=payload.sku,
            quantity=payload.quantity,
            customer_name=payload.customer_name,
        )
    except ProductNotFoundError as exc:
        # Rollback discards the transaction the repository started, so no partial write survives.
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {repository.normalize_sku(payload.sku)} not found",
        ) from exc
    except InsufficientStockError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Insufficient stock for {repository.normalize_sku(payload.sku)}",
        ) from exc

    # Commit is done here, not in the repository, so one request = one transaction boundary.
    await session.commit()
    # created_at is filled by the DB server default; reload it to avoid lazy-loading in async code.
    await session.refresh(order)
    return order


@app.get("/orders/{order_id}", response_model=OrderResponse)
async def get_order(order_id: int, session: SessionDep) -> Order:
    order = await repository.get_order_by_id(session, order_id)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order {order_id} not found",
        )
    return order
