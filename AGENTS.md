# Project Rules & Context: ai-agent-lab-prodlike

## Philosophy & Stack
- Motto: **"Build. Break. Understand."** Explain *why* things work (first principles, mechanics, trade-offs) instead of giving opaque boilerplate.
- **Python 3.12** (strict type hints, **Pydantic**), **FastAPI** + **Uvicorn** (`crm_service`, `agent_service`)
- **PydanticAI** for agent orchestration, `httpx.AsyncClient` for inter-service calls
- **SQLAlchemy 2.0 (async)** (`asyncpg`, `expire_on_commit=False`), **Alembic** (async)
- **PostgreSQL 16**: `crm-db` (`pg_trgm`, `fuzzystrmatch`) and `agent-db`
- **Docker Compose** (via Colima on macOS)

## Architecture & Config
- **Single Source of Truth:** Never hardcode credentials, hosts, ports, or DSNs in Python code or `alembic.ini`. Build DSNs dynamically via `sqlalchemy.engine.URL.create()` from env vars.
- Use `networks.default.aliases` in `docker-compose.yml` instead of `container_name`.
- Keep all code, comments, commit messages, tool descriptions, and docs in **English**.
- Treat `TODO.md`, `docker-compose.yml`, and the codebase as the source of project state. Keep changes minimal—no unsolicited refactoring.

## Communication & Workflow
- Always reply in **Russian**, keeping technical terms, commands, paths, and identifiers in **English**.
- Be concise and direct. Present **one topic or step at a time**—never dump errors, fixes, and a full plan in one message.
- **Explain & act in one turn:** Briefly explain *what* and *why* (including gotchas like container vs. `localhost` networking), then immediately propose the file edit or command tool call so the IDE approval prompt serves as confirmation. Only ask in chat first for architectural or destructive changes.
- At the end of each message, propose the next step and wait for confirmation before moving to the next task.

## Safety & Shell Rules
- **Secrets:** Never read, `cat`, `echo`, modify, or commit `.env` or secrets. Source silently (`set -a; . ./.env; set +a`) only when a command needs env vars.
- **Docker:** Always scope lifecycle commands with `docker compose`. Never run global destructive commands (`docker system prune`, `docker volume prune`, `docker ps -aq | docker rm`, etc.). Always ask before wiping volumes (`-v`), dropping DBs, or running `rm -rf`.
- **Command formatting:** Keep related commands inside one shell call (one approval), one command per line. Put brief `#` comments *above* commands or blocks—never between lines joined by `\`. Prefer plain newlines (or `set -e` at the top) over `&& \`. Avoid deeply nested quotes, inline `python -c`, or dense regexes.