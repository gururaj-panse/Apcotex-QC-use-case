"""Manage a local worker process for the lifetime of the API."""

import asyncio
import logging
import subprocess
import sys
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from app.core.config import settings

log = logging.getLogger("apcotex.worker_process")
BACKEND = Path(__file__).resolve().parents[3]


def start_worker():
    worker = subprocess.Popen(
        [
            sys.executable,
            *(["-S"] if sys.flags.no_site else []),
            "-m",
            "app.modules.knowledge.worker",
            "--exit-on-stdin-close",
        ],
        cwd=BACKEND,
        stdin=subprocess.PIPE,
        # On Windows, let the API handle Ctrl+C and request a clean worker shutdown.
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
    log.info("Started background worker (PID %s)", worker.pid)
    return worker


def stop_worker(worker):
    # Closing the pipe lets the worker finish its current job before exiting.
    worker.stdin.close()
    try:
        worker.wait(timeout=15)
    except subprocess.TimeoutExpired:
        log.warning("Worker shutdown timed out. Jobs can resume when their lease expires")
        worker.kill()
        worker.wait()


@asynccontextmanager
async def lifespan(_app):
    if not settings.run_worker_with_api:
        yield
        return

    worker = start_worker()

    async def monitor():
        nonlocal worker
        while True:
            await asyncio.sleep(5)
            if worker.poll() is None:
                continue
            log.warning("Background worker exited with code %s; restarting", worker.returncode)
            worker.stdin.close()
            try:
                worker = start_worker()
            except OSError:
                log.error("Could not restart background worker; will retry")

    monitor_task = asyncio.create_task(monitor())
    try:
        yield
    finally:
        monitor_task.cancel()
        try:
            with suppress(asyncio.CancelledError):
                await monitor_task
        finally:
            await asyncio.to_thread(stop_worker, worker)
