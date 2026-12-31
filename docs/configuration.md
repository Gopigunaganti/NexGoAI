# Backend configuration

The backend reads settings from environment variables or the repository-root
`.env` file. Configuration is validated by
[`backend/core/config.py`](../backend/core/config.py). Use
[`../.env.example`](../.env.example) as a template, replace its placeholders,
and keep the real `.env` file out of Git.

| Variable | Required | Default | Validation and use |
| --- | --- | --- | --- |
| `DATABASE_URL` | Yes | — | Must be a valid `postgresql+asyncpg` SQLAlchemy URL. Used by the async SQLAlchemy engine. |
| `GROQ_API_KEY` | Yes | — | Groq credential; stored as a secret setting and used for chat completion. |
| `JWT_SECRET_KEY` | Yes | — | At least 32 bytes; signs HS256 access tokens. Generate a separate random value per environment. |
| `AUTH_COOKIE_SECURE` | Yes | — | Must be `true` or `false`. Use `false` only for local HTTP; HTTPS origins require `true`. |
| `GROQ_MODEL` | No | `llama-3.3-70b-versatile` | Must not be empty. |
| `JWT_ACCESS_TOKEN_MINUTES` | No | `15` | Integer from 1 through 1440. Controls access-token/cookie lifetime. |
| `RAG_TOP_K` | No | `5` | Integer from 1 through 20; maximum retrieved chunks per RAG query. |
| `LOG_LEVEL` | No | `INFO` | One of `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`. |
| `CORS_ORIGINS` | No | `http://localhost:5173` | Comma-separated HTTP(S) origins; do not include paths or trailing slashes. |

Generate a signing key locally with `openssl rand -hex 32`, then place its
output in `.env`. Never paste a production key into source control, issues, or
logs. Changing the signing key invalidates all access tokens signed by the
previous key.

The frontend's local Vite server proxies `/api` and `/health` to
`http://127.0.0.1:8000`. Configure `CORS_ORIGINS` to match the browser's
frontend origin in other environments. For an HTTPS frontend, set
`AUTH_COOKIE_SECURE=true` so browsers will send the HttpOnly access cookie.
