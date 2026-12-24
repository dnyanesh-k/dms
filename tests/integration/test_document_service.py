
import hashlib
from io import BytesIO

import pytest
from fastapi import HTTPException, UploadFile
from sqlalchemy.exc import IntegrityError
from starlette.datastructures import Headers

from dms.models.document import DocumentStatus
from dms.models.document_version import DocumentVersionStatus
from dms.models.ingestion_job import IngestionJobStatus
from dms.services.documents.document_service import upload_document
from dms.services.storage import get_storage_backend


def create_upload_file(
    filename: str = "sample.txt",
    content: bytes = b"This is a test document.",
    content_type: str = "text/plain",
) -> UploadFile:
    return UploadFile(
        filename=filename,
        file=BytesIO(content),
        headers=Headers({"content-type": content_type}),
    )


@pytest.mark.asyncio
async def test_upload_document_success(db_session):
    content = b"This is a test document."
    file = create_upload_file(content=content)

    document, version, job = await upload_document(
        db=db_session,
        file=file,
        title="Test Document",
        description="Integration test",
        category="Testing",
    )

    storage = get_storage_backend()

    try:
        # Database records
        assert document.id is not None
        assert document.title == "Test Document"
        assert document.status == DocumentStatus.DRAFT

        assert version.document_id == document.id
        assert version.version_number == 1
        assert version.file_size_bytes == len(content)
        assert version.file_hash == hashlib.sha256(content).hexdigest()
        assert version.status == DocumentVersionStatus.PROCESSING

        assert job.document_version_id == version.id
        assert job.status == IngestionJobStatus.PENDING

        # Object storage
        assert storage.file_exists(version.storage_key)
        assert storage.download_file(version.storage_key) == content

    finally:
        storage.delete_file(version.storage_key)


@pytest.mark.asyncio
async def test_upload_document_rejects_invalid_extension(db_session):
    file = create_upload_file(
        filename="sample.exe",
        content_type="text/plain",
    )

    with pytest.raises(HTTPException) as exc_info:
        await upload_document(
            db=db_session,
            file=file,
            title="Invalid Document",
        )

    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_upload_document_cleans_s3_after_database_failure(
    db_session,
    monkeypatch,
):
    storage = get_storage_backend()
    uploaded_keys = []

    original_upload = storage.upload_file

    def track_upload(file, storage_key, content_type):
        original_upload(file, storage_key, content_type)
        uploaded_keys.append(storage_key)

    monkeypatch.setattr(storage, "upload_file", track_upload)

    file = create_upload_file()

    # Empty title violates the database title check constraint.
    with pytest.raises(IntegrityError):
        await upload_document(
            db=db_session,
            file=file,
            title="   ",
        )

    assert len(uploaded_keys) == 1

    # The database transaction failed, so S3 cleanup must have occurred.
    assert not storage.file_exists(uploaded_keys[0])
