"""Durable worker behavior under missing provider configuration."""

from datetime import timedelta
from uuid import uuid4

from sqlalchemy.orm import Session, sessionmaker
from test_auth import auth_client as shared_auth_client

from app.core.config import settings
from app.modules.cases.models import Complaint, Job, now
from app.modules.cases.schemas import CaseData
from app.modules.knowledge import worker

auth_client = shared_auth_client


def test_index_job_blocks_without_key_and_preserves_target_version(auth_client, monkeypatch):
    _, engine = auth_client
    monkeypatch.setattr(settings, "openai_api_key", "")
    monkeypatch.setattr(worker, "session_factory", lambda: sessionmaker(engine))
    with Session(engine) as db:
        data = CaseData(
            id="WORKER-" + uuid4().hex,
            customer="Synthetic worker test",
            product="Test",
            site="Valia",
            date="2026-12-01",
            statement="Test approved case",
            status="Approved",
        ).model_dump()
        db.add(Complaint(id=data["id"], plant="Valia", data=data, eligible=True))
        job = Job(
            kind="index",
            target_id=data["id"],
            details={"version": 1},
            available_at=now() - timedelta(days=10000),
        )
        db.add(job)
        db.commit()
        job_id = job.id
    assert worker.run_one() is True
    with Session(engine) as db:
        job = db.get(Job, job_id)
        assert job.status == "blocked" and job.error_code == "OPENAI_API_KEY_REQUIRED"
        assert job.details["version"] == 1 and job.attempts == 1
        assert db.get(Complaint, data["id"]).indexed_version is None
