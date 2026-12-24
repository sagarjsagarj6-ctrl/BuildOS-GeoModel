# Local UABI Development

## Requirements

- Python 3.12 or 3.13
- [uv](https://docs.astral.sh/uv/)

## Setup

From the repository root:

```powershell
uv sync --group dev
$env:UABI_DEV_BEARER_TOKEN = (python -c "import secrets; print(secrets.token_urlsafe(32))")
uv run uvicorn uabi_api.main:app --app-dir apps/api/src --reload
```

The local API listens on `http://127.0.0.1:8000`. Supply the generated token as
`Authorization: Bearer <token>` for protected endpoints. The development token
authenticator is local-only; production mode fails closed until an OIDC
identity adapter is configured.

Uploads and SQLite metadata are stored under `.uabi/`, which is ignored by Git.
Do not put real customer drawings in local development unless authorized.
Set `UABI_RETENTION_DAYS` to record a fixed retention expiry on new uploads;
leave it unset to retain them for the project lifetime. Phase 1 records the
policy but does not automatically delete expired data or expose a deletion API.

The Phase 1 API validates files in a timeout-bounded child process and stores
analysis jobs as `queued`; no background analysis worker is implemented yet.
The development bearer-token adapter is not production authentication. Before
production use, add OIDC integration and run file parsing in an OS-restricted
worker with resource limits.

## Checks

```powershell
uv run pytest
uv run ruff check .
```

CI checks Python 3.12 and 3.13 on Linux and Windows.
