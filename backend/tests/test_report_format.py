import io
from copy import deepcopy

from pypdf import PdfReader
from test_auth import auth_client as shared_auth_client

from app.modules.cases.report_content import form_date, investigation_sections, signatures
from app.modules.cases.report_pdf import pdf_report
from app.modules.cases.schemas import CaseData

auth_client = shared_auth_client


def case():
    return CaseData(
        id="REPORT-TEST",
        site="Taloja",
        customer="Test Customer",
        product="Test Grade",
        date="2026-12-03",
        batch="TEST-LOT",
        statement="Synthetic layout test.",
        other="Customer-only information",
        occurrence="Probable filling hold-up.",
        escape="Restart check did not cover the downstream section.",
        whys=["Reviewed investigation chain."] * 5,
        notes="Investigator note.\nGenerated analysis (draft): Reviewed laboratory findings."
        "\nProposed preliminary corrections: Hold material pending QA disposition."
        "\nInvestigation recommendations:\nVerify installed-line drainage.",
        generationRefs=["LOCAL-GENERATION-REFERENCE"],
    ).model_dump()


def test_reference_form_has_two_parts_repeated_metadata_and_no_default_annex():
    data = case()
    original = deepcopy(data)
    reader = PdfReader(io.BytesIO(pdf_report(data)))
    assert len(reader.pages) == 2
    for page in reader.pages:
        text = page.extract_text()
        assert "MKF3/R01" in text and "REVIEW DATE" in text
        assert "QUALITY, ENVIRONMENT" in text and "CORRECTIVE ACTION REPORT" in text
        assert round(float(page.mediabox.width)) == 595
    first, second = [p.extract_text() for p in reader.pages]
    assert "Complaint Received By" in first and "Date of Complaint" in first
    assert "CAUSE OF DEFECT" in first and "OUTFLOW CAUSE" in first
    assert "Short listed causes" in second and "TARGET DATE" in second
    assert "CAPA Prepared By:" in second and "Reviewed and approved By:" in second
    assert "Customer-only information" not in second
    assert "INTERNAL TRACEABILITY ANNEX" not in first + second
    assert "LOCAL-GENERATION-REFERENCE" not in first + second
    assert data == original


def test_annex_is_explicit_and_retains_internal_traceability():
    reader = PdfReader(io.BytesIO(pdf_report(case(), include_annex=True)))
    text = "\n".join(p.extract_text() for p in reader.pages)
    assert "INTERNAL TRACEABILITY ANNEX" in text
    assert "LOCAL-GENERATION-REFERENCE" in text


def test_only_latest_generated_analysis_is_used_without_repeating_old_drafts():
    data = case()
    data["notes"] += (
        "\nGenerated analysis (draft): Latest reviewed findings."
        "\nProposed preliminary corrections: Latest containment."
        "\nInvestigation recommendations:\nLatest verification."
    )
    analysis, preliminary = investigation_sections(data)
    assert "Investigator note." in analysis and "Latest reviewed findings." in analysis
    assert "Reviewed laboratory findings." not in analysis
    assert preliminary == "Latest containment."
    assert investigation_sections({"notes": "Human observations only"}) == (
        "Human observations only",
        "Not recorded",
    )


def test_signatures_require_current_revision_approval_and_use_local_dates():
    data = case()
    data.update(
        status="Returned",
        approvedAt="2026-12-02T22:00:00Z",
        approvedRevision=1,
        revision=2,
        activity=[{"actor": "manager", "text": "Manager decision: approve"}],
    )
    assert signatures(data)[1][1:] == ["Pending", "Date :", "Pending"]
    data.update(status="Approved", approvedRevision=2)
    assert signatures(data)[1][1:] == ["manager", "Date :", "03/12/2026"]
    assert form_date("2026-12-03") == "03/12/2026"


def test_report_route_allows_admin_and_manager_and_denies_officer(auth_client):
    client, _ = auth_client
    credentials = {"username": "role2", "password": "Test-only-password-42"}
    assert client.post("/api/v1/auth/login", json=credentials).status_code == 200
    created = client.post("/api/v1/complaints", json=case())
    assert created.status_code == 201
    route = "/api/v1/complaints/REPORT-TEST/report.pdf"
    assert client.get(route).status_code == 403
    assert client.get(route + "?include_annex=true").status_code == 403
    for i in range(2):
        client.post("/api/v1/auth/login", json={**credentials, "username": f"role{i}"})
        response = client.get(route)
        assert response.status_code == 200 and response.content.startswith(b"%PDF")
        assert "INTERNAL TRACEABILITY ANNEX" not in "".join(
            p.extract_text() for p in PdfReader(io.BytesIO(response.content)).pages
        )
    extended = client.get(route + "?include_annex=true")
    assert "INTERNAL TRACEABILITY ANNEX" in "".join(
        p.extract_text() for p in PdfReader(io.BytesIO(extended.content)).pages
    )
    client.post("/api/v1/auth/logout")
    assert client.get(route).status_code == 401
