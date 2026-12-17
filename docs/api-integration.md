# Business API integration

All URLs below are under /api/v1. Protected endpoints use existing session cookies;
mutations require a permitted Origin and X-Requested-With: Apcotex.

| API                                     | Permission / behavior                                                                                      |
| --------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| GET /workspace                          | Overview; role-scoped case/email/settings response                                                         |
| POST /complaints                        | Officer Complaint Register; creates unapproved version 1                                                   |
| PUT /complaints/{id}                    | Officer Investigations; expected_version and transition guards                                             |
| POST /complaints/{id}/review            | Manager approve permission; approve/return/close/reopen/validate_history                                   |
| PUT /files/{uuid}?plant=Valia           | Officer Investigations; multipart file, persistent original and parse job                                  |
| GET /files/{id}                         | Officer or Manager evidence/source download; Admin denied                                                  |
| GET /sources/{id}                       | Officer or Manager parsed tables/text, locators and warnings                                               |
| POST /communications/import?plant=Valia | Officer Communications; repeated multipart `files`, optional `customer` and `batch` for the import          |
| PUT /communications/{id}                | Officer Communications; association/review metadata only                                                   |
| POST /complaints/{id}/retrieve          | Officer Investigations, optional basis, plant scope and filters                                              |
| POST /complaints/{id}/generate/rca      | Officer Investigations; real retrieval/OpenAI integration                                                  |
| POST /complaints/{id}/generate/capa     | Officer Investigations; separate structured OpenAI call                                                    |
| POST /complaints/{id}/compare           | Officer Investigations; attached same-plant Decimal calculations                                           |
| POST /complaints/{id}/compare/automatic | Officer Investigations; detect all parameters, expected_version, two source IDs, optional batch selections |
| GET /complaints/{id}/compare/workbooks | Officer Investigations, comparisons and parsing status for attached complaint workbooks |
| GET /complaints/{id}/report.pdf         | Admin or Quality Manager                                                                                  |
| PUT /settings                           | Admin Settings; generation model override, never API keys                                                  |
| GET /jobs                               | Overview; safe job state/results                                                                           |
| POST /jobs/{id}/retry                   | Admin Settings; failed/blocked jobs only                                                                   |
| POST /knowledge/reindex                 | Admin Settings; queues eligible cases only                                                                 |

Missing/revoked sessions return 401; disallowed roles/CSRF return 403; stale case
versions/locked states return 409; invalid associations and workflow prerequisites
return 422. Archived initial import rows return 410. Missing provider config returns
503; provider/retrieval failure returns an explicit 502/503 without a mock draft.

The workspace provider loads asynchronously and serializes edits using server-returned
versions. A failed save blocks further editing until reload. It never imports legacy
localStorage records automatically and never falls back to browser fixtures.

Generation requires `expected_version`. Generation and retrieval accept optional `filters`
(customer, product, batch and status) and `plant_scope` (`Valia`, `Taloja` or `both`).
Without `plant_scope`, the complaint's plant is used. Manual retrieval accepts `basis`
with values `semantic` (default), `customer`, `product`, or `category`. The field-based
modes use the current complaint's saved value and return a `match_basis` rather than a
cosine score. For a review request, provide expected_version, action and
optional comment/attest/chosen_source_id. Numeric requests select source IDs, exact
sheets, zero-based column, one-based row range and confirmed unit. See live OpenAPI
for validated schemas; architecture/source findings are in rag-pipeline.md.

Automatic comparisons need no sheet, column, row range or unit inputs. The response
contains all detected parameter rows and review status. selection_needed=true returns
batch options without storing a calculation. Identical repeat calculations are idempotent.
