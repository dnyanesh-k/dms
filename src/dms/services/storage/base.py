from abc import ABC, abstractmethod
from typing import BinaryIO


class StorageBackend(ABC):

    @abstractmethod
    def upload_file(
        self,
        file: BinaryIO,
        storage_key: str,
        content_type: str,
    ) -> None:
        """Upload a file to object storage."""
        pass

    @abstractmethod
    def download_file(
        self,
        storage_key: str,
    ) -> bytes:
        """Download a file and return its contents."""
        pass

    @abstractmethod
    def delete_file(
        self,
        storage_key: str,
    ) -> None:
        """Delete an object from storage."""
        pass

    @abstractmethod
    def file_exists(
        self,
        storage_key: str,
    ) -> bool:
        """Check whether an object exists."""
        pass