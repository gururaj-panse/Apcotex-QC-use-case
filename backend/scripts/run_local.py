"""One terminal owns the local database, API and ingestion/indexing worker."""

import json
import socket
import subprocess
import time

from local_runtime import (
    BACKEND,
    load_config,
    local_env,
    migrate,
    python_command,
    start_database,
    stop_database,
)

from app.core.config import settings


def network_addresses():
    """IPv4 addresses used for LAN URLs and exact browser-origin checks."""
    try:
        addresses = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        return []
    return sorted({info[4][0] for info in addresses if not info[4][0].startswith(("127.", "0."))})


def server_environment(config, addresses):
    env = local_env(config)
    # Vite preserves the browser Origin when proxying /api. Permit this server's
    # exact LAN origins so login and other mutations work from remote browsers.
    env["CORS_ORIGINS"] = json.dumps(
        sorted({*settings.cors_origins, *(f"http://{ip}:5173" for ip in addresses)})
    )
    return env


def main():
    config = load_config()
    if not config.get("ready"):
        raise RuntimeError("Local setup is incomplete; run .\\run-local.ps1 -Setup from backend.")
    with socket.socket() as connection:
        if connection.connect_ex(("127.0.0.1", 8000)) == 0:
            raise RuntimeError("Port 8000 is occupied. Stop the previous backend first.")
    started_database = start_database(config)
    children = []
    try:
        addresses = network_addresses()
        env = server_environment(config, addresses)
        # This launcher starts its own worker below.
        env["RUN_WORKER_WITH_API"] = "false"
        migrate(env)
        children.append(
            subprocess.Popen(
                python_command("-m", "app.modules.knowledge.worker"), cwd=BACKEND, env=env
            )
        )
        children.append(
            subprocess.Popen(
                python_command(
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "0.0.0.0",
                    "--port",
                    "8000",
                    "--loop",
                    "asyncio",
                    "--http",
                    "h11",
                ),
                cwd=BACKEND,
                env=env,
            )
        )
        print(
            "Backend listening on 0.0.0.0:8000 (worker included; Ctrl+C to stop)",
            flush=True,
        )
        print("Frontend: http://127.0.0.1:5173", flush=True)
        for address in addresses:
            print(f"Network frontend: http://{address}:5173", flush=True)
            print(f"Network API docs: http://{address}:8000/docs", flush=True)
        while all(child.poll() is None for child in children):
            time.sleep(0.5)
        raise RuntimeError("A backend service exited; see its error above.")
    except KeyboardInterrupt:
        print("Stopping local backend...", flush=True)
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        if started_database:
            stop_database()


if __name__ == "__main__":
    main()
