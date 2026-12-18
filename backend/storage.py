import os
from pathlib import Path


def use_s3() -> bool:
    return bool(os.getenv("S3_BUCKET") and os.getenv("S3_ENDPOINT_URL"))


def _s3_client():
    import boto3

    return boto3.client(
        "s3",
        endpoint_url=os.getenv("S3_ENDPOINT_URL"),
        aws_access_key_id=os.getenv("S3_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("S3_SECRET_ACCESS_KEY"),
    )


def save_private_file(key: str, data: bytes, local_dir: Path) -> str:
    """Save file to private S3-compatible bucket or local directory."""
    if use_s3():
        _s3_client().put_object(Bucket=os.getenv("S3_BUCKET"), Key=key, Body=data)
        return f"s3://{key}"
    local_dir.mkdir(parents=True, exist_ok=True)
    dest = local_dir / key
    dest.write_bytes(data)
    return str(dest)


def create_signed_url(stored_path: str, expires_in: int = 300) -> str | None:
    """Return a short-lived signed URL for S3 objects, or None for local files."""
    if stored_path.startswith("s3://") and use_s3():
        key = stored_path[5:]
        return _s3_client().generate_presigned_url(
            "get_object",
            Params={"Bucket": os.getenv("S3_BUCKET"), "Key": key},
            ExpiresIn=expires_in,
        )
    return None
