import io
from copy import deepcopy

from pypdf import PdfReader

from app.modules.cases.report_pdf import pdf_report
from app.modules.cases.schemas import CaseData


def fishbone_case(count=2, long=False):
    return CaseData(
        id="SYNTHETIC-FISHBONE",
        site="Valia",
        customer="Synthetic customer",
        product="Test grade",
        date="2026-12-07",
        statement="Synthetic defect",
        causes=[
            {
                "id": f"cause-{i}",
                "description": f"Recorded cause {i + 1}: "
                + ("Review transport controls and test evidence. " * (24 if long else 1)),
                "status": ["Validated", "Hypothesis", "Eliminated"][i % 3],
                "outflow": f"Recorded outflow {i + 1}",
            }
            for i in range(count)
        ],
    ).model_dump()


def test_report_includes_fishbone_and_retains_full_cause_details():
    data = fishbone_case()
    original = deepcopy(data)
    pages = PdfReader(io.BytesIO(pdf_report(data))).pages
    text = "\n".join(page.extract_text() for page in pages)
    assert "Reported defect" in text and "Customer observation" in text
    assert "Cause 1:" in text and "Cause 2:" in text
    for cause in data["causes"]:
        assert cause["description"] in text
        assert cause["outflow"] in text
        assert cause["status"] in text
    assert data == original


def test_long_reports_keep_all_causes_and_paginate_the_diagram():
    data = fishbone_case(8, long=True)
    pages = PdfReader(io.BytesIO(pdf_report(data))).pages
    text = "\n".join(page.extract_text() for page in pages)
    assert len(pages) > 2
    assert text.count("Reported defect") == 1
    assert "first six causes" in text
    for i in range(8):
        assert f"Recorded cause {i + 1}:" in text
        assert f"Recorded outflow {i + 1}" in text
    assert all("MKF3/R01" in page.extract_text() for page in pages)


def test_empty_rca_does_not_invent_a_fishbone():
    text = "\n".join(
        p.extract_text() for p in PdfReader(io.BytesIO(pdf_report(fishbone_case(0)))).pages
    )
    assert "Reported defect" not in text
