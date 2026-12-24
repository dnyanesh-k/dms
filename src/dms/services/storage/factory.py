from functools import lru_cache

from dms.core.config import settings
from dms.services.storage.base import StorageBackend
from dms.services.storage.s3_storage import S3Storage


@lru_cache(maxsize=1)
def get_storage_backend() -> StorageBackend:

    backend = settings.STORAGE_BACKEND.lower()

    if backend == "s3":
        return S3Storage()

    raise ValueError(
        f"Unsupported storage backend: {backend}"
    )