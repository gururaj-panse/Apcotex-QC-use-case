# Architecture

React and Vite serve the frontend. FastAPI uses PostgreSQL as the system of record and
pgvector for semantic ranking. The Windows deployment runs PostgreSQL as a host service.

```mermaid
flowchart LR
    Browser[React and Vite] --> API[FastAPI]
    API --> DB[(PostgreSQL with pgvector)]
    API --> Files[Original files]
    API --> OpenAI[OpenAI query embeddings and drafts]
    Worker[Background worker] --> OpenAI
    Worker --> DB
    Worker --> Files
```
See [RAG pipeline](rag-pipeline.md) for schema, source findings, workflow and technical details.

Frontend pages use WorkspaceProvider and separate API services. The provider loads
shared backend records, serializes local writes and tracks server versions. Errors
block further editing instead of silently falling back to mock data. AuthProvider
supplies server permissions; protected routes and role navigation consume them.

Backend auth owns sessions/users/permissions. Cases owns complaint packages, sources,
reports, versions and approval rules. Knowledge owns parsing, durable jobs, numeric
comparisons, OpenAI integration and retrieval. Shared config/logging/session setup
stays in core/db. Alembic owns schema revisions; application startup never mutates
schemas using create_all.

Runtime files and external data are ignored by Git. Back up PostgreSQL and the
configured `STORAGE_ROOT` together. A database backup includes the historical embeddings.
See [Remote desktop setup](remote-desktop-setup.md) for moving the application and data.
