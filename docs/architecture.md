# Architecture

Current implementation: React/Vite frontend, modular FastAPI backend, PostgreSQL
system of record, immutable filesystem sources and persistent Qdrant vectors.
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

Runtime files and external data are ignored by Git. Backups must include PostgreSQL,
STORAGE_ROOT and Qdrant storage. Local Compose binds services to loopback; production
requires HTTPS, restricted networking, ingress throttling, secrets management,
monitoring, retention and recovery procedures. No deployment has been performed.
