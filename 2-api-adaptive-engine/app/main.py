from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import store
from app.routers import auth, feed, quiz, roadmap, telemetry

app = FastAPI(
    title="Competitive Math AI — Real-Time API & Adaptive Engine",
    version="1.0.0",
    description=(
        "System 2: Serves sequential DAG roadmap, computes speed-weighted Elo & dual-axis "
        "state machine decisions, caches personalized Daily AI Feeds, and ingests telemetry."
    ),
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(roadmap.router)
app.include_router(quiz.router)
app.include_router(feed.router)
app.include_router(telemetry.router)


@app.get("/health", tags=["system"])
def health() -> dict:
    return {
        "status": "ok",
        "system": "2-api-adaptive-engine",
        "db_backend": store.db_backend,
        "topics_loaded": len(store.topics),
        "questions_loaded": len(store.questions),
        "redis_connected": store.redis_client is not None,
    }
