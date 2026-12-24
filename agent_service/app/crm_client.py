import os
from datetime import datetime
from decimal import Decimal
from types import TracebackType
from typing import Any, Self
from urllib.parse import quote

import httpx
from pydantic import BaseModel, ConfigDict


class CRMError(Exception):
    """Base class for every error raised by CRMClient."""


class CRMNotFoundError(CRMError):
    """CRM answered 404: unknown SKU or order id."""


class CRMConflictError(CRMError):
    """CRM answered 409: not enough stock for the requested quantity."""


class CRMServerError(CRMError):
    """CRM answered with a 5xx status."""


class CRMTimeoutError(CRMError):
    """CRM did not answer within the configured timeouts."""


class CRMUnavailableError(CRMError):
    """CRM could not be reached at all (DNS failure, refused or reset connection)."""


class CRMProduct(BaseModel):
    # Mirrors crm-service ProductResponse; frozen so agent tools cannot mutate shared results.
    model_config = ConfigDict(frozen=True)

    sku: str
    name: str
    category: str
    price: Decimal
    stock: int


class CRMOrder(BaseModel):
    # Mirrors crm-service OrderResponse. Field names must match the JSON keys exactly, because
    # model_validate maps them by name; a renamed key here would fail validation at runtime.
    model_config = ConfigDict(frozen=True)

    id: int
    sku: str
    quantity: int
    customer_name: str
    total_price: Decimal
    status: str
    created_at: datetime


# Total budget per request is 5 s; connect gets a tighter 2 s so a dead host fails fast.
DEFAULT_TIMEOUT = httpx.Timeout(5.0, connect=2.0)


def build_crm_base_url() -> str:
    # Same contract as docker-compose: CRM_SERVICE_URL = http://CRM_SERVICE_HOST:CRM_SERVICE_PORT.
    host = os.environ["CRM_SERVICE_HOST"]
    port = os.environ["CRM_SERVICE_PORT"]
    return f"http://{host}:{port}"


class CRMClient:
    def __init__(
        self,
        base_url: str,
        *,
        timeout: httpx.Timeout = DEFAULT_TIMEOUT,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        # transport is injectable so tests can use httpx.MockTransport without a running CRM.
        # AsyncClient keeps a connection pool, so one CRMClient should live for the whole process, not per request.
        self._http = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout,
            transport=transport,
        )

    @classmethod
    def from_env(cls, *, transport: httpx.AsyncBaseTransport | None = None) -> Self:
        # Env is read here (called from lifespan), not at import, so tests can set CRM_SERVICE_* before building the client.
        return cls(build_crm_base_url(), transport=transport)

    async def aclose(self) -> None:
        # Closes the pooled connections; the client cannot be used afterwards.
        await self._http.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def search_products(
        self,
        query: str,
        category: str | None = None,
        limit: int = 10,
    ) -> list[CRMProduct]:
        # category is sent only when set: an empty ?category= makes crm-service filter on "" and return nothing.
        params: dict[str, str | int] = {"query": query, "limit": limit}
        if category is not None:
            params["category"] = category
        data = await self._request("GET", "/products/search", params=params)
        return [CRMProduct.model_validate(item) for item in data]

    async def get_product_price(self, sku: str) -> Decimal:
        # quote() keeps reserved characters in the SKU from changing the URL path (e.g. "/" or "?" in user input).
        data = await self._request("GET", f"/products/{quote(sku, safe='')}")
        return CRMProduct.model_validate(data).price

    async def create_order(self, sku: str, quantity: int, customer_name: str) -> CRMOrder:
        # No automatic retry here: POST /orders is not idempotent yet, so a retry after a timeout could reserve stock twice. Phase 4 adds an Idempotency-Key.
        payload = {"sku": sku, "quantity": quantity, "customer_name": customer_name}
        data = await self._request("POST", "/orders", json=payload)
        return CRMOrder.model_validate(data)

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        # TimeoutException is a subclass of TransportError, so it must be caught first.
        try:
            response = await self._http.request(method, path, **kwargs)
        except httpx.TimeoutException as exc:
            raise CRMTimeoutError(f"CRM {method} {path} timed out") from exc
        except httpx.TransportError as exc:
            raise CRMUnavailableError(f"CRM {method} {path} is unreachable") from exc
        self._raise_for_status(response, method, path)
        # A non-JSON body makes response.json() raise ValueError; it is not wrapped in CRMError yet (see TODO.md).
        return response.json()

    @staticmethod
    def _raise_for_status(response: httpx.Response, method: str, path: str) -> None:
        status_code = response.status_code
        if status_code < 400:
            return
        detail = f"CRM {method} {path} answered {status_code}"
        if status_code == 404:
            raise CRMNotFoundError(detail)
        if status_code == 409:
            raise CRMConflictError(detail)
        if status_code >= 500:
            raise CRMServerError(detail)
        # Other 4xx (e.g. 422) mean our request was malformed, which is a bug on our side, not a business outcome.
        raise CRMError(detail)

