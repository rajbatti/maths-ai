"""
Step 4: Manim Code Generation & Static Linter (Section 6.1).
Generates vertical 1080x1920 (9:16) Manim Community Python scene synced to script beats
and validates imports/AST safety before headless Docker rendering.
"""

from __future__ import annotations

import ast
import os
from dataclasses import dataclass

from video_pipeline.script_generator import VideoScript

ALLOWED_IMPORTS = {"manim", "math", "numpy"}


@dataclass(frozen=True)
class LintResult:
    ok: bool
    errors: list[str]


def build_manim_scene(script: VideoScript, previous_error: str | None = None) -> str:
    """
    Uses Qwen3 Coder 480B (BEDROCK_MANIM_MODEL_ID) when LLM_PROVIDER=bedrock,
    otherwise emits a deterministic 1080x1920 vertical Manim template.
    """
    if os.getenv("LLM_PROVIDER", "mock").lower() == "bedrock":
        from common.llm_router import DEFAULT_BEDROCK_MANIM_MODEL, generate_with_bedrock

        manim_model = os.getenv("BEDROCK_MANIM_MODEL_ID", DEFAULT_BEDROCK_MANIM_MODEL)
        sys_prompt = (
            "Write a valid Manim Community Python file defining class MathReel(Scene). "
            "Must ONLY import from manim, math, or numpy. "
            "Must configure config.pixel_width = 1080, config.pixel_height = 1920, "
            "config.frame_width = 9.0, config.frame_height = 16.0. "
            "Return ONLY raw Python code with no markdown fences."
        )
        err_note = f"\nFix this Manim error from previous attempt:\n{previous_error}" if previous_error else ""
        beats_json = "\n".join(
            f"- {b.name} ({b.start_sec}-{b.end_sec}s): {b.narration}" for b in script.beats
        )
        resp = generate_with_bedrock(
            prompt=f"Title: {script.title}\nBeats:\n{beats_json}{err_note}",
            system_prompt=sys_prompt,
            model_id=manim_model,
        )
        code = resp.text.strip()
        if code.startswith("```"):
            code = code.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        return code

    beat_wait_1 = max(1.0, round(script.beats[0].end_sec - script.beats[0].start_sec, 1))
    beat_wait_2 = max(1.0, round(script.beats[1].end_sec - script.beats[1].start_sec, 1))
    beat_wait_3 = max(1.0, round(script.beats[2].end_sec - script.beats[2].start_sec, 1))
    beat_wait_4 = max(1.0, round(script.beats[3].end_sec - script.beats[3].start_sec, 1))
    safe_title = script.title.replace('"', '\\"')

    return f'''from manim import (
    Scene, Text, MathTex, VGroup, FadeIn, FadeOut, Write, Transform,
    DOWN, UP, WHITE, YELLOW, GREEN, BLUE, config,
)

# Vertical 9:16 reel configuration (1080x1920)
config.pixel_width = 1080
config.pixel_height = 1920
config.frame_width = 9.0
config.frame_height = 16.0
config.background_color = "#0B1220"


class MathReel(Scene):
    def construct(self):
        # Beat 1: Hook (0-5s)
        title = Text("{safe_title}", font_size=44, color=YELLOW).move_to(UP * 5.0)
        self.play(FadeIn(title), run_time=0.8)
        self.wait({max(0.5, beat_wait_1 - 0.8)})

        # Beat 2: Setup (5-15s)
        setup = Text("Standard vs 10s Exam Shortcut", font_size=32, color=WHITE).next_to(title, DOWN, buff=1.0)
        self.play(Write(setup), run_time=1.0)
        self.wait({max(0.5, beat_wait_2 - 1.0)})

        # Beat 3: Visual Derivation / Shortcut (15-45s)
        eq_slow = MathTex(r"\\text{{Base}} = 100 \\Rightarrow \\text{{Step-by-step}}", font_size=44, color=BLUE)
        eq_fast = MathTex(r"\\text{{Shortcut}} = \\frac{{ab}}{{a+b}}", font_size=52, color=GREEN)
        group = VGroup(eq_slow, eq_fast).arrange(DOWN, buff=1.2)
        self.play(Write(eq_slow), run_time=1.5)
        self.wait(1.0)
        self.play(Transform(eq_slow.copy(), eq_fast), run_time=1.5)
        self.wait({max(0.5, beat_wait_3 - 4.0)})

        # Beat 4: Final Takeaway (45-58s)
        cta = Text("Try the speed drill next!", font_size=36, color=YELLOW).to_edge(DOWN, buff=2.5)
        self.play(FadeIn(cta), run_time=0.8)
        self.wait({max(0.5, beat_wait_4 - 0.8)})
        self.play(FadeOut(VGroup(title, setup, group, cta)), run_time=0.6)
'''


def lint_manim_code(code: str) -> LintResult:
    errors: list[str] = []
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return LintResult(ok=False, errors=[f"SyntaxError: {exc.msg} at line {exc.lineno}"])

    has_math_reel = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root not in ALLOWED_IMPORTS:
                    errors.append(f"Disallowed import: {root}")
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if root not in ALLOWED_IMPORTS:
                errors.append(f"Disallowed import: {root}")
        elif isinstance(node, ast.ClassDef) and node.name == "MathReel":
            has_math_reel = True

    if not has_math_reel:
        errors.append("Scene must define class MathReel(Scene)")
    if "pixel_width = 1080" not in code or "pixel_height = 1920" not in code:
        errors.append("Scene must configure vertical 1080x1920 resolution")

    return LintResult(ok=(len(errors) == 0), errors=errors)
