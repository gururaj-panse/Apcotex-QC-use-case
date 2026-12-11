> Historical product-definition baseline. Current implementation and later RAG/communication requirements are described in README and rag-pipeline.md.

# Phase 1 — confirmed workflow

The Quality Manager can prepare an Outlook draft with the approved RCA/CAPA PDF
attached and send it from Outlook. See the current README permission matrix.

The mentor HTML at the repository root is the functional reference. The supplied
screenshots define visual direction, and `apcotexindustrieslogo.png` is the supplied
brand asset. The original reference files are preserved unchanged.

## Personas

- Admin: platform, LLM selection, settings.
- Quality Officer: registration, pre-complaint email import, investigation, RCA/CAPA
  preparation, implementation evidence and three-supply verification.
- Quality Manager: one combined RCA/CAPA decision, customer CAPA communication, closure.

## Lifecycle

```mermaid
flowchart LR
  A[Pre-complaint email history] --> B[Complaint registration]
  B --> C[Understanding and evidence]
  C --> D[RCA and CAPA preparation]
  D --> E[Combined manager review]
  E -->|Return with comments| D
  E -->|Approve| F[Approved package]
  F --> G[Historical eligibility]
  F --> H[Implementation and three supplies]
  H --> I[Manager closure]
  F --> J[Send approved CAPA through Outlook]
```

Historical eligibility occurs at combined manager approval, superseding the original
closure-only proposal. Approved cases may have effectiveness pending; retrieval must
preserve that distinction. Actual RAG construction is deferred.

Manual complaint entry appears above PDF/Excel/DOCX upload. Extracted values must be
reviewable/editable with source provenance; extraction is a future backend feature.
Broader customer correspondence exists before complaints, with relevant reviewed
messages linked during investigation. No post-complaint email imports or separate
complaint communication timeline are required.

Three satisfactory supplies with verification are required for closure.
**Customer feedback as a mandatory closure condition: TBD.** It does not block the demo.

## Prototype choices awaiting detailed validation

Current field inventory starts from mentor HTML. Requiring a reviewed summary,
at least one evidence-supported validated cause, occurrence/outflow conclusions,
and owned and dated cause-linked actions before submission is a proposed gate.
Plant effectiveness can be recorded after submission. Revisions invalidate approval and
require re-verification in this demo. Email date filtering uses the complaint received
calendar day in Asia/Kolkata; exact complaint receipt timestamp is a later field decision.
Document sizes are limited to 20 MB per file for browser storage. These limits and
gates must be confirmed before backend implementation.

## Preserved and changed screens

Home, complaint registration/investigation, Chat with Data, analytics and admin
are retained. Customer Communications and an approvals queue were added for the
confirmed roles and workflow. Investigation has overview, evidence, RCA, CAPA,
combined review, effectiveness, and report/history sections. The controlled template,
plant separation, field dictionary, integrations and RAG design remain deferred.
