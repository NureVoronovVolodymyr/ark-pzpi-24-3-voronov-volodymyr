FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl openssl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py database.py models.py schemas.py crud.py constants.py seed.py ./
COPY routers ./routers
COPY services ./services
COPY utils ./utils
COPY scripts ./scripts

RUN adduser --disabled-password --gecos "" driftuser \
    && chown -R driftuser:driftuser /app

USER driftuser

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=15s --retries=5 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

CMD ["python", "scripts/docker_entrypoint.py"]
