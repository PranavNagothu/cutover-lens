"""Apply recorded human decisions to a CutoverLens review queue."""

import argparse
import json
from pathlib import Path

VALID_DECISIONS = {"approve", "correct", "reject"}


def apply_reviews(report, decisions):
    pending = {item["id"]: item for item in report["review_queue"]}
    approved, corrected, rejected, audit = [], {}, [], []
    for item in decisions:
        document_id = item["id"]
        action = item["decision"]
        reviewer = item.get("reviewer")
        if document_id not in pending:
            raise ValueError(f"Document {document_id} is unknown or already reviewed")
        if action not in VALID_DECISIONS or not isinstance(reviewer, str) or not reviewer.strip():
            raise ValueError(f"Document {document_id} requires a valid decision and reviewer")

        fields = item.get("fields", {})
        if action == "correct":
            allowed = pending[document_id]["candidates"]
            if not isinstance(fields, dict) or not fields or any(
                name not in allowed or not isinstance(value, str) or not value.strip()
                for name, value in fields.items()
            ):
                raise ValueError(f"Document {document_id} requires valid field corrections")
            corrected[document_id] = fields
        elif fields:
            raise ValueError(f"Only a correction may include field values for {document_id}")
        elif action == "approve":
            approved.append(document_id)
        else:
            rejected.append(document_id)

        audit.append({
            "id": document_id,
            "reviewer": reviewer,
            "decision": action,
            "corrected_field_names": sorted(fields),
        })
        del pending[document_id]

    return {
        "auto_accepted": report["accepted"],
        "approved": approved,
        "corrected_values": corrected,
        "rejected": rejected,
        "pending": list(pending),
        "audit_events": audit,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("decisions", type=Path)
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        decisions = json.loads(args.decisions.read_text(encoding="utf-8"))
        result = apply_reviews(report, decisions)
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
