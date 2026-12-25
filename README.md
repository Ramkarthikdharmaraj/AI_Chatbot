# Lumio technical documentation assistant

Lumio is a multi-user document assistant built with Next.js, FastAPI, PostgreSQL, FAISS, and Google Gemini. Users can upload PDF, DOCX, UTF-8 TXT, and Markdown files, ask grounded questions, inspect citations, and view analytics. Owners can share conversations in read-only mode and embed a website-specific chatbot backed by selected documents or all of their completed uploads. Gemini is the only chat and embedding provider. See [WEBSITE_INTEGRATION.md](WEBSITE_INTEGRATION.md) for copy-ready embed instructions.

## Local setup

Requirements: Python 3.11–3.13, Node.js 22.18+ (the validation tests use Node's TypeScript stripping), PostgreSQL 17, and a Gemini API key. Commands below start from the repository root.

1. Start the native local PostgreSQL server with `brew services start postgresql@17`. Install dependencies, initialize the dedicated database, apply migrations, and optionally seed a demo user:

   ```bash
   python3.13 -m venv .venv
   .venv/bin/python -m pip install -r backend/requirements.txt
   .venv/bin/python backend/scripts/init_local_db.py
   cd backend
   ../.venv/bin/alembic upgrade head
   ../.venv/bin/python -m scripts.seed_local
   ../.venv/bin/python -m scripts.verify_database
   cd ..
   ```

2. Set `GEMINI_API_KEY` in `backend/.env`, then start the backend:

   ```bash
   ./backend/run-dev.sh
   ```

3. In a second terminal, install and start the frontend:

   ```bash
   cd frontend
   cp .env.local.example .env.local
   npm install
   npm run dev
   ```

Open [http://localhost:3000](http://localhost:3000), create an account, upload documents, and ask a question. Backend health is at [http://localhost:8000/health](http://localhost:8000/health). If port 3000 is busy, use `npm run dev -- --port 3001`; both local origins are in the example backend CORS setting. `NEXT_PUBLIC_API_URL` contains only the public backend URL. Tailwind CSS v4 is loaded through its PostCSS plugin and `frontend/src/app/style.css`.

The launcher selects the repository-root `.venv` and changes into `backend/` so `.env` and relative storage paths resolve correctly. A plain `uvicorn` command on this computer selects the global Python 3.14 installation, which lacks `pwdlib`. Use `./backend/run-dev.sh` or `cd backend && ../.venv/bin/python -m uvicorn app.main:app --reload`. `python-docx` is the package name, while `docx` is its import name. See [DATABASE.md](DATABASE.md) for TablePlus settings, the full schema, migration commands, and the optional Docker setup.

## Application architecture

```text
frontend/
  src/app/              Next.js pages: overview, chat, upload, integrations, embed, auth
  public/embed.js       external website launcher and inline iframe helper
  src/components/       app shell, auth, sharing dialogs, Markdown answers, embedded chat
  src/lib/              typed API client, Zod validation, brand formatting
  src/app/style.css     Tailwind import, themes, responsive UI
backend/
  app/controllers/      FastAPI HTTP routes (MVC controllers)
  app/schemas/          request/response validation (Pydantic)
  app/models/           SQLAlchemy entities and relationships
  app/repositories/     website-scoped database access
  app/services/         document parsing, retrieval, chat, analytics, website logic
  app/integrations/     Gemini chat and embedding adapter
  app/security.py       password hashing, JWT, cookies, CSRF
  app/dependencies.py   authentication, authorization, rate limiting
  app/main.py           app composition, CORS, errors, security headers
  alembic/              versioned PostgreSQL migrations
  scripts/              local database creation, seeding, verification
  tests/                API, security, schema, provider-contract tests
```

The frontend validates form input with Zod and calls the FastAPI backend with `credentials: include`. FastAPI validates again with Pydantic and identifies the user from an HttpOnly signed JWT cookie. Upload processing extracts text and headings, writes file and chunk metadata to PostgreSQL, and indexes each user's chunks in a separate FAISS directory. Chat embeds the question with Gemini, searches that user's index, filters by `MIN_RELEVANCE`, and asks Gemini for a structured answer restricted to retrieved excerpts. Owners can rename, delete, and share conversations with registered users. Shared users can read the complete conversation and cited excerpts but cannot send messages or change the conversation. Markdown answers render without raw HTML; numeric answer tables can also display a bar chart.

### Database relationships

The twelve application tables are `users`, `conversations`, `conversation_shares`, `messages`, `chat_history`, `uploaded_files`, `user_sessions`, `document_chunks`, `website_integrations`, `website_documents`, `website_conversations`, and `website_messages`. `website_documents` holds manual, owner-validated assignments; an integration can instead select `all_owner` mode to search all completed documents owned by its account, including future uploads. Website visitors receive separate signed tokens and conversation/message rows. Deleting a conversation removes its messages, history, and shares. Deleting a file cascades to its chunks and website assignments and rebuilds that user's FAISS index. See [DATABASE.md](DATABASE.md) for constraints and relationships.

PostgreSQL tables are created by `alembic upgrade head`; backend startup checks that the database is at the current migration revision. The local database is dedicated to this project. See [DATABASE.md](DATABASE.md) for all relationships, indexes, constraints, and TablePlus instructions.

## Authentication and security

Registration and login use Argon2 password hashes. Login creates a signed HS256 JWT with issuer, audience, issue time, expiry, ID, and CSRF claim. The JWT is held in an HttpOnly, SameSite=Lax cookie, and its ID is recorded in `user_sessions`. Mutations require a matching `X-CSRF-Token` header and CSRF cookie; the frontend sends it automatically. Logout revokes the JWT ID in PostgreSQL and clears both cookies, so replay of that token fails. Protected routes resolve the current user and active session from the JWT. Conversation reads allow the owner or an explicitly shared viewer; writes, files, analytics, and vectors remain owner-scoped. Login/register are rate limited by client IP; authenticated mutations are rate limited by user. This limiter is in process and should be replaced with a shared store for a multi-worker deployment.

Sessions issued before the Lumio rename need a fresh sign-in because the cookie names and JWT issuer changed. Stored documents and conversations remain in the database.

CORS allows credentials only for exact configured origins, with no wildcard. Non-local origins require HTTPS and secure cookies. The API adds `nosniff`, no-referrer, frame-denial, and no-store headers. SQLAlchemy binds query values rather than building SQL from user input. Uploaded file paths are generated from IDs under an owner directory; accepted extensions, signatures/containers, size, and extractability are checked. Answers render with Markdown without raw HTML support; source excerpts are escaped text. Provider keys and database credentials are read from backend environment variables and ignored by Git. Use HTTPS, a shared rate limiter, and durable object/index storage for production.

## API and error contract

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/health` | Public | Database health |
| POST | `/auth/register` | Public | Create account, set session cookies |
| POST | `/auth/login` | Public | Sign in, set session cookies |
| GET | `/auth/me` | Authenticated | Current user |
| POST | `/auth/logout` | Authenticated + CSRF | Clear session cookies |
| GET | `/documents` | Authenticated | Own documents |
| POST | `/documents/upload` | Authenticated + CSRF | Upload one supported file in `file` field |
| DELETE | `/documents/{id}` | Authenticated + CSRF | Delete own document and vectors |
| POST | `/ask` | Authenticated + CSRF | Ask `{ "question": "...", "session_id": null }` |
| GET | `/sessions` | Authenticated | List owned and explicitly shared conversations |
| GET | `/sessions/{id}` | Owner or shared viewer | Conversation details and view-only permission |
| GET | `/sessions/{id}/messages` | Owner or shared viewer | Complete saved conversation and citations |
| PATCH | `/sessions/{id}` | Owner + CSRF | Rename conversation |
| DELETE | `/sessions/{id}` | Owner + CSRF | Delete conversation and history |
| GET | `/sessions/{id}/shares` | Owner | List viewers |
| POST | `/sessions/{id}/shares` | Owner + CSRF | Share with a registered email |
| DELETE | `/sessions/{id}/shares/{user_id}` | Owner + CSRF | Revoke view access |
| GET/POST/PUT/DELETE | `/integrations` and `/integrations/{id}` | Owner; CSRF for writes | Website configuration and revocation |
| PUT | `/integrations/{id}/documents` | Owner + CSRF | Assign website knowledge base |
| GET | `/public/integrations/{id}/bootstrap` | Authorized host origin | Issue website-scoped visitor token |
| POST | `/public/integrations/{id}/server-token` | Server API key | Issue website-scoped visitor token |
| POST | `/public/chat/ask` | Visitor token | Ask only documents allowed by this website's access mode |
| GET | `/public/chat/conversations/{id}/messages` | Same visitor token | Read a website visitor transcript |
| POST | `/integrations/{id}/rotate-key` | Owner + CSRF | Replace the server API key and invalidate visitor tokens |
| GET | `/integrations/{id}/conversations` | Owner | List visitor conversations and usage |
| GET | `/analytics` | Authenticated | Own metrics, charts, table, graph |

`/ask` returns `answer`, `found_in_documents`, `sources`, and `session_id`. Each source has `document_id`, `filename`, `page_number`, `section`, `chunk_id`, and `excerpt`. Errors return `{ "error": { "code": "...", "message": "...", "request_id": "..." } }`; invalid requests also include `fields`. The API uses 400 for invalid files, 401 for missing/invalid sessions, 403 for CSRF failures, 404 for data outside the user's workspace, 409 for duplicate accounts, 413 for large uploads, 422 for schema validation, 429 for rate limits, 502 for unverified AI citations, and 503 for provider/index failures. Unexpected errors are logged with a request ID and return a generic 500.

## Grounding and evaluation

PDF page references are one-based from the original file. DOCX, TXT, and Markdown have no page number. PDF headings use bold text cues, TXT headings use conservative detection, DOCX uses heading styles and includes table text, and Markdown preserves heading paths, fenced code, and tables. If no heading is detected, citations say `Section not identified`. Image-only PDFs require OCR before indexing. The default `MIN_RELEVANCE=0.35` is an initial value, not a validated accuracy guarantee. Review answers, citations, partial questions, conflicting documents, and absent questions on the actual corpus. Retrieved similarity alone cannot prove factual support.

Create a CSV with `question,present` columns (`1` when the answer is present, `0` when absent). From `backend/`, run `../.venv/bin/python calibrate.py owner@example.com questions.csv` to estimate a threshold for that user's documents, then inspect false positives and cited answers. Recalibrate when the corpus or embedding model changes. Stored FAISS metadata includes the embedding model fingerprint; if the index is missing or incompatible, it is rebuilt from PostgreSQL chunks, which incurs Gemini embedding usage. Keep one backend worker with local FAISS; concurrent workers need coordinated indexing.

After changing document parsing, reprocess already uploaded originals with `cd backend && ../.venv/bin/python -m scripts.reindex_documents`. Use `--owner USER_ID` to limit this to one user. This replaces stored chunks and their FAISS vectors; old chat messages retain their original citation snapshots. If every answer is unavailable, verify that the signed-in user owns completed documents, check the backend logs for search scores and Gemini failures, and confirm `GEMINI_MODEL` is available to your API key. A provider or broken-index error returns 502/503 instead of an unavailable answer.

## Verification

```bash
cd backend && ../.venv/bin/python -m pytest -q
cd ../frontend && npm test && npm run typecheck && npm run build
```

The default tests use SQLite and a deterministic Gemini substitute for upload, citation, refusal, auth, user isolation, JWT, CSRF, CORS, validation, and failure paths. The optional `RUN_POSTGRES_INTEGRATION=1 ../.venv/bin/python -m pytest -q tests/test_postgres_integration.py` from `backend/` exercises the real PostgreSQL database with disposable accounts. A live Gemini key is needed for provider integration. Deployment also needs HTTPS, shared rate limiting, and persistent uploads/index storage.
