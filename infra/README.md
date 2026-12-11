# Local infrastructure

From the root, configure ignored infra/.env from .env.example, then:

```sh
docker compose --env-file infra/.env -f infra/compose.yaml up -d postgres qdrant
docker compose --env-file infra/.env -f infra/compose.yaml ps
```

PostgreSQL 17 and pinned Qdrant 1.17.0 use separate named volumes and bind to loopback.
This checkout uses PostgreSQL port 55432 and Qdrant port 6333. Set backend DATABASE_URL
and QDRANT_URL to match. Login and all business screens require the backend/database;
background ingestion and indexing require the Python worker documented in README.

Use compose stop to retain services/data for later restart. Never remove volumes
without an approved backup/deletion plan. Original uploads live in backend/var by
default, outside Docker volumes; back them up too. Production deployment, secret
management, TLS, monitoring and backup automation have not been provisioned.
