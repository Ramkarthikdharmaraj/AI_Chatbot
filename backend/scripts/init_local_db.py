"""Create an isolated local PostgreSQL role/database without printing credentials.

Run from the repository root: .venv/bin/python backend/scripts/init_local_db.py
The current operating-system user must have PostgreSQL CREATEDB/CREATEROLE rights.
"""

import os
import secrets
from pathlib import Path

import psycopg
from psycopg import sql
from dotenv import dotenv_values, set_key
from sqlalchemy.engine import URL, make_url


DATABASE = "ai_chatbot"
ROLE = "ai_chatbot_app"
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def main():
    current = dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}
    previous = current.get("DATABASE_URL")
    password = None
    if previous:
        parsed = make_url(previous)
        if (parsed.drivername == "postgresql+psycopg" and parsed.database == DATABASE
                and parsed.username == ROLE and parsed.host == "127.0.0.1"):
            password = parsed.password

    with psycopg.connect("dbname=postgres", autocommit=True) as admin:
        with admin.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (ROLE,))
            role_exists = cursor.fetchone() is not None
            if role_exists and not password:
                raise RuntimeError("The application role exists but backend/.env has no matching password. "
                                   "Configure its DATABASE_URL instead of rotating an unknown credential.")
            if not password:
                password = secrets.token_urlsafe(36)

            if not ENV_FILE.exists():
                ENV_FILE.write_text((ENV_FILE.parent / ".env.example").read_text())
            os.chmod(ENV_FILE, 0o600)
            url = URL.create("postgresql+psycopg", username=ROLE, password=password,
                             host="127.0.0.1", port=5432, database=DATABASE)
            set_key(ENV_FILE, "DATABASE_URL", url.render_as_string(hide_password=False))
            if not current.get("JWT_SECRET"):
                set_key(ENV_FILE, "JWT_SECRET", secrets.token_urlsafe(48))

            if not role_exists:
                cursor.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {}").format(
                    sql.Identifier(ROLE), sql.Literal(password)))
                print(f"Created PostgreSQL role {ROLE}")
            cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DATABASE,))
            if cursor.fetchone() is None:
                cursor.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(
                    sql.Identifier(DATABASE), sql.Identifier(ROLE)))
                print(f"Created PostgreSQL database {DATABASE}")

    with psycopg.connect(dbname=DATABASE, user=ROLE, password=password, host="127.0.0.1", port=5432,
                         connect_timeout=5) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), current_user")
            print("Verified application connection:", *cursor.fetchone())
    print("Saved DATABASE_URL and JWT_SECRET in backend/.env (permissions 0600).")
    print("The database is ready for: cd backend && ../.venv/bin/alembic upgrade head")


if __name__ == "__main__":
    main()
