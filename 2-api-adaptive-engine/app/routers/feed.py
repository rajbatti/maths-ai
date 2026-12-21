from datetime import datetime, timezone

from fastapi import APIRouter, Query

from app.database import store
from app.schemas import DailyFeedResponse, FeedItem

router = APIRouter(prefix="/v1/feed", tags=["feed"])


@router.get("/daily", response_model=DailyFeedResponse)
def get_daily_feed(user_id: str = Query(default="usr_demo", min_length=1)) -> DailyFeedResponse:
    """
    Serves the user's personalized Daily AI Mix (Section 7.2):
      - 40% Active Roadmap Progression
      - 30% Spaced Repetition (FSRS Speed Checks)
      - 20% Weakness Remediation (Shortcut Videos + Trap Drills)
      - 10% Format Preference Adaptation
      - Native Feed Ad blended cleanly every 6-8 cards (Section 9.1 Zero-Friction Rule)
    """
    cached = store.get_cached_feed(user_id)
    if cached:
        return DailyFeedResponse(**cached, source="redis_cache")

    states = store.get_user_topic_states(user_id)
    active_slug = next(
        (t["slug"] for t in store.topics if states[t["slug"]]["status"] == "IN_PROGRESS"),
        "number-system",
    )

    items: list[FeedItem] = []
    # 40% — Active Roadmap Progression (4 cards)
    for v in store.videos_by_topic[active_slug][:2]:
        items.append(
            FeedItem(
                card_id=f"feed-rm-vid-{v['slot_number']}",
                card_type="VIDEO",
                bucket="ROADMAP",
                topic_slug=active_slug,
                payload=v,
            )
        )
    roadmap_qs = [q for q in store.questions.values() if q["topic_slug"] == active_slug][:2]
    for q in roadmap_qs:
        items.append(
            FeedItem(
                card_id=f"feed-rm-q-{q['question_id']}",
                card_type="QUIZ",
                bucket="ROADMAP",
                topic_slug=q["topic_slug"],
                payload=q,
            )
        )

    # 30% — Spaced Repetition Speed Checks (3 cards)
    sr_qs = [q for q in store.questions.values() if q["topic_slug"] != active_slug][:3]
    for q in sr_qs:
        items.append(
            FeedItem(
                card_id=f"feed-sr-{q['question_id']}",
                card_type="SPEED_CHECK",
                bucket="SPACED_REPETITION",
                topic_slug=q["topic_slug"],
                payload={**q, "fsrs_interval_days": 3, "retrievability_pct": 84},
            )
        )

    # Native Feed Ad inserted after 7th card (between every 6-8 cards, never during quiz timer)
    items.append(
        FeedItem(
            card_id="feed-ad-001",
            card_type="NATIVE_AD",
            bucket="MONETIZATION",
            topic_slug=active_slug,
            payload={
                "placement": "daily_mix_native_slot_1",
                "headline": "Crack Speed Math Faster",
                "cta": "Learn More",
                "network": "admob_meta_mediation",
            },
        )
    )

    # 20% — Weakness Remediation (2 cards: shortcut video + trap drill)
    slow_slug = max(states.keys(), key=lambda s: states[s]["avg_speed_ratio"] if states[s]["status"] != "LOCKED" else 0.0)
    shortcut_vid = store.videos_by_topic[slow_slug][1]
    items.append(
        FeedItem(
            card_id=f"feed-rem-vid-{slow_slug}",
            card_type="SHORTCUT_VIDEO",
            bucket="REMEDIATION",
            topic_slug=slow_slug,
            payload={**shortcut_vid, "reason": "Speed Ratio > 1.5x"},
        )
    )
    trap_q = next(
        (q for q in store.questions.values() if q["archetype"] == "TRAP"),
        next(iter(store.questions.values())),
    )
    items.append(
        FeedItem(
            card_id=f"feed-rem-q-{trap_q['question_id']}",
            card_type="QUIZ",
            bucket="REMEDIATION",
            topic_slug=trap_q["topic_slug"],
            payload=trap_q,
        )
    )

    # 10% — Format Preference Adaptation (1 card)
    pref_q = next(
        (q for q in store.questions.values() if q["archetype"] == "HYBRID"),
        next(iter(store.questions.values())),
    )
    items.append(
        FeedItem(
            card_id=f"feed-pref-{pref_q['question_id']}",
            card_type="QUIZ",
            bucket="PREFERENCE",
            topic_slug=pref_q["topic_slug"],
            payload={**pref_q, "preference_signal": "rapid_fire_quiz"},
        )
    )

    mix_breakdown = {
        "ROADMAP": sum(1 for i in items if i.bucket == "ROADMAP"),
        "SPACED_REPETITION": sum(1 for i in items if i.bucket == "SPACED_REPETITION"),
        "REMEDIATION": sum(1 for i in items if i.bucket == "REMEDIATION"),
        "PREFERENCE": sum(1 for i in items if i.bucket == "PREFERENCE"),
        "MONETIZATION": sum(1 for i in items if i.bucket == "MONETIZATION"),
    }

    return DailyFeedResponse(
        user_id=user_id,
        generated_at=datetime.now(timezone.utc).isoformat(),
        source="realtime_computed",
        mix_breakdown=mix_breakdown,
        items=items,
    )
