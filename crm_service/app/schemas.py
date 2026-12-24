from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    # Literal pins the only allowed values, so the response schema documents them in OpenAPI.
    status: Literal["ok"]
    database: Literal["ok"]


class ProductResponse(BaseModel):
    # from_attributes lets Pydantic read attributes of an ORM object (Product) by name.
    # Without it, Pydantic accepts only dicts and would reject the SQLAlchemy instance.
    model_config = ConfigDict(from_attributes=True)

    sku: str
    name: str
    category: str
    # Decimal keeps money exact; float would store 0.1-style binary rounding errors.
    # Pydantic v2 serializes Decimal to a JSON string, so precision survives the wire.
    price: Decimal
    stock: int


class OrderCreateRequest(BaseModel):
    # str_strip_whitespace trims spaces before length checks run, so "  NKE  " is not rejected.
    model_config = ConfigDict(str_strip_whitespace=True)

    # Limits mirror the DB columns (sku String(20), customer_name String(100)).
    # Validating here returns 422 before the query runs, instead of a DB error on overflow.
    sku: str = Field(min_length=1, max_length=20)
    # gt=0 matches the CHECK constraint on orders.quantity; this is the first line of defense.
    quantity: int = Field(gt=0)
    customer_name: str = Field(min_length=1, max_length=100)


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    quantity: int
    customer_name: str
    total_price: Decimal
    status: str
    # Timezone-aware datetime: the DB column is DateTime(timezone=True).
    created_at: datetime
