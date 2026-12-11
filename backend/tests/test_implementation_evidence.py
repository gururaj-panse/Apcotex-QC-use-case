import io
from uuid import uuid4

from pypdf import PdfReader
from sqlalchemy.orm import Session
from test_auth import auth_client as shared_auth_client

from app.core.config import settings
from app.modules.cases.models import Complaint
from app.modules.cases.schemas import CaseData
from app.modules.cases.workflow import closure_errors

auth_client = shared_auth_client


def test_action_files_persist_before_and_after_approval(auth_client, monkeypatch, tmp_path):
    client, engine = auth_client
    monkeypatch.setattr(settings, "storage_root", tmp_path)
    credentials = {"username": "role2", "password": "Test-only-password-42"}
    assert client.post("/api/v1/auth/login", json=credentials).status_code == 200
    data = CaseData(
        id="IMPLEMENTATION-TEST",
        site="Valia",
        customer="Synthetic customer",
        product="Test",
        date="2026-12-07",
        statement="Synthetic test",
        actions=[{"id": "action-1", "description": "Check release", "causeId": "cause-1"}],
    ).model_dump()
    data = client.post("/api/v1/complaints", json=data).json()
    route = "/api/v1/complaints/" + data["id"]
    file_id = str(uuid4())
    content = b"Synthetic implementation record"
    uploaded = client.put(
        f"/api/v1/files/{file_id}?plant=Valia",
        files={"file": ("inspection.pdf", content, "application/pdf")},
    )
    assert uploaded.status_code == 200
    data["actions"][0].update(implementationFiles=[uploaded.json()], verified=True)
    saved = client.put(route, json={"expected_version": data["version"], "data": data})
    assert saved.status_code == 200
    data = saved.json()
    assert data["actions"][0]["implementationFiles"] == [uploaded.json()]
    assert client.get(f"/api/v1/files/{file_id}").content == content
    report = client.get(route + "/report.pdf")
    assert report.status_code == 200
    report_text = "\n".join(
        page.extract_text() for page in PdfReader(io.BytesIO(report.content)).pages
    )
    assert "inspection.pdf" in report_text
    assert file_id in report_text

    # Simulate a previously approved record without the new optional field.
    with Session(engine) as db:
        complaint = db.get(Complaint, data["id"])
        old = dict(complaint.data)
        old.update(status="Approved", approvedAt="2026-12-07T10:00:00Z", approvedRevision=1)
        old["actions"][0].pop("implementationFiles", None)
        complaint.data = old
        db.commit()
        data = dict(complaint.data)
    data["actions"][0]["implementationFiles"] = [uploaded.json()]
    saved = client.put(route, json={"expected_version": data["version"], "data": data})
    assert saved.status_code == 200
    data = saved.json()
    assert "Verified implementation evidence required" not in closure_errors(data)
    data["actions"][0]["description"] = "Unauthorized approved plan change"
    assert (
        client.put(route, json={"expected_version": data["version"], "data": data}).status_code
        == 409
    )


def test_action_files_require_existing_same_plant_sources(auth_client, monkeypatch, tmp_path):
    client, _ = auth_client
    monkeypatch.setattr(settings, "storage_root", tmp_path)
    assert (
        client.post(
            "/api/v1/auth/login",
            json={
                "username": "role2",
                "password": "Test-only-password-42",
            },
        ).status_code
        == 200
    )
    data = CaseData(
        id="INVALID-FILE",
        site="Valia",
        customer="Synthetic",
        product="Test",
        date="2026-12-07",
        statement="Test",
        actions=[{"id": "a", "description": "Test", "causeId": "c"}],
    ).model_dump()
    file_id = str(uuid4())
    data["actions"][0]["implementationFiles"] = [{"id": file_id, "name": "other.txt", "size": 4}]
    assert client.post("/api/v1/complaints", json=data).status_code == 422
    assert (
        client.put(
            f"/api/v1/files/{file_id}?plant=Taloja",
            files={"file": ("other.txt", b"test", "text/plain")},
        ).status_code
        == 200
    )
    assert client.post("/api/v1/complaints", json=data).status_code == 422


def test_supply_files_persist_and_are_validated_and_reported(auth_client, monkeypatch, tmp_path):
    client, engine = auth_client
    monkeypatch.setattr(settings, "storage_root", tmp_path)
    assert (
        client.post(
            "/api/v1/auth/login",
            json={
                "username": "role2",
                "password": "Test-only-password-42",
            },
        ).status_code
        == 200
    )
    data = CaseData(
        id="SUPPLY-FILES",
        site="Valia",
        customer="Synthetic",
        product="Test",
        date="2026-12-07",
        statement="Test",
    ).model_dump()
    created = client.post("/api/v1/complaints", json=data)
    assert created.status_code == 201
    data = created.json()
    route = "/api/v1/complaints/" + data["id"]
    file_id = str(uuid4())
    uploaded = client.put(
        f"/api/v1/files/{file_id}?plant=Valia",
        files={"file": ("supply-test.pdf", b"Synthetic supply results", "application/pdf")},
    )
    assert uploaded.status_code == 200
    data["supplies"][0].update(
        reference="DISPATCH-001", result="Satisfactory", evidenceFiles=[uploaded.json()]
    )
    for approved in (False, True):
        if approved:
            with Session(engine) as db:
                complaint = db.get(Complaint, data["id"])
                complaint.data = {
                    **complaint.data,
                    "status": "Approved",
                    "approvedAt": "2026-12-07T10:00:00Z",
                    "approvedRevision": 1,
                }
                db.commit()
                data = dict(complaint.data)
        saved = client.put(route, json={"expected_version": data["version"], "data": data})
        assert saved.status_code == 200
        data = saved.json()
        assert data["supplies"][0]["evidenceFiles"] == [uploaded.json()]
    assert client.get(f"/api/v1/files/{file_id}").content == b"Synthetic supply results"
    pdf = client.get(route + "/report.pdf")
    assert pdf.status_code == 200
    text = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf.content)).pages)
    assert "supply-test.pdf" in text and "DISPATCH-001" in text
    data["supplies"][1]["evidenceFiles"] = [{"id": str(uuid4()), "name": "missing.pdf", "size": 1}]
    assert (
        client.put(route, json={"expected_version": data["version"], "data": data}).status_code
        == 422
    )
    other_id = str(uuid4())
    other = client.put(
        f"/api/v1/files/{other_id}?plant=Taloja",
        files={"file": ("other.txt", b"test", "text/plain")},
    )
    assert other.status_code == 200
    data["supplies"][1]["evidenceFiles"] = [other.json()]
    assert (
        client.put(route, json={"expected_version": data["version"], "data": data}).status_code
        == 422
    )


def test_closure_accepts_supply_files_and_still_requires_three_satisfactory_references():
    data = CaseData(
        id="SUPPLY-CLOSURE",
        site="Valia",
        customer="Synthetic",
        product="Test",
        date="2026-12-07",
        statement="Test",
    ).model_dump()
    for i, supply in enumerate(data["supplies"]):
        supply.update(
            reference=f"SUPPLY-{i}",
            result="Satisfactory",
            evidenceFiles=[{"id": str(uuid4()), "name": "test.pdf", "size": 4}],
        )
    message = "Three satisfactory documented supplies required"
    assert message not in closure_errors(data)
    data["supplies"][0]["result"] = "Unsatisfactory"
    assert message in closure_errors(data)
    data["supplies"][0]["result"] = "Satisfactory"
    data["supplies"][0]["evidenceFiles"] = []
    assert message in closure_errors(data)
