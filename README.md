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

## Endpoints

### `GET /v2/polls/latest`

Latest poll outcomes, newest first (`meeting_date`, then `poll_id`). Contract: `contracts/polls-api.toml`; interactive documentation: `/docs`.

| Parameter | Default | Allowed |
|-----------|---------|---------|
| `skip` | 0 | 0 or more |
| `limit` | 20 | 1 to 100 |
| `q` | unset | Up to 200 characters; every space-separated word must occur in either case title |
| `outcome` | unset | `Vedtaget` or `Forkastet` |
| `before_date` / `before_id` | unset | Both together; continue after that poll |

`q`, `outcome` and the continuation pair combine. Continuation uses
`meeting_date DESC, poll_id DESC`, so new polls cannot shift an existing result
list. Invalid parameters return status 422.

`for_against_votes` and `absent_votes` are lists of `party_abbr`, `vote_type` (`For`, `Imod` or `Fravær`), `votes` and `fill` (colour, may be null).

A database or data error returns status 500 with a generic Danish message; the cause is logged.

## Verification

```bash
uv run pytest tests/api
```

## Exclusions

The API does not load or transform data. It uses the `marts` contract as read-only input.
