# Complaint investigation and RAG pipeline

The investigation workflow uses PostgreSQL for complaint records and historical
embeddings, pgvector for semantic ranking, and OpenAI for embeddings and drafts.

## Components and data flow

```mermaid
flowchart LR
  UI[React investigation UI] --> API[FastAPI and RBAC]
  API --> DB[(PostgreSQL)]
  API --> Files[Immutable original files]
  Source[Historical source folder] --> Ingest[Ingestion CLI]
  Ingest --> Files
  Ingest --> DB
  DB --> Worker[Leased background jobs]
  Worker --> Parse[Excel / PDF / DOCX / EML parsers]
  Parse --> DB
  Manager[Manager validation / approval] --> API
  Worker --> Emb[OpenAI embeddings]
  Emb --> DB
  API --> Retrieve[Semantic or saved-field retrieval]
  Retrieve --> DB
  Retrieve --> Context[Bounded context and source references]
  DB --> Context
  Context --> OpenAI[Separate RCA and CAPA OpenAI calls]
  OpenAI --> Draft[Validated structured draft]
  Draft --> DB
```

PostgreSQL remains authoritative for eligibility, current version, approval and user
permissions. PostgreSQL stores searchable derived chunks in `local_vector_points`.
Original bytes use SHA-256
content-addressed storage under STORAGE_ROOT. No browser-only storage is used by the
current business workflow; legacy mock modules remain fixtures, not a fallback.

### Database records

| Table                 | Purpose                                                                                              |
| --------------------- | ---------------------------------------------------------------------------------------------------- |
| users / auth_sessions | Existing accounts, roles and revocable session digests                                               |
| complaints            | Plant, typed JSON case package, current version and index eligibility                                |
| complaint_versions    | Immutable case snapshots with actor/event/time and unique case/version                               |
| source_files          | Plant, filename, hash, byte count, original path, parsed locators and warnings                       |
| email_messages        | Original source ID, identifiers, headers, body, attachment references and reviewed associations      |
| generation_runs       | Input case version, model, exact context snapshot/hash, structured result, usage and safe error code |
| pipeline_jobs         | Durable kind/target/status/attempts/lease/results and next retry time                                |
| runtime_settings      | Generation model override and registered plant/product QC workbooks                                   |
| local_vector_points   | Historical embeddings, collection identity, case version and source references                      |

Migration `0002_case_pipeline` adds the seven business/pipeline tables after
`0001_auth`. Revision `0003_email_uniqueness` enforces per-plant message uniqueness,
and `0004_local_vectors` adds the embeddings table. Back up PostgreSQL and the upload
storage together.
JSON packages retain existing frontend shapes; indexed relational columns support
plant/eligibility/version queries without an unnecessary redesign of existing screens.

## Source inspection and ingestion findings

Original directory: `7. QC analytics and RCA Use case/`. All 41 original files were
read without modifying them: 17 EML, 13 PDF, five XLS, five XLSX and one CSV.
Plant comes from the explicit Valia/Taloja parent directory; unknown plants are skipped
and reported. Re-importing the same original path/plant/hash does not create a new job.

| Source                             | Recognized register rows | Canonical cases linked to this source    |
| ---------------------------------- | ------------------------ | ---------------------------------------- |
| Valia FY23–24                      | 30                       | 29                                       |
| Valia FY24–25 XLS                  | 25                       | 25                                       |
| Valia FY24–25 XLSX snapshot        | 25                       | Same 25 with source-version traceability |
| Valia FY25–26                      | 36                       | 36                                       |
| Taloja CC2026–27 register          | 20                       | 20                                       |
| P-8815 original complaint workbook | 1                        | 1                                        |
| P-8815 updated workbook            | 3                        | 3                                        |
| PT-515 complaint workbook          | 1                        | 1                                        |

Final canonical records: **Valia 90, Taloja 25**. The task's expected Valia count of
93 has not been reconciled to these source rows; do not pad or fabricate the count.
Consolidated `All complaints` tabs take precedence over duplicated segment tabs.
Legacy 2015 register tabs remain source evidence rather than being silently mixed
into the current Taloja register. P-8815/PT-515 worksheets containing transposed QC
forms are stored as structured tables, not misinterpreted as dozens of complaints.
The XLSX snapshot is preserved separately from the XLS file.

Initial reconciliation archived 30 non-register rows and 32 duplicate source-row
records. These records, source bytes and previous snapshots were retained; active
workspace views exclude archived rows. One canonical complaint has a conflicting
snapshot and requires manager selection/review. Current trusted/index-eligible count
is **zero** because no real historical RCA was automatically validated.

All 110 ingestion/attachment parse jobs completed. There are 127 source metadata
records: 41 imported originals, 69 attachment records and 17 retained email-original
aliases from the initial import. Identical bytes share content-addressed storage.
Future ingestion reuses the original EML source metadata instead of adding an alias.
Seventeen messages are retained independently of reply quotations.

Review warnings are explicit: 63 image attachments require review/OCR; four unsupported
attachment formats require manual review; one six-page PDF needs OCR; one CSV required
CP1252 decoding. Email/customer/order/product/batch associations require review.
Warnings do not mean verified extraction and are not hidden by a succeeded job status.
Detailed local inspection/manifests are ignored artifacts, avoiding customer-data
content in version control.

### Parsing and normalization

XLS uses xlrd; XLSX uses read-only openpyxl with cached formula values. A supplied
`.XLS` DCS file is actually tab-separated text and is parsed accordingly. Cell types,
ISO dates, time/duration values, sheets and one-based row locators are retained.
Register dates normalize from known explicit formats or Excel serials. `Qty MT` is
converted deterministically to kilograms; unparseable quantities remain empty with
the raw source cell available for review. Corrected local imports have audit snapshots.

PDF uses pypdf page extraction; image-only pages receive OCR warnings. DOCX uses
bounded ZIP/XML parsing of paragraphs and tables, rejects DTDs, and does not execute
document content. CSV decoding is explicit. Unknown/image formats are retained with
review warnings. File uploads are bounded; parser limits include 200 PDF pages,
100 MB expanded ZIP data, 5,000 ZIP entries and 100,000 table rows. These controls
are foundations; malware scanning and process resource isolation remain deployment work.

## Email processing and chronology

Python's MIME parser extracts sender, To, CC, subject, timestamp, body, Message-ID,
In-Reply-To, References and attachments. HTML is converted to text and never injected
into the application DOM. The raw EML and decoded attachments remain downloadable.
Missing identifiers or uncertain associations do not produce invented links.

Exact duplicates use plant plus content hash. A reused Message-ID with different
bytes is preserved and flagged for review. Thread grouping uses identifiers within
the same plant; subject similarity alone does not merge messages. Review/edit controls
cover customer/order/product/batch associations and review status, preserving the raw
message. Complaint links require the same plant. Managers see linked context within
approvals; only Officers can import/edit messages or use the communications library.

Chronology uses timestamp instants; unavailable/ambiguous times sort separately.
Only retrieval excerpts suppress quoted replies; the complete body remains accessible.
Forwarded text is not fabricated into independent messages with guessed headers.
RCA context labels all correspondence as claims or responses, not verified facts.

## Retrieval and generation

The official `openai` Python SDK produces embeddings using configurable
`EMBEDDING_MODEL` (default `text-embedding-3-small`) and 1,536 dimensions. Documents and queries use the same OpenAI embedding model. There is no local embedding model
or synthetic-vector fallback in runtime code.

Approved case sections become 1,600-character chunks with 200-character overlap:
complaint, RCA, validated causes, CAPA, reviewed evidence summaries and appropriate
reviewed communication context. PostgreSQL stores the embeddings as numeric arrays
and pgvector computes exact cosine similarity at query time. Collection identity
includes model/dimensions; metadata contains plant, customer, product, batch, status,
case ID/version, section/offset and source references.

The RCA workbench can search Valia, Taloja or both plants. The selection applies to the
manual evidence preview and RCA generation. Requests without a selection use the
complaint's plant. Optional exact customer, product, batch and status filters apply to
the selected plants. Semantic search ranks up to 30 hits, suppresses duplicate
case/section hits and returns at most six excerpts. The API rechecks eligibility, plant,
current case version and indexed version.

Manual Customer, Product and Complaint category retrieval matches the saved field
on the current complaint against eligible history in the selected plants and returns
up to six complaint records. These modes query PostgreSQL directly. Category matching
requires a recorded category. Imported history marked Unclassified contributes no
category matches. RCA generation uses semantic retrieval.
Stale or reopened cases are rejected even if their vectors have not yet been deleted.
Similarity provides an analogy, never proof about a new complaint.

Historical `HIST-...` record identifiers remain internal keys for associations, routing,
retrieval and audit records. Frontend record labels use customer and batch (or descriptive
fallbacks), including register, approval, chat, report preview and job labels. Retrieved
source details retain document names/locations and versions without displaying the internal
historical complaint key. CSV exports and PDF report headers/footers also use readable labels
instead of historical keys. This presentation change does not renumber records or change RBAC.

RCA and CAPA use separate Responses API calls with Pydantic response schemas.
The context includes reviewed complaint details, reviewed current evidence excerpts,
chronological reviewed email text, deterministic numeric findings and retrieved
history, with allowed citation IDs. Exact context and hash are persisted per run.
Historical database contents are never sent wholesale. Source context uses a deterministic,
lossless compaction step: exact repeated section text is sent once with every original
sheet/page/row location retained in `additional_locators`. Different values or other section
metadata remain separate. Unique excerpts are balanced across sheets/pages within an
18,000-text-character budget per source; there is no default section-count cap. Coverage
reports original sections represented, unique excerpts, combined repeats and genuine
omissions. The originals and parsed data are unchanged; no LLM call is used for compaction.
Email bodies remain bounded to 6,000 characters. API-side token counting still rejects
the complete prompt/schema over CONTEXT_TOKEN_LIMIT rather than silently discarding evidence.

The Workbench shows complete coverage as information. When a source really exceeds the
budget, it clearly labels the successful draft as using partial context and retains the
omission counts for investigator review. This advisory is not an OpenAI/model error and
does not trigger another generation or embedding request.

The system prompt treats source text as untrusted data, distinguishes claims, facts,
calculations, historical analogies and hypotheses, and prohibits invented validation,
measurements, approvals or owners/dates. Missing action dates remain empty for Officer
review. All generated causes are forcibly Hypothesis and actions unverified, regardless
of model text. Unknown source or cause references reject the response. Regenerating
RCA clears the old cause-linked CAPA to avoid retaining orphaned action links.

SDK timeout is 90 seconds per request with two retries (up to three attempts); retry behavior is
SDK-managed for transient errors. `OPENAI_REASONING_EFFORT` defaults to low;
`OPENAI_MAX_OUTPUT_TOKENS` defaults to 8192. API-side token counting includes the
structured output schema; responses use store=false and are audited locally. Input cap is 24,000 tokens and output cap 8,192.
Malformed structured output, provider errors and timeouts produce explicit errors,
retain run failure metadata and leave the prior draft intact. Logs contain execution
metadata/safe error codes, never keys or email bodies. Exact contexts remain sensitive
database records and require retention/access controls.

## Deterministic numerical comparisons

For attached P-8815-style workbooks, the Evidence tab compares the complaint and OK/reference
tabs after parsing. Uploaded OK/reference sheets take priority. The registered workbook
for the same plant and product supplies any missing reference sheet types. Batch processing
includes measurements by stage and sample order and QC
results for dispatch, counter and returned samples. The specification or target supplies the
reference where an OK reading is missing.
DCS comparisons use each tag's count, minimum, maximum and arithmetic mean over its recorded
window. The source details identify the workbook sheets and cells. The same comparison
summaries feed RCA and CAPA generation.

The two-file comparison API accepts attached, same-plant files. Rows and columns are
detected from wide headers, a separate unit row,
or parameter/unit/result tables; parameter rows with batch columns are also supported.
Explicit aliases match names such as Visc/Viscosity and Total solids/Solids content.
Exact normalized names match other parameters. Unknown or ambiguous layouts are flagged.

The union of detected parameters appears in a persistent comparison table: Parameter,
Complaint batch, Reference batch, Difference, Difference %, Status/source details.
Numeric readings use Decimal arithmetic means with counts/min/max. Source IDs, hashes,
sheets and row/column locations remain traceable. Supported explicit unit conversions
include cP/mPa.s/Pa.s, pressure and density scales. Solids-percent differences use percentage
points; relative percentage is omitted for pH, Celsius temperature and zero baselines.
Categorical results show Changed/No change. Missing parameters remain visible.

Different known methods/temperatures, multiple possible matches, censored readings,
missing units and unsupported conversions are marked Needs review or Not comparable.
The system does not pool different batches: multiple batches/data series trigger a
meaningful batch selector. Arithmetic comparison does not establish technical equivalence,
time alignment, causality or specification compliance; sampling windows still need review.
PDF/image-only evidence must first be supplied as structured tables for this feature.

The /compare/automatic endpoint enforces Officer permission, source association, plant,
editable case state and expected version. Results are stored in existing numericFindings
JSON with immutable case snapshots; repeating an identical comparison does not append a
duplicate. Compact summaries feed the RCA context while source details remain in the case.
The prior manual /compare endpoint remains for compatibility with historical results.

## Approval, versions and jobs

Officer submission requires reviewed summary, a validated cause referencing reviewed
current evidence, occurrence/outflow conclusions and owned, dated, cause-linked actions.
Manager's combined RCA/CAPA approval sets eligibility and queues indexing in the same
transaction. Officers can record effectiveness after submission, and the report includes
the saved results. Closure requires verification.

Historical validation requires explicit manager attestation, rationale, documented
RCA, a resolved source status and source references; conflicting snapshots require
authoritative-source selection. Imported status alone never grants eligibility.
Reopening revokes eligibility, clears approval, increments revision and schedules
retraction. Every update appends a server-authored snapshot/activity record and checks
the submitted expected version. Concurrent stale writes return 409.

Implementation updates preserve approved content; three satisfactory supplies and
verified implementation evidence gate manager closure. Feedback remains TBD.
Closure updates indexing so the status filter distinguishes approved and closed cases.

Jobs use PostgreSQL row locks/skip-locked leases, restart recovery and bounded retries.
Expired leases can be reclaimed; provider configuration failures become blocked jobs.
Pending older versions are superseded, index jobs verify the target version, and
retrieval independently checks current state. Admin can retry failures or reindex
eligible cases. No Redis/Celery dependency was introduced for this local workload.

## Report reference and limitations

The Taloja PDFs were inspected for MKF3/R01 metadata, issue/revision dates, complaint
fields, analysis, corrections, WHY/Cause/Outflow columns, fishbone/shortlisted causes,
action/responsibility/target tables, prevention, process/SOP incorporation,
effectiveness and preparer/reviewer blocks. The Altek reference now defines the gridded
form layout and repeated document-control header. Browser preview, download and print
use the same backend PDF. Internal traceability is an optional annex (off by default)
for evidence IDs/source locators/generation runs. See [report format](rca-report-format.md)
for field mapping and current unrecorded fields. The PDF is rendered and visually inspected.

This implementation is a generated report based on that source structure, not an
authorized controlled-document release or a pixel-identical reproduction. The separate
Garware 8D workbook is preserved/parsed; switching export formats to 8D is not implemented.
Automatic complaint-field inference, OCR and automated business association matching
remain manual-review integrations. Live provider execution and quality evaluation
require the user's API key/model and validated reference cases.
