"""Vector persistence, plant isolation, versions and revocation for both stores."""

from uuid import uuid4

import httpx
import pytest
from sqlalchemy import delete
from sqlalchemy.orm import Session, sessionmaker
from test_auth import auth_client as shared_auth_client

from app.core.config import settings
from app.modules.cases.models import Complaint, VectorPoint
from app.modules.cases.schemas import CaseData
from app.modules.knowledge import vectors

auth_client = shared_auth_client


@pytest.mark.parametrize("store", ["postgres", "qdrant"])
def test_vector_plant_filter_versions_and_revocation(auth_client, monkeypatch, store):
    monkeypatch.setattr(settings, "vector_store", store)
    if store == "qdrant":
        try:
            response = httpx.get(settings.qdrant_url + "/healthz", timeout=3, trust_env=False)
            response.raise_for_status()
        except httpx.HTTPError:
            pytest.skip("Qdrant not running; optional for the local demo")
    client, engine = auth_client
    monkeypatch.setattr("app.db.session.session_factory", lambda: sessionmaker(engine))
    collection = "test_apcotex_" + uuid4().hex
    monkeypatch.setattr(vectors, "collection", lambda: collection)
    monkeypatch.setattr(settings, "embedding_dimensions", 2)
    monkeypatch.setattr(vectors, "embed", lambda texts, query=False: [[1.0, 0.0] for _ in texts])
    ids = []
    try:
        with Session(engine) as db:
            for plant in ("Valia", "Taloja"):
                data = CaseData(
                    id="VECTOR-" + uuid4().hex,
                    site=plant,
                    customer="Synthetic vector test",
                    product="Test grade",
                    category="Application performance",
                    date="2026-12-01",
                    statement="Synthetic approved complaint",
                    status="Approved",
                ).model_dump()
                if plant == "Valia":
                    data["reviewComment"] = vectors.TEST_APPROVAL_MARKER + " Explicit test fixture"
                    data["legacyStatus"] = "Open"
                case = Complaint(id=data["id"], plant=plant, data=data, eligible=True)
                db.add(case)
                db.commit()
                ids.append(case.id)
                assert vectors.index_case(db, case)["chunks"] == 1
            hits = vectors.retrieve(db, "test", "Valia", {"customer": "Synthetic vector test"})
            assert len(hits) == 1 and hits[0]["complaint_id"] == ids[0]
            assert hits[0]["historical_test_approval"] is True
            assert hits[0]["legacy_status"] == "Open"
            assert "TEST-ONLY approval" in hits[0]["text"]
            assert vectors.retrieve(db, "test", "Valia", {"product": "Other product"}) == []
            assert vectors.retrieve(db, "test", "Valia", exclude_id=ids[0]) == []
            assert {h["complaint_id"] for h in vectors.retrieve(db, "test", "both")} == set(ids)
            assert [h["complaint_id"] for h in vectors.retrieve(db, "test", "Taloja")] == ids[1:]
            assert vectors.retrieve(db, "test", "both", {"product": "Other product"}) == []
            case = db.get(Complaint, ids[0])
            case.version += 1
            db.commit()
            assert vectors.retrieve(db, "test", "Valia") == []
            vectors.index_case(db, case)
            assert len(vectors.retrieve(db, "test", "Valia")) == 1
            case.eligible = False
            db.commit()
            # PostgreSQL eligibility blocks stale vectors before asynchronous deletion.
            assert vectors.retrieve(db, "test", "Valia") == []
            vectors.retract(case.id)
            assert len(vectors.retrieve(db, "test", "Taloja")) == 1
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"username": "role2", "password": "Test-only-password-42"},
            ).status_code
            == 200
        )
        route = f"/api/v1/complaints/{ids[0]}/retrieve"
        assert client.post(route, json={}).json() == []
        for scope in ("Taloja", "both"):
            result = client.post(route, json={"plant_scope": scope})
            assert result.status_code == 200
            assert [hit["complaint_id"] for hit in result.json()] == ids[1:]
        assert client.post(route, json={"plant_scope": "unknown"}).status_code == 422
        for basis in ("customer", "product", "category"):
            result = client.post(route, json={"plant_scope": "both", "basis": basis})
            assert result.status_code == 200
            [match] = result.json()
            assert match["complaint_id"] == ids[1]
            assert match["match_basis"] == basis and "score" not in match
    finally:
        if store == "qdrant":
            with vectors.connection() as api:
                api.delete("/collections/" + collection).raise_for_status()
        else:
            with Session(engine) as db:
                db.execute(delete(VectorPoint).where(VectorPoint.collection == collection))
                db.commit()


def test_local_cosine_ranking_persists_and_isolates_collections(auth_client):
    from app.modules.knowledge.local_vectors import search, upsert

    _, engine = auth_client
    name = "test_" + uuid4().hex
    points = [
        {
            "id": str(uuid4()),
            "vector": vector,
            "payload": {"complaint_id": "synthetic", "plant": plant},
        }
        for vector, plant in [([0, 2], "Valia"), ([10, 0], "Valia"), ([-1, 0], "Taloja")]
    ]
    try:
        with Session(engine) as db:
            upsert(db, name, points)
        with Session(engine) as db:
            hits = search(db, name, [2, 0], {"plant": "Valia"})
            assert [hit["id"] for hit in hits] == [points[1]["id"], points[0]["id"]]
            assert [hit["score"] for hit in hits] == [1.0, 0.0]
            assert search(db, name + "_other", [2, 0], {}) == []
            assert search(db, name, [2, 0], {"plant": "Taloja"})[0]["score"] == -1.0
            points[1]["vector"] = [0, 3]
            upsert(db, name, [points[1]])
            assert all(hit["score"] == 0.0 for hit in search(db, name, [2, 0], {"plant": "Valia"}))
    finally:
        with Session(engine) as db:
            db.execute(delete(VectorPoint).where(VectorPoint.collection == name))
            db.commit()
