import json
import unittest
from pathlib import Path

from reconcile import reconcile


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        payload = json.loads(Path(__file__).with_name("fixtures.json").read_text())
        self.report = reconcile(payload["cases"], payload["thresholds"])
        self.review = {item["id"]: item["reasons"] for item in self.report["review_queue"]}

    def test_accepts_normalized_match(self):
        self.assertEqual(self.report["accepted"], ["synthetic-1"])

    def test_flags_low_confidence_and_legacy_disagreement(self):
        self.assertEqual(
            [item["reason"] for item in self.review["synthetic-2"]],
            ["confidence_below_threshold", "legacy_output_mismatch"],
        )

    def test_flags_missing_fields_and_failed_extraction(self):
        self.assertEqual(self.review["synthetic-3"][0]["reason"], "missing_required_field")
        self.assertEqual(self.review["synthetic-4"][0]["reason"], "analysis_failed")

    def test_measures_accuracy_independently_of_legacy_agreement(self):
        metrics = self.report["metrics_by_field"]
        self.assertEqual(metrics["ClaimId"]["field_accuracy"], 0.75)
        self.assertEqual(metrics["ProviderName"]["field_accuracy"], 0.5)
        self.assertEqual(metrics["ProviderName"]["legacy_agreement"], 0.25)

    def test_no_truth_labels_yields_no_accuracy_estimate(self):
        report = reconcile([], {"ClaimId": 0.95})
        self.assertIsNone(report["metrics_by_field"]["ClaimId"]["field_accuracy"])

    def test_rejects_invalid_configuration(self):
        with self.assertRaises(ValueError):
            reconcile([], {"ClaimId": 1.05})


if __name__ == "__main__":
    unittest.main()
