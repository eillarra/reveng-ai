"""S3 storage backend for RevEng AI."""

import os

import boto3
from storages.backends.s3 import S3Storage as BaseS3Storage


class S3Storage(BaseS3Storage):
    """Custom S3 storage that rewrites URLs for proxied serving."""

    def url(self, name, parameters=None, expire=None, http_method=None):
        """Rewrite S3 URL to use the local /files/ proxy path.

        :param name: The file name/path in the bucket.
        :returns: Proxied URL path.
        """
        url = super().url(name, parameters, expire, http_method)
        bucket_url = f"{os.environ.get('S3_ENDPOINT_URL')}/{os.environ.get('S3_BUCKET_NAME')}/"
        return url.replace(bucket_url, "/files/")


def get_s3_client():
    """Create and return a boto3 S3 client.

    :returns: Configured boto3 S3 client.
    """
    return boto3.client(
        service_name="s3",
        endpoint_url=os.environ.get("S3_ENDPOINT_URL"),
        aws_access_key_id=os.environ.get("S3_ACCESS_KEY"),
        aws_secret_access_key=os.environ.get("S3_SECRET_KEY"),
    )
