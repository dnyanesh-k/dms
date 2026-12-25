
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
    """
    Upload a document to S3 and create its database records.
    """

    # 1. Validate uploaded file
    await validate_file(file)

    # 2. Generate identifiers
    document_id = uuid4()
    version_id = uuid4()

    # 3. Prepare file metadata
    original_filename = file.filename.replace("\\", "/").split("/")[-1]
    extension = Path(original_filename).suffix.lower().lstrip(".")

    file_hash, file_size = calculate_file_hash(file.file)

    # 4. Generate immutable S3 object key
    storage_key = (
        f"documents/{document_id}/"
        f"versions/{version_id}/"
        f"original.{extension}"
    )

    # 5. Get storage implementation
    storage = get_storage_backend()

    # 6. Upload file to S3
    await asyncio.to_thread(
        storage.upload_file,
        file.file,
        storage_key,
        file.content_type,
    )

    try:
        # 7. Create document record
        document = Document(
            id=document_id,
            title=title,
            description=description,
            category=category,
            status=DocumentStatus.DRAFT,
        )

        # 8. Create document version record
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

        # 9. Create ingestion job
        ingestion_job = IngestionJob(
            id=uuid4(),
            document_version_id=version_id,
            status=IngestionJobStatus.PENDING,
            attempt_number=1,
        )
        db.add(ingestion_job)
        
        outbox_event = OutboxEvent(
            event_type="ingestion.requested",
            aggregate_type="ingestion_job",
            aggregate_id=ingestion_job.id,
            deduplication_key=f"ingestion.requested:{ingestion_job}",
            payload={
                "job_id": str(ingestion_job.id),
            },
            status=OutboxEventStatus.PENDING,
        )

        db.add(outbox_event)

        db.add_all([
            document,
            document_version,
        ])

        # 10. Persist all three records
        await db.flush()
        await db.commit()

        return document, document_version, ingestion_job

    except Exception:
        # 11. Roll back database transaction
        await db.rollback()

        # 12. Compensate for the S3 upload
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
