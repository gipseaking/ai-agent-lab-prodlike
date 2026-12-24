# `ai-agent-lab-prodlike`

> **Build. Break. Understand. Repeat.**

Pre-production evolution of [`ai-agent-lab`](https://github.com/gipseaking/ai-agent-lab) — an e-commerce AI sales assistant refactored into a microservice architecture with **Database-per-Service**, **PydanticAI**, **SQLAlchemy 2.0 + Alembic**, and persistent conversation history.

---

## Architecture Overview

The system is split into two autonomous FastAPI microservices running in Docker Compose, each owning its own isolated PostgreSQL 16 database (**Database-per-Service** pattern):

1. **`crm_service` (FastAPI + PostgreSQL `crm-db`)**
   - Owns the product catalog (`products`) and order reservations (`orders`).
   - Uses `pg_trgm` (`word_similarity`) + `fuzzystrmatch` (`levenshtein`) for typo-tolerant search.
   - Executes `create_order` atomically inside a DB transaction to prevent overselling.
2. **`agent_service` (FastAPI + PydanticAI + PostgreSQL `agent-db`)**
   - Orchestrates the AI agent using **PydanticAI** (type hints & docstrings as the single source of truth).
   - Persists full conversation history (`sessions` & `messages` with `JSONB` payloads for `ToolCallPart` / `ToolReturnPart`).
   - Communicates with `crm_service` exclusively over HTTP via `httpx.AsyncClient`.

### Request flow (`POST /chat`)

```text
client ──POST /chat──▶ agent-service
                        1. get_or_create_session        ──▶ agent-db (sessions)
                        2. load_history                 ◀── agent-db (messages, JSONB)
                        3. agent.run(message, history)
                             ├─ search_products / get_product_price / create_order
                             │      └──HTTP──▶ crm-service ──▶ crm-db
                             └─ structured output (reply, matched_products)
                        4. append_messages(new turn)    ──▶ agent-db
                        5. return ChatResponse
```

If the LLM provider is overloaded, the API returns `503` with `Retry-After`. Other upstream failures return `502`, and the turn is not saved.

---

## Tech Stack

- **Language & Validation:** Python 3.12, strict type hints, Pydantic v2
- **Web Framework:** FastAPI, Uvicorn
- **AI Orchestration:** PydanticAI, Gemini API
- **Database & Migrations:** PostgreSQL 16 (`pg_trgm`, `fuzzystrmatch`), SQLAlchemy 2.0 (async + `asyncpg`), Alembic (async template)
- **HTTP Client:** `httpx.AsyncClient`
- **Infrastructure:** Docker Compose (Colima compatible)

---

## Project Structure (Monorepo)

```text
ai-agent-lab-prodlike/
├── docker-compose.yml           # Orchestrates crm-db, crm-service, agent-db, agent-service
├── .env.example                 # Template for environment variables
├── .gitignore
├── .dockerignore
├── AGENTS.md                    # Engineering & safety rules for AI coding assistants
├── TODO.md                      # Development roadmap & checklist
├── README.md
│
├── crm_service/                 # Standalone CRM Microservice
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/                 # Migrations ONLY for products & orders (+ pg_trgm, fuzzystrmatch)
│   ├── app/
│   │   ├── main.py              # FastAPI: /health, /products/search, /products/{sku}, /orders
│   │   ├── db.py                # Async SQLAlchemy engine & session factory
│   │   ├── models.py            # Product, Order
│   │   ├── repository.py        # Fuzzy search, atomic create_order
│   │   └── schemas.py           # Pydantic DTOs
│   └── seed.py                  # Idempotent seed script for test catalog data
│
└── agent_service/               # AI Agent Orchestrator
    ├── Dockerfile
    ├── requirements.txt
    ├── alembic.ini
    ├── alembic/                 # Migrations ONLY for sessions & messages
    └── app/
        ├── main.py              # FastAPI: /health, /chat, lifespan (agent + CRM client)
        ├── db.py                # Async SQLAlchemy engine & session factory
        ├── models.py            # Session, Message (payload JSONB)
        ├── schemas.py           # Pydantic DTOs for /health and /chat
        ├── session_store.py     # Async repository for conversation history
        ├── crm_client.py        # httpx.AsyncClient -> crm-service, typed errors
        └── agent.py             # PydanticAI Agent, tools, AgentDeps, lazy get_agent()
```

Key variables in `.env`:
- `AGENT_MODEL` — PydanticAI model string, e.g. `google:gemini-3.5-flash-lite`. Switching providers needs only this change.
- `GEMINI_API_KEY` / `ANTHROPIC_API_KEY` — keys for the matching provider.
- `CRM_SERVICE_HOST` / `CRM_SERVICE_PORT` — crm-service address; the base URL is `http://HOST:PORT`.
- `AGENT_SERVICE_PORT` — port published on the host for agent-service.

---

## Local Development Setup

### 1. Environment Variables
Copy the template and fill in your credentials and API keys:
```bash
cp .env.example .env
```

> **Networking note:** Inside Docker Compose, services reach databases via network aliases (`crm-db:5432`, `agent-db:5432`). When running commands from your **host machine**, override hosts/ports to `localhost:5433` (`crm-db`) and `localhost:5434` (`agent-db`).

### 2. Start Everything
```bash
docker compose up -d --build
```

Services and their host ports:

| Service         | Port (host)          | Swagger UI                                   |
|-----------------|----------------------|----------------------------------------------|
| `crm-service`   | `CRM_SERVICE_PORT`   | `http://localhost:<CRM_SERVICE_PORT>/docs`   |
| `agent-service` | `AGENT_SERVICE_PORT` | `http://localhost:<AGENT_SERVICE_PORT>/docs` |
| `crm-db`        | `5433`               | —                                            |
| `agent-db`      | `5434`               | —                                            |

To start only the databases (for migrations and seeding from the host):
```bash
docker compose up -d crm-db agent-db
```

### 3. Run Migrations (Host Machine)
Load `.env` silently and apply Alembic migrations to both isolated databases:
```bash
set -a; . ./.env; set +a

cd crm_service
CRM_DB_HOST=localhost CRM_DB_PORT=5433 ../.venv/bin/alembic upgrade head

cd ../agent_service
AGENT_DB_HOST=localhost AGENT_DB_PORT=5434 ../.venv/bin/alembic upgrade head
```

### 4. Seed Test Catalog Data
`seed.py` is **idempotent** (`ON CONFLICT (sku) DO NOTHING`), so re-running it won't duplicate rows or reset stock:
```bash
cd crm_service
CRM_DB_HOST=localhost CRM_DB_PORT=5433 ../.venv/bin/python seed.py
```

---

SKUs use the format `PREFIX-NNN` (for example `NKE-001`, `ADS-003`, `NB-002`).

---

## API

### `agent-service`

#### `GET /health`
Checks the service and pings `agent-db`. Returns `200` with `{"status": "ok", "database": "ok"}`, or `503` if the database is unavailable.

#### `POST /chat`
Runs one conversation turn. The request body is `ChatRequest`:

| Field        | Type   | Constraints           |
|--------------|--------|-----------------------|
| `session_id` | string | 1–100 chars           |
| `message`    | string | 1–2000 chars, trimmed |

The response is `ChatResponse`:

| Field              | Type            | Meaning                                                    |
|--------------------|-----------------|------------------------------------------------------------|
| `reply`            | string          | Answer to the customer                                     |
| `matched_products` | list of strings | SKUs mentioned in the reply                                |
| `called_tools`     | list of strings | Business tools called this turn, in call order, no repeats |

Status codes: `200` success; `422` invalid body; `502` upstream failure (CRM or LLM), the turn is not saved; `503` LLM provider overloaded, retry after `Retry-After` seconds.

Example, first turn:
```bash
curl -X POST http://localhost:<AGENT_SERVICE_PORT>/chat \
  -H 'Content-Type: application/json' \
  -d '{"session_id": "demo-1", "message": "Есть ли у вас кроссовки Nike? Сколько стоит Nike Air Max?"}'
```

Example, follow-up in the same session (history is loaded from `agent-db`):
```bash
curl -X POST http://localhost:<AGENT_SERVICE_PORT>/chat \
  -H 'Content-Type: application/json' \
  -d '{"session_id": "demo-1", "message": "Спасибо, а есть что-нибудь из аксессуаров?"}'
```

### `crm-service`
`/health`, `/products`, `/products/search`, `/products/{sku}`, `/orders` (`POST` → `201`, `404` unknown SKU, `409` insufficient stock), `/orders/{order_id}`. Full schema in Swagger UI.

---

## Project Status

- [x] Database-per-Service Docker Compose setup (`crm-db`, `agent-db`)
- [x] SQLAlchemy 2.0 async models & Alembic migrations for both services
- [x] Idempotent catalog seeding (`crm_service/seed.py`, 20 test products)
- [x] Clean startup & migration verification on empty containers
- [x] `crm_service` REST API (`/products/search` with `pg_trgm` + `fuzzystrmatch`, `/orders`)
- [x] `agent_service` (PydanticAI agent, `httpx.AsyncClient`, `JSONB` session persistence, `/health`, `/chat`)
- [x] Full containerized stack via Docker Compose
- [ ] Business logic & guardrails, concurrency tests, idempotency keys (Phase 4)
- [ ] Automated testing: unit, `TestModel` integration, LLM evals (Phase 5)

See [`TODO.md`](./TODO.md) for the full checklist.

---

## License

MIT