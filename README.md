# poli-api

Independent read-only HTTP API component.

## Prerequisites

- Python 3.12
- `uv`
- `POLI_DB_PATH` pointing to an existing database file

## Setup

```bash
uv sync
export POLI_DB_PATH=/absolute/path/to/data/data.duckdb
uv run uvicorn backend.run_api:app --host 127.0.0.1 --port 5000
```

## Verification

```bash
uv run pytest tests/api
```

## Exclusions

The API does not load or transform data. It uses the `marts` contract as read-only input.
