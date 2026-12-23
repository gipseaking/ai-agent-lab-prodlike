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
- **Explain & act in one turn:** Briefly explain *what* and *why* (including gotchas), then immediately propose the file edit or command tool call so the IDE approval prompt serves as confirmation. Only ask in chat first for architectural or destructive changes.
- At the end of each message, propose the next step and wait for confirmation before moving to the next task.

## Safety & Shell Rules
- **Secrets:** Never read, `cat`, `echo`, modify, or commit `.env` or secrets. Source silently (`set -a; . ./.env; set +a`) only when a command needs env vars.
- **Docker:** Always scope lifecycle commands with `docker compose`. Never run global destructive commands (`docker system prune`, `docker volume prune`, `docker ps -aq | docker rm`, etc.). Always ask before wiping volumes (`-v`), dropping DBs, or running `rm -rf`.
- **Command formatting:** Don't chain commands on a single line with `&&` or `;`. Put every command on its own line inside one shell call (one approval). Avoid inline `python -c`, nested quotes, or dense regexes.
- **Temp files cleanup:** After verifying a task with temporary scripts (e.g., in `/tmp`), immediately run a cleanup command to delete them via the shell tool (for user approval) once they are no longer needed.

## Git & Repository
- **Commits:** Use Conventional Commits format (`type(scope): short description` or `type: short description`) — e.g., `feat:`, `fix:`, `refactor:`, `docs:`, `chore:`, `test:`. Keep messages concise, imperative, and lowercase.
- **Isolation:** Put documentation-only updates (`README.md`, `AGENTS.md`, `ROADMAP.md`) into separate `docs:` commits rather than mixing them with code changes.
- **Commit handoff:** When changes are ready, reply in one message with both of the following:
  1. Run `git add` / `git commit` commands, one per line, no `&&`.
  2. A fenced code block for IDE commits listing the exact files to stage and the commit message, one block per commit.