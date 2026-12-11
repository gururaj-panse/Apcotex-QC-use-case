# Apcotex Complaint Intelligence

React + Vite, FastAPI, PostgreSQL and Qdrant application for complaint investigation,
RCA/CAPA drafting, combined manager approval and effectiveness tracking. Business
records and original files are persisted by the backend. OpenAI integration uses
OpenAI's official Python SDK; there is no offline RCA or embedding fallback.

**Live OpenAI execution remains unverified until a valid API key and model access are configured.**
The source HTML and supplied logo remain intact. No customer source files, credentials
or runtime storage should be committed.

## Repository

| Directory                     | Responsibility                                                        |
| ----------------------------- | --------------------------------------------------------------------- |
| frontend/src/app              | Routes, application shell, async workspace and session providers      |
| frontend/src/features         | Complaint, email, evidence, RCA/CAPA, approvals, reports and admin UI |
| frontend/src/domain           | Types and presentation-side workflow checks                           |
| frontend/src/services         | Credentialed API clients and backend file operations                  |
| frontend/src/services/mock    | Legacy fixtures used by tests; no runtime fallback                    |
| backend/app/modules/auth      | Database-backed authentication and central RBAC                       |
| backend/app/modules/cases     | Persistence, versioned workflow, sources and PDF reports              |
| backend/app/modules/knowledge | Parsing, ingestion, jobs, embeddings, retrieval, context and OpenAI   |
| database/migrations           | Alembic revisions for auth, cases, email uniqueness and local vectors |
| infra                         | Local PostgreSQL and persistent Qdrant Compose services               |
| docs                          | Architecture, ingestion findings, API boundaries and verification     |
| backend/var                   | Ignored runtime originals; back up alongside PostgreSQL and Qdrant    |

## Run the local demo without Docker

Open two PowerShell terminals in this repository folder. This checkout is configured
with a separate local copy of the existing database, accounts and embeddings.

**Terminal 1 - backend:**

```powershell
npm run dev:backend
```

**Terminal 2 - frontend:**

```powershell
npm run dev:frontend
```

Open [http://127.0.0.1:5173/login](http://127.0.0.1:5173/login). Use the existing
`admin`, `manager` or `officer` accounts; passwords are in the ignored
[Demo Access Guide](artifacts/DEMO_ACCESS.md). Keep both terminals open.
Press **Ctrl+C** in each to stop. Restart using the same two commands.

The backend command starts a project-owned native PostgreSQL database on loopback
port **55433**, applies migrations, and runs both the API on **8000** and the
background ingestion/indexing worker. The frontend stays on **5173** and proxies
`/api` to the backend. The launcher handles this machine's Python runtime fallback.
No Docker command or separate worker terminal is needed.

Demo vectors are persisted in PostgreSQL and ranked by cosine similarity in Python.
This is intended for the current small demo dataset. OpenAI embeddings and RCA/CAPA
still use the real provider and the existing key in `backend/.env`.
The normal Qdrant integration remains available for larger installations.

Local data and connection settings live under ignored `backend/var/local-demo/`.
Original uploaded files continue using `backend/var/`. Back up the entire `backend/var`
directory with the database stopped. The original Docker database and Qdrant data
remain intact; changes made in the local demo are independent and are **not synced**
back to Docker. Do not delete this folder to reset a running demo.

If port 8000 is occupied, stop the previous backend first. The frontend refuses to
silently choose a different port. Use `127.0.0.1` consistently for session cookies.
[API documentation](http://127.0.0.1:8000/docs) is available while the backend runs.

### One-time Docker-free setup on another checkout

Requirements: Windows PowerShell, Node.js 22.12+, Python 3.12+, backend dependencies,
and **native PostgreSQL binaries** (already installed on this machine).
Set `POSTGRES_BIN` if they are outside `C:/Program Files/PostgreSQL/*/bin`.
Copy environment examples only when missing, install `npm ci` and backend dependencies
with `uv sync --locked` using `UV_PROJECT_ENVIRONMENT=.venv-local`, and configure the
OpenAI key in `backend/.env` for AI operations.

To copy an existing configured database and its current Qdrant embeddings, keep those
services running for this one-time operation, then run from the repository root:

```powershell
npm run setup:local -- -ImportCurrent
```

This creates a consistent database dump at
`backend/var/local-demo/original-database.dump`, copies records in a consistent snapshot
into the application's schema in a new native cluster, and copies the active embedding
collection without OpenAI calls. Existing
accounts/passwords and complaint records are retained. Stop the old backend/worker
before using the local copy. Once setup succeeds, Docker is no longer needed for
this demo. Repeating setup after success leaves the local data unchanged.

For a fresh empty demo instead, run `npm run setup:local`; it prompts for an initial
Admin account. Create Manager/Officer accounts in Admin Settings. Existing imported
accounts are never bootstrapped or overwritten.

The Docker-based alternative and its manual worker commands are documented below.

## Fresh-checkout setup (Docker alternative)

Requirements: Node.js 22.12+ (24 recommended), Python 3.12+, uv and Docker Desktop
or your own PostgreSQL/Qdrant services.

Run these steps **once on a fresh checkout**. All commands start in the repository root.

### 1. Create the local configuration files

These commands copy examples only when the destination does not already exist:

```powershell
if (!(Test-Path infra/.env)) { Copy-Item infra/.env.example infra/.env }
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
if (!(Test-Path frontend/.env.local)) { Copy-Item frontend/.env.example frontend/.env.local }
notepad infra/.env
notepad backend/.env
```

Save the files after setting:

- In `infra/.env`: `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` and
  `POSTGRES_PORT`. Use port `55432` to match this guide and avoid a local service on 5432.
- In `backend/.env`: a matching `DATABASE_URL`, for example
  `postgresql+psycopg://apcotex:YOUR_URL_ENCODED_PASSWORD@127.0.0.1:55432/apcotex`
  when the database user and name are both `apcotex`. URL-encode special characters
  in the password for this URL; keep the original password in `infra/.env`.
- Keep `APP_ENV=development` and `QDRANT_URL=http://127.0.0.1:6333` for local use.
  Set `OPENAI_API_KEY` for embeddings and RCA/CAPA generation. A blank key allows
  sign-in and record management, but AI operations require a valid key and model access.

The example files default to port `5432`; change **both** the Compose port and the
port in `DATABASE_URL` if using `55432`. Keep `VITE_API_BASE_URL=/api/v1` in the
frontend configuration.

### 2. Install dependencies

```powershell
npm ci
Set-Location backend
$env:UV_PROJECT_ENVIRONMENT = '.venv-local'
uv sync --locked
Set-Location ..
```

### 3. Start infrastructure and initialize the database

Start Docker Desktop, then run:

```powershell
docker compose --env-file infra/.env -f infra/compose.yaml up -d postgres qdrant
docker compose --env-file infra/.env -f infra/compose.yaml ps
```

Wait until `postgres` is healthy, then run:

```powershell
Set-Location backend
.\.venv-local\Scripts\python.exe -m alembic -c ../database/alembic.ini upgrade head
.\.venv-local\Scripts\python.exe -m app.modules.auth.bootstrap
Set-Location ..
```

Bootstrap prompts for the initial Admin username and confirmed password, requires
12–256 characters, and refuses if an Admin already exists. Use Admin Settings to
create Manager and Officer accounts. There are no hardcoded production users.

Skip bootstrap when using an existing database with an Admin account.

### 4. Run the three application services

Start the API, worker and frontend in separate terminals from the repository root:

```powershell
# Terminal 1
Set-Location backend
.\.venv-local\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# Terminal 2
Set-Location backend
.\.venv-local\Scripts\python.exe -m app.modules.knowledge.worker
# Terminal 3
npm run dev:frontend
```

Use [Windows runtime fallback](#windows-runtime-fallback) if the project interpreter
is blocked. Open http://127.0.0.1:5173/login. Fresh databases have no imported complaints;
use the Admin account to create Manager and Officer users.

### Windows runtime fallback

Use this alternative on the configured machine when `.venv-local` reports
`uv trampoline failed to spawn Python child process`, `permission denied`, or a
Windows Application Control DLL error. It uses the installed system Python 3.14
and the existing local dependencies without changing Windows policy.

**Terminal 1 — backend**, starting in the repository root:

```powershell
Set-Location backend
$apcotexProjectDeps = (Resolve-Path .venv-local/Lib/site-packages).Path
$apcotexPureDeps = (Resolve-Path ../artifacts/apcotex-pure-runtime).Path
$env:PYTHONPATH = "$apcotexPureDeps;$apcotexProjectDeps;$(Get-Location)"
& 'C:/Program Files/Python314/python.exe' -S -m alembic -c ../database/alembic.ini upgrade head
& 'C:/Program Files/Python314/python.exe' -S -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --loop asyncio --http h11
```

**Terminal 2 — worker**, starting in the repository root:

```powershell
Set-Location backend
$apcotexProjectDeps = (Resolve-Path .venv-local/Lib/site-packages).Path
$apcotexPureDeps = (Resolve-Path ../artifacts/apcotex-pure-runtime).Path
$env:PYTHONPATH = "$apcotexPureDeps;$apcotexProjectDeps;$(Get-Location)"
& 'C:/Program Files/Python314/python.exe' -S -m app.modules.knowledge.worker
```

Start the frontend in terminal 3 using `npm run dev:frontend`. If initializing a **new database**
with this fallback, run the following in terminal 1 after migration and before Uvicorn:

```powershell
& 'C:/Program Files/Python314/python.exe' -S -m app.modules.auth.bootstrap
```

The ignored `artifacts/apcotex-pure-runtime` folder contains SQLAlchemy 2.1.9 built
with its supported pure-Python option because Windows blocked its optional compiled
extension. If that folder is missing, recreate it from the repository root before
running the fallback:

```powershell
$env:DISABLE_SQLALCHEMY_CEXT = '1'
uv pip install --python 'C:/Program Files/Python314/python.exe' --target artifacts/apcotex-pure-runtime --no-deps --no-binary sqlalchemy 'SQLAlchemy==2.1.9'
Remove-Item Env:DISABLE_SQLALCHEMY_CEXT
```

### Docker alternative troubleshooting

- **Login fails or the browser shows an API/proxy error:** confirm Docker Desktop,
  healthy PostgreSQL and the backend on port 8000 are running. A Vite page alone
  cannot authenticate users. Check the backend terminal for the actual error.
- **Database connection fails:** check that `DATABASE_URL` matches `infra/.env`,
  including the password and host port (`55432` on this checkout).
- **Port 5173 is in use:** stop the previous frontend with Ctrl+C and rerun the
  frontend command. `--strictPort` prevents Vite from silently changing the login URL.
- **Ingestion or indexing stays queued:** keep the worker running and confirm Qdrant
  is reachable. Jobs blocked by a missing OpenAI key can be retried in Admin Settings
  after configuring the key and restarting both the backend and worker.

### Environment variables

| Variable             | Purpose                                                                   |
| -------------------- | ------------------------------------------------------------------------- |
| DATABASE_URL         | Required SQLAlchemy PostgreSQL URL; URL-encode password characters        |
| VECTOR_STORE         | qdrant normally; local launcher selects postgres automatically            |
| APP_ENV              | development permits local HTTP; other values require Secure HTTPS cookies |
| CORS_ORIGINS         | JSON array of exact frontend origins                                      |
| SESSION_SECONDS      | Absolute session lifetime; default 28800                                  |
| LOG_LEVEL            | Default INFO; avoid sensitive-content logging                             |
| OPENAI_API_KEY       | Backend-only OpenAI API key; blank currently                              |
| OPENAI_MODEL         | Generation model ID; default gpt-6-luna                                   |
| EMBEDDING_MODEL      | Default text-embedding-3-small                                            |
| EMBEDDING_DIMENSIONS | Default 1536; changing model/dimensions selects a new collection          |
| QDRANT_URL           | Default http://127.0.0.1:6333                                             |
| QDRANT_API_KEY       | Optional local; configure access controls in deployment                   |
| STORAGE_ROOT         | Optional persistent originals path; defaults to backend/var               |
| MAX_UPLOAD_BYTES     | Backend limit; default 26214400; UI uses a 20 MB limit                    |
| CONTEXT_TOKEN_LIMIT  | Default 24000 input tokens; excess context is rejected                    |

Compose reads POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB and POSTGRES_PORT.
The configured local DATABASE_URL has this form:
`postgresql+psycopg://postgres:<LOCAL_PASSWORD>@127.0.0.1:55432/apcotex`.
Keep real values in ignored environment files. Frontend `VITE_API_BASE_URL` defaults
to `/api/v1`; never put provider keys or production passwords in VITE variables.

## OpenAI and knowledge setup

Set `OPENAI_API_KEY` and `OPENAI_MODEL` in `backend/.env`, then restart both API and
worker. Admin Settings can save a generation model override; clear it to use the
environment model. Model selection has not been exercised against your OpenAI project.
Do not paste keys into the browser UI or repository.

The worker creates a persistent Qdrant collection on the first eligible index job.
Collections are separated by embedding model and dimension. Approval queues indexing;
missing keys leave jobs **blocked**. After configuration, retry blocked jobs in Admin
Settings. The reindex button queues eligible cases only.

Historical imports remain unverified. In **Approvals → Historical records awaiting validation**,
a Manager must inspect the source, resolve any conflicting snapshot selection, and
explicitly attest to a documented resolved RCA. Open or undocumented source records
cannot become trusted history just because an Excel status was copied. Without a
validated historical case, retrieval may correctly return no matches.

As Officer: register a complaint → upload/review `.eml` communications → continue
investigation → review evidence and summary → retrieve history / Run RCA with LLM →
review hypotheses and verification evidence → Generate CAPA (separate OpenAI call) →
complete owned, dated actions → submit the combined package. As Manager: review and
approve or return. Approval is the knowledge-eligibility point. Effectiveness and
three documented satisfactory supplies are required for closure; mandatory customer
feedback remains TBD. Reopening revokes retrieval eligibility immediately.

Current documents, reviewed email context, relevant historical chunks and deterministic
numeric findings form the prompt. Model findings stay drafts/hypotheses; they cannot
approve or validate a complaint. No runtime placeholder output is generated on failure.
See [pipeline architecture and source findings](docs/rag-pipeline.md).

### Historical ingestion

The supplied folder is gitignored; originals are read only. From `backend`:

```powershell
.\.venv-local\Scripts\python.exe -m app.modules.knowledge.ingestion '../7. QC analytics and RCA Use case'
```

Run the worker to process queued files, or use `python -m app.modules.knowledge.worker --drain`
for currently runnable jobs. Re-running the ingestion command reuses matching original
path/plant/hash records. Source rows, hashes, sheet/row locators and conflicting versions
are retained. This configured database is already ingested; no repeat import is required.

On 1 December 2026: 41 originals processed, 17 email messages and 115 canonical complaint
records (Valia 90; Taloja 25). The stated Valia count of 93 does not match canonical rows
in these files. One complaint has a snapshot conflict. Thirty non-register rows and
32 duplicate source-row records from initial reconciliation were archived, not deleted.
None was automatically approved. OCR/manual-review limitations are listed in the source
findings document and job/source metadata.

## Authentication & Role-Based Access Control (RBAC)

| Module / action              | Admin | Quality Manager | Quality Officer |
| ---------------------------- | ----- | --------------- | --------------- |
| Overview                     | Yes   | Yes             | Yes             |
| Complaint Register           | No    | No              | Yes             |
| Customer Communications      | No    | No              | Yes             |
| Investigations               | No    | No              | Yes             |
| Approval Screen              | No    | Yes             | No              |
| Reports                      | Yes   | Yes             | Yes             |
| Analytics                    | No    | Yes             | Yes             |
| Chat with Data               | No    | Yes             | Yes             |
| Admin Settings / accounts    | Yes   | No              | No              |
| Approve Complaints           | No    | Yes             | No              |
| Prepare Outlook report draft | No    | Yes             | No              |

The central matrix is `backend/app/modules/auth/permissions.py`. There is no Admin
superuser bypass. Managers read investigation details and associated communications
inside approvals; they cannot use Officer mutation APIs or the communications library.
Admin workspace responses redact investigation/source content; Admin can download
reports under its Reports permission. The chat screen remains a keyword/status lookup;
RAG generation lives in the Officer's workbench.

Login verifies salted scrypt hashes and issues an opaque HttpOnly / SameSite=Strict
cookie. PostgreSQL stores only token digests. Logout revokes the token; expiry,
inactive accounts and revoked sessions return **401**. Authenticated permission failures
return **403**, independently of hidden navigation/buttons. Five failed login attempts
lock an existing account for 15 minutes. Malformed inputs return **422**, duplicate
usernames and stale complaint versions return **409**. State-changing API requests
require an allowed Origin and `X-Requested-With: Apcotex`; the client supplies these.

Frontend protected routes consume server permissions, handle 401 immediately and
recheck identity on focus/every 60 seconds. No auth token is stored in localStorage.
Admin Settings supports account creation, role assignment, activation and password
reset; changes revoke that account's sessions. Self-modification is denied.
No public signup, MFA or password recovery is implemented.

In a complaint’s **Report & history** tab, a Quality Officer can select **Send to QC Manager**
once the RCA/CAPA is ready. The case and its report appear under **Approvals → Awaiting approval**.
The Quality Manager can review the PDF and, after approval, download an Outlook `.eml` draft
with the approved PDF attached. Open the draft in Outlook desktop to review and send it.
For Outlook on the web, download the PDF with the internal annex unchecked and attach it to a new message.

## Tests and verification

```powershell
npm test
npm run lint
npm run format:check
npm run build
Set-Location backend
.\.venv-local\Scripts\ruff.exe check app tests ../database/migrations
.\.venv-local\Scripts\ruff.exe format --check app tests ../database/migrations
.\.venv-local\Scripts\python.exe tests/run_postgres.py
```

The Windows runner creates a disposable SCRAM PostgreSQL cluster on loopback 55439,
applies all migrations and stops it after the suite. Set POSTGRES_BIN to override
`C:/Program Files/PostgreSQL/18/bin`. It never uses the application database.
Plain `pytest` defaults to isolated SQLite where supported; this machine's Application
Control policy blocks the Python SQLite DLL, so use the PostgreSQL runner here.
Never set TEST_DATABASE_URL to the live application database: tests reset test users.

Qdrant tests use synthetic test-only vectors in an isolated disposable collection and
skip if Qdrant is unavailable. Generation contract tests use explicit test-only provider
fakes; they verify context, structured drafts, separate RCA/CAPA calls and persistence,
**not live OpenAI availability or output quality**. Missing-key behavior is tested.
The PDF has also been rendered and visually inspected using synthetic case data.

See [verification details](docs/verification.md) and [RBAC design](docs/rbac.md).

## Deployment and remaining work

Live OpenAI embeddings, retrieval, RCA/CAPA and approval-to-index execution have been
verified with an isolated synthetic P-8815 scenario (33 live checks). Validate output
quality across reviewed real cases and operational rate limits before wider use.
Historical counts, conflicting snapshots, source-to-case associations and missing OCR
require business review. Formal complaint uploads are parsed and retained; automatic
complaint-field inference is not yet implemented, so intake values are entered/confirmed
manually. Source-template headings/tables are implemented; controlled report release
and the alternate Garware 8D format require QA validation.

For deployment add HTTPS/same-origin API proxy, restricted service networking, persistent
volume backups, retention, malware scanning, operational alerting and ingress throttling.
Storage is local filesystem plus Compose volumes; do not deploy them ephemerally.
Keep `.env`, `backend/var`, `artifacts`, source data and demo-credential files gitignored.
No remote deployment or Git commit has been created.

## OpenAI test complaint

Paste your key in the ignored `backend/.env` file at `OPENAI_API_KEY=`. Generation
now uses OpenAI Responses API with `gpt-6-luna` and low reasoning effort by default.
Embeddings use `text-embedding-3-small` at 1536 dimensions. Restart the API and worker
after changing the environment. An old Gemini model override is ignored; an OpenAI
override in Admin Settings takes precedence. Real RCA/CAPA requests and embeddings were
verified on 2 December 2026; see the P-8815 validation report below.

Source context is prepared locally before generation. Exact repeated text is combined
with all original source locations preserved; there is no fixed 60-section limit.
The existing 18,000-text-character budget per source and overall token limit remain.
The Workbench reports complete coverage, or an explicit partial-context advisory when
sections genuinely exceed the budget. This advisory is not a provider failure and does
not automatically retry generation. Compaction uses no OpenAI calls or API credits.

Use the [synthetic complaint test pack](examples/synthetic-complaint/README.md) for
uploadable inputs and expected numerical/RCA/CAPA checks. Keep that case unapproved
in this business database. Existing source records and old vector collections are
preserved; changing embedding models uses a separate collection and requires indexing
eligible cases again.

## RCA/CAPA report format

The Root Cause Analysis section includes the same fishbone overview shown in the RCA
workbench, drawn from saved causes and their assessment statuses. Like the workbench,
the overview shows up to six causes; the full descriptions and outflow details of every
recorded cause follow below. The diagram is included in preview, download and print.

Reports follow the supplied Altek MKF3/R01 gridded form, including repeated logo/document
headers, complaint and Five Whys tables, action plan and preparer/reviewer sign-off rows.
The preview, download and **Open PDF / print** use the same backend PDF. Internal traceability
is an optional annex, unchecked by default. Long content continues onto additional pages.
Formatting an existing saved RCA uses no OpenAI calls. See [report layout and field mapping](docs/rca-report-format.md).

## Automatic batch / QC comparison

For a P-8815-style complaint, upload the complete workbook in **Investigation → Evidence**.
After parsing, the comparison appears automatically. It pairs
complaint and OK readings by DCS tag, processing stage and sample order, or QC sample type.
The results appear under **DCS parameters** and **Batch processing parameters**. When an
OK reading is missing, the workbook's stated specification or target supplies the reference
where available. RCA and CAPA generation include these calculated findings.

## P-8815 realistic synthetic RCA/CAPA validation

Use the [Quality Officer testing guide](examples/synthetic-p8815/QUALITY-OFFICER-TEST-GUIDE.md)
for exact registration values, the eight-sheet Excel complaint, two `.eml` messages,
controlled crossover evidence, paired QC, expected RCA/CAPA and three-supply verification.
All generated records are explicitly SYNTHETIC; originals remain unchanged.

The earlier `Undetermined` was the model's evidence-limited conclusion, not a parsing
fallback. The workbench now separates a probable explanation, supporting evidence,
qualitative confidence and missing verification from human cause validation/approval.
Source-excerpt omissions are disclosed and new approved-case attachments are traceable
in historical retrieval. See [diagnosis and live results](docs/rca-investigation-validation.md).

Run the actual, billable provider integration test from the root:

```powershell
backend/.venv-local/Scripts/python.exe backend/scripts/run_live_rca_validation.py --live
```

It uses disposable PostgreSQL on 55441 and a separate Qdrant collection, preserving the
business database/knowledge base. It requires a real `OPENAI_API_KEY` in `backend/.env`,
reachable Qdrant and installed PostgreSQL binaries (`POSTGRES_BIN` optional).
`QDRANT_COLLECTION_PREFIX` defaults to `apcotex`; the runner overrides it only in its own
process. No new database migration is required for the JSON assessment field.
The complete real contexts, responses and checks are in
`examples/synthetic-p8815/live-results/test-results.json`. No LLM responses are mocked in
this runner. Contract/regression tests continue to use explicitly test-only providers.

## Temporary approval of imported history for retrieval testing

At the user's request, the 115 active imported historical records (90 Valia, 25 Taloja)
were marked Approved and queued for the normal embedding/indexing worker on 2 December 2026.
This is explicitly **test-only approval**, not an attestation that every source RCA is
technically validated. Original legacy statuses, missing findings, hypotheses, conflicting
snapshots and source files remain unchanged. Active newly registered investigations and
archived duplicate imports are excluded. Normal API approval rules/RBAC remain unchanged.

Retrieved test-approved excerpts carry an explicit warning and their original legacy status;
the RCA prompt treats them as unverified historical context. Plant filters still apply.
An ignored reversible snapshot is saved in `artifacts/history-test-approval-backup-*.json`.
To revert, from `backend`, run the maintenance module with the exact saved snapshot path:

```powershell
python -m scripts.approve_history_for_retrieval_test --restore ../artifacts/history-test-approval-backup-TIMESTAMP.json
```

It restores only records still at the test-approved version, skips subsequently edited
records, preserves an audit history and queues vector retraction/reindexing. Use the configured
project Python/dependencies; this is a local development maintenance command, not a public API.

For Windows Application Control errors, use the commands in
[Windows runtime fallback](#windows-runtime-fallback).

Historical result cards show the customer, batch/product and **Semantic similarity** from
Qdrant's cosine retrieval score × 100, rounded to one decimal place (negative scores display
as 0%). Scores are not rescaled relative to the other results, and are not calibrated
probabilities, evidence-quality ratings or RCA confidence. They apply to the retrieved
excerpt, so different sections of the same case can have different scores. Missing scores
display as unavailable. Showing the percentage requires no additional LLM call or reindexing.

## Investigation section saves

Implementation evidence can be entered by the Quality Officer during Investigation,
Returned or Approved stages. Each included action supports text and multiple file
attachments (photos, PDFs or other files, up to 20 MB each). Enter text or upload evidence,
optionally tick **Action implemented and verified**, then click **Save effectiveness**.
Uploaded originals can be downloaded from the action; changing evidence clears its
verification checkbox. Pending-approval and closed records remain locked. The three-supply
fields can also be entered during Investigation, Returned or Approved stages. After selecting
a supply's verification result, attach its photographs, PDFs or other files (up to 20 MB each).
Save effectiveness to retain observations and attachments. Each supply requires its reference,
a satisfactory result and written evidence or attached files for manager closure review.
Reports list implementation and supply attachment references.

Each CAPA action retains its fields when excluded. **Delete action** removes it from the
CAPA plan and PDF; **Add Action** includes the same action again without creating a new row.
Click **Save CAPA** to persist selections. Excluded actions remain visible in the CAPA editor
but are omitted from report/annex action lists, implementation checks and historical CAPA
indexing. Existing actions default to included. **Create new action** adds a separate blank row.

The **Summary** tab contains the complaint review checkbox. Tick it and click **Save summary**.
Evidence, RCA, CAPA and Effectiveness have their own explicit Save buttons; editing those
sections does not clear the saved summary review. Changing the complaint details or linked
communications still requires re-review of the summary. Starting a new revision also resets it.

Section edits remain local until Save succeeds. Unsaved sections cannot be switched away
from or used for retrieval, comparison, generation or submission; save first. File bytes are
uploaded when selected, but their complaint associations/findings are committed with the
section save. Generation and comparison continue saving their results through the existing
backend endpoints. A failed section save retains the draft for retry, and does not falsely
mark it saved. Manager approval/closure and backend version/permission checks are unchanged.
