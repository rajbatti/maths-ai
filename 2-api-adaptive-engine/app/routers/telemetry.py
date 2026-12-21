from fastapi import APIRouter

from app.config import settings
from app.database import store
from app.schemas import TelemetryEvent, TelemetryIngestResponse

router = APIRouter(prefix="/v1/telemetry", tags=["telemetry"])


@router.post("", response_model=TelemetryIngestResponse)
def ingest_telemetry(events: list[TelemetryEvent]) -> TelemetryIngestResponse:
    """Batch ingestion endpoint for offline-first client sync queues (Section 2.1 & 7.1)."""
    backend = "in_memory"
    for evt in events:
        backend = store.push_telemetry(evt.model_dump(mode="json"))
    return TelemetryIngestResponse(
        accepted=len(events),
        stream_key=settings.telemetry_stream_key,
        backend=backend,  # type: ignore[arg-type]
    )


@router.get("/recent")
def get_recent_telemetry(limit: int = 20) -> dict:
    return {
        "count": len(store.telemetry_stream),
        "events": store.telemetry_stream[-limit:],
    }
