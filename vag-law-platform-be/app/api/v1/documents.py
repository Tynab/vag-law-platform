import asyncio
import logging
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from pydantic import HttpUrl, TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.core.upstream import UPSTREAM_ERRORS
from app.models.document import Confidentiality, Document, DocumentStatus, LegalStatus
from app.models.user import User
from app.schemas.document import DocumentDownload, DocumentMetadataUpdate, DocumentRead
from app.services.activity import record_activity
from app.services.pinecone_store import pinecone_store
from app.services.s3 import s3_storage
from app.services.vag import process_document, sha256_bytes

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/documents", tags=["Documents"])
ALLOWED_TYPES = {"application/pdf", "image/png", "image/jpeg", "image/webp"}
LEGAL_STATUSES = {
    LegalStatus.UNKNOWN,
    LegalStatus.DRAFT,
    LegalStatus.EFFECTIVE,
    LegalStatus.PARTIALLY_EFFECTIVE,
    LegalStatus.EXPIRED,
    LegalStatus.REPEALED,
}
CONFIDENTIALITY_LEVELS = {
    Confidentiality.PUBLIC,
    Confidentiality.INTERNAL,
    Confidentiality.CONFIDENTIAL,
    Confidentiality.PRIVILEGED,
}
# Columns that must never be cleared through the metadata endpoint.
NON_NULLABLE_FIELDS = {"legal_status", "jurisdiction", "confidentiality"}
# Fields copied into each Pinecone vector's metadata; changing them requires re-indexing.
INDEXED_FIELDS = {
    "document_number",
    "document_type",
    "legal_status",
    "effective_date",
    "expiry_date",
    "matter_reference",
    "confidentiality",
}
UPLOAD_TEXT_LIMITS = {"jurisdiction": 120, "practice_area": 160, "matter_reference": 255}
_http_url = TypeAdapter(HttpUrl)


async def owned_document(document_id: UUID, user_id: UUID, db: AsyncSession) -> Document:
    document = await db.scalar(
        select(Document).where(Document.id == document_id, Document.owner_id == user_id)
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu.")
    return document


def upstream_unavailable(action: str, exc: Exception) -> HTTPException:
    logger.exception("Upstream failure while %s", action, exc_info=exc)
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="Dịch vụ lưu trữ hoặc chỉ mục tạm thời không khả dụng, vui lòng thử lại.",
    )


def clean_optional(value: str | None) -> str | None:
    return value.strip() or None if value else None


@router.post("", response_model=DocumentRead, status_code=status.HTTP_202_ACCEPTED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    legal_status: str = Form(LegalStatus.UNKNOWN),
    jurisdiction: str = Form("Việt Nam"),
    practice_area: str | None = Form(None),
    matter_reference: str | None = Form(None),
    confidentiality: str = Form(Confidentiality.INTERNAL),
    source_url: str | None = Form(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Document:
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="Chỉ hỗ trợ PDF, PNG, JPEG hoặc WebP.")
    raw = await file.read(settings.max_upload_size_bytes + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="File rỗng.")
    if len(raw) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File vượt quá {settings.max_upload_size_mb} MB.",
        )
    if legal_status not in LEGAL_STATUSES:
        raise HTTPException(status_code=422, detail="Trạng thái hiệu lực không hợp lệ.")
    if confidentiality not in CONFIDENTIALITY_LEVELS:
        raise HTTPException(status_code=422, detail="Mức độ bảo mật không hợp lệ.")
    text_values = {
        "jurisdiction": jurisdiction,
        "practice_area": practice_area,
        "matter_reference": matter_reference,
    }
    for field, limit in UPLOAD_TEXT_LIMITS.items():
        value = text_values[field]
        if value and len(value.strip()) > limit:
            raise HTTPException(status_code=422, detail=f"{field} vượt quá {limit} ký tự.")
    source_url = clean_optional(source_url)
    if source_url:
        try:
            source_url = str(_http_url.validate_python(source_url))
        except ValidationError:
            raise HTTPException(status_code=422, detail="Đường dẫn nguồn không hợp lệ.") from None

    filename = Path(file.filename or "document").name[:512]
    document_id = uuid4()
    s3_key = f"users/{current_user.id}/documents/{document_id}/raw/{filename}"
    document = Document(
        id=document_id,
        owner_id=current_user.id,
        filename=filename,
        content_type=content_type,
        size_bytes=len(raw),
        checksum_sha256=sha256_bytes(raw),
        s3_key=s3_key,
        status=DocumentStatus.UPLOADED,
        legal_status=legal_status,
        jurisdiction=jurisdiction.strip() or "Việt Nam",
        practice_area=clean_optional(practice_area),
        matter_reference=clean_optional(matter_reference),
        confidentiality=confidentiality,
        source_url=source_url,
    )
    db.add(document)
    await db.flush()
    try:
        await asyncio.to_thread(
            s3_storage.upload_bytes, raw, document.s3_key, document.content_type
        )
    except UPSTREAM_ERRORS as exc:
        await db.rollback()
        raise upstream_unavailable("uploading a document to S3", exc) from exc

    await record_activity(
        db,
        user_id=current_user.id,
        action="document.uploaded",
        resource_type="document",
        resource_id=str(document.id),
        details={"filename": filename, "size_bytes": len(raw)},
    )
    await db.commit()
    await db.refresh(document)
    background_tasks.add_task(process_document, document.id)
    return document


@router.get("", response_model=list[DocumentRead])
async def list_documents(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Document]:
    result = await db.scalars(
        select(Document)
        .where(Document.owner_id == current_user.id)
        .order_by(Document.created_at.desc())
    )
    return list(result)


@router.get("/{document_id}", response_model=DocumentRead)
async def get_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Document:
    return await owned_document(document_id, current_user.id, db)


@router.patch("/{document_id}", response_model=DocumentRead)
async def update_document_metadata(
    document_id: UUID,
    payload: DocumentMetadataUpdate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Document:
    document = await owned_document(document_id, current_user.id, db)
    if document.status == DocumentStatus.PROCESSING:
        raise HTTPException(status_code=409, detail="Hãy đợi tài liệu xử lý xong trước khi sửa.")
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("source_url") is not None:
        changes["source_url"] = str(changes["source_url"])
    for field, value in changes.items():
        if isinstance(value, str):
            changes[field] = value.strip() or None
    cleared = sorted(
        field for field in NON_NULLABLE_FIELDS if field in changes and not changes[field]
    )
    if cleared:
        raise HTTPException(status_code=422, detail=f"Không được để trống: {', '.join(cleared)}.")
    if changes.get("legal_status") not in LEGAL_STATUSES | {None}:
        raise HTTPException(status_code=422, detail="Trạng thái hiệu lực không hợp lệ.")
    if changes.get("confidentiality") not in CONFIDENTIALITY_LEVELS | {None}:
        raise HTTPException(status_code=422, detail="Mức độ bảo mật không hợp lệ.")
    effective_date = changes.get("effective_date", document.effective_date)
    expiry_date = changes.get("expiry_date", document.expiry_date)
    if effective_date and expiry_date and effective_date > expiry_date:
        raise HTTPException(
            status_code=422, detail="Ngày hết hiệu lực phải sau hoặc bằng ngày hiệu lực."
        )
    changes = {
        field: value for field, value in changes.items() if getattr(document, field) != value
    }
    if not changes:
        return document

    for field, value in changes.items():
        setattr(document, field, value)
    if "legal_status" in changes:
        document.legal_status_verified_at = datetime.now(UTC)
        document.legal_status_verified_by_id = current_user.id

    needs_reindex = document.status == DocumentStatus.READY and bool(
        INDEXED_FIELDS & changes.keys()
    )
    if needs_reindex:
        try:
            await asyncio.to_thread(
                pinecone_store.delete_document,
                user_id=current_user.id,
                document_id=document.id,
            )
        except UPSTREAM_ERRORS as exc:
            await db.rollback()
            raise upstream_unavailable("removing vectors before re-indexing", exc) from exc
        document.status = DocumentStatus.UPLOADED
    await record_activity(
        db,
        user_id=current_user.id,
        action="document.metadata_updated",
        resource_type="document",
        resource_id=str(document.id),
        details={"fields": sorted(changes), "reindexed": needs_reindex},
    )
    await db.commit()
    await db.refresh(document)
    if needs_reindex:
        background_tasks.add_task(process_document, document.id)
    return document


@router.post(
    "/{document_id}/reprocess",
    response_model=DocumentRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def reprocess_document(
    document_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Document:
    """Retry ingestion for a document whose previous processing run failed."""
    document = await owned_document(document_id, current_user.id, db)
    if document.status != DocumentStatus.FAILED:
        raise HTTPException(status_code=409, detail="Chỉ có thể xử lý lại tài liệu bị lỗi.")
    try:
        # A failed run may have stored some vectors; start from a clean slate.
        await asyncio.to_thread(
            pinecone_store.delete_document,
            user_id=current_user.id,
            document_id=document.id,
        )
    except UPSTREAM_ERRORS as exc:
        raise upstream_unavailable("removing vectors before reprocessing", exc) from exc
    document.status = DocumentStatus.UPLOADED
    document.error_message = None
    await record_activity(
        db,
        user_id=current_user.id,
        action="document.reprocess_requested",
        resource_type="document",
        resource_id=str(document.id),
    )
    await db.commit()
    await db.refresh(document)
    background_tasks.add_task(process_document, document.id)
    return document


@router.get("/{document_id}/download", response_model=DocumentDownload)
async def download_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentDownload:
    document = await owned_document(document_id, current_user.id, db)
    try:
        url = await asyncio.to_thread(s3_storage.presigned_get_url, document.s3_key)
    except UPSTREAM_ERRORS as exc:
        raise upstream_unavailable("signing a download URL", exc) from exc
    return DocumentDownload(url=url, expires_in=settings.s3_presigned_url_expire_seconds)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    document = await owned_document(document_id, current_user.id, db)
    if document.status in {DocumentStatus.UPLOADED, DocumentStatus.PROCESSING}:
        raise HTTPException(
            status_code=409,
            detail="Tài liệu đang được xử lý; hãy đợi hoàn tất trước khi xóa.",
        )
    try:
        await asyncio.gather(
            asyncio.to_thread(
                pinecone_store.delete_document,
                user_id=current_user.id,
                document_id=document.id,
            ),
            asyncio.to_thread(
                s3_storage.delete_prefix,
                f"users/{current_user.id}/documents/{document.id}/",
            ),
        )
    except UPSTREAM_ERRORS as exc:
        raise upstream_unavailable("deleting a document", exc) from exc
    await record_activity(
        db,
        user_id=current_user.id,
        action="document.deleted",
        resource_type="document",
        resource_id=str(document.id),
        details={"filename": document.filename},
    )
    await db.delete(document)
    await db.commit()
