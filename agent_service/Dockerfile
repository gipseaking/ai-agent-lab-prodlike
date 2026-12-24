# Build context is the repository root (see docker-compose.yml), so paths are prefixed with agent_service/.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencies first: this layer is cached until requirements.txt changes.
COPY agent_service/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

COPY agent_service/app ./app

# Non-root user: a compromised process does not run with root privileges inside the container.
# The uid is fixed so volume and file ownership stay predictable across rebuilds.
RUN useradd --create-home --uid 1000 appuser
USER appuser

# Documentation only: EXPOSE does not publish anything. The real listening port comes from the
# compose command (AGENT_SERVICE_PORT) and the mapping is set in docker-compose.yml.
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
