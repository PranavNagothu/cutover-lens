"""Evaluate Azure Document Intelligence results during an OCR migration trial."""

import argparse
import json
from collections import Counter
from pathlib import Path


def normalized(value):
    return " ".join(str(value).casefold().split()) if value is not None else ""


def fraction(matches, total):
    return round(matches / total, 4) if total else None


def reconcile(cases, thresholds):
    if not thresholds or any(not 0 <= confidence <= 1 for confidence in thresholds.values()):
        raise ValueError("Supply at least one field threshold between 0 and 1")

    totals = {name: Counter() for name in thresholds}
    decisions = []
    for case in cases:
        result = case.get("azure_result") or {}
        documents = (result.get("analyzeResult") or {}).get("documents") or []
        fields = documents[0].get("fields", {}) if len(documents) == 1 else {}
        reasons = []
        candidates = {}
        if result.get("status") != "succeeded":
            reasons.append({"reason": "analysis_failed"})
        elif len(documents) != 1:
            reasons.append({"reason": "expected_one_document", "count": len(documents)})

        for name, threshold in thresholds.items():
            field = fields.get(name) or {}
            value = normalized(field.get("valueString") or field.get("content"))
            confidence = field.get("confidence")
            legacy_value = normalized(case.get("legacy", {}).get(name))
            expected = normalized(case.get("ground_truth", {}).get(name))
            candidates[name] = {
                "extracted": field.get("valueString") or field.get("content"),
                "legacy": case.get("legacy", {}).get(name),
                "confidence": confidence,
            }
            stats = totals[name]
            stats["nonempty"] += bool(value)
            if expected:
                stats["labeled"] += 1
                stats["correct"] += value == expected
            if legacy_value:
                stats["legacy_populated"] += 1
                stats["legacy_matches"] += value == legacy_value

            if not value:
                reasons.append({"field": name, "reason": "missing_required_field"})
            elif not isinstance(confidence, (int, float)) or not threshold <= confidence <= 1:
                reasons.append({"field": name, "reason": "confidence_below_threshold",
                                "confidence": confidence, "threshold": threshold})
            if value and legacy_value and value != legacy_value:
                reasons.append({"field": name, "reason": "legacy_output_mismatch"})

        decision = {"id": case["id"], "status": "review" if reasons else "accepted",
                    "reasons": reasons}
        if reasons:
            decision["candidates"] = candidates
        decisions.append(decision)

    metrics = {
        name: {
            "field_accuracy": fraction(stats["correct"], stats["labeled"]),
            "legacy_agreement": fraction(stats["legacy_matches"], stats["legacy_populated"]),
            "coverage": fraction(stats["nonempty"], len(cases)),
            "labeled_fields": stats["labeled"],
        }
        for name, stats in totals.items()
    }
    return {
        "metrics_by_field": metrics,
        "accepted": [decision["id"] for decision in decisions if decision["status"] == "accepted"],
        "review_queue": [decision for decision in decisions if decision["status"] == "review"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path, help="JSON file with thresholds and document cases")
    args = parser.parse_args()
    payload = json.loads(args.fixture.read_text(encoding="utf-8"))
    print(json.dumps(reconcile(payload["cases"], payload["thresholds"]), indent=2))


if __name__ == "__main__":
    main()
