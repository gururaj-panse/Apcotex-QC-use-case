"""Persistence, version checks and independent RBAC for automatic comparisons."""

from copy import deepcopy
from io import BytesIO
from uuid import uuid4

from openpyxl import Workbook
from sqlalchemy.orm import Session, sessionmaker
from test_auth import auth_client as shared_auth_client

from app.core.config import settings
from app.modules.cases.models import Complaint, RuntimeSettings, SourceFile
from app.modules.cases.schemas import CaseData
from app.modules.knowledge import api, worker
from app.modules.knowledge.complaint_workbook import workbook_evidence
from app.modules.knowledge.context import context_for

auth_client = shared_auth_client


def test_complaint_only_uses_registered_product_and_plant_reference(auth_client):
    _, engine = auth_client

    def tables(role, flow):
        return [
            {
                "sheet": f"{role} batch form",
                "rows": [
                    [None, "Name of the product:", None, None, "APCOTEX P 8815"],
                    [None, "Batch number and Date of Mfg.", None, None, role + "/12.06.2026"],
                ],
            },
            {
                "sheet": f"{role} batch flow rates",
                "rows": [
                    [None, None, "FLOW_STYR11_27"],
                    [None, None, "Feed"],
                    [None, None, "R1"],
                    [None, None, "kg/hr"],
                    ["Date", "Time"],
                    ["06/12/26", "12:00", flow],
                    ["06/12/26", "12:01", flow + 2],
                ],
            },
        ]

    with Session(engine) as db:
        complaint = SourceFile(
            id=str(uuid4()),
            plant="Taloja",
            name="complaint.xlsx",
            sha256="a" * 64,
            size=1,
            created_by="Test",
            parse_status="parsed",
            parsed={"tables": tables("Complaint", 10)},
        )
        reference = SourceFile(
            id=str(uuid4()),
            plant="Taloja",
            name="reference.xlsx",
            sha256="b" * 64,
            size=1,
            created_by="Test",
            parse_status="parsed",
            parsed={"tables": tables("OK", 6)},
        )
        db.add_all([complaint, reference])
        db.flush()
        db.add(
            RuntimeSettings(
                id="qc:Taloja:p8815", data={"source_id": reference.id, "sha256": reference.sha256}
            )
        )
        data = CaseData(
            id="REF-" + uuid4().hex,
            site="Taloja",
            customer="Test",
            product="APCOTEX P 8815",
            date="2026-12-11",
            statement="Test",
            evidence=[{"id": complaint.id, "name": complaint.name}],
        ).model_dump()
        case = Complaint(id=data["id"], plant="Taloja", data=data)
        db.add(case)
        db.commit()
        report = workbook_evidence(db, case)["reports"][0]
        row = next(r for r in report["rows"] if r["key"] == "dcs/flow_styr11_27")
        assert row["reference_basis"] == "stored_ok_batch"
        assert row["reference"]["mean"] == "7" and row["difference"] == "4"
        assert row["reference"]["source_id"] == reference.id
        assert reference.id in context_for(db, case, [])["allowed_reference_ids"]
        prompt = context_for(db, case, [])["numerical_findings"][0]
        assert prompt["rows"][0]["reference_basis"] == "stored_ok_batch"
        for role in ("OK", "Reference"):
            complaint.parsed = {"tables": [*tables("Complaint", 10), *tables(role, 20)]}
            report = workbook_evidence(db, case)["reports"][0]
            row = next(r for r in report["rows"] if r["key"] == "dcs/flow_styr11_27")
            assert row["reference_basis"] == "ok_batch"
            assert row["reference"]["mean"] == "21"
            assert row["difference"] == "-10"
            assert row["reference"]["source_id"] == complaint.id
            assert "registered_reference" not in report
        complaint.parsed = {"tables": tables("Complaint", 10)}
        changed = deepcopy(case.data)
        changed["product"] = "Other grade"
        case.data = changed
        row = workbook_evidence(db, case)["reports"][0]["rows"][0]
        assert row["reference"] is None


def test_automatic_comparison_api_persistence_permissions_and_versioning(auth_client):
    client, engine = auth_client

    def login(role):
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"username": f"role{role}", "password": "Test-only-password-42"},
            ).status_code
            == 200
        )

    ids = [str(uuid4()), str(uuid4())]
    with Session(engine) as db:
        for source_id, values in zip(ids, ([700, 720, 740], [480, 500, 520]), strict=True):
            db.add(
                SourceFile(
                    id=source_id,
                    name=source_id + ".csv",
                    plant="Valia",
                    sha256="a" * 64,
                    size=30,
                    created_by="Test",
                    parse_status="parsed",
                    parsed={
                        "tables": [
                            {"sheet": "CSV", "rows": [["Viscosity (cP)"], *[[v] for v in values]]}
                        ]
                    },
                )
            )
        db.commit()
    login(2)
    data = CaseData(
        id="AUTO-" + uuid4().hex,
        site="Valia",
        date="2026-12-02",
        customer="Synthetic automatic comparison test",
        product="Test grade",
        statement="Synthetic test only",
        evidence=[{"id": i, "name": i + ".csv"} for i in ids],
    ).model_dump()
    assert client.post("/api/v1/complaints", json=data).status_code == 201
    endpoint = f"/api/v1/complaints/{data['id']}/compare/automatic"
    body = {"expected_version": 1, "complaint_source": ids[0], "reference_source": ids[1]}
    response = client.post(endpoint, json=body)
    assert (
        response.status_code == 200 and response.json()["rows"][0]["percent_difference"] == "44.00"
    )
    assert client.post(endpoint, json=body).status_code == 409
    body["expected_version"] = 2
    assert client.post(endpoint, json=body).status_code == 200
    with Session(engine) as db:
        case = db.get(Complaint, data["id"])
        assert case.version == 2 and len(case.data["numericFindings"]) == 1
        assert context_for(db, case, [])["numerical_findings"][0]["rows"][0]["difference"] == "220"
        assert set(ids) <= set(context_for(db, case, [])["allowed_reference_ids"])
        db.get(SourceFile, ids[0]).parsed = {
            "tables": [
                {"sheet": "CSV", "rows": [["Batch", "Viscosity (cP)"], ["A", 720], ["B", 100]]}
            ]
        }
        db.commit()
    needed = client.post(endpoint, json=body)
    assert needed.status_code == 200 and needed.json()["selection_needed"] is True
    with Session(engine) as db:
        assert db.get(Complaint, data["id"]).version == 2
        db.get(SourceFile, ids[1]).plant = "Taloja"
        db.commit()
    assert client.post(endpoint, json=body).status_code == 404
    for role in (0, 1):
        login(role)
        assert client.post(endpoint, json=body).status_code == 403
    client.post("/api/v1/auth/logout")
    assert client.post(endpoint, json=body).status_code == 401


def test_uploaded_workbook_is_compared_and_included_in_generation(
    auth_client, monkeypatch, tmp_path
):
    client, engine = auth_client
    monkeypatch.setattr(settings, "storage_root", tmp_path)
    monkeypatch.setattr(worker, "session_factory", lambda: sessionmaker(engine))
    monkeypatch.setattr(settings, "openai_api_key", "TEST_ONLY_NOT_A_REAL_KEY")
    monkeypatch.setattr(api, "retrieve", lambda *args: [])
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"username": "role2", "password": "Test-only-password-42"},
        ).status_code
        == 200
    )

    workbook = Workbook()
    workbook.active.title = "Summary"
    for role, batch, ph, flow in (("Complaint", "101", 9.1, 6), ("OK", "102", 8.78, 8)):
        form = workbook.create_sheet(f"{role} batch form")
        form.append([None, "Batch number and Date of Mfg.", None, None, f"{batch}/05.12.2026"])
        form.append([None, "Production", None, None, "Details"])
        form.append([None, "Name of the person done packing", None, None, "QC review"])
        for stage in ["Batch results at the time of dispatch", "Counter sample results"]:
            form.append([None, stage, None, None, "Parameters", None, None, "Specs", "Results"])
            form.append([None, None, None, None, "pH @25°C", None, None, "6.5 ± 0.5", 6.3])
        if role == "Complaint":
            form.append(
                [
                    None,
                    "Customer returned sample results",
                    None,
                    None,
                    "Parameters",
                    None,
                    None,
                    "Specs",
                    "Results",
                ]
            )
            form.append([None, None, None, None, "pH @25°C", None, None, "6.5 ± 0.5", 5.9])
        process = workbook.create_sheet(f"{role} bt processing details")
        process.append(["Batch details", None, None, "Aq.charge results", "Emulsifier results"])
        process.append(
            [
                "Date",
                "Batch No",
                "Batch Code",
                "pH\n9.10 ± 1.0",
                "pH\n2.5 ± 0.5",
                "Strength (%)\n4.50",
                "Particle size nm\n140–160",
            ]
        )
        complaint = role == "Complaint"
        process.append(
            [
                "05.12.2026",
                1,
                batch,
                ph,
                2.9,
                4.3 if complaint else None,
                150 if complaint else None,
            ]
        )
        dcs = workbook.create_sheet(f"{role} batch flow rates")
        dcs.append([None, None, "FLOW_STYR11_27"])
        dcs.append([None, None, "STY feed"])
        dcs.append([None, None, "R1"])
        dcs.append([None, None, None])
        dcs.append(["Date", "Time"])
        dcs.append(["12/05/26", "00:00:00", 0])
        dcs.append(["12/05/26", "00:01:00", flow])
    content = BytesIO()
    workbook.save(content)
    source_id = str(uuid4())
    uploaded = client.put(
        f"/api/v1/files/{source_id}?plant=Taloja",
        files={"file": ("batch-evidence.xlsx", content.getvalue())},
    )
    assert uploaded.status_code == 200
    case_data = CaseData(
        id="WORKBOOK-" + uuid4().hex,
        site="Taloja",
        customer="Synthetic workbook test",
        product="Test grade",
        date="2026-12-05",
        statement="Test complaint",
        summaryReviewed=True,
        causes=[{"id": "cause", "description": "Test hypothesis", "status": "Hypothesis"}],
    ).model_dump()
    created = client.post("/api/v1/complaints", json=case_data)
    assert created.status_code == 201
    case_data = created.json()
    base = f"/api/v1/complaints/{case_data['id']}"
    endpoint = f"{base}/compare/workbooks"
    assert client.get(endpoint).json() == {
        "reports": [],
        "pending": [],
        "failed": [],
        "unrecognized": [],
    }
    case_data["evidence"] = [uploaded.json()]
    saved = client.put(base, json={"expected_version": case_data["version"], "data": case_data})
    assert saved.status_code == 200
    assert client.get(endpoint).json()["pending"] == ["batch-evidence.xlsx"]

    assert worker.run_one()
    result = client.get(endpoint).json()
    assert result["pending"] == [] and len(result["reports"]) == 1
    report = result["reports"][0]
    assert report["selected_batches"] == {"complaint": "101", "reference": "102"}
    rows = {r["key"]: r for r in report["rows"]}
    assert rows["dcs/flow_styr11_27"]["difference"] == "-1"
    assert rows["dcs/flow_styr11_27"]["section"] == "dcs"
    assert rows["dcs/flow_styr11_27"]["reference_basis"] == "ok_batch"
    assert rows["dcs/flow_styr11_27"]["complaint"]["count"] == 2
    assert rows["dcs/flow_styr11_27"]["complaint"]["locators"][0] == {"row": 6, "column": 3}
    aqua = rows["process/aqchargeresults/1/ph"]
    assert aqua["difference"] == "0.32" and aqua["percent_difference"] is None
    assert aqua["section"] == "batch_processing" and aqua["reference_basis"] == "ok_batch"
    assert aqua["complaint"]["specification"]["lower"] == "8.10"
    assert rows["process/emulsifierresults/1/ph"]["difference"] == "0.0"
    returned = rows["qc/returnedsample/ph25c"]
    assert returned["reference"] is None and returned["status"] == "Compared"
    assert returned["reference_basis"] == "workbook_specification"
    assert returned["reference_specification"]["status"] == "Outside specification"
    strength = rows["process/emulsifierresults/1/strength"]
    assert strength["reference_specification"]["status"] == "Different from reference value"
    assert strength["difference"] == "-0.20"
    size = rows["process/emulsifierresults/1/particlesizenm"]
    assert size["reference_specification"]["status"] == "Within specification"
    assert not any("packing" in row["parameter"] for row in rows.values())

    def provider(task, context, schema, model):
        assert task == "capa"
        comparison = context["numerical_findings"][0]
        assert len(comparison["rows"]) == len(rows)
        assert comparison["sources"][0]["source_id"] == source_id
        assert {row["section"] for row in comparison["rows"]} == {"dcs", "batch_processing"}
        assert source_id in context["allowed_reference_ids"]
        assert any(
            row["parameter"] == "FLOW_STYR11_27" and row["difference"] == "-1"
            for row in comparison["rows"]
        )
        assert any(
            row.get("reference_specification", {}).get("status") == "Outside specification"
            for row in comparison["rows"]
        )
        return {
            "actions": [{"description": "Verify conditions", "owner": "QC", "due": ""}],
            "preventive": "",
            "effectiveness": "",
        }, {}

    monkeypatch.setattr(api, "generate", provider)
    generated = client.post(
        f"{base}/generate/capa",
        json={"expected_version": saved.json()["version"]},
    )
    assert generated.status_code == 200
