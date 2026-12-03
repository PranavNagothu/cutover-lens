# CutoverLens

This Python prototype evaluates the validation stage of a proposed migration
from Appian OCR to Azure AI Document Intelligence. It runs locally against
four synthetic claims and consumes Azure Document Intelligence-style JSON,
mock legacy outputs, and known field values. It uses no cloud credentials
and contains no real claims data.

## Run locally

```sh
python reconcile.py fixtures.json
python -m unittest -v
```

The report captures accuracy against the labeled values, agreement with the
legacy export, field coverage, and a review queue. Missing values count
against field accuracy when a reference label is present. The queue captures
analysis failures, missing required values, low-confidence values, and legacy
disagreements. The thresholds in the fixture illustrate the workflow. A
production threshold would be calibrated on representative labeled documents.

## Proposed Azure and Appian migration

1. Use Azure Blob Storage for document intake. Azure Functions can send
   documents to Azure AI Document Intelligence and collect completed results.
2. Normalize Appian exports and extraction results into a common contract.
   Process the same documents through both paths during a validation window.
3. Compare both paths against labeled ground truth and send exceptions to
   reviewers. Track field accuracy, legacy agreement, and the review rate by
   document type.
4. Keep Appian available during a limited cutover. Define acceptance criteria
   and a rollback trigger before routing more documents to Azure.

The implementation covers reconciliation and review routing using synthetic
fixtures. Azure intake and Appian integration are architecture proposals.

## References

- [Microsoft Azure document classification architecture](https://learn.microsoft.com/en-us/azure/architecture/example-scenario/ai/automate-document-classification-durable-functions)
- [Microsoft guidance on extraction accuracy and confidence](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/concept-accuracy-confidence)
- [Microsoft Azure Strangler Fig migration pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/strangler-fig)
