import boto3
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException
from app.core.config import get_settings

settings = get_settings()


def _get_s3_client():
    return boto3.client(
        "s3",
        region_name=settings.AWS_REGION,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID or None,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY or None,
    )


def upload_file_to_s3(
    file_bytes: bytes,
    filename: str,
    content_type: str,
    prefix: str = "uploads",
) -> str:
    """Upload bytes to S3 and return the public URL."""
    if not settings.AWS_ACCESS_KEY_ID:
        # Local dev: skip real upload, return a placeholder
        return f"https://placeholder.s3.amazonaws.com/{prefix}/{filename}"

    key = f"{prefix}/{filename}"
    try:
        s3 = _get_s3_client()
        s3.put_object(
            Bucket=settings.S3_BUCKET_NAME,
            Key=key,
            Body=file_bytes,
            ContentType=content_type,
        )
        return f"https://{settings.S3_BUCKET_NAME}.s3.{settings.AWS_REGION}.amazonaws.com/{key}"
    except (BotoCoreError, ClientError) as e:
        raise HTTPException(status_code=502, detail=f"S3 upload failed: {str(e)}")
