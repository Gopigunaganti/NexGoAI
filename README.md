# NexGoAI

## Prerequisites

- Python 3.9 or newer and Node.js/npm.
- PostgreSQL with the `pgvector` extension installed and enabled. The
  application database role must be allowed to create the extension the first
  time the schema is initialized.
- A Groq API key, set as `GROQ_API_KEY`. Optionally set `GROQ_MODEL` to the
  Groq chat model to use (defaults to `llama-3.3-70b-versatile`).
- A high-entropy `JWT_SECRET_KEY` of at least 32 bytes. Keep it in the local
  environment or a secret manager; do not commit it. The access-token lifetime
  defaults to 15 minutes.
- Set `AUTH_COOKIE_SECURE=false` only for local HTTP development. Set it to
  `true` when serving the frontend over HTTPS.
- PDF embeddings are generated locally with FastEmbed using
  `BAAI/bge-base-en-v1.5`, which produces the 768-dimensional vectors required
  by PostgreSQL's `vector(768)` column. The model downloads on first use, so
  network access is needed the first time a PDF is indexed.

## Local development

Install the Python dependencies and configure `DATABASE_URL`, `GROQ_API_KEY`,
`JWT_SECRET_KEY`, and `AUTH_COOKIE_SECURE` in the environment or local `.env`
file:

```sh
pip install -r requirements.txt
python create_tables.py
alembic upgrade head
```

`create_tables.py` enables the PostgreSQL `vector` extension and creates any
missing tables. Alembic applies the versioned ownership schema for an existing
database. The ownership migration is additive and does not assign existing
conversations or documents to an account. Those records remain unowned and
hidden from authenticated users until an operator explicitly chooses a legacy
owner and approves a separate backfill.
This compatibility migration must run online; its automatic downgrade is
disabled to prevent removal of user or ownership data.

Start the API and frontend in separate terminals:

```sh
uvicorn backend.main:app --reload
```

```sh
cd frontend
npm install
npm run dev
```

Open the Vite URL (normally `http://localhost:5173`). Add PDFs from the
composer's PDF documents panel, then select which uploaded documents to search
for that chat. Uploads are limited to 10 MB and 500 pages; scanned PDFs without
selectable text need OCR before upload. With no documents selected, chat
continues to use the normal Groq conversation path. FastEmbed generates PDF
embeddings locally. Indexed PDF text and vectors are stored in PostgreSQL and
removed when a document is deleted. If replacing a prior Ollama embedding setup,
delete and re-upload previously indexed PDFs so their vectors use the new model.

## User accounts and ownership

The UI supports self-service registration and login. The backend sets a short-
lived, HttpOnly access-token cookie; the browser does not read or persist the
JWT. Authenticated conversation and document operations are scoped to the
signed-in user. Unsafe API requests also require an allowed `Origin`.

The cookie uses `SameSite=Lax` and is host-only. Deploy the frontend and API
behind the same site, configure `CORS_ORIGINS` for the frontend origin, and set
`AUTH_COOKIE_SECURE=true` when HTTPS is enabled. Access tokens expire after the
configured `JWT_ACCESS_TOKEN_MINUTES` and require signing in again; refresh
tokens are not implemented. Before public deployment, add login and registration
rate limiting at the edge; application-level rate limiting and email verification
are not implemented yet.

The UI includes searchable chat history, Markdown responses, a PDF library drawer,
selected-document chips, response copying, mobile navigation and deletion
confirmation. Start the backend on port 8000 and run `npm run dev` in `frontend`.
Open the URL Vite prints, normally http://localhost:5173.
