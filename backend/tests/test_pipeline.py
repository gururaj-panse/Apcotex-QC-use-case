"""Workflow integration uses isolated test records; provider fakes exist only in tests."""

import io
from uuid import uuid4

import pytest
from sqlalchemy import select
from test_auth import auth_client as shared_auth_client

from app.core.config import settings
from app.modules.cases.models import Complaint, Job
from app.modules.cases.schemas import CaseData
from app.modules.knowledge.llm import ProviderUnavailable, embed
from app.modules.knowledge.parsers import parse_document

auth_client = shared_auth_client


def login(client, role):
    result = client.post(
        "/api/v1/auth/login", json={"username": f"role{role}", "password": "Test-only-password-42"}
    )
    assert result.status_code == 200


def test_persistent_workflow_and_missing_key(auth_client, monkeypatch, tmp_path):
    client, engine = auth_client
    monkeypatch.setattr(settings, "storage_root", tmp_path)
    monkeypatch.setattr(settings, "openai_api_key", "")
    from sqlalchemy.orm import Session

    assert client.get("/api/v1/workspace").status_code == 401
    assert client.post("/api/v1/complaints").status_code == 401
    login(client, 2)
    data = CaseData(
        id="CASE-" + uuid4().hex[:12],
        site="Valia",
        customer="Synthetic test customer",
        product="Test grade",
        date="2026-12-01",
        statement="Synthetic defect for integration testing.",
    ).model_dump()
    created = client.post("/api/v1/complaints", json=data)
    assert created.status_code == 201
    case = created.json()
    file_id = str(uuid4())
    assert (
        client.put(
            f"/api/v1/files/{file_id}?plant=Valia",
            files={"file": ("qc.csv", b"value\n10\n12\n", "text/csv")},
        ).status_code
        == 200
    )
    eml = (
        b"From: test@example.invalid\r\nTo: quality@example.invalid\r\n"
        b"Message-ID: <pipeline-test>\r\nSubject: Test complaint\r\n"
        b"Date: Tue, 1 Dec 2026 09:00:00 +0530\r\n\r\nSynthetic complaint context."
    )
    imported = client.post(
        "/api/v1/communications/import?plant=Valia",
        files=[("files", ("test.eml", eml, "message/rfc822"))],
        data={"customer": " Synthetic customer ", "batch": " LOT-001 "},
    )
    assert imported.status_code == 200
    msg = imported.json()[0]["message"]
    assert imported.json()[0]["status"] == "imported"
    assert msg["customer"] == "Synthetic customer"
    assert msg["batch"] == "LOT-001"
    assert msg["reviewed"] is False
    duplicate = client.post(
        "/api/v1/communications/import?plant=Valia",
        files=[("files", ("test.eml", eml, "message/rfc822"))],
        data={"customer": "Another customer", "batch": "LOT-002"},
    )
    assert duplicate.status_code == 200
    assert duplicate.json()[0]["status"] == "duplicate"
    assert duplicate.json()[0]["message"] == msg
    case.update(
        {
            "evidence": [
                {
                    "id": file_id,
                    "name": "qc.csv",
                    "size": 12,
                    "finding": "Synthetic verified test finding",
                    "kind": "Verified fact",
                    "reviewed": True,
                }
            ],
            "emailIds": [msg["id"]],
            "summaryReviewed": True,
            "causes": [
                {
                    "id": "cause-1",
                    "description": "Synthetic tested cause",
                    "outflow": "Test control gap",
                    "evidence": file_id,
                    "status": "Validated",
                }
            ],
            "occurrence": "Synthetic occurrence",
            "escape": "Synthetic outflow",
            "actions": [
                {
                    "id": "action-1",
                    "description": "Synthetic corrective action",
                    "causeId": "cause-1",
                    "owner": "Test owner",
                    "due": "2026-12-10",
                    "verified": False,
                    "proof": "",
                }
            ],
            "effectiveness": "Three satisfactory test supplies",
        }
    )
    updated = client.put(
        "/api/v1/complaints/" + case["id"], json={"expected_version": case["version"], "data": case}
    )
    assert updated.status_code == 200
    case = updated.json()
    assert (
        client.post(
            "/api/v1/complaints/" + case["id"] + "/generate/rca",
            json={"expected_version": case["version"]},
        ).status_code
        == 503
    )
    assert (
        client.post(
            "/api/v1/complaints/" + case["id"] + "/review",
            json={"action": "approve", "expected_version": case["version"]},
        ).status_code
        == 403
    )
    case["status"] = "Awaiting approval"
    submitted = client.put(
        "/api/v1/complaints/" + case["id"], json={"expected_version": case["version"], "data": case}
    )
    assert submitted.status_code == 200
    case = submitted.json()
    login(client, 1)
    assert (
        client.post(
            "/api/v1/complaints/" + case["id"] + "/generate/rca",
            json={"expected_version": case["version"]},
        ).status_code
        == 403
    )
    assert msg["id"] in {m["id"] for m in client.get("/api/v1/workspace").json()["emails"]}
    approved = client.post(
        "/api/v1/complaints/" + case["id"] + "/review",
        json={"action": "approve", "expected_version": case["version"]},
    )
    assert approved.status_code == 200
    case = approved.json()
    with Session(engine) as db:
        assert db.get(Complaint, case["id"]).eligible is True
        assert (
            db.scalar(select(Job).where(Job.target_id == case["id"], Job.kind == "index"))
            is not None
        )
    assert (
        client.post(
            "/api/v1/complaints/" + case["id"] + "/review",
            json={"action": "close", "expected_version": case["version"]},
        ).status_code
        == 422
    )
    pdf = client.get("/api/v1/complaints/" + case["id"] + "/report.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    from pypdf import PdfReader

    assert "CORRECTIVE ACTION REPORT" in "".join(
        p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages
    )
    login(client, 2)
    case["actions"][0].update({"proof": "Test implementation evidence", "verified": True})
    case["supplies"] = [
        {
            "reference": f"TEST-{i}",
            "result": "Satisfactory",
            "evidence": "Synthetic inspection passed",
        }
        for i in range(3)
    ]
    checked = client.put(
        "/api/v1/complaints/" + case["id"], json={"expected_version": case["version"], "data": case}
    )
    assert checked.status_code == 200
    case = checked.json()
    login(client, 1)
    closed = client.post(
        "/api/v1/complaints/" + case["id"] + "/review",
        json={"action": "close", "expected_version": case["version"]},
    )
    assert closed.status_code == 200
    case = closed.json()
    final_pdf = client.get("/api/v1/complaints/" + case["id"] + "/report.pdf")
    final_text = "".join(p.extract_text() for p in PdfReader(io.BytesIO(final_pdf.content)).pages)
    assert "Test implementation evidence" in final_text
    assert "Synthetic inspection passed" in final_text
    reopened = client.post(
        "/api/v1/complaints/" + case["id"] + "/review",
        json={"action": "reopen", "expected_version": case["version"]},
    )
    assert reopened.status_code == 200
    with Session(engine) as db:
        assert db.get(Complaint, case["id"]).eligible is False
    login(client, 0)
    assert (
        client.put(
            f"/api/v1/files/{uuid4()}?plant=Valia", files={"file": ("x.txt", b"x", "text/plain")}
        ).status_code
        == 403
    )


def test_parsing_and_no_offline_embedding_fallback(monkeypatch):
    parsed = parse_document("misnamed.XLS", b"\tSensor A\tSensor B\n1\t10\t12\n")
    assert parsed["tables"][0]["rows"][1][1] == "10"
    monkeypatch.setattr(settings, "openai_api_key", "")
    with pytest.raises(ProviderUnavailable):
        embed(["No mocked embedding is permitted in production code."])
