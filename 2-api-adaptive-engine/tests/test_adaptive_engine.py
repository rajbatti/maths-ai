import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.adaptive.elo import compute_speed_adjusted_score, update_speed_weighted_elo
from app.adaptive.selector import select_next_questions
from app.adaptive.state_machine import UserState, evaluate_user_state
from app.database import store
from app.roadmap.dag import has_cycle, meets_mastery_gate, reconcile_topic_statuses


class TestAdaptiveEngine(unittest.TestCase):
    def test_curriculum_is_valid_dag(self):
        self.assertFalse(has_cycle(store.topics))
        self.assertEqual(len(store.topics), 21)

    def test_speed_weighted_elo_fast_vs_slow_vs_wrong(self):
        s_fast, r_fast = compute_speed_adjusted_score(True, 30, 45)
        s_slow, r_slow = compute_speed_adjusted_score(True, 90, 45)
        s_very_slow, _ = compute_speed_adjusted_score(True, 500, 45)
        s_wrong, _ = compute_speed_adjusted_score(False, 20, 45)

        self.assertEqual(s_fast, 1.0)
        self.assertLess(r_fast, 1.0)
        self.assertGreater(s_slow, 0.65)
        self.assertLess(s_slow, 1.0)
        self.assertGreater(r_slow, 1.0)
        self.assertEqual(s_very_slow, 0.65)  # floor check
        self.assertEqual(s_wrong, 0.0)

        res = update_speed_weighted_elo(1000, 1000, True, 30, 45, is_beginner=True)
        self.assertGreater(res.user_elo_after, 1000)
        self.assertLess(res.question_elo_after, 1000)

    def test_dual_axis_state_machine(self):
        self.assertEqual(evaluate_user_state(0.45, 1.1).state, UserState.STRUGGLING)
        self.assertEqual(evaluate_user_state(0.85, 1.8).state, UserState.ACCURATE_BUT_SLOW)
        self.assertEqual(evaluate_user_state(0.55, 0.5).state, UserState.FAST_BUT_CARELESS)
        self.assertEqual(evaluate_user_state(0.90, 0.9).state, UserState.PRO_MASTERY)

    def test_dag_mastery_gate_and_unlock(self):
        self.assertFalse(meets_mastery_gate(0.85, 1.0, 9))
        self.assertFalse(meets_mastery_gate(0.75, 1.0, 12))
        self.assertFalse(meets_mastery_gate(0.85, 1.3, 12))
        self.assertTrue(meets_mastery_gate(0.80, 1.2, 10))

        states = {
            t["slug"]: {
                "status": "LOCKED",
                "accuracy_ema": 0.0,
                "avg_speed_ratio": 1.5,
                "attempts_count": 0,
            }
            for t in store.topics
        }
        reconcile_topic_statuses(store.topics, states)
        self.assertEqual(states["number-system"]["status"], "IN_PROGRESS")
        self.assertEqual(states["simplification-bodmas"]["status"], "LOCKED")

        states["number-system"].update({"accuracy_ema": 0.88, "avg_speed_ratio": 0.95, "attempts_count": 10})
        unlocked = reconcile_topic_statuses(store.topics, states)
        self.assertEqual(states["number-system"]["status"], "MASTERED")
        self.assertIn("simplification-bodmas", unlocked)

    def test_zpd_selector_excludes_seen(self):
        qs = select_next_questions(
            list(store.questions.values()),
            topic_slug="percentages",
            user_elo=1000.0,
            target_archetype="DRILL",
            seen_ids={"q-pct-003"},
            limit=2,
        )
        self.assertTrue(all(q["question_id"] != "q-pct-003" for q in qs))
        self.assertGreaterEqual(len(qs), 1)


if __name__ == "__main__":
    unittest.main()
