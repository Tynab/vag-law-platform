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
    Query,
    UploadFile,
    status,
)
from pydantic import HttpUrl, TypeAdapter, ValidationError
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.core.upstream import UPSTREAM_ERRORS
from app.models.document import (
    PENDING_STATUSES,
    Confidentiality,
    Document,
    DocumentStatus,
    LegalStatus,
)
from app.models.user import User
from app.schemas.document import DocumentDownload, DocumentMetadataUpdate, DocumentRead
from app.services.activity import record_activity
from app.services.pinecone_store import pinecone_store
from app.services.s3 import s3_storage
from app.services.vag import (
    InvalidDocumentError,
    inspect_document,
    process_document,
    sha256_bytes,
)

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


def read_model(document: Document) -> DocumentRead:
    view = DocumentRead.model_validate(document)
    view.stale = document.is_stale(settings.stale_after)
    return view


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
) -> DocumentRead:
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

    try:
        await asyncio.to_thread(inspect_document, raw, content_type)
    except InvalidDocumentError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    pending = await db.scalar(
        select(func.count())
        .select_from(Document)
        .where(Document.owner_id == current_user.id, Document.status.in_(PENDING_STATUSES))
    )
    if (pending or 0) >= settings.max_pending_documents_per_user:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Đang có quá nhiều văn bản chờ xử lý; hãy đợi chúng xong rồi tải tiếp.",
        )

    filename = Path(file.filename or "document").name[:512]
    document_id = uuid4()
    s3_key = f"users/{current_user.id}/documents/{document_id}/raw/{filename}"
    # Store the file first: if the database write then fails, the object is removed again,
    # and no row ever points at a file that does not exist.
    try:
        await asyncio.to_thread(s3_storage.upload_bytes, raw, s3_key, content_type)
    except UPSTREAM_ERRORS as exc:
        raise upstream_unavailable("uploading a document to S3", exc) from exc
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
    try:
        db.add(document)
        await record_activity(
            db,
            user_id=current_user.id,
            action="document.uploaded",
            resource_type="document",
            resource_id=str(document_id),
            details={"filename": filename, "size_bytes": len(raw)},
        )
        await db.commit()
    except SQLAlchemyError:
        await db.rollback()
        await asyncio.to_thread(
            s3_storage.delete_prefix, f"users/{current_user.id}/documents/{document_id}/"
        )
        raise
    await db.refresh(document)
    background_tasks.add_task(process_document, document.id)
    return read_model(document)


@router.get("", response_model=list[DocumentRead])
async def list_documents(
    document_status: list[str] | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DocumentRead]:
    """Newest first. Filter with ?status=ready (repeatable) and page with limit/offset."""
    statement = select(Document).where(Document.owner_id == current_user.id)
    if document_status:
        statement = statement.where(Document.status.in_(document_status))
    result = await db.scalars(
        statement.order_by(Document.created_at.desc(), Document.id).limit(limit).offset(offset)
    )
    return [read_model(document) for document in result]


@router.get("/{document_id}", response_model=DocumentRead)
async def get_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentRead:
    return read_model(await owned_document(document_id, current_user.id, db))


@router.patch("/{document_id}", response_model=DocumentRead)
async def update_document_metadata(
    document_id: UUID,
    payload: DocumentMetadataUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentRead:
    """Edit legal metadata. Retrieval reads it from the database, so nothing is re-indexed."""
    document = await owned_document(document_id, current_user.id, db)
    if document.status in {DocumentStatus.PROCESSING, DocumentStatus.DELETING}:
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
        return read_model(document)

    for field, value in changes.items():
        setattr(document, field, value)
    # Remember what a person decided (including clearing a field) so extraction keeps out.
    document.manual_metadata_fields = sorted(set(document.manual_metadata_fields) | changes.keys())
    if "legal_status" in changes:
        document.legal_status_verified_at = datetime.now(UTC)
        document.legal_status_verified_by_id = current_user.id
    await record_activity(
        db,
        user_id=current_user.id,
        action="document.metadata_updated",
        resource_type="document",
        resource_id=str(document.id),
        details={"fields": sorted(changes)},
    )
    await db.commit()
    await db.refresh(document)
    return read_model(document)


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
) -> DocumentRead:
    """Retry ingestion of a failed document, or of one whose processing stopped (stale).

    Pages already extracted by an earlier run are reused, so only the missing ones are paid for.
    """
    document = await owned_document(document_id, current_user.id, db)
    if not (document.status == DocumentStatus.FAILED or document.is_stale(settings.stale_after)):
        raise HTTPException(
            status_code=409, detail="Chỉ có thể xử lý lại tài liệu bị lỗi hoặc bị treo."
        )
    # Claim the document atomically so a double click cannot start two runs.
    claimed = await db.scalar(
        update(Document)
        .where(
            Document.id == document.id,
            Document.status == document.status,
            Document.updated_at == document.updated_at,
        )
        .values(status=DocumentStatus.UPLOADED, error_message=None, updated_at=func.now())
        .returning(Document.id)
    )
    if claimed is None:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Tài liệu vừa được xử lý lại.")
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
    return read_model(document)


@router.get("/{document_id}/download", response_model=DocumentDownload)
async def download_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentDownload:
    document = await owned_document(document_id, current_user.id, db)
    if document.status == DocumentStatus.DELETING:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu.")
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
    """Remove vectors, S3 objects and the record. A failed delete can simply be retried."""
    document = await owned_document(document_id, current_user.id, db)
    if document.status in PENDING_STATUSES and not document.is_stale(settings.stale_after):
        raise HTTPException(
            status_code=409,
            detail="Tài liệu đang được xử lý; hãy đợi hoàn tất trước khi xóa.",
        )
    claimed = await db.scalar(
        update(Document)
        .where(
            Document.id == document.id,
            or_(
                Document.status == document.status,
                Document.status == DocumentStatus.DELETING,
            ),
        )
        .values(status=DocumentStatus.DELETING)
        .returning(Document.id)
    )
    await db.commit()
    if claimed is None:
        raise HTTPException(status_code=409, detail="Trạng thái tài liệu vừa thay đổi.")
    try:
        # Vectors first: once they are gone no query can reach the page images.
        await asyncio.to_thread(
            pinecone_store.delete_document,
            user_id=current_user.id,
            document_id=document.id,
        )
        await asyncio.to_thread(
            s3_storage.delete_prefix,
            f"users/{current_user.id}/documents/{document.id}/",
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
