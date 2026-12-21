from io import BytesIO

import boto3
from botocore.config import Config

from app.core.config import settings
from app.core.upstream import StorageError


class S3DeleteError(StorageError):
    """Some objects could not be deleted; the caller should retry."""


class S3Storage:
    def __init__(self) -> None:
        self.bucket = settings.s3_bucket_name
        client_options = {
            "region_name": settings.aws_region,
            "config": Config(signature_version="s3v4"),
        }
        if settings.aws_access_key_id and settings.aws_secret_access_key:
            client_options.update(
                aws_access_key_id=settings.aws_access_key_id,
                aws_secret_access_key=settings.aws_secret_access_key,
            )
        self.client = boto3.client(
            "s3", endpoint_url=settings.s3_endpoint_url or None, **client_options
        )
        self.public_client = boto3.client(
            "s3",
            endpoint_url=(settings.s3_public_endpoint_url or settings.s3_endpoint_url or None),
            **client_options,
        )

    def upload_bytes(self, data: bytes, key: str, content_type: str) -> None:
        extra_args = {"ContentType": content_type}
        if settings.s3_server_side_encryption:
            extra_args["ServerSideEncryption"] = settings.s3_server_side_encryption
        self.client.upload_fileobj(
            BytesIO(data),
            self.bucket,
            key,
            ExtraArgs=extra_args,
        )

    def download_bytes(self, key: str) -> bytes:
        response = self.client.get_object(Bucket=self.bucket, Key=key)
        return response["Body"].read()

    def presigned_get_url(self, key: str) -> str:
        return self.public_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=settings.s3_presigned_url_expire_seconds,
        )

    def delete_prefix(self, prefix: str) -> None:
        paginator = self.client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix):
            objects = [{"Key": item["Key"]} for item in page.get("Contents", [])]
            if objects:
                response = self.client.delete_objects(
                    Bucket=self.bucket,
                    Delete={"Objects": objects, "Quiet": True},
                )
                # delete_objects reports per-key failures in the body, not as an exception.
                errors = response.get("Errors") or []
                if errors:
                    raise S3DeleteError(
                        f"{len(errors)} objects under {prefix} could not be deleted: "
                        f"{errors[0].get('Code')}"
                    )


s3_storage = S3Storage()
