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
- **Explain & act in one turn:** Briefly explain *what* and *why* (including gotchas), then immediately propose the **complete** edit for the current file in a single tool call (exactly one edit call per file per message; before editing, list every change for every file). Do not split one file's changes across multiple sequential tool calls — combine them into one edit (either a multi-hunk edit if supported, or a single span covering the changed block). Only ask in chat first for architectural or destructive changes.
- **Continuous execution:** After completing a step, immediately proceed to the next logical step while briefly explaining *what* and *why* you are about to do (including gotchas). Do not pause to ask for permission between steps — manual approval in the IDE serves as confirmation. Only pause if you need a genuine architectural decision, ambiguous clarification, or before destructive actions.
- **Editor:** Do not use `insert_line` or search/replace (`old_str`/`new_str`, `replace_in_file`). When creating or modifying files, always rewrite the full file in a single call (passing only `path` and `new_text`) so changes open in a separate editor window instead of inline in the chat.
  <!-- Note: Acceptable while project files are small (50–200 lines). Revisit if files grow significantly or when reusing these rules in a larger project to avoid unnecessary token usage and generation time. -->

## Safety & Shell Rules
- **Secrets:** Never read, `cat`, `echo`, modify, or commit `.env` or secrets. Source silently (`set -a; . ./.env; set +a`) only when a command needs env vars.
- **Docker:** Always scope lifecycle commands with `docker compose`. Never run global destructive commands (`docker system prune`, `docker volume prune`, `docker ps -aq | docker rm`, etc.). Always ask before wiping volumes (`-v`), dropping DBs, or running `rm -rf`.
- **Command formatting (`run_commands`):**
  - **Batching (mandatory, no exceptions):** the `commands` array of a `run_commands` call must contain exactly **one** string. If a batch has more than one command, put all of them into that single string, one command per line (newline-separated). Never create one array element per command.
  - **No chaining:** never join commands with `&&` or `;`, not even inside one element.
  - **Read-only batches:** put read-only commands (e.g., `status`, `diff`, `log`, `ls`, `grep`, `ps`, `logs`, `curl`) into the single `commands` element described in **Batching** above. Independence of the commands is not a reason to split them.
  - **State-changing commands:** allow at most one logical step per call (e.g., one `git add` + `git commit` pair).
  - **No inline scripts:** avoid `python -c`, nested quotes, or dense regexes. For checks inside containers use `printenv`, `grep`, or `docker compose logs`.
  - **Example, correct:** one element containing `docker compose ... ps crm-service` and `docker compose ... logs --tail 30 crm-service` on separate lines.
  - **Example, incorrect:** the same two commands as two separate array elements.
- **Temp files cleanup:** After verifying a task with temporary scripts (e.g., in `/tmp`), immediately run a cleanup command to delete them via the shell tool (for user approval) once they are no longer needed.
- **No redundant syntax checks:** Do not run `python -m py_compile` if you plan to execute or import that file to verify the edit. Only use `py_compile` when you are not going to run the code at all.

## Git & Repository
- **Commits:** Use Conventional Commits format (`type(scope): short description` or `type: short description`) — e.g., `feat:`, `fix:`, `refactor:`, `docs:`, `chore:`, `test:`. Keep messages concise, imperative, and lowercase.
- **Isolation:** Put documentation-only updates (`README.md`, `AGENTS.md`, `ROADMAP.md`) into separate `docs:` commits rather than mixing them with code changes.
- **Commit handoff:** When running git commands, show the IDE commit block in the same message, before the commands. One block per commit, listing the exact files to stage and the commit message. Then run the `git add` / `git commit` commands, one per line, no `&&`. Never put two commits in one call. The `git add` and `git commit` of one commit always go together in one `run_commands` call, never in separate calls.
- **History safety:** Never run history-rewriting commands (`git reset`, `git commit --amend`, `git rebase`) without explicit approval.
## Code Comments
- Write comments in English.
- Write slightly more detailed, educational comments when introducing non-obvious patterns, framework mechanics, or architectural decisions (e.g., how `lifespan` manages pooled clients, why `ModelRetry` feeds errors back to the LLM, why `dict.fromkeys` preserves call order, why a value matches a DB column limit).
- Focus on **why** and **how it works under the hood**, not on restating trivial syntax (still skip `# return the result`, `# increment counter`, `# create FastAPI app`).
- Use 2–4 lines when a brief explanation genuinely helps the reader learn the concept or edge case.
- Keep docstrings concise and PEP 257-compliant on public functions, classes, and tools (especially when they become LLM tool descriptions).