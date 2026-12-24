from dms.services.storage import (
    S3Storage,
    get_storage_backend,
)


def test_storage_factory_returns_s3():

    storage = get_storage_backend()

    assert isinstance(storage, S3Storage)


def test_storage_factory_reuses_instance():

    first = get_storage_backend()
    second = get_storage_backend()

    assert first is second