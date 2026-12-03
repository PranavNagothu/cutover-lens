import shutil
import unittest
from pathlib import Path

from scan import fields_from_lines, scan_batch, tesseract_lines


class ScanTests(unittest.TestCase):
    def test_classifies_and_preserves_confidence(self):
        document_type, fields = fields_from_lines([
            ("PROVIDER FORM", 0.98),
            ("CLAIM ID: SYN-102", 0.92),
            ("PROVIDER NAME: Example Health", 0.79),
            ("UNEXPECTED LABEL: Ignored", 0.99),
        ])
        self.assertEqual(document_type, "provider")
        self.assertEqual(fields["ClaimId"]["content"], "SYN-102")
        self.assertEqual(fields["ProviderName"]["confidence"], 0.79)
        self.assertEqual(len(fields), 2)

    @unittest.skipUnless(shutil.which("pdftoppm") and shutil.which("tesseract"),
                         "Requires Poppler and Tesseract")
    def test_pdf_to_report(self):
        manifest = Path(__file__).parent / "samples" / "manifest.json"
        report = scan_batch(manifest, tesseract_lines)
        self.assertEqual(report["accepted"], ["claim-clean"])
        self.assertEqual([item["type"] for item in report["classifications"]],
                         ["claim", "provider", "claim", "unrecognized"])
        review = {item["id"]: item["reasons"][0]["reason"] for item in report["review_queue"]}
        self.assertEqual(review, {
            "provider-mismatch": "legacy_output_mismatch",
            "claim-missing": "missing_required_field",
            "unknown-form": "expected_one_document",
        })
        self.assertEqual(report["metrics_by_field"]["ProviderName"]["field_accuracy"], 0.5)


if __name__ == "__main__":
    unittest.main()
