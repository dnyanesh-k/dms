
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from dms.models.document import DocumentStatus
from dms.models.document_version import DocumentVersionStatus
from dms.models.ingestion_job import IngestionJobStatus


class DocumentUploadResponse(BaseModel):
    """Response returned after a document is uploaded."""

    document_id: UUID
    title: str
    description: str | None
    category: str | None
    document_status: DocumentStatus

    version_id: UUID
    version_number: int
    file_name: str
    file_size_bytes: int
    mime_type: str
    version_status: DocumentVersionStatus

    ingestion_job_id: UUID
    ingestion_status: IngestionJobStatus

    created_at: datetime
    uploaded_at: datetime

    model_config = ConfigDict(from_attributes=True)
