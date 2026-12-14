import time

from fastapi.testclient import TestClient
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import Base
from app.main import app
from app.modules.cases.models import Job
from app.modules.knowledge import worker_process


def test_api_starts_worker_and_waits_for_it_to_stop(monkeypatch, tmp_path):
    url = URL.create("sqlite", database=str(tmp_path / "queue.db"))
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        # A superseded case can be processed without OpenAI or Qdrant.
        job = Job(kind="index", target_id="no-longer-present", details={"version": 1})
        db.add(job)
        db.commit()
        job_id = job.id

    monkeypatch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setattr(settings, "run_worker_with_api", True)
    processes = []
    spawn = worker_process.start_worker

    def capture_worker():
        process = spawn()
        processes.append(process)
        return process

    monkeypatch.setattr(worker_process, "start_worker", capture_worker)
    try:
        with TestClient(app) as client:
            assert client.get("/api/v1/health").status_code == 200
            assert len(processes) == 1
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                with Session(engine) as db:
                    if db.get(Job, job_id).status == "succeeded":
                        break
                time.sleep(0.1)
            else:
                raise AssertionError("The API's worker did not process the queued job")
            assert processes[0].poll() is None
        assert processes[0].returncode == 0
    finally:
        engine.dispose()
