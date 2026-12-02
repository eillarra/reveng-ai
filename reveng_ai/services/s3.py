"""S3 storage backend for RevEngAI."""

import os
from typing import Any

import boto3
import requests
from botocore.client import BaseClient
from botocore.config import Config
from storages.backends.s3 import S3Storage as BaseS3Storage


# UGent S3 rejects the checksum trailers boto3/botocore send by default since 1.36 (XAmzContentSHA256Mismatch).
S3_CLIENT_CONFIG = Config(request_checksum_calculation="when_required", response_checksum_validation="when_required")


class S3Storage(BaseS3Storage):
    """Custom S3 storage that rewrites URLs for proxied serving."""

    def url(
        self,
        name: str,
        parameters: dict[str, Any] | None = None,
        expire: int | None = None,
        http_method: str | None = None,
    ) -> str:
        """Rewrite S3 URL to use the local /files/ proxy path.

        :param name: The file name/path in the bucket.
        :returns: Proxied URL path.
        """
        url = super().url(name, parameters, expire, http_method)
        bucket_url = f"{os.environ.get('S3_ENDPOINT_URL')}/{os.environ.get('S3_BUCKET_NAME')}/"
        return url.replace(bucket_url, "/files/")


def get_s3_client() -> BaseClient:
    """Create and return a boto3 S3 client.

    :returns: Configured boto3 S3 client.
    """
    return boto3.client(
        service_name="s3",
        endpoint_url=os.environ.get("S3_ENDPOINT_URL"),
        aws_access_key_id=os.environ.get("S3_ACCESS_KEY"),
        aws_secret_access_key=os.environ.get("S3_SECRET_KEY"),
        config=S3_CLIENT_CONFIG,
    )


def delete_s3_object(key: str) -> None:
    """Delete a single object from the S3 bucket.

    :param key: The object key (path) to delete.
    :raises botocore.exceptions.ClientError: If the deletion request fails.
    """
    client = get_s3_client()
    bucket = os.environ.get("S3_BUCKET_NAME", "")
    client.delete_object(Bucket=bucket, Key=key)


def list_s3_objects() -> list[str]:
    """List every object key in the configured S3 bucket.

    :returns: Stored object keys.
    """
    client = get_s3_client()
    bucket = os.environ.get("S3_BUCKET_NAME", "")
    paginator = client.get_paginator("list_objects_v2")
    return [obj["Key"] for page in paginator.paginate(Bucket=bucket) for obj in page.get("Contents", [])]


def get_s3_presigned_url(object_key: str, expires: int = 3600) -> str:
    """Generate a short-lived presigned URL for an S3 object.

    :param object_key: The S3 object key.
    :param expires: Seconds until the URL expires.
    :returns: A presigned HTTPS URL string.
    """
    client = get_s3_client()
    bucket = os.environ.get("S3_BUCKET_NAME", "")
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": object_key},
        ExpiresIn=expires,
    )


def get_s3_response(object_key: str) -> requests.Response:
    """Fetch an S3 object via a short-lived presigned URL, streaming the response.

    :param object_key: The S3 object key to fetch.
    :returns: A streaming requests.Response.
    :raises requests.HTTPError: If the S3 request returns an error status.
    """
    url = get_s3_presigned_url(object_key, expires=10)
    res = requests.get(url=url, stream=True, timeout=30)
    res.raise_for_status()
    return res
