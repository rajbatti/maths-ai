import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analytics.fsrs import compute_retrievability, schedule_next_review
from analytics.loop1_feed_ranker import build_daily_mix
from analytics.loop2_cohort_learning import (
    optimize_dag_weights,
    recalibrate_questions,
    score_and_prune_videos,
)


class TestAnalyticsEngine(unittest.TestCase):
    def test_fsrs_decay_and_schedule(self):
        now = datetime.now(timezone.utc)
        self.assertGreater(compute_retrievability(0.5, 3.0), 0.90)
        review = schedule_next_review("number-system", now - timedelta(days=4), current_stability_days=3.0, now=now)
        self.assertTrue(review.is_due)
        self.assertEqual(review.next_interval_days, 3)

        promoted = schedule_next_review(
            "number-system", now, current_stability_days=3.0, last_recall_success=True, now=now
        )
        self.assertEqual(promoted.next_interval_days, 7)

    def test_loop1_40_30_20_10_mix_and_native_ad(self):
        mix = build_daily_mix(
            user_id="u1",
            active_topic_slug="percentages",
            topic_states={"percentages": {"status": "IN_PROGRESS", "avg_speed_ratio": 1.6}},
            user_events=[],
            total_cards=10,
        )
        self.assertEqual(mix["mix_breakdown"]["ROADMAP"], 4)
        self.assertEqual(mix["mix_breakdown"]["SPACED_REPETITION"], 3)
        self.assertEqual(mix["mix_breakdown"]["REMEDIATION"], 2)
        self.assertEqual(mix["mix_breakdown"]["PREFERENCE"], 1)
        self.assertEqual(mix["mix_breakdown"]["MONETIZATION"], 1)
        self.assertEqual(mix["items"][7]["card_type"], "NATIVE_AD")

    def test_loop2_recalib_pruning_and_dag_weights(self):
        recal = recalibrate_questions([
            {"question_id": "q1", "elo_difficulty": 1000, "attempts": 250, "correct": 70},
        ])
        self.assertEqual(len(recal), 1)
        self.assertGreaterEqual(recal[0].new_elo, 1350.0)

        audits = score_and_prune_videos([
            {"video_id": "v_good", "watch_completion": 0.80, "post_quiz_pass_rate": 0.80},
            {"video_id": "v_bad", "watch_completion": 0.25, "post_quiz_pass_rate": 0.50},
        ])
        statuses = {a.video_id: a.status for a in audits}
        self.assertEqual(statuses["v_good"], "ACTIVE")
        self.assertEqual(statuses["v_bad"], "DEPRECATED")

        weights = optimize_dag_weights([
            {"prereq_topic_slug": "ratio-proportion", "target_topic_slug": "percentages", "days_to_mastery": 3.0},
            {"prereq_topic_slug": "fractions-decimals", "target_topic_slug": "percentages", "days_to_mastery": 6.0},
        ])
        self.assertGreater(weights["percentages"]["ratio-proportion"], 1.2)


if __name__ == "__main__":
    unittest.main()
