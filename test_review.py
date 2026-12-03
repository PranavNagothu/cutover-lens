import json
import unittest
from pathlib import Path

from reconcile import reconcile
from review import apply_reviews


class ReviewerTests(unittest.TestCase):
    def setUp(self):
        fixture_path = Path(__file__).with_name("fixtures.json")
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.report = reconcile(fixture["cases"], fixture["thresholds"])

    def test_reviewer_can_see_candidate_and_legacy_values(self):
        candidate = self.report["review_queue"][0]["candidates"]["ProviderName"]
        self.assertEqual(candidate["extracted"], "Example Health")
        self.assertEqual(candidate["legacy"], "Example Health West")

    def test_reviews_resolve_exceptions_without_logging_values(self):
        outcome = apply_reviews(self.report, [
            {"id": "synthetic-2", "decision": "approve", "reviewer": "review-1"},
            {"id": "synthetic-3", "decision": "correct", "reviewer": "review-1",
             "fields": {"ProviderName": "Example Medical"}},
            {"id": "synthetic-4", "decision": "reject", "reviewer": "review-1"},
        ])
        self.assertEqual(outcome["approved"], ["synthetic-2"])
        self.assertEqual(outcome["rejected"], ["synthetic-4"])
        self.assertEqual(outcome["corrected_values"]["synthetic-3"], {"ProviderName": "Example Medical"})
        self.assertEqual(outcome["pending"], [])
        self.assertNotIn("Example Medical", json.dumps(outcome["audit_events"]))

    def test_duplicate_or_unrecognized_review_fails(self):
        decision = {"id": "synthetic-2", "decision": "approve", "reviewer": "review-1"}
        with self.assertRaisesRegex(ValueError, "already reviewed"):
            apply_reviews(self.report, [decision, decision])
        with self.assertRaisesRegex(ValueError, "unknown"):
            apply_reviews(self.report, [{**decision, "id": "unrecognized"}])

    def test_invalid_correction_fails(self):
        with self.assertRaisesRegex(ValueError, "requires valid field corrections"):
            apply_reviews(self.report, [
                {"id": "synthetic-3", "decision": "correct", "reviewer": "review-1",
                 "fields": {"Unexpected": "Value"}}
            ])


if __name__ == "__main__":
    unittest.main()
