from typing import BinaryIO

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from dms.core.config import settings
from dms.services.storage.base import StorageBackend


class S3Storage(StorageBackend):

    def __init__(self):

        self.bucket_name = settings.S3_BUCKET_NAME

        self.client = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL,
            region_name=settings.S3_REGION,
            aws_access_key_id=settings.S3_ACCESS_KEY_ID,
            aws_secret_access_key=settings.S3_SECRET_ACCESS_KEY,
            config=Config(
                s3={"addressing_style": "path"}
            ),
        )

    def upload_file(
        self,
        file: BinaryIO,
        storage_key: str,
        content_type: str,
    ) -> None:

        self.client.upload_fileobj(
            file,
            self.bucket_name,
            storage_key,
            ExtraArgs={
                "ContentType": content_type,
            },
        )

    def download_file(
        self,
        storage_key: str,
    ) -> bytes:

        response = self.client.get_object(
            Bucket=self.bucket_name,
            Key=storage_key,
        )

        return response["Body"].read()

    def delete_file(
        self,
        storage_key: str,
    ) -> None:

        self.client.delete_object(
            Bucket=self.bucket_name,
            Key=storage_key,
        )

    def file_exists(
        self,
        storage_key: str,
    ) -> bool:

        try:
            self.client.head_object(
                Bucket=self.bucket_name,
                Key=storage_key,
            )
            return True

        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code")

            if error_code in ("404", "NoSuchKey", "NotFound"):
                return False

            raise
