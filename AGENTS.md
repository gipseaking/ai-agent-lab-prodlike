# Project Rules & Context: ai-agent-lab

## Engineering Philosophy
- Core motto: **"Build. Break. Understand."**
- Always prioritize first principles: explain *why* a solution works, underlying mechanics, and architectural trade-offs instead of giving opaque boilerplate.
- Favor clean, modular architecture and explicit typing.

## Tech Stack
- **Python 3.12** with strict type annotations and **Pydantic** validation
- **FastAPI** + **Uvicorn** (two independent microservices: `crm_service` and `agent_service`)
- **PydanticAI** for agent orchestration and `httpx.AsyncClient` for inter-service calls
- **SQLAlchemy 2.0 (async)** with `asyncpg` and `expire_on_commit=False`
- **Alembic** (async template) for database migrations
- **PostgreSQL 16** (two separate DBs: `crm-db` with `pg_trgm` & `fuzzystrmatch` extensions, and `agent-db`)
- **Docker Compose** (running via Colima on macOS)

## Configuration & Architecture Rules
- **Single Source of Truth:** Never hardcode credentials, hosts, ports, or DSNs in Python code or `alembic.ini`.
- Build connection strings dynamically via `sqlalchemy.engine.URL.create()` using environment variables.
- Use `networks.default.aliases` in `docker-compose.yml` for service discovery instead of rigid `container_name`.
- Keep all code, comments, commit messages, tool descriptions, and documentation in **English**.

## Safety & Workflow
- **Never** read, print, modify, or commit `.env` or any secrets unless explicitly asked.
- **Direct edits:** Briefly explain what and why, then apply the file edit directly—the IDE approval prompt serves as confirmation. Do not stop to ask for permission in chat first unless the change is architectural or destructive.
- Treat `TODO.md`, `docker-compose.yml`, and the actual codebase as the current source of project state.
- Keep changes minimal and focused on the current task — avoid unsolicited refactoring.

## Communication Style
- Always communicate in **Russian**, but keep all technical terms, libraries, commands, file paths, code identifiers, and engineering concepts in **English** (e.g., *migration*, *healthcheck*, *network alias*, *dependency injection*, *async session*).
- **Explain before executing:** Always briefly explain in plain language what you are about to do and why *before* proposing or running any terminal command or file edit.
- **Propose edits as diffs:** In `Act` mode, do not ask for permission in plain text before editing files. Instead, briefly explain what needs to change and immediately propose the edit tool call so the user can review the diff and click Approve/Reject.
- **Step-by-step pacing:** Never dump errors, fixes, and the full execution plan in a single message. Present **one topic or one step at a time** (e.g., list found issues first, before giving the execution plan).
- At the end of each message, **propose the next step** and wait for the user's explicit confirmation before proceeding (unless the user explicitly asks to move forward).
- Be concise, direct, and matter-of-fact.
- When proposing fixes or commands, briefly explain the reasoning and any non-obvious gotchas (e.g., container vs. `localhost` networking).

## Shell & Docker Safety Rules
- **Project-scoped only:** Never run global destructive Docker commands (`docker ps -aq | docker rm`, `docker system prune`, `docker volume prune`, or `docker volume ls | grep ... | docker volume rm`).
- **Use Docker Compose:** Always scope lifecycle commands to this project using `docker compose`.
- **Ask before wiping data:** Always confirm before running commands that delete volumes (`-v`), drop databases, or run destructive file deletions (`rm -rf`).
- **Never read or print `.env`:** Do not read, `cat`, or `echo` `.env` contents into context. Source it silently (`set -a; . ./.env; set +a`) when a command needs env vars.