# Apcotex Complaint Intelligence

Evidence-based quality complaint investigation, root cause analysis, and corrective action management.

![Version](https://img.shields.io/badge/version-0.1.0-blue)
![Python](https://img.shields.io/badge/python-3.12%2B-blue)
![Node](https://img.shields.io/badge/node-22.12%2B-green)

## Overview

Apcotex Complaint Intelligence connects customer communications, QC measurements, investigation evidence, and approval decisions in a versioned complaint record. It supports the Valia and Taloja plants and preserves original source files alongside parsed findings.

Quality Officers prepare investigations and RCA/CAPA drafts. Quality Managers review the combined package and verify closure. Administrators manage users and operational settings. Human review controls cause validation and approval; generated text does not establish a root cause.

## Key features

- Role-based access with database-backed sessions and revocation.
- Complaint registration, revision history, optimistic concurrency, approval, return, reopening, and closure.
- Customer email library grouped by batch or complaint, with reply threads, preserved attachments, and duplicate detection.
- Document parsing and deterministic QC comparisons, including automatic workbook parameter detection.
- OpenAI RCA and CAPA drafting with source references, context coverage, and generation metadata.
- Retrieval from eligible approved history using Qdrant; PostgreSQL vector storage for the small local demo.
- PDF reports and downloadable Outlook `.eml` drafts containing the approved report. Sending remains a user action in Outlook.
- Dashboard, reports, analytics, and local register search. The chat screen searches loaded records; it is not a general AI assistant.

## Screenshots and demo

No sanitized application screenshots are committed. Use the [synthetic test guide](examples/synthetic-p8815/QUALITY-OFFICER-TEST-GUIDE.md) for sample investigation material.

Follow [Installation and setup](#installation-and-setup) and [Running the application](#running-the-application), then open <http://127.0.0.1:5173/login>. A fresh database has no default accounts or passwords.

## System architecture

```mermaid
flowchart LR
    Browser[Browser on localhost or server IP] --> Web[Vite frontend on port 5173]
    Web -->|/api/v1 proxy| API[FastAPI API on port 8000]
    API --> DB[(PostgreSQL)]
    API --> Files[(Immutable source files)]
    API --> Vectors[(Qdrant or PostgreSQL vectors)]
    API --> AI[OpenAI API]
    Worker[Python job worker] --> DB
    Worker --> Files
    Worker --> Vectors
    Worker --> AI
    Migrate[Alembic migrations] --> DB
```

Frontend and backend listen on `0.0.0.0`; browser requests reach the backend through Vite's `/api` proxy. Uvicorn serves the API, Alembic manages the schema, and the Python worker handles background jobs. See [Architecture](docs/architecture.md) for module responsibilities.

## Technology stack

| Layer         | Implementation                                                        |
| ------------- | --------------------------------------------------------------------- |
| Web UI        | React 19, TypeScript 5.9, React Router 7, Vite 7                      |
| API           | Python 3.12+, FastAPI, Uvicorn, Pydantic Settings                     |
| Persistence   | SQLAlchemy 2, Psycopg 3, PostgreSQL, Alembic                          |
| Knowledge     | OpenAI Python SDK, Qdrant REST API, optional local PostgreSQL vectors |
| Files/reports | OpenPyXL, xlrd, pypdf, ReportLab, MIME email parsing                  |
| Quality       | Vitest, Testing Library, ESLint, pytest, Ruff, Prettier               |

Frontend versions are locked in `frontend/package-lock.json`. Backend packages are pinned in `backend/requirements.txt`; `backend/uv.lock` is also available for uv users.

## Project structure

```text
.
|-- frontend/
|   |-- package.json and package-lock.json
|   |-- .env.example
|   |-- src/app/             # Routing, workspace and session state
|   |-- src/features/        # Investigation, approvals, reports and admin UI
|   |-- src/services/        # API clients and test fixtures
|   `-- public/              # Brand and report assets
|-- backend/
|   |-- app/core/            # Settings and logging
|   |-- app/db/              # Shared SQLAlchemy sessions
|   |-- app/modules/         # auth, cases and knowledge
|   |-- alembic.ini          # Migration configuration
|   |-- migrations/          # Alembic revisions and schema notes
|   |-- requirements.txt    # Pinned Python dependencies for pip
|   |-- .env.example
|   |-- scripts/             # Optional local launchers and utilities
|   `-- tests/
|-- docs/                   # Technical and workflow documentation
|-- examples/               # Synthetic test material
`-- .github/workflows/      # Quality checks
```

Runtime data, generated outputs, populated environment files, and parked deployment files are ignored.

## Prerequisites

- Python **3.12+**, with `pip` and `venv`.
- Node.js **22.12+** and npm. CI uses Node 24.
- A running PostgreSQL server and a dedicated application database and role. The role needs permission to create and modify tables in its database schema.
- An OpenAI API key and model access for AI drafting, embeddings, and historical retrieval. A Qdrant server is needed only if you select `VECTOR_STORE=qdrant`.

## Installation and setup

### 1. Set up the Python backend

From the repository root on Windows PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

On macOS or Linux, run `python3 -m venv .venv`, `source .venv/bin/activate`, `python -m pip install -r requirements.txt`, and `cp -n .env.example .env` from `backend/`.

Set `DATABASE_URL` in `backend/.env` to the running PostgreSQL instance using the existing `postgresql+psycopg://` format. Replace the example password and URL-encode special characters. The example uses `VECTOR_STORE=postgres`, so only PostgreSQL is required for the local vector store. If you run Qdrant separately, set `VECTOR_STORE=qdrant` and point `QDRANT_URL` to that instance. Add your `OPENAI_API_KEY` privately if you need AI features.

If PostgreSQL is running and you still need a local application database, connect with `psql -U postgres -d postgres` (or use your PostgreSQL administrator account), then run:

```sql
CREATE ROLE apcotex LOGIN;
\password apcotex
CREATE DATABASE apcotex OWNER apcotex;
```

`\password` prompts for the password. Set the matching role, password, host, port, and database in `DATABASE_URL`. Skip database creation if an application database has already been provisioned.

### 2. Upgrade the database and create the first Admin

With the virtual environment active, run these commands from `backend/`:

```sh
python -m alembic upgrade head
python -m alembic current
```

The current revision should show `0004_local_vectors (head)`. `backend/alembic.ini` and `backend/migrations/` are the configuration and schema history. Run the upgrade after pulling a release with new migrations, using the database selected by `DATABASE_URL`.

If Python reports `No module named alembic`, use the backend virtual environment directly from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
```

If Alembic reports a database connection error, start PostgreSQL and check that the host and port in `backend/.env` match the running instance. If you use the optional Windows native demo, its launcher supplies the demo database connection separately from `backend/.env`.

If this database has no Admin, run `python -m app.modules.auth.bootstrap` from `backend/` and follow the prompts. Create Manager and Officer accounts in Admin Settings after signing in.

### 3. Install frontend dependencies

From the repository root:

```sh
cd frontend
npm ci
```

`npm ci` creates `frontend/node_modules/` using `frontend/package-lock.json`. Commit the manifest and lockfile. Git ignores `node_modules/` and the Python `.venv/` because each machine installs its own copies. The frontend defaults to `/api/v1`. If you need to set it explicitly, copy `frontend/.env.example` to `frontend/.env.local`.

## Environment variables

| Setting                                    | Purpose                                     | Configuration                                                        |
| ------------------------------------------ | ------------------------------------------- | -------------------------------------------------------------------- |
| `APP_ENV`                                  | Session cookie security                     | Use `development` for local HTTP; Secure cookies outside development |
| `RUN_WORKER_WITH_API`                      | API-managed background worker               | Set `true` for the two-terminal setup                                |
| `DATABASE_URL`                             | SQLAlchemy PostgreSQL destination           | Set in `backend/.env` or the process environment                     |
| `CORS_ORIGINS`                             | Allowed browser origins and mutation checks | JSON array; include the exact browser origin for LAN use             |
| `VITE_API_BASE_URL`                        | Public JSON API prefix                      | Keep `/api/v1` for the frontend proxy and file/report routes         |
| `STORAGE_ROOT`                             | Immutable upload storage                    | Defaults to `backend/var`                                            |
| `VECTOR_STORE`                             | Vector backend                              | Example uses `postgres`; set `qdrant` to use Qdrant                  |
| `QDRANT_URL` / `QDRANT_API_KEY`            | Optional Qdrant destination/authentication  | Configure only when using Qdrant                                     |
| `OPENAI_API_KEY`                           | Backend-only provider credential            | Never place credentials in frontend environment variables            |
| `OPENAI_MODEL`                             | Generation model                            | Existing default `gpt-6-luna`; verify account access                 |
| `EMBEDDING_MODEL` / `EMBEDDING_DIMENSIONS` | Embedding configuration                     | Defaults: `text-embedding-3-small` / `1536`                          |
| `SESSION_SECONDS`                          | Session lifetime                            | Default 28800 seconds                                                |

See [backend example](backend/.env.example) and [frontend example](frontend/.env.example). Process environment values override backend `.env`. Vite exposes only public `VITE_API_` settings; local demo passwords are excluded from browser code. Never use `0.0.0.0` as a database or proxy destination.

## Running the application

Start PostgreSQL and complete [Installation and setup](#installation-and-setup) first. If you use Qdrant, start your local Qdrant service as well. Add this setting to `backend/.env` to run the API and worker together:

```dotenv
RUN_WORKER_WITH_API=true
```

Open two PowerShell terminals at the repository root.

### Terminal 1 ? Backend API and worker

```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
```

Run the Alembic upgrade on first setup and after pulling new migrations. Start Uvicorn once the upgrade succeeds.

Uvicorn starts the background worker for file parsing and historical indexing. Press **Ctrl+C** to stop both. Run with one Uvicorn process and keep `--reload` off for this setup. For a separately managed worker, set `RUN_WORKER_WITH_API=false` and run `python -m app.modules.knowledge.worker` from `backend/` using the backend virtual environment.

### Terminal 2 ? Frontend

```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173` on the host, or use the network URL Vite prints from another computer. For LAN login, add that exact origin, including port `5173`, to `CORS_ORIGINS` in `backend/.env` and restart Uvicorn. Allow inbound TCP `5173` for testers. Vite forwards `/api` requests to `127.0.0.1:8000` on the host.

## Application workflow

In **Customer communications**, choose the plant and customer, enter the batch if known, and upload that batch's `.eml` files together. Imports from a complaint use its customer and plant. Older emails without a customer or a clear complaint link appear under **Unassigned customer** until you save their associations.

Quality Officers submit cases from **Submission & history**. Admins and Quality Managers can access **Reports** and case PDFs.

```mermaid
flowchart LR
    Register[Register complaint] --> Investigate[Review summary and evidence]
    Investigate --> Draft[Compare QC and prepare RCA/CAPA]
    Draft --> Submit[Awaiting approval]
    Submit --> Decision{Manager review}
    Decision -->|Return| Returned[Returned with comments]
    Returned --> Investigate
    Decision -->|Approve| Approved[Approved package]
    Approved --> Verify[Verify implementation and three supplies]
    Verify --> Closed[Manager closes complaint]
    Approved --> History[Eligible history indexing]
    Closed --> History
    Closed -->|Manager reopens| Investigate
```

Submission requires reviewed evidence, a validated cause, occurrence/outflow conclusions, and complete cause-linked actions. Closure requires implementation evidence and three satisfactory documented supplies. Reopening or revising an approved investigation revokes retrieval eligibility until reapproval. See [RBAC](docs/rbac.md), [RAG pipeline](docs/rag-pipeline.md), and [report format](docs/rca-report-format.md).

## API documentation

Local interactive docs: <http://127.0.0.1:8000/docs>. Full schema: `/openapi.json`. Application endpoints use `/api/v1`.

| Method | Endpoint                                  | Purpose                   |
| ------ | ----------------------------------------- | ------------------------- |
| GET    | `/api/v1/health`                          | Process liveness          |
| POST   | `/api/v1/auth/login`                      | Create a session          |
| GET    | `/api/v1/workspace`                       | Role-filtered workspace   |
| POST   | `/api/v1/complaints`                      | Register a complaint      |
| POST   | `/api/v1/complaints/{id}/review`          | Manager decision          |
| POST   | `/api/v1/complaints/{id}/generate/{task}` | Officer RCA/CAPA drafting |

See [API integration](docs/api-integration.md) for the endpoint catalog and error semantics. Mutations require an allowed `Origin`, `X-Requested-With: Apcotex`, and the session cookie.

## Database design

PostgreSQL stores users, hashed sessions, complaint documents, version snapshots, file metadata, emails, generation runs, job leases, and runtime settings. Uploads live on persistent storage; Qdrant stores derived vectors. Alembic owns schema changes; application startup does not create tables.

See [Database schema management](backend/migrations/README.md) and the [RAG pipeline](docs/rag-pipeline.md) for schema and persistence details.

## Testing

From `frontend/`:

```sh
npm run lint
npm run format:check
npm test
npm run build
```

From `backend/`, with the Python virtual environment active:

```sh
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
```

Backend tests use isolated SQLite fixtures by default. Optional Qdrant integration skips if the service is unavailable. On Windows, `python tests/run_postgres.py` exercises a disposable PostgreSQL cluster. Use `TEST_DATABASE_URL` only for a disposable database because fixtures replace test users.

## Troubleshooting

| Symptom                                         | Check                                                                                |
| ----------------------------------------------- | ------------------------------------------------------------------------------------ |
| Session disappears after login                  | Use one browser hostname consistently; non-development Secure cookies require HTTPS. |
| Mutation returns 403                            | Exact browser origin in `CORS_ORIGINS`; preserve `Origin` and `X-Requested-With`.    |
| Upload/PDF/email fails on a separate API origin | Use the same-origin frontend `/api` proxy for JSON, upload, email and PDF routes.    |
| Parsing/indexing stays queued                   | Worker process and matching database/storage/vector settings.                        |
| AI operation fails                              | Provider key, model permissions, egress, token limits, and blocked jobs.             |
| Port occupied                                   | Stop the previous process or change the host port and matching local URL.            |

## Security considerations

- Keep credentials, customer data, demo access guides, and runtime storage out of Git and images.
- UAT requires HTTPS, exact origins, strong database credentials, private database/vector networking, and ingress authentication throttling.
- Sessions use HttpOnly, SameSite=Strict cookies, Secure outside development, and hashed server-side tokens. Passwords use salted scrypt.
- Backend roles and version checks enforce access; Admin does not grant investigation editing or approval.
- OpenAI processing sends selected evidence/context externally. Approve data handling before using customer documents.
- Patch and scan release dependencies/images; maintain encrypted, tested backups and monitor jobs, login failures, storage, and health.
- SSO, MFA, self-service password recovery, distributed rate limiting, and automated disaster recovery are not implemented.

## License and acknowledgements

No repository license is provided. Repository access does not establish open-source redistribution rights. The owner must choose a license before public distribution.

The application uses supplied Apcotex branding and the original workflow mockup. Dependencies retain their own licenses. Their inclusion does not grant rights to Apcotex marks or customer data.
