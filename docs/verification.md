# Verification record — 1 December 2026

| Check                                     | Observed result                                                                                                  |
| ----------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Frontend Vitest / Testing Library         | 16 tests passed                                                                                                  |
| TypeScript and Vite production build      | Passed                                                                                                           |
| ESLint                                    | Passed                                                                                                           |
| Backend suite on isolated PostgreSQL      | 16 tests passed; all three Alembic revisions applied                                                             |
| Real local Qdrant HTTP integration        | Passed using synthetic vectors in a disposable test collection                                                   |
| Ruff lint/format and Alembic schema check | Passed; local head 0003_email_uniqueness                                                                         |
| Live demo account smoke checks            | All three roles passed login, 33 permission probes, workspace access, PDF response and logout through Vite proxy |
| Production bundle demo-secret check       | No configured demo passwords in build output                                                                     |
| Pipeline ingestion                        | 41 original files; 110 parse/ingestion jobs succeeded with explicit review warnings                              |
| Canonical records                         | Valia 90, Taloja 25; zero automatically eligible                                                                 |
| Email persistence                         | 17 MIME messages plus preserved originals/attachments                                                            |
| PDF export                                | Generated, text assertions passed, all three synthetic report pages visually inspected                           |
| Live OpenAI embeddings / OpenAI calls     | Not run: API key/model pending                                                                                   |

Generation tests explicitly replace the provider only inside tests. They verify
context construction, schema-shaped RCA and separate CAPA execution, citations,
hypothesis/unverified status, exact-context persistence, optimistic version conflicts,
provider-failure preservation and no runtime fallback. These do not establish live
model quality, rate limits, account permissions or remote API compatibility.

The Qdrant test exercises actual collection creation, upsert, query, metadata filters,
plant isolation, version mismatch, immediate SQL eligibility revocation and deletion.
It creates/removes only its random test collection. It does not generate OpenAI vectors.

PostgreSQL tests cover the all-role permission matrix, 401/403, cookies/CSRF, expiry,
lockout, user administration, complaint creation, email import/deduplication,
evidence association, submission, combined approval/queued indexing, implementation,
three-supply closure, reopen invalidation and PDF response. Ingestion tests verify
idempotence, original bytes and unverified historical status. Decimal tests verify
mean deltas, missing values, zero reference percentage and plant checks.

Windows Application Control blocks the installed Python SQLite DLL. The documented
PostgreSQL runner was used successfully; no security policy was altered. Default
SQLite pytest failed in this environment for that dependency reason, not a passing
application test run. The application database and demo accounts were not reset.

Run commands are in README. Test data/temporary clusters and report renderings live
in ignored artifacts. The earlier frontend-phase browser checks are not evidence of
a new exhaustive browser or accessibility audit. Live model evaluation, controlled
report authorization, OCR review, production deployment and recovery remain pending.

OpenAI migration: the real OpenAI Python SDK was additionally exercised with a local
mock HTTP transport for embedding ordering/dimensions, structured Responses requests,
usage recording and token-limit rejection. All 16 backend tests passed against isolated
PostgreSQL; 16 frontend tests, lint and production build passed. Live OpenAI calls remain
unverified until the user supplies a key. The five synthetic test inputs parse successfully
and the generated one-page complaint PDF was rendered and visually inspected.

## Automatic batch comparison — 2 December 2026

The new comparison table passed 19 frontend tests, ESLint and production build checks.
The isolated PostgreSQL regression run passed 26 tests. After final unit/missing-value
guards, all 10 parameter-detection/comparison tests were rerun successfully; the focused
API integration test was rerun against a disposable cluster. Ruff lint/format and
Prettier checks passed. No database migration is required.

A live local smoke check used the existing synthetic complaint through the Vite API
proxy. It saved/reloaded the automatic result with Viscosity 720 vs 500 mPa.s (+220,
+44%) and Temperature 25 vs 25 deg C (0; percentage not applicable). No LLM requests,
approvals or new complaints were created by this check. Source hashes and locators
are retained. Identical-repeat persistence and stale-version/cross-plant/RBAC guards
are covered by the integration test. This is not a new exhaustive browser audit.

## RCA assessment and real P-8815 provider validation — 2 December 2026

The isolated PostgreSQL regression suite passed **29 tests**. After the final report and
coverage/citation changes, the focused PostgreSQL generation/workflow/comparison suite
passed **15 tests**. All **20 frontend tests**, ESLint, production build, touched-file
Prettier checks and backend Ruff lint/format checks passed.

The separate, real-provider runner passed **33/33 live checks** with `gpt-6-luna` and
`text-embedding-3-small`, actual Qdrant storage/retrieval, actual PostgreSQL migrations,
authentication/RBAC, officer-reviewed RCA → CAPA, combined manager approval/indexing,
three-supply closure and immediate reopening revocation. No model or embedding call in
that runner was mocked. This supersedes the earlier notes that live OpenAI was unverified.

Workbook typography/default/formula checks passed (8 sheets, 1,184 populated cells;
the complaint workbook contains source data, not calculated formulas). Sheet previews
were inspected. The exported five-page synthetic report was rendered and inspected;
it includes implementation evidence, three supplies and the structured RCA assessment.
Original P-8815 SHA-256 remains unchanged. The business DB retains 116 active records,
zero eligible records and zero cases from this isolated test.

See [root-cause diagnosis and execution details](rca-investigation-validation.md) and
the [exact Quality Officer guide](../examples/synthetic-p8815/QUALITY-OFFICER-TEST-GUIDE.md).
Source content is bounded, not silently assumed complete: 60/187 workbook sections were
included with omission counts; the focused controlled-trial/QC/recipe evidence was included
in full. Production case quality and an exhaustive browser/accessibility audit remain pending.

## User-authorized historical test approval — 2 December 2026

Following the explicit request to make the initial imports available for testing, all
**115 active imported historical records** (90 Valia, 25 Taloja) were labelled Approved
for retrieval testing. All **115 real embedding/index jobs succeeded**, with indexed
versions matching current case versions. The 3 current nonhistorical investigations
and archived duplicates were excluded. Source statuses, hypotheses, missing RCA content,
conflicting snapshots and original documents remain intact. This is a test approval,
not a claim of independent technical validation.

An authenticated Officer request to the actual complaint retrieval endpoint returned
**6 Taloja historical excerpts**, each carrying the test-approval flag and source references.
The RCA prompt and UI explicitly disclose the test-only status. Plant filtering and normal
approval/RBAC endpoints were not relaxed. A reversible pre-change snapshot is stored under
ignored artifacts; the maintenance script skips subsequently edited cases during rollback.

The focused Qdrant regression test passed, including new marker/original-status assertions;
frontend build/ESLint and touched backend lint/format checks passed. Windows Application
Control blocked the uv interpreter's XML/Unicode DLLs on restart. API and worker now run
successfully with the compatible installed system Python and isolated project dependencies;
no Windows security policy was changed. Startup alternatives and rollback are in README.
