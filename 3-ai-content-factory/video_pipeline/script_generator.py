"""
Step 2: Script & Timing Generation (Section 6.1) — Dual English + Hinglish.
Generates a tight 125-140 word narration script (52-58s at ~145 words/min) broken into
4 timed visual beats, returning BOTH:
  - Indian English narration (`narration`)
  - Hinglish TTS text (`tts_hinglish`: Devanagari + English math terms for natural voice)
  - Hinglish caption text (`caption_hinglish`: crisp Roman Hinglish for on-screen Reels reading)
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
    tts_hinglish: str = ""
    caption_hinglish: str = ""


@dataclass(frozen=True)
class VideoScript:
    topic_slug: str
    slot_number: int
    title: str
    beats: list[VisualBeat]
    full_text: str
    full_text_hinglish_tts: str
    word_count: int
    estimated_duration_sec: float


def generate_script(topic_slug: str, slot_number: int) -> VideoScript:
    topic_label = topic_slug.replace("-", " ").title()
    provider = os.getenv("LLM_PROVIDER", "mock").lower()

    if provider in ("openrouter", "bedrock"):
        from common.llm_router import generate_text

        sys_prompt = (
            "Write a tight 125-140 word script for a 55-second vertical competitive math reel. "
            "Return STRICT JSON with key 'beats' containing 4 objects with keys: "
            "{name, start_sec, end_sec, narration, tts_hinglish, caption_hinglish} covering "
            "Hook (0-5s), Setup (5-15s), Visual Derivation & Shortcut (15-45s), Final Takeaway (45-56s). "
            "'narration' is crisp Indian English. "
            "'tts_hinglish' mixes Devanagari Hindi with English math terms (e.g. 'percentage', 'ratio', 'LCM') "
            "for natural TTS pronunciation. "
            "'caption_hinglish' is clean Roman Hinglish for on-screen subtitles."
        )
        llm_resp = generate_text(
            prompt=f"Topic: {topic_label}. Slot {slot_number} (1=Concept, 2=Shortcut, 3=Solved Basic, 4=Trap).",
            system_prompt=sys_prompt,
            json_mode=True,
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
                tts_hinglish=str(b.get("tts_hinglish") or b["narration"]),
                caption_hinglish=str(b.get("caption_hinglish") or b["narration"]),
            )
            for b in data["beats"]
        ]
    else:
        beats = [
            VisualBeat(
                name="Hook",
                start_sec=0.0,
                end_sec=5.0,
                narration=f"Stop solving {topic_label} the slow way in competitive exams. Watch this shortcut.",
                tts_hinglish=f"Competitive exams में {topic_label} को slow तरीके से solve करना बंद करो। ये 10 second का shortcut देखो।",
                caption_hinglish=f"Competitive exams mein {topic_label} slow solve karna band karo. Ye 10s shortcut dekho!",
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
                tts_hinglish=(
                    f"ज़्यादातर students {topic_label} में लंबे algebra steps लिखकर sixty seconds waste करते हैं। "
                    "Exam day पर हर एक second important है, इसलिए formula लगाने से पहले visual pattern पकड़ते हैं।"
                ),
                caption_hinglish=(
                    f"Zyada tar students {topic_label} mein 60s waste karte hain. "
                    "Formula se pehle visual pattern spot karte hain."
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
                tts_hinglish=(
                    "सबसे पहले core value को एक clean base जैसे hundred या LCM पर ले आओ। "
                    "देखो numerator और denominator एक ही glance में cancel हो जाते हैं। "
                    "बड़े numbers multiply करने की जगह value को easy mental chunks में तोड़ो, अलग अलग calculate करो, "
                    "और combine कर दो। इससे silly mistakes खत्म होती हैं और solve time fifty seconds से सीधा ten seconds हो जाता है।"
                ),
                caption_hinglish=(
                    "Core value ko clean base (100 ya LCM) pe lao. Numerator aur denominator seedha cancel honge. "
                    "Mental chunks mein split karke calculate karo — 50s se seedha 10s mein answer!"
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
                tts_hinglish=(
                    f"{topic_label} के लिए यह golden rule याद रखो: clean base चुनो, cancellation पकड़ो, "
                    "और answer tap करने से पहले units check करो। अब अगला timed speed drill try करो।"
                ),
                caption_hinglish=(
                    f"{topic_label} golden rule: clean base lo, cancellation spot karo, aur units double-check karo. "
                    "Ab next speed drill try karo!"
                ),
            ),
        ]

    full_text = " ".join(b.narration for b in beats)
    full_hinglish_tts = " ".join(b.tts_hinglish for b in beats)
    words = len(full_text.split())
    est_sec = round((words / WORDS_PER_MINUTE) * 60.0, 1)
    return VideoScript(
        topic_slug=topic_slug,
        slot_number=slot_number,
        title=f"{topic_label} — Slot {slot_number}",
        beats=beats,
        full_text=full_text,
        full_text_hinglish_tts=full_hinglish_tts,
        word_count=words,
        estimated_duration_sec=est_sec,
    )
