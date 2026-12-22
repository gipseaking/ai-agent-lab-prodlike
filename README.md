# `ai-agent-lab-prodlike`

> **Build. Break. Understand. Repeat.**

Pre-production evolution of [`ai-agent-lab`](../ai-agent-lab) — an e-commerce AI sales assistant refactored into a microservice architecture with **Database-per-Service**, **PydanticAI**, **SQLAlchemy 2.0 + Alembic**, and persistent conversation history.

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

## Project Structure (Monorepo)

```text
ai-agent-lab-preprod/
├── docker-compose.yml           # Orchestrates crm-db, crm-service, agent-db, agent-service
├── .env.example                 # Template for environment variables
├── .gitignore
├── .dockerignore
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