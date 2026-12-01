"""Test setup: a throwaway Postgres database with the real migration and seed data.

Set TEST_DATABASE_URL to point at an empty database you're happy to wipe.
"""

import os
import time
from pathlib import Path

import jwt
import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[2]
TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5432/support_mate_test")
SECRET = "test-secret-at-least-32-characters-long!!"

os.environ["DATABASE_URL"] = TEST_DB
os.environ["SUPABASE_JWT_SECRET"] = SECRET
os.environ["ANTHROPIC_API_KEY"] = ""

USERS = {
    "admin": "00000000-0000-4000-8000-000000000001",
    "coordinator": "00000000-0000-4000-8000-000000000002",
    "therapist": "00000000-0000-4000-8000-000000000003",
    "speech": "00000000-0000-4000-8000-000000000004",
    "worker": "00000000-0000-4000-8000-000000000005",
    "participant": "00000000-0000-4000-8000-000000000006",
    "carer": "00000000-0000-4000-8000-000000000007",
}
SAM = "10000000-0000-4000-8000-000000000001"
JORDAN = "10000000-0000-4000-8000-000000000002"


def reset_database() -> None:
    with psycopg.connect(TEST_DB, autocommit=True) as conn:
        conn.execute("drop schema if exists public cascade; drop schema if exists auth cascade;")
        conn.execute("drop schema if exists extensions cascade; create schema public;")
        conn.execute((Path(__file__).parent / "auth_stub.sql").read_text())
        for migration in sorted((ROOT / "supabase" / "migrations").glob("*.sql")):
            conn.execute(migration.read_text())
        conn.execute((ROOT / "supabase" / "seed.sql").read_text())


@pytest.fixture(scope="session", autouse=True)
def database():
    reset_database()
    yield


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


def token(user: str, secret: str = SECRET, expires_in: int = 3600) -> str:
    now = int(time.time())
    return jwt.encode(
        {"sub": USERS[user], "aud": "authenticated", "role": "authenticated", "iat": now, "exp": now + expires_in},
        secret,
        algorithm="HS256",
    )


def auth(user: str) -> dict:
    return {"Authorization": f"Bearer {token(user)}"}
