import os

DEFAULTS = {
    "SECRET_KEY": "test-secret-key-with-at-least-32-characters",
    "DB_USER": "test",
    "DB_PASS": "test",
    "POSTGRES_DATABASE": "test",
    "DB_HOST": "localhost",
    "DB_PORT": "5432",
    "DB_SSL_MODE": "disable",
    "OPENAI_API_KEY": "sk-test-placeholder",
    "PINECONE_API_KEY": "pc-test-placeholder",
    "PINECONE_INDEX_HOST": "https://test.svc.pinecone.io",
    "AWS_ACCESS_KEY_ID": "test",
    "AWS_SECRET_ACCESS_KEY": "test",
    "AWS_REGION": "us-east-1",
    "S3_BUCKET_NAME": "test-bucket",
}

for key, value in DEFAULTS.items():
    os.environ.setdefault(key, value)

# API tests drop and recreate every table, so they only run against a database named
# explicitly for them (e.g. VAG_TEST_DATABASE=vag_test), never the one from .env.
TEST_DATABASE = os.environ.get("VAG_TEST_DATABASE")
if TEST_DATABASE:
    os.environ["POSTGRES_DATABASE"] = TEST_DATABASE

# Imports below must run after the environment defaults above are in place.
from collections.abc import AsyncIterator  # noqa: E402
from unittest.mock import MagicMock  # noqa: E402

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.exc import SQLAlchemyError  # noqa: E402


@pytest.fixture(scope="session")
async def database() -> AsyncIterator[None]:
    """Create the schema in the throwaway VAG_TEST_DATABASE, or skip the API tests.

    Connection settings come from DB_HOST/DB_PORT/DB_USER/DB_PASS. Every table in that
    database is dropped before and after the run.
    """
    if not TEST_DATABASE:
        pytest.skip("Set VAG_TEST_DATABASE to a throwaway PostgreSQL database to run API tests")

    from app import models  # noqa: F401
    from app.core.database import Base, engine

    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
            await connection.run_sync(Base.metadata.create_all)
    except (OSError, SQLAlchemyError) as exc:
        pytest.skip(f"PostgreSQL is not available for API tests: {exc}")
    yield
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
async def clean_database(database: None) -> AsyncIterator[None]:
    yield
    from app.core.database import engine

    async with engine.begin() as connection:
        await connection.execute(
            text("TRUNCATE query_history, activities, documents, users RESTART IDENTITY CASCADE")
        )


@pytest.fixture
def providers(monkeypatch: pytest.MonkeyPatch) -> dict[str, MagicMock]:
    """Replace S3, Pinecone and the ingestion pipeline with in-memory fakes."""
    from app.api.v1 import documents

    s3 = MagicMock()
    s3.presigned_get_url.return_value = "https://s3.example.test/signed"
    pinecone = MagicMock()
    processed: list = []

    async def fake_process_document(document_id) -> None:
        processed.append(document_id)

    monkeypatch.setattr(documents, "s3_storage", s3)
    monkeypatch.setattr(documents, "pinecone_store", pinecone)
    monkeypatch.setattr(documents, "process_document", fake_process_document)
    return {"s3": s3, "pinecone": pinecone, "processed": processed}  # type: ignore[dict-item]


@pytest.fixture
async def client(clean_database: None) -> AsyncIterator[AsyncClient]:
    from app.api.v1.auth import failed_logins
    from app.main import app

    failed_logins._attempts.clear()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http:
        yield http


@pytest.fixture(scope="session")
def password() -> str:
    """Throwaway password generated per run, so no credential-like literal sits in the repo."""
    import secrets

    return secrets.token_urlsafe(16)


@pytest.fixture
def register(client: AsyncClient, password: str):
    """Return a coroutine that registers a user and yields its Authorization header."""

    async def _register(email: str = "luatsu@example.vn") -> dict[str, str]:
        response = await client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Nguyễn Văn A", "password": password},
        )
        assert response.status_code == 201, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _register
