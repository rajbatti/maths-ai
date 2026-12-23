"""
Step 3: Dual-Language Audio Synthesis & Captions (English + Hinglish, Section 6.1).
Pre-generates BOTH audio + VTT subtitle tracks for a single shared Manim animation:
  - English (Indian English): en-IN-PrabhatNeural (Edge-TTS free) or Polly Kajal
  - Hinglish (Hindi+English): hi-IN-MadhurNeural (Edge-TTS free) or Polly Kajal
    (uses Devanagari+English for TTS pronunciation, crisp Roman Hinglish for .vtt captions!)
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from video_pipeline.script_generator import VideoScript

DEFAULT_VOICE_EN = "en-IN-PrabhatNeural"
DEFAULT_VOICE_HINGLISH = "hi-IN-MadhurNeural"


@dataclass(frozen=True)
class AudioTrackResult:
    lang: str  # "en" | "hinglish"
    voice: str
    audio_path: str
    vtt_path: str
    duration_sec: float
    provider: str


@dataclass(frozen=True)
class AudioSynthesisResult:
    # Backward-compatible primary fields (English)
    audio_path: str
    vtt_path: str
    duration_sec: float
    provider: str
    # Dual pre-generated tracks ("en" and "hinglish")
    tracks: dict[str, AudioTrackResult] | None = None


def _fmt_vtt_time(seconds: float) -> str:
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hrs:02d}:{mins:02d}:{secs:06.3f}"


def build_vtt_captions(script: VideoScript, lang: str = "en") -> str:
    lines = ["WEBVTT", ""]
    for idx, beat in enumerate(script.beats, start=1):
        lines.append(str(idx))
        lines.append(f"{_fmt_vtt_time(beat.start_sec)} --> {_fmt_vtt_time(beat.end_sec)}")
        text = beat.caption_hinglish or beat.narration if lang == "hinglish" else beat.narration
        lines.append(text)
        lines.append("")
    return "\n".join(lines)


def _synthesize_single_track(
    text: str,
    vtt_content: str,
    audio_file: Path,
    vtt_file: Path,
    lang: str,
    voice: str,
    duration_sec: float,
    dry_run: bool,
) -> AudioTrackResult:
    vtt_file.write_text(vtt_content, encoding="utf-8")
    if dry_run:
        return AudioTrackResult(
            lang=lang,
            voice=voice,
            audio_path=str(audio_file),
            vtt_path=str(vtt_file),
            duration_sec=duration_sec,
            provider="dry_run_vtt",
        )

    tts_provider = os.getenv("TTS_PROVIDER", "edge_tts").lower()
    if tts_provider == "polly":
        import boto3

        polly = boto3.client("polly", region_name=os.getenv("AWS_REGION", "ap-south-1"))
        resp = polly.synthesize_speech(
            Engine="neural",
            VoiceId=os.getenv("POLLY_VOICE_ID", "Kajal"),
            OutputFormat="mp3",
            Text=text,
        )
        audio_file.write_bytes(resp["AudioStream"].read())
        return AudioTrackResult(
            lang=lang,
            voice=os.getenv("POLLY_VOICE_ID", "Kajal"),
            audio_path=str(audio_file),
            vtt_path=str(vtt_file),
            duration_sec=duration_sec,
            provider="aws_polly",
        )

    # Default: free Edge-TTS neural voices
    subprocess.run(
        [
            "edge-tts",
            "--voice", voice,
            "--text", text,
            "--write-media", str(audio_file),
            "--write-subtitles", str(vtt_file),
        ],
        check=True,
    )
    return AudioTrackResult(
        lang=lang,
        voice=voice,
        audio_path=str(audio_file),
        vtt_path=str(vtt_file),
        duration_sec=duration_sec,
        provider="edge_tts",
    )


def synthesize_dual_audio(
    script: VideoScript,
    output_dir: Path,
    dry_run: bool = True,
) -> AudioSynthesisResult:
    """Pre-generates BOTH Indian English AND Hinglish audio/VTT tracks for instant app toggle."""
    output_dir.mkdir(parents=True, exist_ok=True)
    voice_en = os.getenv("TTS_VOICE_EN", DEFAULT_VOICE_EN)
    voice_hi = os.getenv("TTS_VOICE_HINGLISH", DEFAULT_VOICE_HINGLISH)

    en_track = _synthesize_single_track(
        text=script.full_text,
        vtt_content=build_vtt_captions(script, lang="en"),
        audio_file=output_dir / f"{script.topic_slug}_slot{script.slot_number}_en.mp3",
        vtt_file=output_dir / f"{script.topic_slug}_slot{script.slot_number}_en.vtt",
        lang="en",
        voice=voice_en,
        duration_sec=script.estimated_duration_sec,
        dry_run=dry_run,
    )
    hi_track = _synthesize_single_track(
        text=script.full_text_hinglish_tts or script.full_text,
        vtt_content=build_vtt_captions(script, lang="hinglish"),
        audio_file=output_dir / f"{script.topic_slug}_slot{script.slot_number}_hinglish.mp3",
        vtt_file=output_dir / f"{script.topic_slug}_slot{script.slot_number}_hinglish.vtt",
        lang="hinglish",
        voice=voice_hi,
        duration_sec=script.estimated_duration_sec,
        dry_run=dry_run,
    )

    return AudioSynthesisResult(
        audio_path=en_track.audio_path,
        vtt_path=en_track.vtt_path,
        duration_sec=script.estimated_duration_sec,
        provider=en_track.provider,
        tracks={"en": en_track, "hinglish": hi_track},
    )


def synthesize_audio(
    script: VideoScript,
    output_dir: Path,
    dry_run: bool = True,
) -> AudioSynthesisResult:
    return synthesize_dual_audio(script, output_dir, dry_run=dry_run)
