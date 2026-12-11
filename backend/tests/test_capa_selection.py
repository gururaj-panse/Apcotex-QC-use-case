import io

import pytest
from pypdf import PdfReader
from test_auth import auth_client as shared_auth_client

from app.modules.cases.report_pdf import pdf_report
from app.modules.cases.schemas import CaseData
from app.modules.cases.workflow import closure_errors, submission_errors
from app.modules.knowledge.vectors import chunks

auth_client = shared_auth_client


def case():
    return CaseData(
        id="SYNTHETIC-CAPA-SELECTION",
        customer="Synthetic customer",
        date="2026-12-07",
        site="Valia",
        product="Synthetic product",
        statement="Synthetic selection test",
        causes=[{"id": "cause-1", "description": "Test cause"}],
        actions=[
            {
                "id": "keep",
                "description": "INCLUDED RELEASE TEST",
                "causeId": "cause-1",
                "owner": "Quality",
                "due": "2026-12-20",
                "verified": True,
                "proof": "Test evidence",
            },
            {
                "id": "remove",
                "description": "EXCLUDED RETAINED ACTION",
                "causeId": "",
                "included": False,
            },
        ],
    ).model_dump()


@pytest.mark.parametrize("include_annex", [False, True])
def test_pdf_selection_and_reinclusion(include_annex):
    data = case()
    retained = dict(data["actions"][1])
    text = "\n".join(
        page.extract_text()
        for page in PdfReader(io.BytesIO(pdf_report(data, include_annex=include_annex))).pages
    )
    assert "INCLUDED RELEASE TEST" in text
    assert "EXCLUDED RETAINED ACTION" not in text
    assert data["actions"][1] == retained
    data["actions"][1]["included"] = True
    text = "\n".join(
        page.extract_text()
        for page in PdfReader(io.BytesIO(pdf_report(data, include_annex=include_annex))).pages
    )
    assert "EXCLUDED RETAINED ACTION" in text


def test_workflow_checks_only_included_actions_and_requires_one():
    data = case()
    data["status"] = "Approved"
    assert (
        "Complete cause-linked actions, responsibilities and target dates"
        not in submission_errors(data)
    )
    assert "Verified implementation evidence required" not in closure_errors(data)
    data["actions"][0]["included"] = False
    assert "Complete cause-linked actions, responsibilities and target dates" in submission_errors(
        data
    )
    assert "Verified implementation evidence required" in closure_errors(data)


def test_excluded_actions_are_not_indexed_as_approved_capa():
    assert "EXCLUDED RETAINED ACTION" not in str(chunks(case()))


def test_legacy_actions_remain_included_and_exclusion_round_trips():
    data = CaseData.model_validate(case()).model_dump()
    assert data["actions"][0]["included"] is True
    assert data["actions"][1]["included"] is False


def test_saved_selection_controls_pdf_and_can_be_reversed(auth_client):
    client, _ = auth_client
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"username": "role2", "password": "Test-only-password-42"},
        ).status_code
        == 200
    )
    response = client.post("/api/v1/complaints", json=case())
    assert response.status_code == 201
    data = response.json()
    route = "/api/v1/complaints/" + data["id"]
    original = dict(data["actions"][1])
    for included in (True, False, True):
        data["actions"][1]["included"] = included
        response = client.put(route, json={"expected_version": data["version"], "data": data})
        assert response.status_code == 200
        data = response.json()
        assert data["actions"][1] == {**original, "included": included}
        pdf = client.get(route + "/report.pdf")
        assert pdf.status_code == 200
        text = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages)
        assert ("EXCLUDED RETAINED ACTION" in text) == included
