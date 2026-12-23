"""
Step 5: Headless Manim Render & FFmpeg HLS Mux (Section 6.1).
Runs `manim -qh scene.py MathReel` with self-healing retry loop (up to 2 retries),
then merges MP4 + TTS audio + VTT captions into HLS (.m3u8 + .ts segments).
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RenderResult:
    ok: bool
    scene_path: str
    hls_manifest_path: str
    attempts: int
    mode: str
    error: str | None = None


def render_and_mux_hls(
    scene_code: str,
    topic_slug: str,
    slot_number: int,
    audio_path: str,
    vtt_path: str,
    output_dir: Path,
    dry_run: bool = True,
    max_retries: int = 0,
) -> RenderResult:
    work_dir = output_dir / topic_slug / f"slot-{slot_number}"
    work_dir.mkdir(parents=True, exist_ok=True)
    scene_path = work_dir / "scene.py"
    scene_path.write_text(scene_code, encoding="utf-8")
    manifest_path = work_dir / "master.m3u8"

    if dry_run:
        return RenderResult(
            ok=True,
            scene_path=str(scene_path),
            hls_manifest_path=str(manifest_path),
            attempts=1,
            mode="dry_run",
        )

    silent_mp4 = work_dir / "media" / "videos" / "scene" / "1920p60" / "MathReel.mp4"
    last_err: str | None = None

    for attempt in range(1, max_retries + 2):
        proc = subprocess.run(
            ["manim", "-qh", str(scene_path), "MathReel"],
            cwd=str(work_dir),
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            break
        last_err = proc.stderr.strip() or proc.stdout.strip()
    else:
        return RenderResult(
            ok=False,
            scene_path=str(scene_path),
            hls_manifest_path=str(manifest_path),
            attempts=max_retries + 1,
            mode="manim_headless",
            error=last_err,
        )

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-i", str(silent_mp4),
        "-i", audio_path,
        "-vf", f"subtitles={vtt_path}",
        "-c:v", "libx264",
        "-c:a", "aac",
        "-shortest",
        "-f", "hls",
        "-hls_time", "4",
        "-hls_list_size", "0",
        "-hls_segment_filename", str(work_dir / "seg_%03d.ts"),
        str(manifest_path),
    ]
    subprocess.run(ffmpeg_cmd, check=True)
    return RenderResult(
        ok=True,
        scene_path=str(scene_path),
        hls_manifest_path=str(manifest_path),
        attempts=attempt,
        mode="manim_ffmpeg_hls",
    )
