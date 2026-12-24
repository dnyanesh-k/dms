
from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from dms.core.database import get_db
from dms.schemas.document import DocumentUploadResponse
from dms.services.documents.document_service import upload_document


router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
)


@router.post(
    "",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_document(
    file: UploadFile = File(...),
    title: str = Form(..., min_length=1, max_length=255),
    description: str | None = Form(default=None),
    category: str | None = Form(default=None, max_length=100),
    db: AsyncSession = Depends(get_db),
):
    document, version, job = await upload_document(
        db=db,
        file=file,
        title=title.strip(),
        description=description,
        category=category,
    )

    return DocumentUploadResponse(
        document_id=document.id,
        title=document.title,
        description=document.description,
        category=document.category,
        document_status=document.status,
        version_id=version.id,
        version_number=version.version_number,
        file_name=version.file_name,
        file_size_bytes=version.file_size_bytes,
        mime_type=version.mime_type,
        version_status=version.status,
        ingestion_job_id=job.id,
        ingestion_status=job.status,
        created_at=document.created_at,
        uploaded_at=version.uploaded_at,
    )
