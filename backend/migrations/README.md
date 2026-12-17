# Database schema management

Alembic owns PostgreSQL schema history. Revision 0001_auth creates users/sessions;
0002_case_pipeline adds complaints, complaint_versions, source_files, email_messages,
generation_runs, pipeline_jobs and runtime_settings. Revision 0003_email_uniqueness
adds per-plant message uniqueness, and 0004_local_vectors adds the PostgreSQL vector
store in `local_vector_points`. Install pgvector at the PostgreSQL server level and
enable it with `CREATE EXTENSION IF NOT EXISTS vector;` in the application database.
The migration files use static schema operations. The revision IDs and their
history were preserved when Alembic moved under `backend/`.

From `backend/`, after installing `requirements.txt` in the virtual environment and
setting `DATABASE_URL` in `backend/.env`:

```sh
python -m alembic upgrade head
python -m alembic current
python -m alembic check
```

For future changes, add model imports to migrations/env.py, generate a revision,
review its operations and test the upgrade on a disposable database. Back up first
and assess data loss before any downgrade. Never point test fixtures at live data;
fixtures reset test users. Application startup does not run create_all.
