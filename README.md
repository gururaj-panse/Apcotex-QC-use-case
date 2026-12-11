# Apcotex Complaint Intelligence

Evidence-based quality complaint investigation, root cause analysis, and corrective action management.

![Version](https://img.shields.io/badge/version-0.1.0-blue)
![Python](https://img.shields.io/badge/python-3.12%2B-blue)
![Node](https://img.shields.io/badge/node-22.12%2B-green)

## Contents

- [Overview](#overview)
- [Key features](#key-features)
- [Screenshots and demo](#screenshots-and-demo)
- [System architecture](#system-architecture)
- [Technology stack](#technology-stack)
- [Project structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation and setup](#installation-and-setup)
- [Environment variables](#environment-variables)
- [Running the application](#running-the-application)
- [Application workflow](#application-workflow)
- [API documentation](#api-documentation)
- [Database design](#database-design)
- [Testing](#testing)
- [Deployment](#deployment)
- [Troubleshooting](#troubleshooting)
- [Security considerations](#security-considerations)
- [Contributing](#contributing)
- [License and acknowledgements](#license-and-acknowledgements)

## Overview

Apcotex Complaint Intelligence connects customer communications, QC measurements, investigation evidence, and approval decisions in a versioned complaint record. It supports the Valia and Taloja plants and preserves original source files alongside parsed findings.

Quality Officers prepare investigations and RCA/CAPA drafts. Quality Managers review the combined package and verify closure. Administrators manage users and operational settings. Human review controls cause validation and approval; generated text does not establish a root cause.

## Key features

- Role-based access with database-backed sessions and revocation.
- Complaint registration, revision history, optimistic concurrency, approval, return, reopening, and closure.
- Email import with attachments, duplicate detection, and reviewed complaint associations.
- Document parsing and deterministic QC comparisons, including automatic workbook parameter detection.
- OpenAI RCA and CAPA drafting with source references, context coverage, and generation metadata.
- Retrieval from eligible approved history using Qdrant; PostgreSQL vector storage for the small local demo.
- PDF reports and downloadable Outlook `.eml` drafts containing the approved report. Sending remains a user action in Outlook.
- Dashboard, reports, analytics, and local register search. The chat screen searches loaded records; it is not a general AI assistant.

## Screenshots and demo

No sanitized application screenshots are committed. The [original HTML mockup](Apcotex_RCA_CAPA_Interactive_Mockup_v9.html) is a design reference, not the deployed application. Use the [synthetic test guide](examples/synthetic-p8815/QUALITY-OFFICER-TEST-GUIDE.md) for sample investigation material.

For an already initialized Windows demo, run `npm run dev:backend` and `npm run dev:frontend` in separate terminals. Open <http://127.0.0.1:5173/login>. See [Installation and setup](#installation-and-setup) for fresh native PostgreSQL setup. A fresh database has no default accounts or passwords.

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

Frontend and backend listen on `0.0.0.0`; browser requests reach the backend through Vite's `/api` proxy. The Windows launcher starts native PostgreSQL, migrations, API, and worker together. It uses PostgreSQL vector storage for the small demo. See [Architecture](docs/architecture.md) for module responsibilities.

## Technology stack

| Layer         | Implementation                                                        |
| ------------- | --------------------------------------------------------------------- |
| Web UI        | React 19, TypeScript 5.9, React Router 7, Vite 7                      |
| API           | Python 3.12+, FastAPI, Uvicorn, Pydantic Settings                     |
| Persistence   | SQLAlchemy 2, Psycopg 3, PostgreSQL, Alembic                          |
| Knowledge     | OpenAI Python SDK, Qdrant REST API, optional local PostgreSQL vectors |
| Files/reports | OpenPyXL, xlrd, pypdf, ReportLab, MIME email parsing                  |
| Quality       | Vitest, Testing Library, ESLint, pytest, Ruff, Prettier               |

Exact resolutions are in `package-lock.json` and `backend/uv.lock`. CI uses Node 24. The Windows launcher uses installed native PostgreSQL binaries.

## Project structure

```text
.
|-- frontend/
|   |-- src/app/             # Routing, workspace and session state
|   |-- src/features/        # Investigation, approvals, reports and admin UI
|   |-- src/services/        # API clients and test fixtures
|   `-- public/              # Brand and report assets
|-- backend/
|   |-- app/core/            # Settings and logging
|   |-- app/db/              # Shared SQLAlchemy sessions
|   |-- app/modules/         # auth, cases and knowledge
|   |-- scripts/             # Local launchers and data/test utilities
|   `-- tests/
|-- database/migrations/    # Alembic schema history
|-- infra/                  # Existing optional local database/vector infrastructure
|-- docs/                   # Technical and workflow documentation
|-- examples/               # Synthetic test material
`-- .github/workflows/      # Quality checks
```

Runtime data, generated outputs, populated environment files, and parked deployment files are ignored.

## Prerequisites

- Node.js **22.12+**; CI uses Node 24.
- Python **3.12+** and [uv](https://docs.astral.sh/uv/).
- Windows PowerShell and native PostgreSQL binaries for the bundled launcher. Set `POSTGRES_BIN` when binaries are outside `C:/Program Files/PostgreSQL/*/bin`.
- OpenAI API key and model access for embeddings, historical retrieval, and AI drafting. Core record management works without the key.

Docker is not required for the native Windows setup below. Existing optional infrastructure instructions remain in [infra/README.md](infra/README.md).

## Installation and setup

Start in the repository root. Preserve existing configuration and data.

```powershell
npm ci
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
if (!(Test-Path frontend/.env.local)) { Copy-Item frontend/.env.example frontend/.env.local }
Set-Location backend
$env:UV_PROJECT_ENVIRONMENT = '.venv-local'
uv sync --locked
Set-Location ..
npm run setup:local
```

The setup creates a project-owned PostgreSQL cluster on loopback port 55433, applies migrations, and prompts for the first Admin. Enter a confirmed password of at least 12 characters. Create Manager and Officer accounts in Admin Settings. Existing initialized demo data is retained.

Set `OPENAI_API_KEY` privately in `backend/.env` when using AI features. Keep local environment files out of Git. The native launcher stores its database configuration under ignored `backend/var/local-demo/` and overrides the backend database destination at runtime. Original uploads remain under `backend/var`.

For an existing independently managed PostgreSQL/Qdrant installation, follow [infrastructure setup](infra/README.md) and [database migrations](database/README.md), then run API and worker separately as described below.

## Environment variables

| Setting                                    | Purpose                                     | Configuration                                                          |
| ------------------------------------------ | ------------------------------------------- | ---------------------------------------------------------------------- |
| `APP_ENV`                                  | Session cookie security                     | Native launcher uses `development`; Secure cookies outside development |
| `DATABASE_URL`                             | SQLAlchemy PostgreSQL destination           | Native launcher injects its private local database URL                 |
| `CORS_ORIGINS`                             | Allowed browser origins and mutation checks | JSON array; launcher adds detected server IPv4 origins on port 5173    |
| `VITE_API_BASE_URL`                        | Public JSON API prefix                      | Keep `/api/v1` for the frontend proxy and file/report routes           |
| `STORAGE_ROOT`                             | Immutable upload storage                    | Defaults to `backend/var`                                              |
| `VECTOR_STORE`                             | Vector backend                              | Native demo uses `postgres`; normal integration supports `qdrant`      |
| `QDRANT_URL` / `QDRANT_API_KEY`            | Optional Qdrant destination/authentication  | Configure only when using Qdrant                                       |
| `OPENAI_API_KEY`                           | Backend-only provider credential            | Never place credentials in frontend environment variables              |
| `OPENAI_MODEL`                             | Generation model                            | Existing default `gpt-6-luna`; verify account access                   |
| `EMBEDDING_MODEL` / `EMBEDDING_DIMENSIONS` | Embedding configuration                     | Defaults: `text-embedding-3-small` / `1536`                            |
| `SESSION_SECONDS`                          | Session lifetime                            | Default 28800 seconds                                                  |

See [backend example](backend/.env.example) and [frontend example](frontend/.env.example). Process environment values override backend `.env`. Vite exposes only public `VITE_API_` settings; local demo passwords are excluded from browser code. Never use `0.0.0.0` as a database or proxy destination.

## Running the application

For the initialized Windows setup, open two terminals at the repository root:

```powershell
# Terminal 1: database, migrations, API and worker
npm run dev:backend
```

```powershell
# Terminal 2: frontend
npm run dev:frontend
```

The frontend listens on **`0.0.0.0:5173`**, and the API listens on **`0.0.0.0:8000`**. Vite prints network URLs; the backend launcher also prints detected server IP addresses. Open `http://127.0.0.1:5173` locally or `http://YOUR_SERVER_IP:5173` from another computer. Allow inbound TCP **5173** through the host firewall. Normal frontend requests use the proxy, so only port 5173 needs to be reachable by testers.

The backend launcher adds exact detected IPv4 origins for login and mutations without rewriting `.env`. It keeps database connections on loopback. Restart both commands after changing listener settings or the server IP.

For an independently running database, start these in separate terminals from `backend`:

```powershell
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
uv run python -m app.modules.knowledge.worker
```

For manual API startup, add the exact `http://YOUR_SERVER_IP:5173` browser origin to `CORS_ORIGINS` in `backend/.env` and restart the API. Use the same hostname consistently for cookies. `0.0.0.0` is a listening address, not the URL to open.

`npm run build` creates `frontend/dist`. `npm run preview` is a static preview and does not provide Vite's development API proxy.

## Application workflow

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

See [Database schema management](database/README.md) and the [RAG pipeline](docs/rag-pipeline.md) for schema and persistence details.

## Testing

```powershell
npm run lint
npm run format:check
npm test
npm run build
Set-Location backend
uv run ruff check . ../database/migrations
uv run ruff format --check . ../database/migrations
uv run pytest -q
```

Backend tests default to isolated SQLite fixtures. Use `TEST_DATABASE_URL` only for a disposable database: fixtures delete users. Optional Qdrant integration skips if unavailable. For native PostgreSQL integration, run `uv run python tests/run_postgres.py` from `backend`; it creates a disposable cluster.

Mocks test code behavior, not live model quality. [Verification records](docs/verification.md) describe earlier snapshots; record the results for each new release separately.

## Deployment

The current shared-server workflow uses the two commands in [Running the application](#running-the-application), with frontend port 5173 reachable from the tester network. Both listeners bind to `0.0.0.0`, and the browser uses the actual server IP.

Container deployment work is retained locally and excluded from Git for now. This repository change does not provision a remote environment or an HTTPS endpoint. For hosting beyond a controlled LAN trial, plan HTTPS, access restrictions, process supervision, backups, and monitoring with the environment owner.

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

## Contributing

Keep changes focused, use synthetic data, include meaningful tests and documentation, and run quality checks before review. Describe behavior/configuration changes and verification in the pull request. Never commit secrets or private customer artifacts; review migrations on a disposable database before deployment.

## License and acknowledgements

No repository license is provided. Repository access does not establish open-source redistribution rights. The owner must choose a license before public distribution.

The application uses supplied Apcotex branding and the original workflow mockup. Dependencies retain their own licenses. Their inclusion does not grant rights to Apcotex marks or customer data.
