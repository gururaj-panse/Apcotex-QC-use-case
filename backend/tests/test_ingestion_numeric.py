"""Read-only parsing, idempotent ingestion and deterministic comparison coverage."""

import io
from uuid import uuid4

import openpyxl
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_auth import auth_client as shared_auth_client

from app.core.config import settings
from app.modules.cases.models import Complaint, SourceFile
from app.modules.cases.schemas import NumericComparison
from app.modules.knowledge.ingestion import ingest_file
from app.modules.knowledge.numerical import compare
from app.modules.knowledge.storage import file_path, save_source

auth_client = shared_auth_client


def test_register_ingestion_preserves_original_and_requires_validation(
    auth_client, monkeypatch, tmp_path
):
    client, engine = auth_client
    monkeypatch.setattr(settings, "storage_root", tmp_path)
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "All complaints"
    sheet.append(
        [
            "CCR No",
            "Name of the Customer",
            "Date of receipt",
            "Customer feedback",
            "Status",
            "Qty MT",
            "Analysis Investigation",
            "Lot No",
        ]
    )
    sheet.append(
        [
            uuid4().hex,
            "Synthetic ingestion customer",
            "01.12.2026",
            "Test defect",
            "Closed",
            1.25,
            "Reported source RCA; unverified",
            "TEST-LOT",
        ]
    )
    stream = io.BytesIO()
    book.save(stream)
    original = stream.getvalue()
    with Session(engine) as db:
        source = save_source(db, "test-register.xlsx", original, "Valia", "Test", queue=False)
        db.commit()
        first = ingest_file(db, source)
        assert first["created"] == 1 and first["register_rows"] == 1
        second = ingest_file(db, source)
        assert second["created"] == 0 and second["duplicate_rows"] == 1
        case = next(
            c
            for c in db.scalars(select(Complaint))
            if any(r["id"] == source.id for r in c.data.get("sourceRefs", []))
        )
        assert case.eligible is False and case.data["causes"][0]["status"] == "Hypothesis"
        assert case.data["quantity"] == "1250.00" and case.data["date"] == "2026-12-01"
        assert case.data["sourceRefs"][0]["row"] == 2
        assert file_path(source.sha256).read_bytes() == original
        case_id, version = case.id, case.version
    client.post(
        "/api/v1/auth/login",
        json={"username": "role1", "password": "Test-only-password-42"},
    )
    route = f"/api/v1/complaints/{case_id}/review"
    assert (
        client.post(
            route,
            json={
                "expected_version": version,
                "action": "validate_history",
                "comment": "Test rationale",
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            route,
            json={
                "expected_version": version,
                "action": "validate_history",
                "attest": True,
                "comment": "Synthetic manager source validation for testing",
            },
        ).status_code
        == 200
    )
    with Session(engine) as db:
        assert db.get(Complaint, case_id).eligible is True


def test_decimal_comparison_source_association_and_plant_guard(auth_client):
    _, engine = auth_client
    with Session(engine) as db:
        sources = []
        for values in ([0.2, 0.4, None], [0.1, 0.1, "missing"]):
            source = SourceFile(
                id=str(uuid4()),
                name="test.csv",
                plant="Valia",
                sha256="a" * 64,
                size=10,
                created_by="Test",
                parsed={"tables": [{"sheet": "CSV", "rows": [[v] for v in values]}]},
            )
            db.add(source)
            sources.append(source)
        db.flush()
        case = Complaint(
            id="NUM-" + uuid4().hex, plant="Valia", data={"files": [{"id": s.id} for s in sources]}
        )
        request = NumericComparison(
            complaint_source=sources[0].id,
            reference_source=sources[1].id,
            sheet="CSV",
            reference_sheet="CSV",
            column=0,
            start_row=1,
            end_row=3,
            unit="test-unit",
        )
        result = compare(db, case, request)
        assert result["delta"] == "0.2" and result["percent_delta"] == "200"
        assert result["sources"][0]["missing_rows"] == [3]
        sources[1].parsed = {"tables": [{"sheet": "CSV", "rows": [[0], [0]]}]}
        assert compare(db, case, request)["percent_delta"] is None
        sources[1].plant = "Taloja"
        with pytest.raises(HTTPException) as error:
            compare(db, case, request)
        assert error.value.status_code == 404
