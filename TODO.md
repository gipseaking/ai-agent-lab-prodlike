# TODO — `ai-agent-lab-prodlike` (v2 of `ai-agent-lab`)

## Phase 1: Infrastructure & Data Layer (Database-per-Service)
- [x] ~~Set up monorepo structure: `crm_service/` and `agent_service/`~~
- [x] ~~Configure `docker-compose.yml` with two isolated PostgreSQL 16 (alpine) instances:~~
  - ~~`crm-db` (catalog & orders)~~
  - ~~`agent-db` (conversation sessions & messages)~~
- [x] ~~Define **SQLAlchemy 2.0 (async)** declarative models:~~
  - ~~`crm_service`: `Product`, `Order`~~
  - ~~`agent_service`: `Session`, `Message` (`payload JSONB`, index on `(session_id, id)`)~~
- [x] ~~Set up **Alembic** (async) independently in both `crm_service/` and `agent_service/`~~
- [x] ~~Create initial Alembic migrations:~~
  - ~~`crm_service`: enable `pg_trgm` and `fuzzystrmatch` extensions, create `products` and `orders`~~
  - ~~`agent_service`: create `sessions` and `messages`~~
- [x] ~~Add idempotent `seed.py` for test catalog data (`Nike Air Max`, `Adidas Gazelle`, `Nike Running Hoodie`, `New Balance 574`, etc. — 20 items)~~
- [x] ~~Verify clean startup from scratch in Docker (`alembic upgrade head` + `seed.py`)~~

## Phase 2: Standalone `crm-service` Microservice
- [x] ~~Build `crm_service` FastAPI app foundation (`Dockerfile`, `requirements.txt`, `app/db.py`, `app/schemas.py`, `app/repository.py`, `app/main.py`)~~
- [x] ~~Implement async DB repository methods (`app/repository.py`):~~
  - ~~`search_products(query, category, limit)`: fuzzy SQL search using `pg_trgm` (`word_similarity`) + `fuzzystrmatch` (`levenshtein`) for short typos (`Nkie` vs `New Balance`)~~
  - ~~`get_product_by_sku(sku)`: exact lookup returning `Product | None`~~
  - ~~`list_products(category, in_stock_only, limit, offset)`: catalog browsing (useful for general questions like "what shoes do you have?")~~
  - ~~`create_order(sku, quantity, customer_name)`: atomic `UPDATE ... WHERE stock >= quantity` with rollback on insufficient stock~~
  - ~~`get_order_by_id(order_id)`: order status lookup (optional, for post-purchase questions)~~
- [x] ~~Expose REST endpoints (`app/main.py`) with Pydantic DTO validation (`app/schemas.py`):~~
  - ~~`GET /health` (DB ping check)~~
  - ~~`GET /products` (optional `category`, `in_stock_only`, pagination)~~
  - ~~`GET /products/search` (`query`, optional `category`, `limit`)~~
  - ~~`GET /products/{sku}` (`404` if not found)~~
  - ~~`POST /orders` (`201 Created`, `404` unknown SKU, `409 Conflict` insufficient stock)~~
  - ~~`GET /orders/{order_id}` (`404` if not found)~~
- [x] ~~Add `crm-service` to `docker-compose.yml` with `healthcheck` and `depends_on: crm-db`~~
- [x] ~~Verify `crm-service` endpoints independently via Swagger UI (`/docs`)~~

## Phase 3: `agent-service` (PydanticAI & Persistent Memory)
- [x] ~~Implement async HTTP client `CRMClient` (`agent_service/app/crm_client.py`) using `httpx.AsyncClient` (base URL built from `CRM_SERVICE_HOST` + `CRM_SERVICE_PORT` env vars, explicit timeouts, typed error mapping for `404`/`409`/`5xx`/timeouts):~~
  - ~~`search_products(query, category, limit)` (`limit` added to match the CRM endpoint)~~
  - ~~`get_product_price(sku)`~~
  - ~~`create_order(sku, quantity, customer_name)` (`customer_name` is required by crm-service)~~
- [x] ~~Implement async `SessionStore` (`agent_service/app/session_store.py`) against `agent-db`:~~
  - ~~`get_or_create_session(session_id)`~~
  - ~~`load_history(session_id)` -> deserialized via `ModelMessagesTypeAdapter`~~
  - ~~`append_messages(session_id, messages)` -> persist full `ToolCallPart` / `ToolReturnPart` in `messages.payload` (`JSONB`)~~
- [x] ~~Implement **PydanticAI** agent (`agent_service/app/agent.py`):~~
  - ~~Type hints + docstrings as single source of truth with automatic argument validation~~
  - ~~Built-in retries for validation/tool errors (`retries={"tools": 2, "output": 2}`)~~
  - ~~Env-driven model swapping (switch LLM provider/model via `AGENT_MODEL` in `.env` without changing code)~~
  - ~~Dependency Injection (`AgentDeps` dataclass with `CRMClient` and `session_id`)~~
  - ~~`Structured Output` (`reply`, `matched_products`; `called_tools` is derived from message history in `main.py`)~~
  - ~~Tools (`search_products`, `get_product_price`, `create_order`) registered in `build_agent()` via `agent.tool(...)`; the agent is built lazily by `get_agent()`~~
- [x] ~~Build FastAPI app (`agent_service/app/main.py`):~~
  - ~~`GET /health` (service + `agent-db` ping)~~
  - ~~`POST /chat` (`session_id`, `message` -> loads history, runs agent, saves new messages, returns structured response)~~
- [x] ~~Add `agent-service` to `docker-compose.yml` (`depends_on: agent-db, crm-service`) and verify end-to-end flow via Swagger UI (`/docs`)~~
- [x] ~~Update `README.md` with final API endpoints, architecture flow, and example `/chat` requests~~

## Phase 4: Business Logic & Guardrails
- [ ] Verify inventory checks and DB transaction rollback in `create_order` (`stock` never goes below zero)
- [ ] Add a concurrency test for `create_order`: two parallel orders for the last unit (two sessions), exactly one succeeds, `stock` ends at 0 and never below
- [ ] Add **Idempotency Key** support to `POST /orders` (prevent duplicate reservations on network retries)
- [ ] Add **prompt injection protection** (guardrails against hallucinated discounts and bypassing store rules)
- [ ] Define **Human-in-the-loop** escalation flow/stub for disputed or out-of-policy requests

## Phase 5: Automated Testing (3 Layers)
- [ ] **Layer 1: Unit Tests (`pytest`, no LLM)**
  - Pydantic schema validation tests (`SearchProductsInput`, `CreateOrderInput`, `ProductPriceInput`)
  - `crm_service` search tests (`Nike`, typo `Nkie`, non-existent SKU, category filter)
  - Transaction tests (`create_order` rollback / never drives `stock` below zero)
- [ ] **Layer 2: Integration Tests (`TestModel`)**
  - Use PydanticAI's built-in `TestModel` to test agent flow and `/chat` endpoint
  - Test HTTP error handling (`APIStatusError`, CRM timeouts / 404 / 500)
- [ ] **Layer 3: Evals (Real LLM Behavior)**
  - Build a golden dataset of 20–50 scenarios (direct queries, slang, typos, Cyrillic input, category filters, adversarial/jailbreak attempts)
  - **Deterministic checks:** right tool called, expected arguments (`category="shoes"`), expected SKUs present and noise excluded, latency bounds
  - **LLM-as-a-Judge:** evaluator model with rubric (no hallucinated prices/discounts, accuracy, tone)

## Phase 6: Cost, Latency, Observability & Integrations (Stretch Goals)
- [ ] Redis caching for frequent read-only catalog/search queries
- [ ] Hybrid search: combine fuzzy search (`pg_trgm` / `fuzzystrmatch`) with vector search (RAG) for semantic queries
- [ ] Model routing (fast/cheap model for simple queries, stronger model for complex ones)
- [ ] Conversation history compression (prevent context window bloat)
- [ ] Word-by-word response streaming (SSE)
- [ ] Tracing / step-by-step agent logging and token usage tracking
- [ ] Visual workflow orchestration with **n8n** (connect `agent-service` and `crm-service` via webhooks/HTTP nodes for external automations)
- [ ] **Telegram bot** integration (webhook/polling client forwarding messages to `agent-service /chat` with persistent `session_id`)
- [ ] Task queues & external service integrations (payments, shipping notifications)
- [ ] Bake Alembic migrations into the `crm-service` image (run as an init step in Compose instead of from the host; `seed.py` stays test-only and out of the image)
- [ ] `crm_client`: include CRM response `detail` in `_raise_for_status` error messages (4xx/5xx) and wrap `response.json()` decode errors in `CRMError`.
- [ ] Create a reusable **Copier** project template based on the finished repo (parameterize service names, DB ports, and env vars; include boilerplate stubs, `.jinja` configs, and static files)
`- [ ] Prevent concurrent /chat requests for the same session_id from racing on history (e.g. per-session PostgreSQL advisory lock returning 409 Conflict)`