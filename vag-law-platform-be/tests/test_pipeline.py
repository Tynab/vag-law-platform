"""Ingestion and answering, end to end against PostgreSQL, with in-memory S3/Pinecone/OpenAI."""

import json
from datetime import date
from types import SimpleNamespace
from uuid import UUID, uuid4

import pymupdf
import pytest
from botocore.exceptions import ClientError
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionFactory
from app.models.document import Document, DocumentChunk, DocumentStatus, LegalStatus
from app.models.user import User
from app.schemas.query import QueryRequest
from app.services import vag


class FakeS3:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def upload_bytes(self, data: bytes, key: str, content_type: str) -> None:
        self.objects[key] = data

    def download_bytes(self, key: str) -> bytes:
        if key not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        return self.objects[key]

    def presigned_get_url(self, key: str) -> str:
        return f"https://s3.test/{key}"

    def delete_prefix(self, prefix: str) -> None:
        for key in [key for key in self.objects if key.startswith(prefix)]:
            del self.objects[key]


class FakePinecone:
    def __init__(self) -> None:
        self.vectors: dict[str, dict] = {}

    def upsert(self, *, user_id, vectors, batch_size: int = 100) -> int:
        for vector in vectors:
            self.vectors[vector["id"]] = vector
        return len(vectors)

    def query(self, *, user_id, vector, top_k, document_ids=None) -> list[dict]:
        allowed = {str(item) for item in document_ids or []}
        return [
            {"id": item["id"], "score": 0.7, "metadata": dict(item["metadata"])}
            for item in self.vectors.values()
            if not allowed or item["metadata"]["document_id"] in allowed
        ][:top_k]

    def delete_document(self, *, user_id, document_id) -> None:
        for key in [key for key in self.vectors if key.startswith(f"{document_id}:")]:
            del self.vectors[key]


def page_knowledge(page_number: int, **overrides) -> dict:
    knowledge = {
        "document_title": "Nghị định mẫu",
        "document_number": "130/2025/NĐ-CP",
        "document_type": "Nghị định",
        "issuing_authority": "Chính phủ",
        "jurisdiction": "Việt Nam",
        "issued_date": "01/08/2025",
        "effective_date": "15/08/2025",
        "expiry_date": "",
        "full_text": f"Nội dung trang {page_number}",
        "sections": [
            {
                "label": f"Điều {page_number}",
                "title": "Phạm vi",
                "article": str(page_number),
                "clause": "1",
                "point": "",
                "content": f"Quy định tại trang {page_number}.",
                "entities": [],
                "dates": [],
                "legal_references": [],
            }
        ],
        "continues_from_previous_page": False,
        "continues_to_next_page": False,
        "visual_notes": [],
        "uncertain_text": [],
        "confidence": 0.9,
    }
    knowledge.update(overrides)
    return knowledge


class FakeOpenAI:
    """Returns page extractions, a canned answer and constant embeddings."""

    def __init__(self) -> None:
        self.page_calls = 0
        self.answer: dict = {
            "answer": "Điều 1 quy định phạm vi.",
            "key_points": ["Phạm vi"],
            "legal_basis": [
                {"statement": "Điều 1 Nghị định 130/2025/NĐ-CP", "evidence_ids": ["E1"]},
                {"statement": "Điều 99 Luật không có trong kho", "evidence_ids": ["E42"]},
            ],
            "uncertainties": [],
            "disclaimer": "Chỉ để tham khảo.",
        }
        self.page_override: dict = {}
        self.refuse_pages = False
        self.responses = SimpleNamespace(create=self._create_response)
        self.embeddings = SimpleNamespace(create=self._create_embeddings)

    async def _create_response(self, **kwargs):
        if kwargs["text"]["format"]["name"] == "page_knowledge":
            self.page_calls += 1
            if self.refuse_pages:
                return SimpleNamespace(status="completed", output_text="")
            prompt = kwargs["input"][0]["content"][0]["text"]
            page_number = int(prompt.split("trang ")[1].split(" ")[0])
            payload = page_knowledge(page_number, **self.page_override)
        else:
            payload = self.answer
        return SimpleNamespace(status="completed", output_text=json.dumps(payload))

    async def _create_embeddings(self, *, model, input, dimensions):
        return SimpleNamespace(
            data=[
                SimpleNamespace(index=index, embedding=[0.1] * dimensions)
                for index, _ in enumerate(input)
            ]
        )


@pytest.fixture
def fakes(monkeypatch, clean_database):
    s3, pinecone, openai_client = FakeS3(), FakePinecone(), FakeOpenAI()
    monkeypatch.setattr(vag, "s3_storage", s3)
    monkeypatch.setattr(vag, "pinecone_store", pinecone)
    monkeypatch.setattr(vag, "get_openai_client", lambda: openai_client)
    return SimpleNamespace(s3=s3, pinecone=pinecone, openai=openai_client)


async def make_document(fakes, *, pages: int = 2, **fields) -> UUID:
    with pymupdf.open() as pdf:
        for _ in range(pages):
            pdf.new_page()
        raw = pdf.tobytes()
    async with AsyncSessionFactory() as db:
        user = await db.scalar(select(User).where(User.email == "pipeline@example.vn"))
        if user is None:
            user = User(email="pipeline@example.vn", full_name="Pipeline", hashed_password="x")
            db.add(user)
            await db.flush()
        document_id = uuid4()
        key = f"users/{user.id}/documents/{document_id}/raw/scan.pdf"
        fakes.s3.objects[key] = raw
        db.add(
            Document(
                id=document_id,
                owner_id=user.id,
                filename="scan.pdf",
                content_type="application/pdf",
                size_bytes=len(raw),
                checksum_sha256="0" * 64,
                s3_key=key,
                **fields,
            )
        )
        await db.commit()
        return document_id


async def load(document_id: UUID) -> Document:
    async with AsyncSessionFactory() as db:
        document = await db.get(Document, document_id)
        assert document is not None
        return document


async def test_ingestion_indexes_pages_and_keeps_text_in_postgres(fakes) -> None:
    document_id = await make_document(fakes)
    await vag.process_document(document_id)

    document = await load(document_id)
    assert document.status == DocumentStatus.READY
    assert (document.page_count, document.chunk_count) == (2, 2)
    assert document.document_number == "130/2025/NĐ-CP"
    assert document.effective_date == date(2025, 8, 15)

    async with AsyncSessionFactory() as db:
        chunks = list(await db.scalars(select(DocumentChunk).order_by(DocumentChunk.id)))
    assert [chunk.page_number for chunk in chunks] == [1, 2]
    assert "Quy định tại trang 1." in chunks[0].text
    # The vector store gets structure only: no legal text, no editable document metadata.
    metadata = next(iter(fakes.pinecone.vectors.values()))["metadata"]
    assert "chunk_text" not in metadata
    assert "legal_status" not in metadata
    assert any(key.endswith("page-0002.json") for key in fakes.s3.objects)


async def test_reprocessing_reuses_extracted_pages(fakes) -> None:
    document_id = await make_document(fakes)
    await vag.process_document(document_id)
    assert fakes.openai.page_calls == 2
    await vag.process_document(document_id)
    assert fakes.openai.page_calls == 2
    assert (await load(document_id)).status == DocumentStatus.READY


async def test_failed_extraction_marks_document_failed_without_internals(fakes) -> None:
    fakes.openai.refuse_pages = True
    document_id = await make_document(fakes)
    await vag.process_document(document_id)
    document = await load(document_id)
    assert document.status == DocumentStatus.FAILED
    assert document.error_message is not None
    assert "JSON" not in document.error_message
    assert "AI" in document.error_message


async def test_extraction_respects_manual_fields_and_column_limits(fakes) -> None:
    fakes.openai.page_override = {"document_title": "T" * 5000, "expiry_date": "01/01/2030"}
    document_id = await make_document(fakes, manual_metadata_fields=["expiry_date"])
    await vag.process_document(document_id)
    document = await load(document_id)
    assert document.status == DocumentStatus.READY
    assert document.title is not None and len(document.title) == 1000
    assert document.expiry_date is None


def request(question: str, **fields) -> QueryRequest:
    return QueryRequest(question=question, as_of_date=date(2026, 1, 1), **fields)


async def test_answer_flags_legal_basis_not_backed_by_evidence(fakes) -> None:
    document_id = await make_document(fakes, pages=1, legal_status=LegalStatus.EFFECTIVE)
    await vag.process_document(document_id)
    document = await load(document_id)

    response = await vag.answer_query(user_id=document.owner_id, request=request("Điều 1?"))
    assert response.legal_basis == ["Điều 1 Nghị định 130/2025/NĐ-CP [E1]"]
    assert any("Điều 99" in item for item in response.uncertainties)
    # Display metadata comes from PostgreSQL.
    assert response.sources[0].legal_status == LegalStatus.EFFECTIVE
    assert response.sources[0].document_number == "130/2025/NĐ-CP"
    assert response.sources[0].semantic_score == pytest.approx(0.7)


async def test_document_numbers_in_question_match_exactly(fakes) -> None:
    fakes.openai.page_override = {"document_number": "111/2020/NĐ-CP"}
    first = await make_document(fakes, pages=1)
    await vag.process_document(first)
    fakes.openai.page_override = {"document_number": "11/2020/NĐ-CP"}
    second = await make_document(fakes, pages=1)
    await vag.process_document(second)
    owner = (await load(first)).owner_id

    scope = await vag.resolve_legal_document_scope(owner, request("Nghị định 11/2020/NĐ-CP?"))
    assert [document.id for document in scope] == [second]

    both = await vag.resolve_legal_document_scope(
        owner, request("So sánh 11/2020/NĐ-CP và 111/2020/NĐ-CP")
    )
    assert {document.id for document in both} == {first, second}

    # An explicit selection wins over numbers mentioned in the question.
    chosen = await vag.resolve_legal_document_scope(
        owner, request("Nghị định 11/2020/NĐ-CP?", document_ids=[first])
    )
    assert [document.id for document in chosen] == [first]


async def test_no_scope_raises_no_evidence(fakes) -> None:
    with pytest.raises(vag.NoEvidenceError):
        await vag.answer_query(user_id=uuid4(), request=request("Điều 1?"))


def test_page_rendering_is_capped(monkeypatch) -> None:
    monkeypatch.setattr(settings, "vag_max_page_pixels", 800)
    with pymupdf.open() as pdf:
        pdf.new_page(width=5000, height=5000)
        raw = pdf.tobytes()
    page = vag.render_page(raw, "application/pdf", 0)
    with pymupdf.open(stream=page.image_bytes, filetype="png") as image:
        assert max(image[0].rect.width, image[0].rect.height) <= 800


async def test_failure_after_partial_writes_does_not_deadlock(fakes, monkeypatch) -> None:
    # Fail after the ingestion transaction already updated the document row (row lock held).
    real_record_activity = vag.record_activity

    async def flaky_record_activity(db, **kwargs):
        if kwargs["action"] == "document.processed":
            await db.flush()
            raise RuntimeError("boom")
        return await real_record_activity(db, **kwargs)

    monkeypatch.setattr(vag, "record_activity", flaky_record_activity)
    document_id = await make_document(fakes, pages=1)
    await vag.process_document(document_id)
    assert (await load(document_id)).status == DocumentStatus.FAILED
