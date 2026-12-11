"""Provider contract tests use explicit fakes; these do not verify live OpenAI execution."""

from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session
from test_auth import auth_client as shared_auth_client

from app.core.config import settings
from app.modules.cases.models import Generation
from app.modules.cases.schemas import CaseData
from app.modules.knowledge import api

auth_client = shared_auth_client


def test_separate_rca_capa_calls_context_and_draft_persistence(auth_client, monkeypatch):
    client, engine = auth_client
    client.post(
        "/api/v1/auth/login",
        json={"username": "role2", "password": "Test-only-password-42"},
    )
    monkeypatch.setattr(settings, "openai_api_key", "TEST_ONLY_NOT_A_REAL_KEY")
    monkeypatch.setattr(settings, "openai_model", "test-only-model")
    monkeypatch.setattr(
        api, "retrieve", lambda db, text, scope, *args: [{"id": "history-test", "plant": scope}]
    )
    calls = []

    def fake_provider(task, context, schema, model):
        calls.append(task)
        assert context["complaint"]["site"] == "Valia"
        assert context["historical_analogies"][0]["id"] == "history-test"
        assert model == "test-only-model"
        if task == "rca":
            output = {
                "analysis": "Synthetic test analysis",
                "preliminary": "Test containment proposal",
                "causes": [
                    {
                        "group": "Machine",
                        "description": "Test hypothesis",
                        "outflow": "Test control gap",
                        "evidence_refs": ["history-test"],
                        "verification_test": "Perform a current-case test",
                    }
                ],
                "whys": ["Unverified test why"] * 5,
                "occurrence": "Test hypothesis only",
                "escape": "Test escape hypothesis",
                "recommendations": ["Gather current QC evidence"],
                "assessment": {
                    "status": "Insufficient evidence",
                    "probable_cause": "Test hypothesis only; further evidence needed",
                    "supporting_findings": [],
                    "evidence_refs": ["history-test"],
                    "confidence": "Low",
                    "confidence_basis": "Only a historical analogy",
                    "missing_evidence": ["Current-case controlled test"],
                },
            }
        else:
            output = {
                "actions": [
                    {
                        "description": "Synthetic proposed action",
                        "owner": "Proposed quality owner",
                        "due": "",
                    }
                ],
                "preventive": "Synthetic prevention proposal",
                "effectiveness": "Confirm using current measurements",
            }
        return schema.model_validate(output).model_dump(), {"total_token_count": 100}

    monkeypatch.setattr(api, "generate", fake_provider)
    case = CaseData(
        id="GEN-" + uuid4().hex,
        site="Valia",
        customer="Synthetic generation test",
        product="Test grade",
        date="2026-12-01",
        statement="Test complaint",
        summaryReviewed=True,
    ).model_dump()
    case = client.post("/api/v1/complaints", json=case).json()
    base = "/api/v1/complaints/" + case["id"]
    result = client.post(
        base + "/generate/rca", json={"expected_version": case["version"], "plant_scope": "Taloja"}
    )
    assert result.status_code == 200
    case = result.json()["complaint"]
    assert result.json()["context_coverage"] == []
    assert result.json()["retrieved"] == [{"id": "history-test", "plant": "Taloja"}]
    assert case["status"] == "Investigation" and case["causes"][0]["status"] == "Hypothesis"
    assert "Gather current QC evidence" in case["notes"]
    assert case["occurrence"] == "Test hypothesis only"
    assert case["rcaAssessment"]["status"] == "Insufficient evidence"
    result = client.post(base + "/generate/capa", json={"expected_version": case["version"]})
    assert result.status_code == 200 and calls == ["rca", "capa"]
    case = result.json()["complaint"]
    assert case["actions"][0]["verified"] is False
    assert case["actions"][0]["causeId"] == case["causes"][0]["id"]
    assert case["actions"][0]["due"] == ""
    assert client.post(base + "/generate/rca", json={"expected_version": 1}).status_code == 409
    with Session(engine) as db:
        runs = list(db.scalars(select(Generation).where(Generation.complaint_id == case["id"])))
        assert len(runs) == 2
        assert all(r.context_hash and r.context and r.result for r in runs)
        rca = next(r for r in runs if r.task == "rca")
        assert rca.context["historical_plant_scope"] == "Taloja"
        assert rca.context["historical_analogies"][0]["plant"] == "Taloja"
        capa = next(r for r in runs if r.task == "capa")
        assert capa.context["historical_plant_scope"] == "Valia"
        assert capa.context["complaint"]["rcaAssessment"] == case["rcaAssessment"]

    def invalid_citation(*args):
        output, usage = fake_provider(*args)
        output["assessment"]["evidence_refs"] = ["invented-source"]
        return output, usage

    monkeypatch.setattr(api, "generate", invalid_citation)
    assert (
        client.post(base + "/generate/rca", json={"expected_version": case["version"]}).status_code
        == 502
    )
    current = next(
        c for c in client.get("/api/v1/workspace").json()["complaints"] if c["id"] == case["id"]
    )
    assert current["version"] == case["version"] and current["occurrence"] == case["occurrence"]

    def failed_provider(*args):
        raise TimeoutError("TEST_ONLY_FAILURE")

    monkeypatch.setattr(api, "generate", failed_provider)
    failed = client.post(base + "/generate/rca", json={"expected_version": case["version"]})
    assert failed.status_code == 502
    after = client.get("/api/v1/workspace").json()["complaints"]
    assert next(c for c in after if c["id"] == case["id"])["version"] == case["version"]


def test_capa_uses_selected_cause_and_preserves_other_actions(auth_client, monkeypatch):
    client, _ = auth_client
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"username": "role2", "password": "Test-only-password-42"},
        ).status_code
        == 200
    )
    monkeypatch.setattr(settings, "openai_api_key", "TEST_ONLY_NOT_A_REAL_KEY")
    monkeypatch.setattr(api, "retrieve", lambda *args: [])

    def fake_capa(task, context, schema, model):
        assert task == "capa"
        assert [cause["id"] for cause in context["complaint"]["causes"]] == ["chosen"]
        return schema.model_validate(
            {
                "actions": [{"description": "Inspect after the hold", "owner": "QC", "due": ""}],
                "preventive": "New proposal",
                "effectiveness": "Compare the next supplies",
            }
        ).model_dump(), {}

    monkeypatch.setattr(api, "generate", fake_capa)
    case = CaseData(
        id="CAPA-" + uuid4().hex,
        site="Taloja",
        customer="Synthetic CAPA test",
        product="Test grade",
        date="2026-12-09",
        statement="Synthetic complaint",
        summaryReviewed=True,
        causes=[
            {"id": "other", "description": "Other cause"},
            {"id": "eliminated", "description": "Ruled out", "status": "Eliminated"},
            {"id": "chosen", "description": "Missing inspection", "status": "Validated"},
        ],
        preventive="Officer's existing prevention plan",
        actions=[
            {"id": "keep", "description": "Existing action for another cause", "causeId": "other"},
            {"id": "replace", "description": "Old draft for selected cause", "causeId": "chosen"},
        ],
    ).model_dump()
    created = client.post("/api/v1/complaints", json=case)
    assert created.status_code == 201
    case = created.json()
    url = f"/api/v1/complaints/{case['id']}/generate/capa"
    body = {"expected_version": case["version"]}
    assert client.post(url, json=body).status_code == 422
    assert client.post(url, json={**body, "cause_id": "eliminated"}).status_code == 422
    result = client.post(url, json={**body, "cause_id": "chosen"})
    assert result.status_code == 200
    saved = result.json()["complaint"]
    assert saved["actions"][0] == case["actions"][0]
    assert [(a["causeId"], a["description"]) for a in saved["actions"][1:]] == [
        ("chosen", "Inspect after the hold")
    ]
    assert saved["preventive"] == case["preventive"]
    assert saved["causes"] == case["causes"]
