# CutoverLens

CutoverLens evaluates OCR outputs during a proposed migration from Appian to
Azure AI Document Intelligence. The local workflow classifies scanned claim
and provider forms, extracts structured fields from their OCR text, and
creates a reconciliation report and review queue. The sample PDFs and Appian
exports are synthetic.

## Run locally

Requires Python 3.10 or later. Install Poppler (for `pdftoppm`) and Tesseract
with English language data to run the scanned-PDF demo.

```sh
python scan.py samples/manifest.json
python -m unittest -v
```

The demo reads raster-only, single-page PDFs. A rule-based classifier recognizes
the two sample form headers. The field extractor matches printed labels and
uses the lowest OCR word confidence on the field line as a conservative proxy.
Per-field thresholds are configurable in the manifest. Accuracy uses labeled
field values as ground truth. Legacy agreement is a separate measure because a
legacy value can itself be wrong. The included forms deliberately exercise
missing fields, unsupported form types, and disagreements. Their report metrics
are fixture results and do not estimate performance on payer documents.

The JSON-only path exercises additional cases such as failed analysis and low
confidence without requiring local OCR tools.

```sh
python reconcile.py fixtures.json
```

## Optional Azure OCR backend

Install `azure-ai-documentintelligence>=1.0,<2` and configure
`AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT` and `AZURE_DOCUMENT_INTELLIGENCE_KEY`
in your environment. The backend sends the sample PDFs to the Azure
`prebuilt-read` model and reuses the local classifier and field parser.

```sh
python scan.py samples/manifest.json --engine azure
```

The local Tesseract path was verified end to end. The Azure backend requires
a configured service and has not been verified against a live endpoint.

## Proposed Appian migration

1. **Inventory the existing workflow.** Record Appian intake events, document
   types, required fields, confidence rules, exception queues, review ownership,
   and downstream JSON contracts with business and operations stakeholders.
2. **Map the replacement.** Use Azure Blob Storage for intake and Azure Functions
   to collect Document Intelligence results. Keep a stable document identifier
   and map both OCR outputs into the same downstream field contract.
3. **Run parallel validation.** Compare outputs on the same labeled documents.
   Track per-field accuracy, agreement, review rate, and downstream delivery
   failures. Require stakeholder sign-off on acceptance criteria before cutover.
4. **Stage cutover and rollback.** Route one form type at a time to Azure. Keep
   Appian intake available through the observation window. Revert routing if
   accuracy or exception rates breach agreed limits, and reconcile in-flight work.
5. **Protect healthcare data in production.** Design restricted access to
   document storage and the review queue, redact field contents from operational
   logs, and include document IDs and status transitions in an audit trail.

These are design steps for a future deployment. The project uses mock Appian
exports and has no live Appian workflow integration.

## References

- [Azure Document Intelligence Python client](https://learn.microsoft.com/en-us/python/api/overview/azure/ai-documentintelligence-readme)
- [Azure document classification architecture](https://learn.microsoft.com/en-us/azure/architecture/example-scenario/ai/automate-document-classification-durable-functions)
- [Azure extraction accuracy and confidence](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/concept-accuracy-confidence)
- [Azure Strangler Fig migration pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/strangler-fig)
