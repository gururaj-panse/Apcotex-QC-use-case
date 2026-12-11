import io
from email import policy
from email.parser import BytesParser
from uuid import uuid4

from pypdf import PdfReader
from test_auth import auth_client as shared_auth_client

from app.core.config import settings
from app.modules.cases.schemas import CaseData

auth_client = shared_auth_client


def test_submitted_case_report_can_be_shared_by_manager_after_approval(
    auth_client, monkeypatch, tmp_path
):
    client, _ = auth_client
    monkeypatch.setattr(settings, "storage_root", tmp_path)

    def login(role_index):
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"username": f"role{role_index}", "password": "Test-only-password-42"},
            ).status_code
            == 200
        )

    login(2)
    file = client.put(
        f"/api/v1/files/{uuid4()}?plant=Valia",
        files={"file": ("test-evidence.txt", b"Synthetic evidence", "text/plain")},
    ).json()
    registered = client.post(
        "/api/v1/complaints",
        json=CaseData(
            id=f"OUTLOOK-TEST-{uuid4().hex}",
            customer="Synthetic customer",
            date="2026-12-07",
            site="Valia",
            product="Synthetic product",
            statement="Synthetic complaint for manager review",
            summaryReviewed=True,
            occurrence="Confirmed condition at release",
            escape="Release check omitted",
            evidence=[{**file, "kind": "Verified fact", "finding": "Verified", "reviewed": True}],
            causes=[
                {
                    "id": "cause-1",
                    "description": "Fixture RCA cause",
                    "evidence": file["id"],
                    "status": "Validated",
                }
            ],
            actions=[
                {
                    "id": "action-1",
                    "causeId": "cause-1",
                    "description": "Add release check",
                    "owner": "Quality",
                    "due": "2026-12-20",
                }
            ],
        ).model_dump(),
    )
    assert registered.status_code == 201
    data = registered.json()
    route = f"/api/v1/complaints/{data['id']}"
    data["status"] = "Awaiting approval"
    submitted = client.put(route, json={"expected_version": data["version"], "data": data})
    assert submitted.status_code == 200
    data = submitted.json()
    assert not data["effectiveness"]
    assert (
        client.put(
            route,
            json={"expected_version": data["version"], "data": {**data, "escape": "Changed RCA"}},
        ).status_code
        == 409
    )
    data["supplies"][0]["reference"] = "DISPATCH-PLANNED"
    pending_update = client.put(route, json={"expected_version": data["version"], "data": data})
    assert pending_update.status_code == 200
    assert pending_update.json()["status"] == "Awaiting approval"

    draft = {
        "expected_version": pending_update.json()["version"],
        "recipient": "quality@example.com",
        "subject": "Approved report",
        "message": "Please find the approved report attached.",
    }
    draft_route = route + "/report/outlook-draft"
    assert client.post(draft_route, json=draft).status_code == 403
    login(1)
    queue = client.get("/api/v1/workspace").json()["complaints"]
    assert pending_update.json() in queue
    assert client.get(route + "/report.pdf").content.startswith(b"%PDF")
    assert client.post(draft_route, json=draft).status_code == 409

    approved = client.post(
        route + "/review", json={"expected_version": draft["expected_version"], "action": "approve"}
    )
    assert approved.status_code == 200
    assert client.post(draft_route, json=draft).status_code == 409
    data = approved.json()
    assert (
        client.post(
            route + "/review", json={"expected_version": data["version"], "action": "close"}
        ).status_code
        == 422
    )

    login(2)
    data["effectiveness"] = "Check three consecutive supplies"
    data["supplies"][0].update(result="Satisfactory", evidence="Plant inspection passed")
    saved = client.put(route, json={"expected_version": data["version"], "data": data})
    assert saved.status_code == 200
    assert saved.json()["status"] == "Approved"
    assert saved.json()["approvedAt"] == data["approvedAt"]
    login(1)
    assert saved.json() in client.get("/api/v1/workspace").json()["complaints"]
    report = client.get(route + "/report.pdf")
    assert report.status_code == 200
    report_text = "\n".join(
        page.extract_text() for page in PdfReader(io.BytesIO(report.content)).pages
    )
    assert "Check three consecutive supplies" in report_text
    assert "Plant inspection passed" in report_text

    draft["expected_version"] = saved.json()["version"]
    assert client.post(draft_route, json={**draft, "recipient": "invalid"}).status_code == 422
    response = client.post(draft_route, json=draft)
    assert response.status_code == 200
    message = BytesParser(policy=policy.default).parsebytes(response.content)
    assert message["X-Unsent"] == "1"
    assert message["To"].addresses[0].addr_spec == draft["recipient"]
    assert message["Subject"] == draft["subject"]
    assert message.get_body().get_content().strip() == draft["message"]
    (attachment,) = message.iter_attachments()
    assert attachment.get_content_type() == "application/pdf"
    text = "\n".join(
        page.extract_text() for page in PdfReader(io.BytesIO(attachment.get_content())).pages
    )
    assert "Fixture RCA cause" in text
    assert "Approved | Valia | Case revision 1" in text
    assert "Plant inspection passed" in text

    login(0)
    assert client.post(draft_route, json=draft).status_code == 403
