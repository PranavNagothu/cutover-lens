"""Classify and reconcile one-page synthetic forms from OCR output."""

import argparse
import csv
import io
import json
import os
import subprocess
from itertools import groupby
from pathlib import Path

from reconcile import reconcile

FORM_TYPES = {"CLAIM FORM": "claim", "PROVIDER FORM": "provider"}
FIELD_LABELS = {"CLAIM ID": "ClaimId", "PROVIDER NAME": "ProviderName"}


def tesseract_lines(pdf):
    raster = subprocess.run(
        ["pdftoppm", "-f", "1", "-l", "1", "-r", "220", "-png", "-singlefile", str(pdf)],
        capture_output=True, check=True, timeout=30,
    ).stdout
    data = subprocess.run(
        ["tesseract", "stdin", "stdout", "--psm", "6", "tsv"],
        input=raster, capture_output=True, check=True, timeout=30,
    ).stdout.decode("utf-8")
    rows = csv.DictReader(io.StringIO(data), delimiter="\t")
    words = (row for row in rows if row["level"] == "5" and row["text"].strip())
    for _, line in groupby(words, lambda row: (row["block_num"], row["par_num"], row["line_num"])):
        line_words = list(line)
        yield (
            " ".join(word["text"] for word in line_words),
            min(float(word["conf"]) / 100 for word in line_words),
        )


def azure_reader():
    endpoint = os.environ.get("AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT")
    key = os.environ.get("AZURE_DOCUMENT_INTELLIGENCE_KEY")
    if not endpoint or not key:
        raise ValueError("Set AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT and AZURE_DOCUMENT_INTELLIGENCE_KEY")

    from azure.ai.documentintelligence import DocumentIntelligenceClient
    from azure.ai.documentintelligence.models import AnalyzeDocumentRequest
    from azure.core.credentials import AzureKeyCredential

    def read(pdf):
        with DocumentIntelligenceClient(endpoint, AzureKeyCredential(key)) as client:
            result = client.begin_analyze_document(
                "prebuilt-read",
                AnalyzeDocumentRequest(bytes_source=pdf.read_bytes()),
                pages="1",
            ).result(timeout=90)
        for page in result.pages:
            for line in page.lines or ():
                spans = line.spans or ()
                scores = [
                    word.confidence for word in page.words or ()
                    if any(
                        span.offset <= word.span.offset
                        and word.span.offset + word.span.length <= span.offset + span.length
                        for span in spans
                    )
                ]
                yield line.content, min(scores, default=None)

    return read


def fields_from_lines(lines):
    document_type = None
    fields = {}
    for text, confidence in lines:
        label, separator, value = text.partition(":")
        label = label.strip().upper()
        if label in FORM_TYPES and not separator:
            document_type = FORM_TYPES[label]
        elif separator and label in FIELD_LABELS and value.strip():
            fields[FIELD_LABELS[label]] = {"content": value.strip(), "confidence": confidence}
    return document_type, fields


def scan_batch(manifest, read_lines):
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    cases = []
    classifications = []
    for sample in payload["cases"]:
        pdf = manifest.parent / sample["pdf"]
        try:
            document_type, fields = fields_from_lines(read_lines(pdf))
        except (OSError, subprocess.SubprocessError):
            document_type, fields = None, {}
            result = {"status": "failed"}
        else:
            result = {"status": "succeeded", "analyzeResult": {"documents": (
                [{"fields": fields}] if document_type else []
            )}}
        cases.append({**sample, "azure_result": result})
        classifications.append({"id": sample["id"], "type": document_type or "unrecognized"})
    return {**reconcile(cases, payload["thresholds"]), "classifications": classifications}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--engine", choices=("tesseract", "azure"), default="tesseract")
    args = parser.parse_args()
    try:
        reader = azure_reader() if args.engine == "azure" else tesseract_lines
    except (ValueError, ImportError) as error:
        parser.error(str(error))
    print(json.dumps(scan_batch(args.manifest, reader), indent=2))


if __name__ == "__main__":
    main()
