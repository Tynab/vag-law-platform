from datetime import date
from io import BytesIO
from uuid import uuid4

from PIL import Image

from app.main import app
from app.models.document import Document
from app.services.vag import (
    knowledge_to_chunks,
    legal_citation,
    legal_rerank,
    parse_legal_date,
    render_pages,
    split_with_overlap,
)


def test_routes_are_exposed_in_openapi() -> None:
    paths = app.openapi()["paths"]
    assert "/api/v1/documents" in paths
    assert "/api/v1/queries" in paths
    assert "/api/v1/activities/stats" in paths


def test_image_is_normalized_to_one_png_page() -> None:
    buffer = BytesIO()
    Image.new("RGB", (100, 60), "white").save(buffer, "JPEG")
    pages = render_pages(buffer.getvalue(), "image/jpeg")
    assert len(pages) == 1
    assert pages[0].page_number == 1
    assert pages[0].image_bytes.startswith(b"\x89PNG")


def test_overlap_split_and_chunk_source_metadata() -> None:
    pieces = split_with_overlap("A" * 120, size=50, overlap=10)
    assert len(pieces) == 3
    assert pieces[0][-10:] == pieces[1][:10]

    document = Document(
        id=uuid4(),
        owner_id=uuid4(),
        filename="legal-scan.pdf",
        content_type="application/pdf",
        size_bytes=100,
        checksum_sha256="0" * 64,
        s3_key="raw/key",
    )
    knowledge = {
        "document_title": "Nghị định mẫu",
        "document_number": "130/2025/NĐ-CP",
        "confidence": 0.98,
        "sections": [
            {
                "label": "Điều 1",
                "title": "Phạm vi",
                "content": "Nội dung pháp lý cần truy vấn.",
                "entities": ["Chính phủ"],
                "dates": ["2025"],
            }
        ],
    }
    chunks = knowledge_to_chunks(
        knowledge=knowledge,
        document=document,
        page_number=2,
        page_s3_key="pages/2.png",
    )
    assert chunks[0]["metadata"]["page_number"] == 2
    assert chunks[0]["metadata"]["page_s3_key"] == "pages/2.png"
    assert "Điều 1" in chunks[0]["text"]


def test_legal_date_citation_and_exact_reference_rerank() -> None:
    assert parse_legal_date("15/08/2025") == date(2025, 8, 15)
    metadata = {
        "filename": "nghi-dinh.pdf",
        "document_number": "130/2025/NĐ-CP",
        "page_number": 7,
        "article": "5",
        "clause": "2",
        "point": "a",
    }
    assert legal_citation(metadata) == "Điểm a, Khoản 2, Điều 5, 130/2025/NĐ-CP, trang 7"
    matches = [
        {"score": 0.70, "metadata": metadata},
        {"score": 0.80, "metadata": {"article": "9", "document_number": "khác"}},
    ]
    reranked = legal_rerank("Điểm a khoản 2 Điều 5 Nghị định 130/2025/NĐ-CP", matches)
    assert reranked[0]["metadata"]["article"] == "5"
    assert reranked[0]["score"] == 1.0


def test_parse_legal_date_formats() -> None:
    assert parse_legal_date("2025-08-15") == date(2025, 8, 15)
    assert parse_legal_date("ngày 15 tháng 8 năm 2025") == date(2025, 8, 15)
    assert parse_legal_date("31/02/2025") is None
    assert parse_legal_date("") is None
    assert parse_legal_date(None) is None


def test_database_tls_connect_args() -> None:
    import ssl

    import certifi

    from app.core.config import Settings

    assert Settings(db_ssl_mode="disable").database_connect_args == {"ssl": "disable"}
    assert Settings(db_ssl_mode="require").database_connect_args == {"ssl": "require"}
    assert "ssl" not in Settings().database_dsn

    cafile = certifi.where()  # any PEM bundle works for building the context
    verify_ca = Settings(db_ssl_mode="verify-ca", db_ssl_root_cert=cafile).database_connect_args
    assert isinstance(verify_ca["ssl"], ssl.SSLContext)
    assert verify_ca["ssl"].check_hostname is False
    verify_full = Settings(db_ssl_mode="verify-full", db_ssl_root_cert=cafile)
    assert verify_full.database_connect_args["ssl"].check_hostname is True


def test_phone_photos_are_rotated_upright() -> None:
    from app.services.vag import render_page

    image = Image.new("RGB", (200, 100), "white")
    exif = image.getexif()
    exif[0x0112] = 6  # Orientation: rotate 90° clockwise to display.
    buffer = BytesIO()
    image.save(buffer, "JPEG", exif=exif)
    page = render_page(buffer.getvalue(), "image/jpeg", 0)
    with Image.open(BytesIO(page.image_bytes)) as rendered:
        assert rendered.size == (100, 200)
