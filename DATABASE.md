# Local PostgreSQL database

The application now uses PostgreSQL through SQLAlchemy and `psycopg`. The local Homebrew PostgreSQL 17 server has a dedicated `ai_chatbot` database and `ai_chatbot_app` login role. The role password and database URL are stored only in the ignored `backend/.env` file, with file permissions `0600`.

## Create and initialize

From the repository root on a Mac with Homebrew PostgreSQL 17:

```bash
brew services start postgresql@17
pg_isready -h 127.0.0.1 -p 5432
python3.13 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python backend/scripts/init_local_db.py
cd backend
../.venv/bin/alembic upgrade head
../.venv/bin/python -m scripts.seed_local
../.venv/bin/python -m scripts.verify_database
```

`init_local_db.py` is idempotent. It creates the app role and database if absent, generates a strong database password, and writes `DATABASE_URL` plus a random `JWT_SECRET` to `backend/.env`. It does not replace an existing role's unknown password. The seed script creates a local development user only when run explicitly. Its generated `SEED_PASSWORD` is stored in `backend/.env`; no credentials are printed. Set `GEMINI_API_KEY` there before running the full chatbot backend.

To inspect the migration state and compare the ORM to the live schema:

```bash
cd backend
../.venv/bin/alembic current
../.venv/bin/alembic check
../.venv/bin/python -m scripts.verify_database
```

For future schema changes, create a migration with `../.venv/bin/alembic revision --autogenerate -m "description"`, review the generated file, then run `../.venv/bin/alembic upgrade head`. The backend checks the migration revision at startup. It does not create PostgreSQL tables implicitly.

The optional `compose.yaml` runs a separate PostgreSQL 17 container on host port 5433 to avoid conflicting with the native server on 5432. For that route, copy `.env.compose.example` to root `.env`, fill `POSTGRES_PASSWORD`, run `docker compose up -d postgres`, and set the backend `DATABASE_URL` to the container credentials with host port 5433. Compose creates the database and role; then run the Alembic migration and seed commands. The native setup above is already initialized on this machine.

## TablePlus connection

Create a new **PostgreSQL** connection in TablePlus:

| Field | Value |
| --- | --- |
| Name | Lumio local |
| Host | `127.0.0.1` |
| Port | `5432` |
| User | `ai_chatbot_app` |
| Password | The password in `DATABASE_URL` inside `backend/.env` |
| Database | `ai_chatbot` |
| SSL | Disabled for this local-only connection |

In TablePlus, choose **Create a new connection → PostgreSQL**, enter those fields, select **Test**, then **Connect**. The twelve application tables appear under the `public` schema. The TablePlus role can inspect all rows; per-user and per-website permissions are enforced on the application API.

To view question/answer text from the normalized history table in TablePlus, run:

```sql
SELECT h.id, u.email, q.content AS question, a.content AS answer, h.created_at
FROM chat_history AS h
JOIN users AS u ON u.id = h.owner_id
JOIN messages AS q ON q.id = h.question_message_id
JOIN messages AS a ON a.id = h.answer_message_id
ORDER BY h.created_at DESC;
```

## Schema and relationships

| Table | Primary key | Main relationships and purpose |
| --- | --- | --- |
| `users` | `id` | Unique case-insensitive email, display name, Argon2 password hash |
| `user_sessions` | `id` (JWT ID) | `user_id → users.id`; expiry and revocation |
| `conversations` | `id` | `owner_id → users.id`; optional owner-defined title; owns messages |
| `conversation_shares` | `id` | `conversation_id → conversations.id`, `user_id → users.id`; unique read-only viewer per conversation |
| `messages` | `id` | `session_id → conversations.id`; constrained user/assistant role, saved citations |
| `chat_history` | `id` | `owner_id → users.id`; references one conversation and its question/answer messages |
| `uploaded_files` | `id` | `owner_id → users.id`; original filename, type, path, processing status |
| `document_chunks` | `id` | `document_id → uploaded_files.id`; indexed content, page, section, vector reference |
| `website_integrations` | `id` | `owner_id → users.id`; brand, authorized origins, hashed server key, token version, status, selected/all-owner document mode |
| `website_documents` | `(website_id, document_id)` | `website_id → website_integrations.id`, `document_id → uploaded_files.id`; assigned knowledge base |
| `website_conversations` | `id` | `website_id → website_integrations.id`; signed visitor ID and conversation timestamp |
| `website_messages` | `id` | `conversation_id → website_conversations.id`; visitor/assistant content, sources, Gemini token usage |

Every ownership FK is indexed and non-null. File type, processing status, message role, chunk order, and page values have database constraints. `chat_history` has composite foreign keys that ensure both messages belong to its conversation and owner. Related records use cascade deletion. The original files remain in `backend/uploads/`; FAISS vectors remain in `backend/vector_store/`. PostgreSQL stores their metadata and relationships.

The authentication dependency validates a signed, unrevoked JWT. Documents, analytics, and vectors are scoped to their owner. Conversation reads require ownership or an explicit `conversation_shares` row. Rename, delete, share management, and sending messages require ownership. Website integration management requires its owner. Public website chat uses a separate, short-lived JWT scoped to one website and visitor; retrieved chunks must belong to the owner and either the website's selected documents or all completed owner documents when that website explicitly uses `all_owner` mode. The latter resolves current owner documents at question time, so upload and deletion use the existing document/index pipeline without copying rows or vectors. Users without a share receive 404; shared viewers receive 403 on writes.

## Verification completed locally

- Alembic revision `b8c2e4d917a0` adds the website document access mode and is applied to the local database.
- The read-only verifier checks twelve application tables, sixteen foreign-key column relationships, cascade rules, owner constraints, indexes, checks, and uniqueness.
- A PostgreSQL-backed FastAPI integration test passed for registration, upload, chat-history persistence, cross-user denial, and deletion. The seed user remains; temporary test users were removed.

The full chatbot still requires a real `GEMINI_API_KEY` in `backend/.env`. Database verification used a deterministic Gemini substitute and did not consume API credits.
