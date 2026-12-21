"""Orchestrator for the 6-step 1-Minute Manim Video Pipeline (Section 6.1)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from video_pipeline.manim_builder import build_manim_scene, lint_manim_code
from video_pipeline.priority_queue import select_video_jobs
from video_pipeline.renderer import render_and_mux_hls
from video_pipeline.script_generator import generate_script
from video_pipeline.tts_engine import synthesize_audio
from video_pipeline.uploader import to_catalog_record, upload_and_register


def run_video_pipeline(
    candidates: list[dict[str, Any]],
    output_dir: Path | None = None,
    dry_run: bool = True,
    max_jobs: int = 5,
) -> dict[str, Any]:
    out = output_dir or Path(__file__).resolve().parents[1] / "artifacts" / "videos"
    jobs = select_video_jobs(candidates, max_jobs=max_jobs)
    results: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []

    for job in jobs:
        script = generate_script(job.topic_slug, job.slot_number)
        audio = synthesize_audio(script, out / job.topic_slug / f"slot-{job.slot_number}", dry_run=dry_run)
        scene_code = build_manim_scene(script)
        lint = lint_manim_code(scene_code)
        if not lint.ok:
            failed.append({"topic_slug": job.topic_slug, "slot": job.slot_number, "errors": lint.errors})
            continue
        rendered = render_and_mux_hls(
            scene_code=scene_code,
            topic_slug=job.topic_slug,
            slot_number=job.slot_number,
            audio_path=audio.audio_path,
            vtt_path=audio.vtt_path,
            output_dir=out,
            dry_run=dry_run,
        )
        if not rendered.ok:
            failed.append({"topic_slug": job.topic_slug, "slot": job.slot_number, "errors": [rendered.error]})
            continue
        upload = upload_and_register(script, rendered.hls_manifest_path, audio.vtt_path, dry_run=dry_run)
        results.append(to_catalog_record(upload, script))

    return {
        "jobs_selected": len(jobs),
        "rendered_count": len(results),
        "failed_count": len(failed),
        "videos": results,
        "failed": failed,
    }
