"""Amazon S3 integration — mission reports, drone imagery, video frames, telemetry archives.

Features:
 - Upload PDF mission reports to S3 with presigned download URLs
 - Archive video frames from live FMV analysis
 - Store telemetry snapshots and decision archives
 - Graceful fallback: returns None/empty when S3 is unavailable
"""

import io
import logging
import time
from typing import Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from backend.config import config

logger = logging.getLogger(__name__)

_s3_client = None
_s3_available = False


def _get_s3_client():
    """Return the singleton S3 client, lazily initialized."""
    global _s3_client, _s3_available
    if _s3_client is None or not _s3_available:
        try:
            if _s3_client is None:
                _s3_client = boto3.client("s3", region_name=config.aws.region)
            # Quick check: try head-bucket to verify credentials + bucket
            _s3_client.head_bucket(Bucket=config.aws.s3_bucket)
            _s3_available = True
            logger.info("S3 connected — bucket: %s", config.aws.s3_bucket)
        except (BotoCoreError, ClientError, Exception) as e:
            logger.warning("S3 unavailable (using local fallback): %s", e)
            _s3_available = False
    return _s3_client


def is_available() -> bool:
    """Check if S3 is available."""
    _get_s3_client()
    return _s3_available


def upload_bytes(data: bytes, key: str, content_type: str = "application/octet-stream",
                 metadata: Optional[dict] = None) -> Optional[str]:
    """Upload raw bytes to S3.

    Returns the S3 URI (s3://bucket/key) on success, or None if S3 is unavailable.
    """
    if not is_available():
        return None
    try:
        extra_args = {"ContentType": content_type}
        if metadata:
            extra_args["Metadata"] = {k: str(v) for k, v in metadata.items()}
        _s3_client.put_object(
            Bucket=config.aws.s3_bucket,
            Key=key,
            Body=data,
            **extra_args,
        )
        uri = f"s3://{config.aws.s3_bucket}/{key}"
        logger.info("S3 upload OK: %s (%d bytes)", key, len(data))
        return uri
    except (BotoCoreError, ClientError) as e:
        logger.error("S3 upload failed for %s: %s", key, e)
        return None


def upload_mission_report(pdf_bytes: bytes, mission_id: str = "auto") -> Optional[str]:
    """Upload a mission PDF report to S3 under reports/ prefix."""
    ts = time.strftime("%Y%m%d-%H%M%S")
    key = f"reports/{mission_id}/{ts}-mission-report.pdf"
    return upload_bytes(pdf_bytes, key, content_type="application/pdf",
                        metadata={"mission_id": mission_id, "generated_at": ts})


def upload_video_frame(frame_bytes: bytes, session_id: str, frame_number: int,
                       media_type: str = "image/jpeg") -> Optional[str]:
    """Archive a video frame to S3 under video-frames/ prefix."""
    ext = "jpg" if "jpeg" in media_type else media_type.split("/")[-1]
    key = f"video-frames/{session_id}/frame-{frame_number:06d}.{ext}"
    return upload_bytes(frame_bytes, key, content_type=media_type,
                        metadata={"session_id": session_id, "frame_number": str(frame_number)})


def upload_telemetry_archive(records: list[dict], drone_id: str) -> Optional[str]:
    """Archive telemetry records as JSON to S3."""
    import json
    ts = time.strftime("%Y%m%d-%H%M%S")
    key = f"telemetry/{drone_id}/{ts}-telemetry.json"
    data = json.dumps(records, default=str).encode()
    return upload_bytes(data, key, content_type="application/json",
                        metadata={"drone_id": drone_id, "record_count": str(len(records))})


def get_presigned_url(key: str, expires_in: int = 3600) -> Optional[str]:
    """Generate a presigned download URL for an S3 object."""
    if not is_available():
        return None
    try:
        url = _s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": config.aws.s3_bucket, "Key": key},
            ExpiresIn=expires_in,
        )
        return url
    except (BotoCoreError, ClientError) as e:
        logger.error("Presigned URL generation failed: %s", e)
        return None


def list_objects(prefix: str, max_keys: int = 100) -> list[dict]:
    """List objects under a prefix. Returns list of {key, size, last_modified}."""
    if not is_available():
        return []
    try:
        resp = _s3_client.list_objects_v2(
            Bucket=config.aws.s3_bucket, Prefix=prefix, MaxKeys=max_keys,
        )
        return [
            {"key": obj["Key"], "size": obj["Size"],
             "last_modified": obj["LastModified"].isoformat()}
            for obj in resp.get("Contents", [])
        ]
    except (BotoCoreError, ClientError) as e:
        logger.error("S3 list failed for prefix %s: %s", prefix, e)
        return []


def get_status() -> dict:
    """Return S3 integration status."""
    return {
        "available": is_available(),
        "bucket": config.aws.s3_bucket,
        "region": config.aws.region,
    }
