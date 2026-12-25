
import asyncio
import hashlib
import logging
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from dms.models.document import Document, DocumentStatus
from dms.models.document_version import (
    DocumentVersion,
    DocumentVersionStatus,
)
from dms.models.ingestion_job import (
    IngestionJob,
    IngestionJobStatus,
)
from dms.services.documents.validation import validate_file
from dms.services.storage import get_storage_backend
from dms.models.outbox_event import OutboxEvent, OutboxEventStatus

logger = logging.getLogger(__name__)


def calculate_file_hash(file) -> tuple[str, int]:
    """Calculate SHA-256 hash and file size."""

    sha256 = hashlib.sha256()
    file_size = 0

    file.seek(0)

    while chunk := file.read(1024 * 1024):
        sha256.update(chunk)
        file_size += len(chunk)

    file.seek(0)

    return sha256.hexdigest(), file_size


async def upload_document(
    db: AsyncSession,
    file: UploadFile,
    title: str,
    description: str | None = None,
    category: str | None = None,
):
    """Upload a document and atomically create ingestion records."""

    await validate_file(file)

    document_id = uuid4()
    version_id = uuid4()
    job_id = uuid4()

    original_filename = file.filename.replace("\\", "/").split("/")[-1]
    extension = Path(original_filename).suffix.lower().lstrip(".")

    file_hash, file_size = calculate_file_hash(file.file)

    storage_key = (
        f"documents/{document_id}/"
        f"versions/{version_id}/"
        f"original.{extension}"
    )

    storage = get_storage_backend()
    uploaded = False

    try:
        # Upload original document to S3.
        await asyncio.to_thread(
            storage.upload_file,
            file.file,
            storage_key,
            file.content_type,
        )
        uploaded = True

        document = Document(
            id=document_id,
            title=title,
            description=description,
            category=category,
            status=DocumentStatus.DRAFT,
        )

        document_version = DocumentVersion(
            id=version_id,
            document_id=document_id,
            version_number=1,
            file_name=original_filename,
            storage_key=storage_key,
            mime_type=file.content_type,
            file_size_bytes=file_size,
            file_hash=file_hash,
            status=DocumentVersionStatus.PROCESSING,
        )

        ingestion_job = IngestionJob(
            id=job_id,
            document_version_id=version_id,
            status=IngestionJobStatus.PENDING,
            attempt_number=1,
        )

        outbox_event = OutboxEvent(
            event_type="ingestion.requested",
            aggregate_type="ingestion_job",
            aggregate_id=job_id,
            deduplication_key=f"ingestion.requested:{job_id}",
            payload={"job_id": str(job_id)},
            status=OutboxEventStatus.PENDING,
        )

        db.add_all([
            document,
            document_version,
            ingestion_job,
            outbox_event,
        ])

        await db.flush()
        await db.commit()

        return document, document_version, ingestion_job

    except Exception:
        await db.rollback()

        if uploaded:
            try:
                await asyncio.to_thread(
                    storage.delete_file,
                    storage_key,
                )
            except Exception:
                logger.exception(
                    "Failed to clean up S3 object: %s",
                    storage_key,
                )

        raise
