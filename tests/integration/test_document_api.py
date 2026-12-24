
import pytest
import httpx

from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

from dms.main import app
from dms.core.database import get_db


@pytest.mark.asyncio
async def test_upload_document_api(db_engine, storage):

    test_session_factory = async_sessionmaker(
        bind=db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async def override_get_db():
        async with test_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    # The test engine is created by db_engine.
    # Reuse it instead of creating another engine in the app lifespan.
    app.state.engine = db_engine
    app.state.session_factory = test_session_factory

    content = b"This is an API integration test document."

    result = None

    try:
        transport = httpx.ASGITransport(app=app)

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:

            response = await client.post(
                "/api/v1/documents",
                data={
                    "title": "API Test Document",
                    "description": "Uploaded through FastAPI",
                    "category": "Testing",
                },
                files={
                    "file": (
                        "api-test.txt",
                        content,
                        "text/plain",
                    )
                },
            )

        assert response.status_code == 201

        result = response.json()

        assert result["title"] == "API Test Document"
        assert result["category"] == "Testing"
        assert result["file_name"] == "api-test.txt"
        assert result["file_size_bytes"] == len(content)
        assert result["version_number"] == 1

        assert result["document_status"] == "draft"
        assert result["version_status"] == "processing"
        assert result["ingestion_status"] == "pending"

        storage_key = (
            f"documents/{result['document_id']}/"
            f"versions/{result['version_id']}/original.txt"
        )

        assert storage.file_exists(storage_key)
        assert storage.download_file(storage_key) == content

    finally:
        app.dependency_overrides.pop(get_db, None)

        if result is not None:
            storage.delete_file(
                f"documents/{result['document_id']}/"
                f"versions/{result['version_id']}/original.txt"
            )
