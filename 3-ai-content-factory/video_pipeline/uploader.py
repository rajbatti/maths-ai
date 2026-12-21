"""Step 6: Cloudflare R2 / GCS Upload & Catalog Registration (Section 6.1)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from video_pipeline.script_generator import VideoScript


@dataclass(frozen=True)
class UploadResult:
    video_id: str
    topic_slug: str
    slot_number: int
    hls_url: str
    captions_url: str
    duration_sec: float
    status: str


def upload_and_register(
    script: VideoScript,
    manifest_path: str,
    vtt_path: str,
    dry_run: bool = True,
) -> UploadResult:
    cdn_base = os.getenv("CDN_BASE_URL", "https://cdn.mathsai.local").rstrip("/")
    hls_url = f"{cdn_base}/videos/{script.topic_slug}/slot-{script.slot_number}/master.m3u8"
    captions_url = f"{cdn_base}/videos/{script.topic_slug}/slot-{script.slot_number}/captions.vtt"

    if not dry_run:
        # Production hook: upload HLS directory to Cloudflare R2 (zero egress) via boto3 S3 API.
        bucket = os.getenv("R2_BUCKET", "mathsai-videos")
        _ = (bucket, manifest_path, vtt_path)

    return UploadResult(
        video_id=f"vid-{script.topic_slug}-{script.slot_number}",
        topic_slug=script.topic_slug,
        slot_number=script.slot_number,
        hls_url=hls_url,
        captions_url=captions_url,
        duration_sec=script.estimated_duration_sec,
        status="ACTIVE",
    )


def to_catalog_record(upload: UploadResult, script: VideoScript) -> dict[str, Any]:
    return {
        "video_id": upload.video_id,
        "topic_slug": upload.topic_slug,
        "slot_number": upload.slot_number,
        "title": script.title,
        "hls_url": upload.hls_url,
        "captions_url": upload.captions_url,
        "duration_sec": upload.duration_sec,
        "script_text": script.full_text,
        "status": upload.status,
    }
