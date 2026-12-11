"""One terminal owns the local database, API and ingestion/indexing worker."""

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


def main():
    config = load_config()
    if not config.get("ready"):
        raise RuntimeError("Local setup is incomplete; run npm run setup:local.")
    with socket.socket() as connection:
        if connection.connect_ex(("127.0.0.1", 8000)) == 0:
            raise RuntimeError("Port 8000 is occupied. Stop the previous backend first.")
    started_database = start_database(config)
    children = []
    try:
        env = local_env(config)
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
                    "127.0.0.1",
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
            "Local backend: http://127.0.0.1:8000/docs (worker included; Ctrl+C to stop)",
            flush=True,
        )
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
