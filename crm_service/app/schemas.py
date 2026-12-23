from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: Literal["ok"]
    database: Literal["ok"]


class ProductResponse(BaseModel):
    # from_attributes lets Pydantic read ORM objects (Product) directly.
    model_config = ConfigDict(from_attributes=True)

    sku: str
    name: str
    category: str
    price: Decimal
    stock: int


class OrderCreateRequest(BaseModel):
    # str_strip_whitespace removes leading/trailing spaces before validation.
    model_config = ConfigDict(str_strip_whitespace=True)

    sku: str = Field(min_length=1, max_length=20)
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
    created_at: datetime
