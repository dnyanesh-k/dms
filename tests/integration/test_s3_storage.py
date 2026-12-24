from io import BytesIO
from uuid import uuid4

from dms.services.storage import S3Storage


def test_s3_storage_lifecycle():

    storage = S3Storage()

    storage_key = f"test/{uuid4()}.txt"
    original_content = b"DMS S3 integration test"

    # 1. Verify object does not exist
    assert storage.file_exists(storage_key) is False

    # 2. Upload object
    storage.upload_file(
        file=BytesIO(original_content),
        storage_key=storage_key,
        content_type="text/plain",
    )

    try:
        # 3. Verify object exists
        assert storage.file_exists(storage_key) is True

        # 4. Download and verify contents
        downloaded_content = storage.download_file(storage_key)

        assert downloaded_content == original_content

    finally:
        # 5. Delete object, even if an assertion fails
        storage.delete_file(storage_key)

    # 6. Verify object was deleted
    assert storage.file_exists(storage_key) is False