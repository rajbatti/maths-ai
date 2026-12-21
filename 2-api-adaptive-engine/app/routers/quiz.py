from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, HTTPException

from app.adaptive.elo import update_speed_weighted_elo
from app.adaptive.selector import select_next_questions
from app.adaptive.state_machine import evaluate_user_state
from app.database import store
from app.roadmap.dag import reconcile_topic_statuses
from app.schemas import (
    AdaptiveStatePayload,
    NextQuizRequest,
    NextQuizResponse,
    QuestionPayload,
    SubmitQuizRequest,
    SubmitQuizResponse,
)

router = APIRouter(prefix="/v1/quiz", tags=["quiz"])


def _to_adaptive_payload(prescription) -> AdaptiveStatePayload:
    return AdaptiveStatePayload(
        user_state=prescription.state.value,
        recommended_count=prescription.recommended_count,
        target_archetype=prescription.target_archetype,
        inject_video_slot=prescription.inject_video_slot,
        require_solution_review_sec=prescription.require_solution_review_sec,
        unlock_eligible=prescription.unlock_eligible,
        reason=prescription.reason,
    )


@router.post("/next", response_model=NextQuizResponse)
def next_quiz(req: NextQuizRequest) -> NextQuizResponse:
    if req.topic_slug not in store.topics_by_slug:
        raise HTTPException(status_code=404, detail=f"Topic '{req.topic_slug}' not found")

    states = store.get_user_topic_states(req.user_id)
    st = states[req.topic_slug]
    prescription = evaluate_user_state(st["accuracy_ema"], st["avg_speed_ratio"])

    count = req.limit or prescription.recommended_count
    seen_ids = store.get_seen_set(req.user_id)
    picked = select_next_questions(
        questions=list(store.questions.values()),
        topic_slug=req.topic_slug,
        user_elo=st["elo_rating"],
        target_archetype=prescription.target_archetype,
        seen_ids=seen_ids,
        limit=count,
        elo_offset=prescription.elo_offset,
    )

    # Fallback: if the topic has few seeded questions, top up from neighboring topics
    if not picked:
        picked = select_next_questions(
            questions=list(store.questions.values()),
            topic_slug="percentages",
            user_elo=st["elo_rating"],
            target_archetype=prescription.target_archetype,
            seen_ids=set(),
            limit=count,
            elo_offset=prescription.elo_offset,
        )

    return NextQuizResponse(
        topic_slug=req.topic_slug,
        adaptive=_to_adaptive_payload(prescription),
        questions=[
            QuestionPayload(
                question_id=q["question_id"],
                topic_slug=q["topic_slug"],
                archetype=q["archetype"],
                question_latex=q["question_latex"],
                options_json=q["options_json"],
                elo_difficulty=q["elo_difficulty"],
                target_time_sec=q["target_time_sec"],
            )
            for q in picked
        ],
    )


@router.post("/submit", response_model=SubmitQuizResponse)
def submit_quiz(req: SubmitQuizRequest) -> SubmitQuizResponse:
    question = store.questions.get(req.question_id)
    if not question:
        raise HTTPException(status_code=404, detail=f"Question '{req.question_id}' not found")
    if req.topic_slug not in store.topics_by_slug:
        raise HTTPException(status_code=404, detail=f"Topic '{req.topic_slug}' not found")

    states = store.get_user_topic_states(req.user_id)
    st = states[req.topic_slug]

    is_correct = req.selected_option == question["correct_option"]
    actual_time_sec = req.total_solve_time_ms / 1000.0
    target_time_sec = float(question["target_time_sec"])

    elo_res = update_speed_weighted_elo(
        user_elo=st["elo_rating"],
        question_elo=question["elo_difficulty"],
        is_correct=is_correct,
        actual_time_sec=actual_time_sec,
        target_time_sec=target_time_sec,
        is_beginner=(st["attempts_count"] < 20),
    )

    # Update rolling state (EMA alpha = 0.25)
    alpha = 0.25
    st["elo_rating"] = elo_res.user_elo_after
    question["elo_difficulty"] = elo_res.question_elo_after
    st["attempts_count"] += 1
    if st["attempts_count"] == 1:
        st["accuracy_ema"] = 1.0 if is_correct else 0.0
        st["avg_speed_ratio"] = elo_res.speed_ratio
    else:
        st["accuracy_ema"] = round((1 - alpha) * st["accuracy_ema"] + alpha * (1.0 if is_correct else 0.0), 4)
        st["avg_speed_ratio"] = round((1 - alpha) * st["avg_speed_ratio"] + alpha * elo_res.speed_ratio, 4)

    store.mark_seen(req.user_id, req.question_id)
    newly_unlocked = reconcile_topic_statuses(store.topics, states)
    store.save_user_topic_states(req.user_id, states, {req.topic_slug, *newly_unlocked})
    store.save_question_elo(req.question_id, elo_res.question_elo_after)
    prescription = evaluate_user_state(st["accuracy_ema"], st["avg_speed_ratio"])

    # Automatically emit telemetry event into Redis Streams / buffer
    store.push_telemetry(
        {
            "event_id": f"evt_{uuid.uuid4().hex[:12]}",
            "user_id": req.user_id,
            "event_type": "QUESTION_ATTEMPTED",
            "topic_id": req.topic_slug,
            "entity_id": req.question_id,
            "metrics": {
                "is_correct": is_correct,
                "solve_time_ms": req.total_solve_time_ms,
                "target_time_ms": int(target_time_sec * 1000),
                "hint_used": req.hint_used,
                "time_to_first_tap_ms": req.time_to_first_tap_ms,
                "option_switches": req.option_switches,
                "video_watch_pct": None,
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )

    return SubmitQuizResponse(
        is_correct=is_correct,
        correct_option=question["correct_option"],
        solution_latex=question["solution_latex"],
        shortcut_latex=question["shortcut_latex"],
        user_elo_before=elo_res.user_elo_before,
        user_elo_after=elo_res.user_elo_after,
        question_elo_after=elo_res.question_elo_after,
        speed_ratio=elo_res.speed_ratio,
        actual_score=elo_res.actual_score,
        topic_status=st["status"],
        newly_unlocked_topics=newly_unlocked,
        adaptive=_to_adaptive_payload(prescription),
    )
