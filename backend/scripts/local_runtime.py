"""Project-owned native PostgreSQL for the Windows demo launchers."""

import json
import os
import socket
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
RUNTIME = BACKEND / "var" / "local-demo"
CONFIG = RUNTIME / "config.json"
DATA = RUNTIME / "postgres"


def postgres_bin():
    configured = os.getenv("POSTGRES_BIN")
    candidates = [Path(configured)] if configured else []
    candidates += sorted(Path("C:/Program Files/PostgreSQL").glob("*/bin"), reverse=True)
    for candidate in candidates:
        if (candidate / "pg_ctl.exe").is_file():
            return candidate
    raise RuntimeError("Install PostgreSQL or set POSTGRES_BIN to its bin directory.")


def pg(command, *args, env=None):
    if command == "pg_ctl" and args[-1] == "start":
        # A background Windows server may inherit pipe handles and prevent
        # communicate() from returning even after pg_ctl exits successfully.
        log = RUNTIME / "pg-ctl.log"
        with log.open("w", encoding="utf-8") as output:
            result = subprocess.run(
                [str(postgres_bin() / "pg_ctl.exe"), *map(str, args)],
                cwd=BACKEND,
                env=env,
                stdout=output,
                stderr=output,
            )
        if result.returncode:
            raise RuntimeError(f"pg_ctl failed; see {log}")
        return result
    result = subprocess.run(
        [str(postgres_bin() / (command + ".exe")), *map(str, args)],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(f"{command} failed: {result.stderr or result.stdout}")
    return result


def load_config():
    if not CONFIG.is_file():
        raise RuntimeError(
            "Run npm run setup:local first (see README for importing existing data)."
        )
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def save_config(config):
    CONFIG.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")


def start_database(config):
    status = subprocess.run(
        [str(postgres_bin() / "pg_ctl.exe"), "-D", str(DATA), "status"],
        capture_output=True,
    )
    if status.returncode == 0:
        return False
    with socket.socket() as connection:
        if connection.connect_ex(("127.0.0.1", config["port"])) == 0:
            raise RuntimeError(f"Local demo database port {config['port']} is already occupied.")
    pg(
        "pg_ctl",
        "-D",
        DATA,
        "-l",
        RUNTIME / "postgres.log",
        "-o",
        f"-p {config['port']} -h 127.0.0.1",
        "-w",
        "start",
    )
    return True


def stop_database():
    pg("pg_ctl", "-D", DATA, "-m", "fast", "-w", "stop")


def local_env(config):
    return dict(
        os.environ,
        DATABASE_URL=config["database_url"],
        VECTOR_STORE="postgres",
        APP_ENV="development",
        PYTHONPATH=os.pathsep.join([str(BACKEND), os.environ.get("PYTHONPATH", "")]),
    )


def python_command(*args):
    return [sys.executable, *(["-S"] if sys.flags.no_site else []), *args]


def migrate(env):
    subprocess.run(
        python_command("-m", "alembic", "-c", "../database/alembic.ini", "upgrade", "head"),
        cwd=BACKEND,
        env=env,
        check=True,
    )
