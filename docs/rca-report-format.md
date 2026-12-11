# RCA/CAPA report format

The report renderer follows `16. Altek International FZE.pdf` from the supplied Taloja
complaint registry. Only the form layout, document-control metadata and embedded Apcotex
logo are reused. Customer details, findings, action plans, names and approvals come from
the selected saved complaint, never from the reference case.

## Form layout

- A4 portrait, white cells and thin grey borders.
- Repeated logo/document-control header: MKF3/R01, issue 01 dated 01/07/2021,
  form revision 02 dated 01/10/2025, review date 01/10/2025.
- Part one: complaint details, separate received-by/date cells, sample analysis,
  preliminary corrections, WHY/cause/outflow table, potential causes/quality tool.
- Part two starts on a new page: shortlisted causes, corrective-action table with
  responsibility and target date, prevention/horizontal deployment, process/system
  incorporation, effectiveness and separate preparer/reviewer sign-off rows.
- Longer cases continue across additional pages with repeated headers and table labels;
  content is not shortened, shrunk or discarded to force a two-page document.
- The form revision is separate from the complaint revision and approval status.
  Draft/current-revision approval state and page numbers appear in the footer.

The report preview embeds the exact backend PDF. Download and **Open PDF / print** use
that same document. Native PDF viewing/printing replaces the previous independent HTML
report, which could diverge in layout and pagination. Browsers without embedded PDF
support can use the open/download links. Reports require the existing `reports` permission.

## Content mapping and traceability

The latest generated analysis/preliminary corrections are extracted only from the known
markers already persisted in investigation notes. Investigator notes preceding generation
are retained; older generated drafts are not repeated as current findings. Complete saved
notes remain in the optional annex and database. No LLM summarization is performed.

Five Whys answers populate the cause column, numbered in the WHY column. The case-level
outflow conclusion appears once rather than being copied into every row; individual cause
outflow findings appear with the potential causes. This avoids inventing a separate outflow
chain or an unsupported correspondence between the causes and the Five Whys.

Unrecorded values are marked **Not recorded**. Customer additional information is used only
for **Any Other Information**; it is not reused as proof of process/SOP incorporation. There
is currently no dedicated process/system-incorporation field, so that form section remains
Not recorded pending a future explicit input. No new field or database migration is added.

Preparer identity/date use the recorded package submission when available. Current-revision
manager approval is required to populate reviewer details; stale/reopened approvals do not
appear as current sign-off. Timestamps use India local dates. Reference-case signatures and
dates are never copied to new cases. Historical complaint keys remain internal.

Internal generation references, evidence source IDs, assessment/confidence/gaps, saved notes,
implementation proof, customer feedback and source checksums remain available in an
**optional internal traceability annex**, disabled by default. Select its checkbox or call
`GET /api/v1/complaints/{id}/report.pdf?include_annex=true`. Approval/RBAC are unchanged.

## Local verification

Regression tests cover both form parts and repeated metadata, optional annexes, historical
ID hiding, unchanged input data, latest-note mapping, current-revision signatures, all three
roles, unauthenticated rejection, and common preview/download/print PDF content. Rendered
pages are visually checked; a 20-action stress case verifies continuation without losing
the final action. Report rendering and preview make no OpenAI generation/embedding calls.
