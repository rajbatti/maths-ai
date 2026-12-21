import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.llm_router import generate_with_fallback
from question_pipeline.deduplicator import compute_embedding, is_duplicate
from question_pipeline.gap_analyzer import find_content_gaps
from question_pipeline.pipeline import run_question_pipeline
from question_pipeline.sympy_verifier import verify_with_sympy
from video_pipeline.manim_builder import build_manim_scene, lint_manim_code
from video_pipeline.pipeline import run_video_pipeline
from video_pipeline.script_generator import generate_script


class TestContentFactory(unittest.TestCase):
    def test_gap_analyzer_rules(self):
        gaps = find_content_gaps([
            {"topic_slug": "a", "archetype": "DRILL", "elo_bucket": 1000, "active_count": 60, "failure_rate": 0.30},
            {"topic_slug": "b", "archetype": "DRILL", "elo_bucket": 1000, "active_count": 40, "failure_rate": 0.20},
            {"topic_slug": "c", "archetype": "TRAP", "elo_bucket": 1100, "active_count": 80, "failure_rate": 0.49},
        ])
        self.assertEqual({g.topic_slug for g in gaps}, {"b", "c"})

    def test_sympy_verifier_passes_and_blocks_unsafe(self):
        ok = verify_with_sympy("from fractions import Fraction; print(int(Fraction(15,100)*240))", "36")
        self.assertTrue(ok.passed)
        bad = verify_with_sympy("print(42)", "36")
        self.assertFalse(bad.passed)
        unsafe = verify_with_sympy("import os; print(os.listdir('.'))", "[]")
        self.assertFalse(unsafe.passed)
        self.assertIn("Forbidden import", unsafe.error or "")

    def test_semantic_deduplicator(self):
        existing = [compute_embedding("What is 20% of 180?")]
        dup, sim, _ = is_duplicate("What is 20% of 180?", existing)
        self.assertTrue(dup)
        self.assertGreater(sim, 0.88)

        not_dup, _, _ = is_duplicate("Find the volume of a cylinder with radius 7 and height 10.", existing)
        self.assertFalse(not_dup)

    def test_question_pipeline_end_to_end(self):
        res = run_question_pipeline(
            [{"topic_slug": "percentages", "archetype": "FOUNDATION", "elo_bucket": 950, "active_count": 10, "failure_rate": 0.3}],
            max_per_gap=2,
        )
        self.assertEqual(res["gaps_detected"], 1)
        self.assertGreaterEqual(res["published_count"], 1)

    def test_video_script_manim_lint_and_pipeline(self):
        script = generate_script("percentages", 2)
        self.assertGreaterEqual(script.word_count, 100)
        scene = build_manim_scene(script)
        lint = lint_manim_code(scene)
        self.assertTrue(lint.ok, msg=f"Lint errors: {lint.errors}")

        with tempfile.TemporaryDirectory() as tmp:
            out = run_video_pipeline(
                [{"topic_slug": "percentages", "slot_number": 2, "status": "MISSING"}],
                output_dir=Path(tmp),
                dry_run=True,
            )
            self.assertEqual(out["rendered_count"], 1)
            self.assertEqual(out["failed_count"], 0)

    def test_llm_router_uses_gemini_then_falls_back_to_bedrock_on_429(self):
        calls = []

        def fake_gemini_ok(**kwargs):
            calls.append(("gemini", kwargs["model"]))
            return '{"ok": true}'

        def fake_bedrock(**kwargs):
            calls.append(("bedrock", kwargs["model_id"]))
            return '{"ok": "fallback"}'

        r1 = generate_with_fallback(
            prompt="test",
            system_prompt="sys",
            gemini_api_key="dummy-key",
            gemini_caller=fake_gemini_ok,
            bedrock_caller=fake_bedrock,
        )
        self.assertEqual(r1.provider, "gemini")
        self.assertEqual(r1.model, "gemini-helium")
        self.assertEqual(calls, [("gemini", "gemini-helium")])

        def fake_gemini_429(**kwargs):
            raise RuntimeError("Gemini HTTP 429: RESOURCE_EXHAUSTED quota exceeded")

        r2 = generate_with_fallback(
            prompt="test",
            system_prompt="sys",
            gemini_api_key="dummy-key",
            gemini_caller=fake_gemini_429,
            bedrock_caller=fake_bedrock,
        )
        self.assertEqual(r2.provider, "bedrock")
        self.assertIn("429", r2.fallback_reason or "")
        self.assertEqual(r2.text, '{"ok": "fallback"}')

        r3 = generate_with_fallback(
            prompt="test",
            system_prompt="sys",
            gemini_api_key="",
            gemini_caller=fake_gemini_ok,
            bedrock_caller=fake_bedrock,
        )
        self.assertEqual(r3.provider, "bedrock")
        self.assertIn("not found", r3.fallback_reason or "")


if __name__ == "__main__":
    unittest.main()
