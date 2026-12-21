"""Step 3: Audio Synthesis & Word/Sentence Timestamps (Edge-TTS + VTT/SRT, Section 6.1)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from video_pipeline.script_generator import VideoScript


@dataclass(frozen=True)
class AudioSynthesisResult:
    audio_path: str
    vtt_path: str
    duration_sec: float
    provider: str


def _fmt_vtt_time(seconds: float) -> str:
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hrs:02d}:{mins:02d}:{secs:06.3f}"


def build_vtt_captions(script: VideoScript) -> str:
    lines = ["WEBVTT", ""]
    for idx, beat in enumerate(script.beats, start=1):
        lines.append(str(idx))
        lines.append(f"{_fmt_vtt_time(beat.start_sec)} --> {_fmt_vtt_time(beat.end_sec)}")
        lines.append(beat.narration)
        lines.append("")
    return "\n".join(lines)


def synthesize_audio(
    script: VideoScript,
    output_dir: Path,
    dry_run: bool = True,
) -> AudioSynthesisResult:
    output_dir.mkdir(parents=True, exist_ok=True)
    audio_file = output_dir / f"{script.topic_slug}_slot{script.slot_number}.mp3"
    vtt_file = output_dir / f"{script.topic_slug}_slot{script.slot_number}.vtt"
    vtt_file.write_text(build_vtt_captions(script), encoding="utf-8")

    if dry_run:
        return AudioSynthesisResult(
            audio_path=str(audio_file),
            vtt_path=str(vtt_file),
            duration_sec=script.estimated_duration_sec,
            provider="dry_run_vtt",
        )

    # Production hook: edge-tts CLI (`edge-tts --text ... --write-media ... --write-subtitles ...`)
    import subprocess

    subprocess.run(
        [
            "edge-tts",
            "--voice", "en-US-AndrewNeural",
            "--text", script.full_text,
            "--write-media", str(audio_file),
            "--write-subtitles", str(vtt_file),
        ],
        check=True,
    )
    return AudioSynthesisResult(
        audio_path=str(audio_file),
        vtt_path=str(vtt_file),
        duration_sec=script.estimated_duration_sec,
        provider="edge_tts",
    )
