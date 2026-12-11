# Feature modules

- auth: database users, password hashing, revocable sessions, central RBAC and bootstrap.
- cases: typed case packages, SQLAlchemy mappings, versioned transitions, source APIs and reports.
- knowledge: read-only parsing, source ingestion, worker jobs, OpenAI, Qdrant retrieval and numeric comparison.

HTTP/schema/persistence/workflow responsibilities remain separate within these
modules. Add abstractions only when used; do not introduce empty repository/service
layers. Every protected API enforces its own permission independently of navigation.
