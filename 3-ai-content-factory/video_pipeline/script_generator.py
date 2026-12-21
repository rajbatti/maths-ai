"""
Step 2: Script & Timing Generation (Section 6.1).
Generates a tight 125-140 word narration script (52-58s at ~145 words/min)
broken into 4 timed visual beats: Hook (0-5s), Setup (5-15s), Derivation/Shortcut (15-45s), Takeaway (45-58s).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

TARGET_MIN_WORDS = 125
TARGET_MAX_WORDS = 140
WORDS_PER_MINUTE = 145.0


@dataclass(frozen=True)
class VisualBeat:
    name: str
    start_sec: float
    end_sec: float
    narration: str


@dataclass(frozen=True)
class VideoScript:
    topic_slug: str
    slot_number: int
    title: str
    beats: list[VisualBeat]
    full_text: str
    word_count: int
    estimated_duration_sec: float


def generate_script(topic_slug: str, slot_number: int) -> VideoScript:
    provider = os.getenv("LLM_PROVIDER", "mock").lower()
    if provider in ("auto", "gemini", "bedrock", "gemini_bedrock"):
        from common.llm_router import generate_with_fallback

        topic_label = topic_slug.replace("-", " ").title()
        sys_prompt = (
            "Write a tight 125-140 word voiceover script for a 55-second vertical math reel. "
            "Return STRICT JSON with key 'beats' containing 4 objects: "
            "{name, start_sec, end_sec, narration} covering Hook (0-5s), Setup (5-15s), "
            "Visual Derivation & Shortcut (15-45s), Final Takeaway (45-56s)."
        )
        llm_resp = generate_with_fallback(
            prompt=f"Topic: {topic_label}. Slot {slot_number} (1=Concept, 2=Shortcut, 3=Solved Basic, 4=Trap).",
            system_prompt=sys_prompt,
            json_mode=True,
            gemini_api_key="" if provider == "bedrock" else None,
        )
        raw = llm_resp.text.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        data = json.loads(raw)
        beats = [
            VisualBeat(
                name=str(b["name"]),
                start_sec=float(b["start_sec"]),
                end_sec=float(b["end_sec"]),
                narration=str(b["narration"]),
            )
            for b in data["beats"]
        ]
        full_text = " ".join(b.narration for b in beats)
        words = len(full_text.split())
        return VideoScript(
            topic_slug=topic_slug,
            slot_number=slot_number,
            title=f"{topic_label} — Slot {slot_number}",
            beats=beats,
            full_text=full_text,
            word_count=words,
            estimated_duration_sec=round((words / WORDS_PER_MINUTE) * 60.0, 1),
        )

    topic_label = topic_slug.replace("-", " ").title()
    beats = [
        VisualBeat(
            name="Hook",
            start_sec=0.0,
            end_sec=5.0,
            narration=f"Stop solving {topic_label} the slow way in competitive exams. Watch this shortcut.",
        ),
        VisualBeat(
            name="Setup",
            start_sec=5.0,
            end_sec=15.0,
            narration=(
                f"Most students waste over sixty seconds writing long algebra steps for {topic_label}. "
                "On exam day, every single second counts, so let us spot the exact visual pattern first "
                "before we touch any formula."
            ),
        ),
        VisualBeat(
            name="Visual Derivation & Shortcut",
            start_sec=15.0,
            end_sec=45.0,
            narration=(
                "Start by scaling the core quantity to a clean friendly base like one hundred or the least common multiple. "
                "Notice how the numerator and denominator cancel cleanly in one quick glance. "
                "Instead of multiplying large two digit numbers, split the value into easy mental chunks, compute each piece "
                "out loud, and combine the result. This eliminates careless arithmetic mistakes and cuts your solve time "
                "from fifty seconds straight down to ten."
            ),
        ),
        VisualBeat(
            name="Final Takeaway",
            start_sec=45.0,
            end_sec=56.0,
            narration=(
                f"Remember this golden rule whenever you see {topic_label}: pick a clean base, spot the cancellation, "
                "and double check units before tapping your answer. Try the next timed speed drill right now."
            ),
        ),
    ]
    full_text = " ".join(b.narration for b in beats)
    words = len(full_text.split())
    est_sec = round((words / WORDS_PER_MINUTE) * 60.0, 1)
    return VideoScript(
        topic_slug=topic_slug,
        slot_number=slot_number,
        title=f"{topic_label} — Slot {slot_number}",
        beats=beats,
        full_text=full_text,
        word_count=words,
        estimated_duration_sec=est_sec,
    )
