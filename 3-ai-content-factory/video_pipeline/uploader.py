"""Step 6: Amazon S3 Upload & Catalog Registration (Section 6.1)."""

from __future__ import annotations

import mimetypes
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from video_pipeline.script_generator import VideoScript


@dataclass(frozen=True)
class UploadResult:
    video_id: str
    topic_slug: str
    slot_number: int
    hls_url: str
    captions_url: str
    hls_url_hinglish: str
    captions_url_hinglish: str
    duration_sec: float
    status: str
    files_uploaded: int = 0


def upload_and_register(
    script: VideoScript,
    manifest_path: str,
    vtt_path: str,
    dry_run: bool = True,
) -> UploadResult:
    cdn_base = os.getenv("CDN_BASE_URL", "https://cdn.mathsai.local").rstrip("/")
    prefix = f"videos/{script.topic_slug}/slot-{script.slot_number}"
    hls_url = f"{cdn_base}/{prefix}/en/master.m3u8"
    captions_url = f"{cdn_base}/{prefix}/en/captions.vtt"
    hls_url_hinglish = f"{cdn_base}/{prefix}/hinglish/master.m3u8"
    captions_url_hinglish = f"{cdn_base}/{prefix}/hinglish/captions.vtt"
    uploaded = 0

    if not dry_run:
        import boto3

        bucket = os.getenv("S3_VIDEO_BUCKET", "")
        region = os.getenv("AWS_REGION", "ap-south-1")
        if not bucket:
            raise ValueError("S3_VIDEO_BUCKET is required when dry_run=False")

        s3 = boto3.client("s3", region_name=region)
        work_dir = Path(manifest_path).parent
        for file_path in work_dir.iterdir():
            if not file_path.is_file():
                continue
            if file_path.suffix not in (".m3u8", ".ts", ".vtt", ".mp4"):
                continue
            content_type = {
                ".m3u8": "application/vnd.apple.mpegurl",
                ".ts": "video/mp2t",
                ".vtt": "text/vtt",
                ".mp4": "video/mp4",
            }.get(file_path.suffix) or mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
            s3.upload_file(
                Filename=str(file_path),
                Bucket=bucket,
                Key=f"{prefix}/{file_path.name}",
                ExtraArgs={"ContentType": content_type},
            )
            uploaded += 1

        # Upload captions explicitly if stored outside manifest folder
        vtt_file = Path(vtt_path)
        if vtt_file.exists() and vtt_file.parent != work_dir:
            s3.upload_file(
                Filename=str(vtt_file),
                Bucket=bucket,
                Key=f"{prefix}/captions.vtt",
                ExtraArgs={"ContentType": "text/vtt"},
            )
            uploaded += 1

    return UploadResult(
        video_id=f"vid-{script.topic_slug}-{script.slot_number}",
        topic_slug=script.topic_slug,
        slot_number=script.slot_number,
        hls_url=hls_url,
        captions_url=captions_url,
        hls_url_hinglish=hls_url_hinglish,
        captions_url_hinglish=captions_url_hinglish,
        duration_sec=script.estimated_duration_sec,
        status="ACTIVE",
        files_uploaded=uploaded,
    )


def to_catalog_record(upload: UploadResult, script: VideoScript) -> dict[str, Any]:
    return {
        "video_id": upload.video_id,
        "topic_slug": upload.topic_slug,
        "slot_number": upload.slot_number,
        "title": script.title,
        "hls_url": upload.hls_url,
        "captions_url": upload.captions_url,
        "hls_url_hinglish": upload.hls_url_hinglish,
        "captions_url_hinglish": upload.captions_url_hinglish,
        "audio_languages": ["en", "hinglish"],
        "duration_sec": upload.duration_sec,
        "script_text": script.full_text,
        "status": upload.status,
        "files_uploaded": upload.files_uploaded,
    }
