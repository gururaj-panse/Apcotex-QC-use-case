import io
from copy import deepcopy

from pypdf import PdfReader

from app.modules.cases.reports import pdf_report
from app.modules.cases.schemas import CaseData


def test_historical_pdf_uses_customer_batch_without_changing_record_identity():
    data = CaseData(
        id="HIST-fdcf069847f329f3a0a5",
        site="Taloja",
        customer="Example Customer",
        product="Example grade",
        batch="LOT-001",
        date="2026-12-03",
        statement="Report identity test.",
    ).model_dump()
    original = deepcopy(data)
    reader = PdfReader(io.BytesIO(pdf_report(data)))
    text = "\n".join(page.extract_text() for page in reader.pages)
    assert "HIST-" not in text
    assert "Example Customer" in text and "LOT-001" in text
    assert data == original
