"""S3 service for file storage operations."""

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from src.core.config import settings


class S3Service:
    """Service for interacting with AWS S3."""

    def __init__(self):
        self.client = boto3.client(
            "s3",
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
            region_name=settings.aws_region,
            config=Config(signature_version="s3v4"),
        )
        self.landing_bucket = settings.s3_bucket_landing
        self.output_bucket = settings.s3_bucket_output

    def create_buckets_if_not_exist(self) -> None:
        """Create S3 buckets if they don't exist."""
        for bucket in [self.landing_bucket, self.output_bucket]:
            try:
                self.client.head_bucket(Bucket=bucket)
            except ClientError as e:
                error_code = e.response.get("Error", {}).get("Code")
                if error_code == "404":
                    # Bucket doesn't exist, create it
                    if settings.aws_region == "us-east-1":
                        self.client.create_bucket(Bucket=bucket)
                    else:
                        self.client.create_bucket(
                            Bucket=bucket,
                            CreateBucketConfiguration={
                                "LocationConstraint": settings.aws_region
                            },
                        )
                    # Set CORS for the output bucket (for video playback)
                    if bucket == self.output_bucket:
                        self._set_cors(bucket)
                else:
                    raise

    def _set_cors(self, bucket: str) -> None:
        """Set CORS configuration for a bucket."""
        cors_configuration = {
            "CORSRules": [
                {
                    "AllowedHeaders": ["*"],
                    "AllowedMethods": ["GET", "HEAD"],
                    "AllowedOrigins": ["*"],
                    "ExposeHeaders": ["ETag", "Content-Length"],
                    "MaxAgeSeconds": 3600,
                }
            ]
        }
        self.client.put_bucket_cors(Bucket=bucket, CORSConfiguration=cors_configuration)

    def create_multipart_upload(
        self, key: str, content_type: str
    ) -> str:
        """Initiate a multipart upload and return the upload ID."""
        response = self.client.create_multipart_upload(
            Bucket=self.landing_bucket,
            Key=key,
            ContentType=content_type,
        )
        return response["UploadId"]

    def generate_presigned_upload_url(
        self,
        key: str,
        upload_id: str,
        part_number: int,
        expires_in: int = 3600,
    ) -> str:
        """Generate a presigned URL for uploading a part."""
        return self.client.generate_presigned_url(
            "upload_part",
            Params={
                "Bucket": self.landing_bucket,
                "Key": key,
                "UploadId": upload_id,
                "PartNumber": part_number,
            },
            ExpiresIn=expires_in,
        )

    def complete_multipart_upload(
        self,
        key: str,
        upload_id: str,
        parts: list[dict],
    ) -> str:
        """Complete a multipart upload."""
        response = self.client.complete_multipart_upload(
            Bucket=self.landing_bucket,
            Key=key,
            UploadId=upload_id,
            MultipartUpload={"Parts": parts},
        )
        return response["Location"]

    def abort_multipart_upload(self, key: str, upload_id: str) -> None:
        """Abort a multipart upload."""
        self.client.abort_multipart_upload(
            Bucket=self.landing_bucket,
            Key=key,
            UploadId=upload_id,
        )

    def upload_file(
        self,
        file_path: str,
        key: str,
        bucket: str | None = None,
        content_type: str | None = None,
    ) -> None:
        """Upload a file to S3."""
        bucket = bucket or self.landing_bucket
        extra_args = {}
        if content_type:
            extra_args["ContentType"] = content_type

        self.client.upload_file(file_path, bucket, key, ExtraArgs=extra_args or None)

    def download_file(
        self,
        key: str,
        file_path: str,
        bucket: str | None = None,
    ) -> None:
        """Download a file from S3."""
        bucket = bucket or self.landing_bucket
        self.client.download_file(bucket, key, file_path)

    def copy_file(
        self,
        source_key: str,
        dest_key: str,
        source_bucket: str | None = None,
        dest_bucket: str | None = None,
    ) -> None:
        """Copy a file within or between buckets."""
        source_bucket = source_bucket or self.landing_bucket
        dest_bucket = dest_bucket or self.output_bucket

        copy_source = {"Bucket": source_bucket, "Key": source_key}
        self.client.copy(copy_source, dest_bucket, dest_key)

    def delete_file(self, key: str, bucket: str | None = None) -> None:
        """Delete a file from S3."""
        bucket = bucket or self.landing_bucket
        self.client.delete_object(Bucket=bucket, Key=key)

    def delete_folder(self, prefix: str, bucket: str | None = None) -> None:
        """Delete all files with a given prefix."""
        bucket = bucket or self.output_bucket

        paginator = self.client.get_paginator("list_objects_v2")
        pages = paginator.paginate(Bucket=bucket, Prefix=prefix)

        delete_objects = []
        for page in pages:
            for obj in page.get("Contents", []):
                delete_objects.append({"Key": obj["Key"]})

        if delete_objects:
            # Delete in batches of 1000 (S3 limit)
            for i in range(0, len(delete_objects), 1000):
                batch = delete_objects[i : i + 1000]
                self.client.delete_objects(
                    Bucket=bucket, Delete={"Objects": batch}
                )

    def get_file_url(self, key: str, bucket: str | None = None) -> str:
        """Get the public URL for a file."""
        bucket = bucket or self.output_bucket
        return f"https://{bucket}.s3.{settings.aws_region}.amazonaws.com/{key}"

    def generate_presigned_url(
        self,
        key: str,
        bucket: str | None = None,
        expires_in: int = 3600,
    ) -> str:
        """Generate a presigned URL for downloading a file."""
        bucket = bucket or self.output_bucket
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=expires_in,
        )

    def file_exists(self, key: str, bucket: str | None = None) -> bool:
        """Check if a file exists in S3."""
        bucket = bucket or self.landing_bucket
        try:
            self.client.head_object(Bucket=bucket, Key=key)
            return True
        except ClientError:
            return False


# Singleton instance
s3_service = S3Service()
