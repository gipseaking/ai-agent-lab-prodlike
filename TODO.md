# TODO — `ai-agent-lab-prodlike` (v2 of `ai-agent-lab`)

## Phase 1: Infrastructure & Data Layer (Database-per-Service)
- [ ] Set up monorepo structure: `crm_service/` and `agent_service/`
- [ ] Update `docker-compose.yml` with two isolated PostgreSQL 16 (alpine) instances:
  - `crm-db` (catalog & orders)
  - `agent-db` (conversation sessions & messages)
- [x] ~~Introduce **SQLAlchemy 2.0 (async)** declarative models:~~
  - ~~`crm_service`: `Product`, `Order`~~
  - ~~`agent_service`: `Session`, `Message` (`payload JSONB`, index on `(session_id, id)`)~~
- [x] ~~Set up **Alembic** (async) independently in both `crm_service/` and `agent_service/` (replace manual `init_db.py`)~~
- [x] ~~Create initial Alembic migrations:~~
  - ~~`crm_service`: enable `pg_trgm` and `fuzzystrmatch` extensions, create `products` and `orders`~~
  - ~~`agent_service`: create `sessions` and `messages`~~
- [x] ~~Add idempotent `seed.py` for test catalog data (`Nike Air Max`, `Adidas Gazelle`, `Nike Running Hoodie`, `New Balance 574`)~~
- [ ] Upgrade `search_products` SQL query with `pg_trgm` (`word_similarity`) + `levenshtein` (`fuzzystrmatch`) for sharper separation of short typos (`Nkie` vs `New Balance`)
- [x] ~~Verify clean startup from scratch in Docker (`alembic upgrade head` + `seed.py`)~~

## Phase 2: Standalone `crm-service` Microservice
- [ ] Build `crm_service` FastAPI app (`Dockerfile`, `requirements.txt`, `app/main.py`, `app/schemas.py`, `app/db.py`)
- [ ] Expose REST endpoints:
  - `GET /health`
  - `GET /products/{sku}`
  - `GET /products/search` (`query` and `category` params)
  - `POST /orders` (atomic stock check & decrement inside DB transaction, rollback if insufficient stock)
- [ ] Add `crm-service` to `docker-compose.yml` with `healthcheck` and `depends_on: crm-db`
- [ ] Verify `crm-service` endpoints independently via Swagger UI (`/docs`)
- [ ] Refactor `CRMClient` in `agent_service`: switch from direct SQL to `httpx.AsyncClient` (`CRM_SERVICE_URL` from env, explicit timeouts, clean HTTP error handling)

## Phase 3: Migrate Agent to PydanticAI & Persistent Memory
- [ ] Implement async `SessionStore` in `agent_service` to load/save `sessions` and `messages` in `agent-db`
- [ ] Migrate agent to **PydanticAI**:
  - Type hints + docstrings as single source of truth with automatic argument validation
  - Dependency Injection (`Deps` dataclass with `CRMClient` and `session_id`)
  - `Structured Output` (`reply` text + `matched_products` + `called_tools`)
  - Migrate tools: `get_product_price`, `search_products`, `create_order`
  - Remove manual `MAX_STEPS` loop, `model_json_schema()`, `inspect.getdoc()`, and in-memory `SESSIONS`
- [ ] Wire `ModelMessagesTypeAdapter` to persist full `message_history` (including `ToolCallPart` / `ToolReturnPart`) in `messages.payload` (`JSONB`)
- [ ] Update `agent_service/app/main.py` (`/chat`, `/health`) and add `agent-service` to `docker-compose.yml`
- [ ] Update `README.md` (architecture diagram, Database-per-Service rationale, env vars, setup instructions, example queries)

## Phase 4: Business Logic & Guardrails
- [ ] Verify inventory checks and DB transaction rollback in `create_order` (`stock` never goes below zero)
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
- [ ] Task queues & external integrations (payments, shipping, Telegram bot)