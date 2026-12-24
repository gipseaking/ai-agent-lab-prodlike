# Build context is the repository root (see docker-compose.yml), so paths are prefixed with crm_service/.
FROM python:3.12-slim

# PYTHONUNBUFFERED=1 writes logs immediately, so `docker compose logs` shows them in real time.
# PYTHONDONTWRITEBYTECODE=1 skips .pyc files in the image; PIP_NO_CACHE_DIR=1 keeps the layer small.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencies first: Docker reuses this layer until requirements.txt changes, so code edits skip pip install.
COPY crm_service/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

COPY crm_service/app ./app

# Run as a non-root user: if the app is compromised, the attacker does not get root inside the container.
RUN useradd --create-home --uid 1000 appuser
USER appuser

# EXPOSE is documentation only; the port is actually published by docker-compose.yml.
EXPOSE 8000

# Exec form (JSON array) makes uvicorn PID 1, so it receives SIGTERM directly and shuts down cleanly.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
