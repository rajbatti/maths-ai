"""
Telemetry Event Stream Consumer (Section 7.1).
Consumes lightweight JSON events from Redis Streams and persists batches
into BigQuery / ClickHouse (or local JSONL sink for dev).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


class TelemetryWarehouseSink:
    def __init__(self, backend: str = "local_jsonl", output_path: str | None = None) -> None:
        self.backend = backend
        self.output_path = Path(output_path or os.getenv("LOCAL_EVENTS_PATH", "./data/telemetry_events.jsonl"))

    def write_batch(self, events: list[dict[str, Any]]) -> int:
        if not events:
            return 0
        if self.backend == "local_jsonl":
            self.output_path.parent.mkdir(parents=True, exist_ok=True)
            with self.output_path.open("a", encoding="utf-8") as fh:
                for evt in events:
                    fh.write(json.dumps(evt, default=str) + "\n")
            return len(events)
        raise NotImplementedError(f"Configure warehouse client for backend='{self.backend}'.")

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
