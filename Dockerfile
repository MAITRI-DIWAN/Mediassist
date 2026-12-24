# One image for all the Python services (gateway, agent, appointments, records, billing) and the migration job.
# Which one runs is decided by the command in compose.yaml.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 MEDIASSIST_ENV=production
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY common ./common
COPY services ./services
COPY migrations ./migrations
COPY scripts ./scripts
COPY alembic.ini .

# Not root: a bug in a service must not be a bug in the container.
RUN useradd --system --uid 10001 --no-create-home app && mkdir /app/.data && chown app /app/.data
USER app

EXPOSE 8000
CMD ["python", "-m", "uvicorn", "services.gateway.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "172.28.0.0/24"]
