"""
Loop 1: Real-Time Per-User Feed Optimization (05:00 AM IST, Section 7.2).
Builds each user's personalized Daily Mix:
  - 40% Active Roadmap Progression
  - 30% Spaced Repetition (FSRS Speed Checks)
  - 20% Weakness Remediation (Speed Ratio > 1.5x)
  - 10% Format Preference Adaptation (video-first vs rapid-fire quiz)
  - Zero-Friction Native Feed Ad every 6-8 cards (never during active quiz timer)
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from analytics.fsrs import schedule_next_review


def compute_format_preference(user_events: list[dict[str, Any]]) -> str:
    video_views = sum(
        1 for e in user_events
        if e.get("event_type") == "VIDEO_WATCHED" and (e.get("metrics", {}).get("video_watch_pct") or 0) >= 60
    )
    quiz_attempts = sum(1 for e in user_events if e.get("event_type") == "QUESTION_ATTEMPTED")
    return "video_first" if video_views > quiz_attempts * 0.6 else "rapid_fire_quiz"


def build_daily_mix(
    user_id: str,
    active_topic_slug: str,
    topic_states: dict[str, dict[str, Any]],
    user_events: list[dict[str, Any]],
    total_cards: int = 10,
    now: datetime | None = None,
) -> dict[str, Any]:
    ref = now or datetime.now(timezone.utc)
    roadmap_n = max(1, round(total_cards * 0.40))
    sr_n = max(1, round(total_cards * 0.30))
    rem_n = max(1, round(total_cards * 0.20))
    pref_n = max(1, total_cards - roadmap_n - sr_n - rem_n)

    items: list[dict[str, Any]] = []

    # 40% Active Roadmap Progression
    for i in range(roadmap_n):
        is_video = i < (roadmap_n // 2)
        items.append({
            "card_id": f"mix-{user_id}-rm-{i + 1}",
            "card_type": "VIDEO" if is_video else "QUIZ",
            "bucket": "ROADMAP",
            "topic_slug": active_topic_slug,
            "payload": {"slot": i + 1 if is_video else None, "adaptive": True},
        })

    # 30% Spaced Repetition (FSRS)
    due_topics = []
    for slug, st in topic_states.items():
        if st.get("status") == "MASTERED" and st.get("mastered_at"):
            last_dt = datetime.fromisoformat(st["mastered_at"])
            review = schedule_next_review(slug, last_dt, st.get("fsrs_stability", 3.0), now=ref)
            if review.is_due:
                due_topics.append(review)
    due_topics.sort(key=lambda r: r.retrievability)

    for i in range(sr_n):
        if due_topics:
            r = due_topics[i % len(due_topics)]
            slug, interval, ret = r.topic_slug, r.next_interval_days, r.retrievability
        else:
            slug, interval, ret = active_topic_slug, 3, 0.85
        items.append({
            "card_id": f"mix-{user_id}-sr-{i + 1}",
            "card_type": "SPEED_CHECK",
            "bucket": "SPACED_REPETITION",
            "topic_slug": slug,
            "payload": {"fsrs_interval_days": interval, "retrievability": ret},
        })

    # 20% Weakness Remediation (Speed Ratio > 1.5x)
    slow_topics = [
        slug for slug, st in topic_states.items()
        if st.get("avg_speed_ratio", 1.0) > 1.5
    ]
    weak_slug = slow_topics[0] if slow_topics else active_topic_slug
    for i in range(rem_n):
        items.append({
            "card_id": f"mix-{user_id}-rem-{i + 1}",
            "card_type": "SHORTCUT_VIDEO" if i == 0 else "QUIZ",
            "bucket": "REMEDIATION",
            "topic_slug": weak_slug,
            "payload": {"reason": "Speed Ratio > 1.5x", "archetype": "TRAP" if i else None},
        })

    # 10% Format Preference Adaptation
    pref_mode = compute_format_preference(user_events)
    for i in range(pref_n):
        items.append({
            "card_id": f"mix-{user_id}-pref-{i + 1}",
            "card_type": "VIDEO" if pref_mode == "video_first" else "QUIZ",
            "bucket": "PREFERENCE",
            "topic_slug": active_topic_slug,
            "payload": {"preference_signal": pref_mode},
        })

    # Zero-Friction Native Ad after 7th card (Section 9.1: every 6-8 cards)
    ad_index = min(7, len(items))
    items.insert(ad_index, {
        "card_id": f"mix-{user_id}-ad-1",
        "card_type": "NATIVE_AD",
        "bucket": "MONETIZATION",
        "topic_slug": active_topic_slug,
        "payload": {"placement": "daily_mix_native_slot_1", "network": "admob_meta_mediation"},
    })

    return {
        "user_id": user_id,
        "generated_at": ref.isoformat(),
        "mix_breakdown": {
            "ROADMAP": roadmap_n,
            "SPACED_REPETITION": sr_n,
            "REMEDIATION": rem_n,
            "PREFERENCE": pref_n,
            "MONETIZATION": 1,
        },
        "preference_mode": pref_mode,
        "items": items,
    }
