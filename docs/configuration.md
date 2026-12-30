# Backend configuration

The backend uses Groq. `GROQ_API_KEY` is required and `GROQ_MODEL` selects the
model, defaulting to `llama-3.3-70b-versatile`.

| Setting | Required | Default | Current consumer |
| --- | --- | --- | --- |
| `DATABASE_URL` | Yes | — | `backend/database.py`; must use `postgresql+asyncpg` |
| `GROQ_API_KEY` | Yes | — | `backend/services.py`; masked as a secret |
| `GROQ_MODEL` | No | `llama-3.3-70b-versatile` | `backend/services.py` |
| `LOG_LEVEL` | No | `INFO` | `backend/main.py` |
| `CORS_ORIGINS` | No | `http://localhost:5173` | `backend/main.py`; comma-separated HTTP(S) origins |
| `RAG_TOP_K` | No | `5` | `backend/retrieval.py`; maximum retrieved chunks per chat |

`RAG_TOP_K` must be between 1 and 20. PDF uploads and the document library are
available through the frontend and `/api/v1/documents`. This API currently has
no user authentication, so its document library is shared; keep the service on
a trusted local network and do not expose it publicly.

Keep real credentials in a local, untracked `.env` file. `DATABASE_URL` is
stored as a secret in the settings object; this masks accidental
representations but does not encrypt the environment or `.env` file.
