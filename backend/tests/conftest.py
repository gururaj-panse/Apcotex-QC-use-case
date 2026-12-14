import pytest

from app.core.config import settings


@pytest.fixture(autouse=True)
def disable_managed_worker_by_default(monkeypatch):
    # TestClient startup must never consume jobs from the developer's database.
    monkeypatch.setattr(settings, "run_worker_with_api", False)
