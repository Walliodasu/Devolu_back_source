# syntax=docker/dockerfile:1
#
# L'image de production du backend. Elle tourne telle quelle sur AWS Lambda (ADR-016) et partout
# ailleurs (`docker run -p 8000:8000 …`) : Lambda Web Adapter est une extension Lambda, un simple
# fichier que rien n'exécute hors de Lambda.

FROM ghcr.io/astral-sh/uv:0.12-python3.12-trixie-slim AS builder
# Bytecode compilé à la construction : le disque de Lambda est en lecture seule, Python
# recompilerait donc chaque module à chaque démarrage à froid.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.12-slim-trixie AS runtime
# Traduit une invocation Lambda en requête HTTP ordinaire vers uvicorn : l'application ne sait pas
# qu'elle tourne sur Lambda.
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:1.1.0 /lambda-adapter /opt/extensions/lambda-adapter
RUN useradd --create-home --uid 1000 devolu
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
# Lu par chemin relatif (`Path("referentiel")`) : doit rester dans WORKDIR.
COPY referentiel ./referentiel
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LITELLM_LOCAL_MODEL_COST_MAP=True
USER devolu
EXPOSE 8000
CMD ["uvicorn", "devolu.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
