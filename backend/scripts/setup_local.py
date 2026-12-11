"""Initialize a Docker-free demo; optionally clone the current DB and embeddings."""

import argparse
import os
import secrets
import subprocess

from local_runtime import (
    CONFIG,
    DATA,
    RUNTIME,
    load_config,
    local_env,
    migrate,
    pg,
    python_command,
    save_config,
    start_database,
    stop_database,
)
from sqlalchemy import MetaData, create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.cases.models import VectorPoint
from app.modules.knowledge import local_vectors, vectors


def database_env(url):
    parsed = make_url(url)
    return dict(
        os.environ,
        PGHOST=parsed.host or "127.0.0.1",
        PGPORT=str(parsed.port or 5432),
        PGUSER=parsed.username or "postgres",
        PGPASSWORD=parsed.password or "",
        PGDATABASE=parsed.database or "postgres",
    )


def clone_current(config):
    if not settings.database_url:
        raise RuntimeError("Set the source DATABASE_URL in backend/.env before importing.")
    if make_url(settings.database_url).port == config["port"]:
        raise RuntimeError("Import source must differ from the local demo database.")
    backup = RUNTIME / "original-database.dump"
    print("Taking a consistent copy of the current database...", flush=True)
    pg("pg_dump", "--format=custom", "--file", backup, env=database_env(settings.database_url))
    # Apply our portable schema instead of restoring server-specific table options
    # emitted by a different PostgreSQL build. Copy all business rows in one snapshot.
    migrate(local_env(config))
    source = create_engine(settings.database_url, isolation_level="REPEATABLE READ")
    target = create_engine(config["database_url"])
    try:
        with source.connect() as original, original.begin(), target.begin() as destination:
            original.execute(text("SET TRANSACTION READ ONLY"))
            source_schema, target_schema = MetaData(), MetaData()
            source_schema.reflect(original)
            target_schema.reflect(destination)
            for table in source_schema.sorted_tables:
                if table.name == "alembic_version":
                    continue
                if table.name not in target_schema.tables:
                    raise RuntimeError(f"No local schema for source table {table.name}.")
                copied = 0
                for rows in original.execute(select(table)).mappings().partitions(200):
                    destination.execute(target_schema.tables[table.name].insert(), list(rows))
                    copied += len(rows)
                print(f"Copied {table.name}: {copied} rows.", flush=True)
    finally:
        source.dispose()
        target.dispose()


def clone_vectors(config):
    name = vectors.collection()
    engine = create_engine(config["database_url"])
    total = 0
    try:
        with vectors.connection() as api, Session(engine) as db:
            response = api.get("/collections/" + name)
            if response.status_code == 404:
                print("No active embedding collection to copy.", flush=True)
                return
            response.raise_for_status()
            offset = None
            while True:
                body = {"limit": 100, "with_payload": True, "with_vector": True}
                if offset is not None:
                    body["offset"] = offset
                page = vectors.query(api, "POST", "/collections/" + name + "/points/scroll", body)
                local_vectors.upsert(db, name, page["points"])
                total += len(page["points"])
                offset = page.get("next_page_offset")
                if offset is None:
                    break
            stored = db.scalar(
                select(func.count()).select_from(VectorPoint).where(VectorPoint.collection == name)
            )
            if stored != total:
                raise RuntimeError("Vector copy count mismatch.")
        print(f"Copied {total} existing embeddings (no OpenAI calls).", flush=True)
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--import-current", action="store_true")
    args = parser.parse_args()
    RUNTIME.mkdir(parents=True, exist_ok=True)
    if CONFIG.exists():
        config = load_config()
        if config.get("ready"):
            print("Local demo is already configured. Run .\\run-local.ps1 from backend.")
            return
    else:
        if DATA.exists():
            raise RuntimeError("Existing local cluster has no config; review it before setup.")
        password = secrets.token_urlsafe(32)
        config = {
            "port": 55433,
            "database_url": f"postgresql+psycopg://postgres:{password}@127.0.0.1:55433/apcotex",
            "ready": False,
            "database_copied": False,
            "import_current": args.import_current,
        }
        pwfile = RUNTIME / "init-password"
        try:
            pwfile.write_text(password, encoding="utf-8")
            pg(
                "initdb",
                "-D",
                DATA,
                "-U",
                "postgres",
                "--auth=scram-sha-256",
                "--encoding=UTF8",
                f"--pwfile={pwfile}",
            )
        finally:
            pwfile.unlink(missing_ok=True)
        save_config(config)
    if args.import_current != config["import_current"]:
        raise RuntimeError("Resume setup using the same --import-current option as initially.")
    started_database = start_database(config)
    try:
        if not config["database_copied"]:
            target_env = database_env(config["database_url"])
            # A failed restore is never overwritten automatically.
            existing = pg(
                "psql",
                "-d",
                "postgres",
                "-Atc",
                "SELECT 1 FROM pg_database WHERE datname='apcotex'",
                env=target_env,
            )
            if existing.stdout.strip():
                raise RuntimeError("Partial local database exists; review before repeating import.")
            pg("createdb", "apcotex", env=target_env)
            if args.import_current:
                clone_current(config)
            config["database_copied"] = True
            save_config(config)
        migrate(local_env(config))
        if args.import_current:
            clone_vectors(config)
        else:
            subprocess.run(
                python_command("-m", "app.modules.auth.bootstrap"),
                cwd=RUNTIME.parents[1],
                env=local_env(config),
                check=True,
            )
        config["ready"] = True
        save_config(config)
        print("Demo ready. Run .\\run-local.ps1 from backend and npm run dev from frontend.")
    finally:
        if started_database:
            stop_database()


if __name__ == "__main__":
    main()
