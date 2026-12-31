# NexGoAI

NexGoAI is a full-stack AI assistant for private conversations and PDF
knowledge-base chat. It combines a FastAPI backend, PostgreSQL with pgvector,
Groq chat completion, local FastEmbed embeddings, and a React/Vite frontend.

## What it can do

- Create an account and sign in; the API issues a short-lived JWT in an
  HttpOnly cookie.
- Chat with the configured Groq model, either with a normal response or an
  event-streaming response.
- Keep conversation history scoped to the signed-in user.
- Upload text-based PDFs, extract and chunk their text, and create local
  embeddings for retrieval-augmented generation (RAG).
- Select owned documents for a chat and receive answers with source citations.
- Browse and delete conversations and documents.

Agent Mode orchestration code is present, but its API routes are intentionally
not registered or exposed.

## Architecture

NexGoAI is a modular monolith: the backend is one application with distinct
modules for HTTP APIs, business services, persistence, and AI work.

```text
backend/
├── api/v1/          # HTTP routes and request dependencies
├── core/            # Configuration and authentication utilities
├── db/              # Async SQLAlchemy engine and session
├── repositories/    # Database reads and writes
├── services/        # Chat, account, conversation, and document workflows
├── ai/              # LLM, embeddings, retrieval, and agent orchestration
├── models.py        # SQLAlchemy models
├── schemas.py       # Pydantic API contracts
└── pdf_processing.py

frontend/            # React application built with Vite
migrations/          # Alembic database migrations
```

The browser calls `/api` on the Vite development server; Vite proxies those
requests to the backend on `127.0.0.1:8000`.

## Requirements

- Python 3.9 or newer
- Node.js and npm
- PostgreSQL with the pgvector extension installed
- A Groq API key
- Network access on first PDF indexing, so FastEmbed can download its model

The database role must be able to create the `vector` extension if it is not
already enabled in the database.

## Run locally

### 1. Install backend dependencies

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

### 2. Configure the environment

Create a local environment file and edit the placeholders:

```bash
cp .env.example .env
```

Generate a signing secret with:

```bash
openssl rand -hex 32
```

Put the generated value in `JWT_SECRET_KEY` in `.env`. Do not commit `.env` or
share the secret. Use a separate key for each environment.

The local template uses a placeholder PostgreSQL URL and Groq key; replace
those with values for your PostgreSQL database and Groq account. The database
must already exist. URL-encode special characters in the database username or
password.

### 3. Create or update the database schema

With the virtual environment active and `.env` configured, run from the
repository root:

```bash
python create_tables.py
alembic upgrade head
```

`create_tables.py` enables pgvector and creates missing tables. Alembic applies
the versioned user-ownership migration and records the database revision.
Running both is supported: the migration checks for schema elements that
`create_tables.py` may already have created.

**Existing data:** the migration preserves existing conversations and
documents, leaving their `user_id` as `NULL`. They are not visible to signed-in
users until an operator explicitly chooses an owner and performs a separately
approved backfill. Do not assign legacy records to an account automatically.
The migration must run online, and its automatic downgrade is disabled to
avoid deleting ownership data.

### 4. Start the backend

From the repository root, with the virtual environment active:

```bash
uvicorn backend.main:app --reload
```

The API listens at `http://127.0.0.1:8000`. FastAPI's interactive API
documentation is available at `http://127.0.0.1:8000/docs`.

### 5. Start the frontend

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open the Vite URL (normally `http://localhost:5173`). Register an account or
sign in to use chat and documents.

## Configuration reference

Settings are loaded from environment variables or the root `.env` file by
[`backend/core/config.py`](backend/core/config.py). Required values are
validated during application startup. See
[`docs/configuration.md`](docs/configuration.md) for additional deployment notes.

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `DATABASE_URL` | Yes | — | SQLAlchemy async URL using `postgresql+asyncpg`, e.g. `postgresql+asyncpg://user:password@localhost:5432/nexgoai` |
| `GROQ_API_KEY` | Yes | — | Groq API credential; keep it secret |
| `JWT_SECRET_KEY` | Yes | — | JWT signing secret, at least 32 bytes; generate a random value |
| `AUTH_COOKIE_SECURE` | Yes | — | `false` for local HTTP; `true` for HTTPS |
| `GROQ_MODEL` | No | `llama-3.3-70b-versatile` | Groq chat model |
| `JWT_ACCESS_TOKEN_MINUTES` | No | `15` | Access-cookie lifetime, from 1 through 1440 minutes |
| `RAG_TOP_K` | No | `5` | Maximum retrieved chunks per RAG query, from 1 through 20 |
| `LOG_LEVEL` | No | `INFO` | One of `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `CORS_ORIGINS` | No | `http://localhost:5173` | Comma-separated HTTP(S) origins, with no path or trailing slash |

If any configured CORS origin uses HTTPS, `AUTH_COOKIE_SECURE` must be `true`.
For deployment, configure these values using the hosting platform's secret and
environment-variable facilities rather than committing credentials.

## HTTP API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Basic liveness response |
| `POST` | `/api/v1/auth/register` | Register and set the access cookie |
| `POST` | `/api/v1/auth/login` | Sign in and set the access cookie |
| `POST` | `/api/v1/auth/logout` | Clear the access cookie |
| `GET` | `/api/v1/auth/me` | Return the signed-in user |
| `POST` | `/api/v1/chat` | Generate a non-streaming response |
| `POST` | `/api/v1/chat/stream` | Stream a response as server-sent events |
| `GET` | `/api/v1/conversations` | List the signed-in user's conversations |
| `GET` | `/api/v1/conversations/{conversation_id}` | Get an owned conversation |
| `DELETE` | `/api/v1/conversations` | Delete all of the signed-in user's conversations |
| `DELETE` | `/api/v1/conversations/{conversation_id}` | Delete an owned conversation |
| `GET` | `/api/v1/documents` | List the signed-in user's documents |
| `POST` | `/api/v1/documents` | Upload and index a PDF |
| `DELETE` | `/api/v1/documents/{document_id}` | Delete an owned document |

Conversation, document, and chat endpoints require authentication. Resource
lookups are scoped to the current user; an ID belonging to another user is not
treated as accessible. Mutating API requests must also have an allowed
`Origin`.

The streaming endpoint emits `conversation_id`, `token`, `done`, and `error`
events. The browser sends the HttpOnly cookie automatically; frontend code
does not read or store the JWT.

## PDF and retrieval behavior

- Uploads are limited to 10 MiB and 500 pages. Password-protected PDFs and PDFs
  without selectable text are not supported; scanned documents need OCR before
  upload.
- Text is extracted and chunked per page. FastEmbed uses
  `BAAI/bge-base-en-v1.5`, producing 768-dimensional vectors stored in
  PostgreSQL's `vector(768)` column.
- The embedding model is downloaded locally on first use; subsequent runs can
  reuse the cached model.
- RAG searches only the documents explicitly selected by the user, uses
  cosine-distance ranking, and includes source filename/page citations.
- Without selected documents, chat follows the regular conversation path.

Changing the embedding model or vector dimension requires a migration and
re-indexing plan; neither is configurable through the current environment.

## Tests and checks

With backend dependencies installed and required settings available in `.env`:

```bash
python -m unittest discover -s backend/tests -v
python -m unittest discover -s tests -p 'test_clear_conversations.py' -v
```

Run frontend linting and a production build:

```bash
cd frontend
npm ci
npm run lint
npm run build
```

Backend unit and API tests use mocks for external services; the commands above
do not apply migrations to a database.

## Security and deployment notes

- Registration is open. Passwords are hashed with Argon2; access tokens are
  signed with HS256 and stored in short-lived HttpOnly cookies.
- There is no refresh-token flow. Users must sign in again when an access
  token expires.
- Login and registration rate limiting and email verification are not
  implemented. Add rate limiting at the edge before exposing the service
  publicly, and serve production traffic over HTTPS.
- Keep `JWT_SECRET_KEY`, `GROQ_API_KEY`, and database credentials out of source
  control and logs.
- `/health` is a liveness endpoint; it does not verify database, Groq, or
  embedding-model readiness.
- Agent Mode routes are intentionally not exposed in the API.
