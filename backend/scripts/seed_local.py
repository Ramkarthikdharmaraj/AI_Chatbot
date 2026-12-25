"""Idempotently create one local development account; never run automatically."""

import os
import secrets
from pathlib import Path
from uuid import uuid4

from dotenv import dotenv_values, set_key
from sqlalchemy import func, select
from sqlalchemy.engine import make_url

from app.db import make_session_factory
from app.models import User
from app.schemas.api import RegisterRequest
from app.security import hash_password


ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def main():
    if not ENV_FILE.exists():
        raise RuntimeError("Create backend/.env and initialize the database first")
    values = dotenv_values(ENV_FILE)
    database_url = os.environ.get("DATABASE_URL") or values.get("DATABASE_URL")
    if not database_url or make_url(database_url).drivername != "postgresql+psycopg":
        raise RuntimeError("Seed script requires a PostgreSQL DATABASE_URL")
    email = os.environ.get("SEED_EMAIL") or values.get("SEED_EMAIL") or "local-demo@example.com"
    display_name = os.environ.get("SEED_DISPLAY_NAME") or values.get("SEED_DISPLAY_NAME") or "Local Demo"
    password = os.environ.get("SEED_PASSWORD") or values.get("SEED_PASSWORD")

    engine, session_factory = make_session_factory(database_url)
    try:
        with session_factory() as session:
            if session.scalar(select(User.id).where(func.lower(User.email) == email.lower())):
                print("Seed account already exists; no changes made:", email.lower())
                return
            if not password:
                password = secrets.token_urlsafe(24) + "Aa1!"
                set_key(ENV_FILE, "SEED_PASSWORD", password)
                os.chmod(ENV_FILE, 0o600)
            payload = RegisterRequest(email=email, display_name=display_name, password=password)
            session.add(User(id=str(uuid4()), email=payload.email, display_name=payload.display_name,
                             password_hash=hash_password(payload.password)))
            session.commit()
            print("Created local seed account:", payload.email)
            print("Its password is stored as SEED_PASSWORD in backend/.env (not printed).")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
