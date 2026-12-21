from fastapi import APIRouter, HTTPException, Query

from app.database import store
from app.roadmap.dag import reconcile_topic_statuses
from app.schemas import RoadmapResponse, TopicNodeResponse, VideoSummary

router = APIRouter(prefix="/v1", tags=["roadmap"])


@router.get("/roadmap", response_model=RoadmapResponse)
def get_roadmap(user_id: str = Query(default="usr_demo", min_length=1)) -> RoadmapResponse:
    states = store.get_user_topic_states(user_id)
    reconcile_topic_statuses(store.topics, states)

    nodes: list[TopicNodeResponse] = []
    active_slug = store.topics[0]["slug"]
    mastered_count = 0

    for t in store.topics:
        slug = t["slug"]
        st = states[slug]
        if st["status"] == "MASTERED":
            mastered_count += 1
        elif st["status"] == "IN_PROGRESS" and active_slug == store.topics[0]["slug"]:
            active_slug = slug

        nodes.append(
            TopicNodeResponse(
                slug=slug,
                title=t["title"],
                level_tier=t["level_tier"],
                target_time_sec=t["target_time_sec"],
                display_order=t["display_order"],
                prereqs=t["prereqs"],
                status=st["status"],
                elo_rating=round(st["elo_rating"], 2),
                avg_speed_ratio=round(st["avg_speed_ratio"], 2),
                accuracy_ema=round(st["accuracy_ema"], 3),
                attempts_count=st["attempts_count"],
                videos=[VideoSummary(**v) for v in store.videos_by_topic[slug]],
            )
        )

    return RoadmapResponse(
        user_id=user_id,
        active_topic_slug=active_slug,
        mastered_count=mastered_count,
        total_topics=len(nodes),
        topics=nodes,
    )


@router.get("/topics/{slug}", response_model=TopicNodeResponse)
def get_topic(slug: str, user_id: str = Query(default="usr_demo")) -> TopicNodeResponse:
    topic = store.topics_by_slug.get(slug)
    if not topic:
        raise HTTPException(status_code=404, detail=f"Topic '{slug}' not found")
    states = store.get_user_topic_states(user_id)
    st = states[slug]
    return TopicNodeResponse(
        slug=slug,
        title=topic["title"],
        level_tier=topic["level_tier"],
        target_time_sec=topic["target_time_sec"],
        display_order=topic["display_order"],
        prereqs=topic["prereqs"],
        status=st["status"],
        elo_rating=round(st["elo_rating"], 2),
        avg_speed_ratio=round(st["avg_speed_ratio"], 2),
        accuracy_ema=round(st["accuracy_ema"], 3),
        attempts_count=st["attempts_count"],
        videos=[VideoSummary(**v) for v in store.videos_by_topic[slug]],
    )
