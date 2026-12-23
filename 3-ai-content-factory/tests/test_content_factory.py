import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.llm_router import (
    LLMCallBlockedError,
    generate_text,
    generate_with_bedrock,
    reset_circuit_breaker,
)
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
            video = out["videos"][0]
            self.assertEqual(video["audio_languages"], ["en", "hinglish"])
            self.assertIn("/en/master.m3u8", video["hls_url"])
            self.assertIn("/hinglish/master.m3u8", video["hls_url_hinglish"])
            self.assertTrue((Path(tmp) / "percentages" / "slot-2" / "percentages_slot2_en.vtt").exists())
            self.assertTrue((Path(tmp) / "percentages" / "slot-2" / "percentages_slot2_hinglish.vtt").exists())

    def test_bedrock_client(self):
        captured = {}

        def fake_bedrock(**kwargs):
            captured.update(kwargs)
            return '{"ok": true}'

        resp = generate_with_bedrock(
            prompt="test prompt",
            system_prompt="test sys",
            bedrock_caller=fake_bedrock,
        )
        self.assertEqual(resp.provider, "bedrock")
        self.assertEqual(resp.model, "qwen.qwen3-235b-a22b-2507-v1:0")
        self.assertEqual(resp.text, '{"ok": true}')
        self.assertEqual(captured["prompt"], "test prompt")

        manim_resp = generate_with_bedrock(
            prompt="manim scene",
            system_prompt="code only",
            model_id="qwen.qwen3-coder-480b-a35b-v1:0",
            bedrock_caller=fake_bedrock,
        )
        self.assertEqual(manim_resp.model, "qwen.qwen3-coder-480b-a35b-v1:0")

    def test_openrouter_models_and_strict_no_retry_circuit_breaker(self):
        import os

        reset_circuit_breaker()
        old_provider = os.environ.get("LLM_PROVIDER")
        os.environ["LLM_PROVIDER"] = "openrouter"
        try:
            calls = []

            def fake_or(**kwargs):
                calls.append(kwargs["model_id"])
                return '{"ok": true}'

            r_q = generate_text("q", "s", openrouter_api_key="sk-or-test", openrouter_caller=fake_or)
            r_m = generate_text("m", "s", for_code=True, openrouter_api_key="sk-or-test", openrouter_caller=fake_or)
            self.assertEqual(r_q.provider, "openrouter")
            self.assertEqual(r_q.model, "qwen/qwen3-235b-a22b-2507")
            self.assertEqual(r_m.model, "qwen/qwen3-coder")
            self.assertEqual(len(calls), 2)

            # Simulate missing key -> trips circuit breaker immediately (no retry!)
            old_flag = os.environ.get("DISABLE_AWS_SECRET_LOOKUP")
            os.environ["DISABLE_AWS_SECRET_LOOKUP"] = "true"
            try:
                with self.assertRaises(LLMCallBlockedError):
                    generate_text("x", "s", openrouter_api_key="", openrouter_caller=fake_or)
                # Second call must be blocked immediately without invoking caller
                with self.assertRaises(LLMCallBlockedError):
                    generate_text("y", "s", openrouter_api_key="sk-or-test", openrouter_caller=fake_or)
                self.assertEqual(len(calls), 2)
            finally:
                if old_flag is None:
                    os.environ.pop("DISABLE_AWS_SECRET_LOOKUP", None)
                else:
                    os.environ["DISABLE_AWS_SECRET_LOOKUP"] = old_flag
        finally:
            reset_circuit_breaker()
            if old_provider is None:
                os.environ.pop("LLM_PROVIDER", None)
            else:
                os.environ["LLM_PROVIDER"] = old_provider

    def test_question_pipeline_defaults_to_zero_retries(self):
        res = run_question_pipeline(
            [{"topic_slug": "percentages", "archetype": "FOUNDATION", "elo_bucket": 950, "active_count": 10, "failure_rate": 0.3}],
            max_per_gap=1,
        )
        self.assertEqual(res["max_verify_retries"], 0)


if __name__ == "__main__":
    unittest.main()
