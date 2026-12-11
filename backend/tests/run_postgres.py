"""Isolated PostgreSQL integration runner; uses only a disposable cluster."""

import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
bin_dir = Path(os.getenv("POSTGRES_BIN", "C:/Program Files/PostgreSQL/18/bin"))
(root / "artifacts").mkdir(exist_ok=True)
directory = Path(tempfile.mkdtemp(prefix="auth-pg-", dir=root / "artifacts"))
password = secrets.token_urlsafe(32)
pwfile = directory / "password"
pwfile.write_text(password, encoding="utf-8")
data = directory / "data"
env = dict(
    os.environ, DATABASE_URL=f"postgresql+psycopg://postgres:{password}@127.0.0.1:55439/postgres"
)
env["TEST_DATABASE_URL"] = env["DATABASE_URL"]
try:
    subprocess.run(
        [
            str(bin_dir / "initdb.exe"),
            "-D",
            str(data),
            "-U",
            "postgres",
            "--auth=scram-sha-256",
            f"--pwfile={pwfile}",
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            str(bin_dir / "pg_ctl.exe"),
            "-D",
            str(data),
            "-l",
            str(directory / "server.log"),
            "-o",
            "-p 55439 -h 127.0.0.1",
            "start",
        ],
        check=True,
    )
    subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "../database/alembic.ini", "upgrade", "head"],
        cwd=root / "backend",
        env=env,
        check=True,
    )
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *sys.argv[1:]], cwd=root / "backend", env=env
    )
    raise SystemExit(result.returncode)
finally:
    if data.exists():
        subprocess.run(
            [str(bin_dir / "pg_ctl.exe"), "-D", str(data), "stop", "-m", "fast"],
            capture_output=True,
        )
    pwfile.unlink(missing_ok=True)
