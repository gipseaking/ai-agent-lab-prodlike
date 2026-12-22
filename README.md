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
│   │   └── schemas.py           # Pydantic DTOs
│   └── seed.py                  # Idempotent seed script for test catalog data
│
└── agent_service/               # AI Agent Orchestrator
    ├── Dockerfile
    ├── requirements.txt
    ├── alembic.ini
    ├── alembic/                 # Migrations ONLY for sessions & messages
    └── app/
        ├── main.py              # FastAPI: /health, /chat
        ├── db.py                # Async SQLAlchemy engine & session factory
        ├── models.py            # Session, Message (payload JSONB)
        ├── session_store.py     # Async repository for conversation history
        ├── crm_client.py        # httpx.AsyncClient -> http://crm-service:8000
        └── agent.py             # PydanticAI Agent + @agent.tool + Deps
```

---

## Local Development Setup

### 1. Environment Variables
Copy the template and fill in your credentials and API keys:
```bash
cp .env.example .env
```

> **Networking note:** Inside Docker Compose, services reach databases via network aliases (`crm-db:5432`, `agent-db:5432`). When running commands from your **host machine**, override hosts/ports to `localhost:5433` (`crm-db`) and `localhost:5434` (`agent-db`).

### 2. Start Databases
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

## Project Status

- [x] Database-per-Service Docker Compose setup (`crm-db`, `agent-db`)
- [x] SQLAlchemy 2.0 async models & Alembic migrations for both services
- [x] Idempotent catalog seeding (`crm_service/seed.py`, 20 test products)
- [x] Clean startup & migration verification on empty containers
- [ ] `crm_service` endpoints (`/products/search` with `pg_trgm` + `fuzzystrmatch`, `/orders`)
- [ ] `agent_service` implementation (PydanticAI, `httpx.AsyncClient`, `JSONB` session persistence)
- [ ] Full containerized stack & end-to-end verification

See [`TODO.md`](./TODO.md) for the full checklist.

---

## License

MIT