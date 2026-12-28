# Debris AI backend

The backend is a FastAPI service. It is intentionally introduced separately
from the static frontend and the existing orbital/ML scripts.

## Local setup

From the repository root:

```bash
python -m venv .venv
```

Activate the virtual environment, then run:

```bash
python -m pip install -r backend/requirements-dev.txt
```

Start the API from the `backend/` directory:

```bash
uvicorn app.main:app --reload
```

Useful URLs:

- API root: http://127.0.0.1:8000/
- Health: http://127.0.0.1:8000/api/v1/health
- Swagger docs: http://127.0.0.1:8000/docs

Run tests from the `backend/` directory:

```bash
python -m pytest -q
```

## CORS configuration

The default allowed origins include the deployed GitHub Pages origin and
local development origins. Override them in deployment with a comma-separated
`CORS_ORIGINS` environment variable, for example:

```text
CORS_ORIGINS=https://joshika2501.github.io,http://localhost:8000
```

Do not put API keys or other secrets in frontend runtime configuration.

## Current scope

This first milestone provides application startup, API metadata, health checks,
CORS and automated tests. Orbital data ingestion, propagation, conjunction
screening and ML inference are not exposed as API endpoints yet.
