import os
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent, ModelRetry, RunContext

from app.crm_client import (
    CRMClient,
    CRMConflictError,
    CRMNotFoundError,
    CRMOrder,
    CRMProduct,
)

# Categories are fixed in the crm-service seed data (crm_service/seed.py).
# A Literal turns them into a JSON-schema enum, so the model cannot send "shoe" and get silent empty results.
ProductCategory = Literal["shoes", "apparel", "accessories"]


@dataclass
class AgentDeps:
    # Injected per request, so tools never build their own HTTP client or read session state globally.
    crm: CRMClient
    session_id: str


class AgentReply(BaseModel):
    # Structured output: PydanticAI validates the model's answer against this schema and retries on mismatch.
    reply: str = Field(description="Answer to the customer, in the customer's language.")
    matched_products: list[str] = Field(
        default_factory=list,
        description="SKUs of the products mentioned in the reply.",
    )


# The prompt only steers the model. Hard guarantees (stock, duplicate orders) are enforced by crm-service, never by this text.
SYSTEM_PROMPT = (
    "You are the sales assistant of a shoe store. "
    "Use the tools to look up products, prices, and to place orders. "
    "Never invent prices, stock, SKUs, or discounts: take them only from tool results. "
    "Before calling create_order, make sure you know the SKU, the quantity, and the customer's name, "
    "and that the customer has explicitly confirmed placing the order. "
    "Reply in the customer's language and include exact SKUs and prices when mentioning products."
)


async def search_products(
    ctx: RunContext[AgentDeps],
    query: str,
    category: ProductCategory | None = None,
) -> list[CRMProduct]:
    """Fuzzy-search the catalog by product name, typo, or SKU fragment.

    Args:
        query: Words from the customer, e.g. "Nike" or "Nkie".
        category: Optional category filter: "shoes", "apparel", or "accessories".

    If you are unsure of the category, omit it. If a search with `category` returns no results, retry without `category`.
    """
    # A wrong guessed category would hide valid products, so the model is told it can drop the filter.
    return await ctx.deps.crm.search_products(query, category=category)


async def get_product_price(ctx: RunContext[AgentDeps], sku: str) -> Decimal:
    """Return the current price of a product by its exact SKU.

    Args:
        sku: Exact product SKU, e.g. "NKE-001". Use search_products first if the exact SKU is unknown.

    The returned Decimal is the current authoritative price to cite in the reply.
    """
    try:
        return await ctx.deps.crm.get_product_price(sku)
    except CRMNotFoundError as exc:
        # ModelRetry is not shown to the customer: it is sent back to the LLM as a tool error,
        # so the model can correct the SKU on its next step instead of the whole request failing.
        raise ModelRetry(f"No product with SKU {sku!r}. Use search_products to find the correct SKU.") from exc


async def create_order(
    ctx: RunContext[AgentDeps],
    sku: str,
    quantity: int,
    customer_name: str,
) -> CRMOrder:
    """Place an order and reserve stock. Call ONLY after you have the exact SKU, quantity, and customer name, AND the customer has explicitly confirmed they want to buy (do not call on price inquiries or tentative questions).

    Args:
        sku: Exact product SKU.
        quantity: Number of pairs, must be at least 1.
        customer_name: Name the customer gave for the order.
    """
    try:
        return await ctx.deps.crm.create_order(sku, quantity, customer_name)
    except CRMNotFoundError as exc:
        raise ModelRetry(f"No product with SKU {sku!r}. Use search_products to find the correct SKU.") from exc
    except CRMConflictError as exc:
        # Conflict means nothing was reserved, so retrying the same order would only repeat the failure.
        raise ModelRetry(
            f"Not enough stock for {quantity} pcs of {sku!r}. Tell the customer and offer a smaller quantity; do not retry the same order."
        ) from exc


# Names of our business tools. PydanticAI adds an internal output tool ("final_result") that is not one of them.
TOOL_NAMES: frozenset[str] = frozenset({"search_products", "get_product_price", "create_order"})


def build_agent() -> Agent[AgentDeps, AgentReply]:
    # AGENT_MODEL is read here, not at import time, so importing this module never raises KeyError.
    # The model is a "provider:model_name" string, so switching providers needs no code change.
    agent: Agent[AgentDeps, AgentReply] = Agent(
        os.environ["AGENT_MODEL"],
        deps_type=AgentDeps,
        output_type=AgentReply,
        system_prompt=SYSTEM_PROMPT,
        # Separate retry budgets: tool errors (wrong SKU) and output validation errors.
        # Both are bounded, so a confused model cannot loop forever and burn tokens.
        retries={"tools": 2, "output": 2},
    )
    agent.tool(search_products)
    agent.tool(get_product_price)
    agent.tool(create_order)
    return agent


@lru_cache(maxsize=1)
def get_agent() -> Agent[AgentDeps, AgentReply]:
    # One agent per process: built on first use, then reused by every request.
    # The Agent holds only configuration, no per-request state (that lives in AgentDeps), so sharing it is safe.
    return build_agent()

