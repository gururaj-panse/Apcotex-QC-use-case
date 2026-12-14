"""Explicit, paid OpenAI end-to-end test in isolated PostgreSQL/Qdrant storage.

Usage from repository root: backend/.venv-local/Scripts/python.exe
    backend/scripts/run_live_rca_validation.py --live
No production accounts/cases are changed. No LLM/embedding responses are mocked.
"""

import argparse
import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Authorize real OpenAI API usage")
    args = parser.parse_args()
    if not args.live:
        parser.error("Pass --live to execute real, billable API calls")
    bin_dir = Path(os.getenv("POSTGRES_BIN", "C:/Program Files/PostgreSQL/18/bin"))
    (ROOT / "artifacts").mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="live-rca-", dir=ROOT / "artifacts"))
    password = secrets.token_urlsafe(32)
    password_file = directory / "password"
    password_file.write_text(password, encoding="utf-8")
    data = directory / "data"
    env = dict(
        os.environ,
        DATABASE_URL=f"postgresql+psycopg://postgres:{password}@127.0.0.1:55441/postgres",
        STORAGE_ROOT=str(directory / "storage"),
        QDRANT_COLLECTION_PREFIX="apcotex_live_" + directory.name.replace("-", "_"),
        LOG_LEVEL="WARNING",
        APP_ENV="test",
        RUN_WORKER_WITH_API="false",
        PYTHONPATH=str(ROOT / "backend"),
    )
    try:
        subprocess.run(
            [
                str(bin_dir / "initdb.exe"),
                "-D",
                str(data),
                "-U",
                "postgres",
                "--auth=scram-sha-256",
                f"--pwfile={password_file}",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                str(bin_dir / "pg_ctl.exe"),
                "-D",
                str(data),
                "-l",
                str(directory / "server.log"),
                "-o",
                "-p 55441 -h 127.0.0.1",
                "start",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=ROOT / "backend",
            env=env,
            check=True,
        )
        result = subprocess.run(
            [sys.executable, str(ROOT / "backend/scripts/live_rca_scenario.py")],
            cwd=ROOT / "backend",
            env=env,
        )
        raise SystemExit(result.returncode)
    finally:
        if data.exists():
            subprocess.run(
                [str(bin_dir / "pg_ctl.exe"), "-D", str(data), "stop", "-m", "fast"],
                capture_output=True,
            )
        password_file.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
