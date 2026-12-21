"""API tests against a real PostgreSQL database with S3/Pinecone/OpenAI faked out."""

from datetime import date
from uuid import uuid4

import jwt
from httpx import AsyncClient

from app.core.config import settings
from app.core.database import AsyncSessionFactory
from app.models.document import Document, DocumentStatus

PDF = ("scan.pdf", b"%PDF-1.4 fake", "application/pdf")


async def upload(client: AsyncClient, headers: dict[str, str], **form: str) -> dict:
    response = await client.post(
        "/api/v1/documents", headers=headers, files={"file": PDF}, data=form
    )
    assert response.status_code == 202, response.text
    return response.json()


async def set_status(document_id: str, status: str) -> None:
    async with AsyncSessionFactory() as db:
        document = await db.get(Document, document_id)
        assert document is not None
        document.status = status
        await db.commit()


async def test_register_login_and_me(client: AsyncClient, register, password: str) -> None:
    headers = await register()
    me = await client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "luatsu@example.vn"

    duplicate = await client.post(
        "/api/v1/auth/register",
        json={"email": "LuatSu@Example.vn", "full_name": "Bê", "password": password},
    )
    assert duplicate.status_code == 409

    login = await client.post(
        "/api/v1/auth/login", data={"username": "luatsu@example.vn", "password": password}
    )
    assert login.status_code == 200
    wrong = await client.post(
        "/api/v1/auth/login", data={"username": "luatsu@example.vn", "password": password[::-1]}
    )
    unknown = await client.post(
        "/api/v1/auth/login", data={"username": "khong-co@example.vn", "password": password}
    )
    assert wrong.status_code == unknown.status_code == 401


async def test_rejects_tokens_that_are_not_access_tokens(client: AsyncClient, register) -> None:
    await register()
    token = jwt.encode(
        {"sub": str(uuid4()), "type": "refresh", "ver": 0, "exp": 9999999999},
        settings.secret_key,
        "HS256",
    )
    response = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


async def test_upload_validates_and_schedules_processing(
    client: AsyncClient, register, providers
) -> None:
    headers = await register()
    bad_type = await client.post(
        "/api/v1/documents", headers=headers, files={"file": ("a.txt", b"hi", "text/plain")}
    )
    assert bad_type.status_code == 415
    bad_url = await client.post(
        "/api/v1/documents", headers=headers, files={"file": PDF}, data={"source_url": "ftp:/x"}
    )
    assert bad_url.status_code == 422
    too_long = await client.post(
        "/api/v1/documents", headers=headers, files={"file": PDF}, data={"practice_area": "x" * 161}
    )
    assert too_long.status_code == 422

    document = await upload(client, headers, practice_area="  Thuế ", matter_reference="")
    assert document["status"] == "uploaded"
    assert document["practice_area"] == "Thuế"
    assert document["matter_reference"] is None
    providers["s3"].upload_bytes.assert_called_once()
    assert [str(item) for item in providers["processed"]] == [document["id"]]


async def test_upload_reports_storage_failure_without_leaking_details(
    client: AsyncClient, register, providers
) -> None:
    from botocore.exceptions import EndpointConnectionError

    headers = await register()
    providers["s3"].upload_bytes.side_effect = EndpointConnectionError(
        endpoint_url="http://internal-s3:9000"
    )
    response = await client.post("/api/v1/documents", headers=headers, files={"file": PDF})
    assert response.status_code == 502
    assert "internal-s3" not in response.text
    listing = await client.get("/api/v1/documents", headers=headers)
    assert listing.json() == []


async def test_documents_are_isolated_per_user(client: AsyncClient, register, providers) -> None:
    owner = await register("a@example.vn")
    other = await register("b@example.vn")
    document = await upload(client, owner)
    assert (
        await client.get(f"/api/v1/documents/{document['id']}", headers=other)
    ).status_code == 404
    assert (await client.get("/api/v1/documents", headers=other)).json() == []


async def test_metadata_update_rules(client: AsyncClient, register, providers) -> None:
    headers = await register()
    document = await upload(client, headers)
    await set_status(document["id"], DocumentStatus.READY)
    url = f"/api/v1/documents/{document['id']}"

    cleared = await client.patch(url, headers=headers, json={"jurisdiction": None})
    assert cleared.status_code == 422
    blank = await client.patch(url, headers=headers, json={"jurisdiction": "  "})
    assert blank.status_code == 422
    dates = await client.patch(
        url, headers=headers, json={"effective_date": "2026-05-01", "expiry_date": "2026-01-01"}
    )
    assert dates.status_code == 422

    # Re-submitting unchanged values is a no-op: no verification stamp, no re-index.
    unchanged = await client.patch(
        url, headers=headers, json={"legal_status": "unknown", "jurisdiction": "Việt Nam"}
    )
    assert unchanged.status_code == 200
    assert unchanged.json()["legal_status_verified_at"] is None
    assert unchanged.json()["status"] == "ready"

    # Fields that are not stored on the vectors are saved without re-indexing.
    title = await client.patch(url, headers=headers, json={"title": "Nghị định 130"})
    assert title.json()["title"] == "Nghị định 130"
    assert title.json()["status"] == "ready"
    providers["pinecone"].delete_document.assert_not_called()

    status = await client.patch(
        url, headers=headers, json={"legal_status": "effective", "effective_date": "2025-08-15"}
    )
    body = status.json()
    assert body["legal_status"] == "effective"
    assert body["legal_status_verified_at"] is not None
    assert body["effective_date"] == date(2025, 8, 15).isoformat()
    assert body["status"] == "uploaded"
    providers["pinecone"].delete_document.assert_called_once()
    assert [str(item) for item in providers["processed"]][-1] == document["id"]


async def test_reprocess_only_failed_documents(client: AsyncClient, register, providers) -> None:
    headers = await register()
    document = await upload(client, headers)
    url = f"/api/v1/documents/{document['id']}/reprocess"
    assert (await client.post(url, headers=headers)).status_code == 409

    await set_status(document["id"], DocumentStatus.FAILED)
    response = await client.post(url, headers=headers)
    assert response.status_code == 202
    assert response.json()["status"] == "uploaded"
    assert response.json()["error_message"] is None
    providers["pinecone"].delete_document.assert_called_once()


async def test_delete_and_stats(client: AsyncClient, register, providers) -> None:
    headers = await register()
    document = await upload(client, headers)
    url = f"/api/v1/documents/{document['id']}"
    assert (await client.delete(url, headers=headers)).status_code == 409

    stats = (await client.get("/api/v1/activities/stats", headers=headers)).json()
    assert stats["total_documents"] == 1

    await set_status(document["id"], DocumentStatus.READY)
    assert (await client.delete(url, headers=headers)).status_code == 204
    assert (await client.get(url, headers=headers)).status_code == 404
    providers["s3"].delete_prefix.assert_called_once()

    actions = [
        item["action"] for item in (await client.get("/api/v1/activities", headers=headers)).json()
    ]
    assert actions[0] == "document.deleted"
    assert "document.uploaded" in actions


async def test_query_without_ready_documents_returns_404(client: AsyncClient, register) -> None:
    headers = await register()
    response = await client.post(
        "/api/v1/queries", headers=headers, json={"question": "Điều 5 quy định gì?"}
    )
    assert response.status_code == 404


async def test_logout_revokes_issued_tokens(client: AsyncClient, register) -> None:
    headers = await register()
    assert (await client.post("/api/v1/auth/logout", headers=headers)).status_code == 204
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401


async def test_tokens_without_expiry_are_rejected(client: AsyncClient, register) -> None:
    await register()
    me = await client.get("/api/v1/auth/me", headers=await register("c@example.vn"))
    token = jwt.encode(
        {"sub": me.json()["id"], "type": "access", "ver": 0}, settings.secret_key, "HS256"
    )
    response = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


async def test_upload_without_or_over_content_length_is_refused(
    client: AsyncClient, register
) -> None:
    headers = await register()
    too_big = {**headers, "Content-Length": str(settings.max_upload_size_bytes * 2)}
    response = await client.post("/api/v1/documents", headers=too_big, content=b"x")
    assert response.status_code == 413
