# syntax=docker/dockerfile:1
#
# Multi-stage, utilisateur non-root. Cible un déploiement futur (voir TODO.md, phase P0/L8) ;
# le POC lui-même tourne en local via `poe serve`, cette image n'est pas encore utilisée.

FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

FROM base AS builder
RUN pip install --no-cache-dir uv
WORKDIR /app
COPY pyproject.toml uv.lock* ./
RUN uv sync --no-dev --no-install-project
COPY src ./src
COPY referentiel ./referentiel
RUN uv sync --no-dev

FROM base AS runtime
RUN useradd --create-home --uid 1000 devolu
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/src /app/src
COPY --from=builder /app/referentiel /app/referentiel
ENV PATH="/app/.venv/bin:$PATH"
USER devolu
EXPOSE 8000
CMD ["uvicorn", "devolu.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "src"]
