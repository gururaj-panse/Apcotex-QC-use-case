# Set up the app on the company Windows desktop

Pull the GitHub update for application code, scripts, and documentation. Move the
database and original complaint files separately through the company's approved file
transfer channel. Keep environment files, database dumps, and embedding exports out
of GitHub. Embedding exports include excerpts from complaint records.

## 1. Update the checkout

Stop the remote API, background worker, and frontend. Back up the remote application
database, its configured `STORAGE_ROOT`, and the remote `backend/.env`. From the
checkout, pull the branch that contains the update, then install dependencies using
the project's Python virtual environment and Node.js.

```powershell
git pull --ff-only
Set-Location backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Set-Location ../frontend
npm.cmd ci
Set-Location ..
```

## 2. Install pgvector on the remote PostgreSQL server

Use the existing PostgreSQL Windows service. Check its major version with
`SELECT version();` and install a pgvector build compatible with that version
and architecture. The Windows source build uses the x64 Visual Studio C++ tools
and administrator access for installation. Follow the [official pgvector
Windows instructions](https://github.com/pgvector/pgvector#installation).

For a database you are keeping, connect to that database as a PostgreSQL
administrator and run the following. For a database restored from a full dump,
the restore creates the extension after its server files have been installed.

```sql
CREATE EXTENSION IF NOT EXISTS vector;
SELECT extversion FROM pg_extension WHERE extname = 'vector';
```

In the remote `backend/.env`, keep the remote database credentials, OpenAI key,
storage location, and browser origins. Set these retrieval settings to match
the local export.

```dotenv
VECTOR_STORE=postgres
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSIONS=1536
RUN_WORKER_WITH_API=true
```

The database name can differ from the local name. Set `DATABASE_URL` to the
database chosen in the next step.

## 3. Choose which data the remote app will use

### Copy the local app state into a new remote database

Use this route to reproduce the local complaint register, P 8815 consolidation,
registered QC reference, source associations, and historical embeddings. Take the
dump and copy the configured local `STORAGE_ROOT` while writes are paused so the
database and original files represent the same state. Copy the complete storage
directory, including its `files` subdirectory.

Run these commands on the respective machines with PostgreSQL's tools on
`PATH`. Substitute the real database names and use the PostgreSQL administrator
role available on each machine.

```powershell
# Local desktop
pg_dump -h 127.0.0.1 -U postgres -d QC_analytics_db -Fc --exclude-table-data=auth_sessions -f apcotex-local.dump

# Company desktop, after moving the dump privately
createdb -h 127.0.0.1 -U postgres apcotex_remote_copy
pg_restore -h 127.0.0.1 -U postgres --single-transaction --no-owner --no-privileges -d apcotex_remote_copy apcotex-local.dump
```

The new database contains the accounts from the local copy. Give the remote app's
database role access to the restored schema and tables. Run future schema upgrades
as the restored objects' owner or a database administrator. Copy the source files
to a separate remote storage directory and repoint `DATABASE_URL` and
`STORAGE_ROOT` after verifying the copy. Keep the original remote database and
storage available to switch back. The dump already contains the embeddings, so
skip the separate vector import. [PostgreSQL restore options](https://www.postgresql.org/docs/18/app-pgrestore.html)

### Keep the remote database and import matching embeddings

Use this route when the remote database contains records you want to keep in
place. Once the schema is updated in step 4, copy the local embedding export to
the company desktop and import it from `backend/`.

```powershell
.\.venv\Scripts\python.exe -m scripts.transfer_vectors import "C:\PrivateTransfer\apcotex-postgres-embeddings.json.gz"
```

Create a fresh export when the local index has changed since the last transfer.

```powershell
.\.venv\Scripts\python.exe -m scripts.transfer_vectors export "..\artifacts\apcotex-postgres-embeddings.json.gz"
```

The import reuses vectors for matching eligible complaint IDs, versions, content,
and sources. Review the skipped count. Align mismatched complaint records or
index those cases on the remote desktop. Manual Customer, Product, and Category
lookup can use eligible remote records as soon as they exist there. Semantic
search still creates an OpenAI embedding for each query.

The embeddings export transfers vectors only. Reconcile the P 8815 complaint
consolidation and removal of old test cases against the remote records if you
need those same data changes. To configure the default Taloja reference on this
route, privately copy the complete Updated workbook and run this from `backend/`.

```powershell
.\.venv\Scripts\python.exe -m scripts.register_qc_reference "C:\PrivateTransfer\P 8815 complaint data for AI Updated.xlsx" --plant Taloja --product "APCOTEX P 8815"
```

## 4. Upgrade the schema and verify the app

From `backend/`, with `DATABASE_URL` pointing to the selected remote database
and a role that can run migrations, run:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
```

If keeping the remote database, run the vector import after this step. Start
the API, worker, and Vite frontend using the [README](../README.md#running-the-application).
Open an existing complaint as a Quality Officer and verify the following.

- An existing attachment opens from the configured storage directory.
- **Retrieve by → Product** returns an eligible complaint for the same grade.
- **Retrieve by → Semantic similarity** returns historical excerpts for the selected plant scope.
- The P 8815 QC panel uses the stored OK batch when the evidence upload omits an OK/reference sheet.
