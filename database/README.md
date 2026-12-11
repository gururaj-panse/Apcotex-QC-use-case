# Database schema management

Alembic owns PostgreSQL schema history. Revision 0001_auth creates users/sessions;
0002_case_pipeline adds complaints, complaint_versions, source_files, email_messages,
generation_runs, pipeline_jobs and runtime_settings. Revision 0003_email_uniqueness
adds the per-plant exact-message uniqueness constraint. The migration uses static schema
operations, not imports of evolving application model definitions.

From backend, after installing dependencies and configuring DATABASE_URL:

```sh
uv run alembic -c ../database/alembic.ini current
uv run alembic -c ../database/alembic.ini upgrade head
uv run alembic -c ../database/alembic.ini check
```

For future changes, add model imports to migrations/env.py, generate a revision,
review its operations and test the upgrade on a disposable database. Back up first
and assess data loss before any downgrade. Never point test fixtures at live data;
fixtures reset test users. Application startup does not run create_all.
