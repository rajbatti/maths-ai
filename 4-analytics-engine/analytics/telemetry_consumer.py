"""
Telemetry Event Stream Consumer (Section 7.1).
Consumes lightweight JSON events from Redis Streams and persists batches
into S3 JSONL (for Amazon Athena) or local JSONL sink for dev.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class TelemetryWarehouseSink:
    def __init__(
        self,
        backend: str | None = None,
        output_path: str | None = None,
        s3_bucket: str | None = None,
        aws_region: str | None = None,
    ) -> None:
        self.backend = backend or os.getenv("WAREHOUSE_BACKEND", "local_jsonl")
        self.output_path = Path(output_path or os.getenv("LOCAL_EVENTS_PATH", "./data/telemetry_events.jsonl"))
        self.s3_bucket = s3_bucket or os.getenv("S3_VIDEO_BUCKET", "")
        self.aws_region = aws_region or os.getenv("AWS_REGION", "ap-south-1")

    def write_batch(self, events: list[dict[str, Any]]) -> int:
        if not events:
            return 0
        payload = "\n".join(json.dumps(evt, default=str) for evt in events) + "\n"

        if self.backend == "local_jsonl":
            self.output_path.parent.mkdir(parents=True, exist_ok=True)
            with self.output_path.open("a", encoding="utf-8") as fh:
                fh.write(payload)
            return len(events)

        if self.backend == "s3":
            if not self.s3_bucket:
                raise ValueError("S3_VIDEO_BUCKET is required when WAREHOUSE_BACKEND=s3")
            import boto3

            now = datetime.now(timezone.utc)
            key = (
                f"telemetry/dt={now.strftime('%Y-%m-%d')}/"
                f"batch_{now.strftime('%H%M%S')}_{uuid.uuid4().hex[:8]}.jsonl"
            )
            s3 = boto3.client("s3", region_name=self.aws_region)
            s3.put_object(
                Bucket=self.s3_bucket,
                Key=key,
                Body=payload.encode("utf-8"),
                ContentType="application/x-ndjson",
            )
            return len(events)

        raise NotImplementedError(f"Unsupported warehouse backend='{self.backend}'.")

    def read_all(self) -> list[dict[str, Any]]:
        if not self.output_path.exists():
            return []
        events: list[dict[str, Any]] = []
        with self.output_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    events.append(json.loads(line))
        return events


def consume_redis_stream_once(
    redis_client: Any,
    stream_key: str,
    sink: TelemetryWarehouseSink,
    last_id: str = "0-0",
    batch_size: int = 100,
) -> tuple[str, int]:
    """Reads one batch from Redis Streams via XREAD and flushes to warehouse sink."""
    response = redis_client.xread({stream_key: last_id}, count=batch_size, block=500)
    if not response:
        return last_id, 0

    events: list[dict[str, Any]] = []
    new_last_id = last_id
    for _stream, entries in response:
        for entry_id, fields in entries:
            new_last_id = entry_id
            payload = fields.get("payload")
            if payload:
                events.append(json.loads(payload))
    written = sink.write_batch(events)
    return new_last_id, written
