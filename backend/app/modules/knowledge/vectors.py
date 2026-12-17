"""Semantic retrieval using Qdrant or the PostgreSQL local-demo store."""

import hashlib
from uuid import NAMESPACE_URL, uuid5

import httpx
from sqlalchemy import select

from app.core.config import settings
from app.modules.cases.models import Complaint, SourceFile
from app.modules.knowledge import local_vectors
from app.modules.knowledge.llm import embed
from app.modules.knowledge.parameters import normalized

TEST_APPROVAL_MARKER = "TEST-ONLY HISTORICAL RETRIEVAL APPROVAL:"


def collection():
    identity = f"{settings.embedding_model}:{settings.embedding_dimensions}"
    return (
        settings.qdrant_collection_prefix + "_" + hashlib.sha256(identity.encode()).hexdigest()[:16]
    )


def connection():
    return httpx.Client(
        base_url=settings.qdrant_url,
        headers={"api-key": settings.qdrant_api_key} if settings.qdrant_api_key else {},
        timeout=30,
        trust_env=False,
    )


def query(api, method, path, body=None):
    response = api.request(method, path, json=body)
    response.raise_for_status()
    return response.json().get("result")


def condition(key, value):
    return {"key": key, "match": {"value": value}}


def chunks(data):
    sections = [
        ("complaint", data.get("statement", "")),
        ("rca", data.get("occurrence", "") + "\n" + data.get("escape", "")),
        (
            "causes",
            "\n".join(
                c.get("description", "") + " Evidence: " + c.get("evidence", "")
                for c in data.get("causes", [])
                if c.get("status") == "Validated"
            ),
        ),
        (
            "capa",
            "\n".join(
                a.get("description", "") for a in data.get("actions", []) if a.get("included", True)
            ),
        ),
        (
            "reviewed_evidence",
            "\n".join(
                f"{e['id']} [{e['kind']}]: {e.get('finding', '')}"
                for e in data.get("evidence", [])
                if e.get("reviewed") and e.get("kind") in ("Verified fact", "Calculated finding")
            ),
        ),
        ("communication_context", data.get("approvedCommunicationContext", "")),
    ]
    result = []
    for label, text in sections:
        for start in range(0, len(text), 1400):
            part = text[start : start + 1600]
            if part.strip():
                result.append({"section": label, "offset": start, "text": part})
    return result


def index_case(db, case):
    if not case.eligible:
        return {"skipped": "NOT_ELIGIBLE"}
    version = case.version
    data = dict(case.data)
    source_refs = [{k: v for k, v in r.items() if k != "raw"} for r in data.get("sourceRefs", [])]
    # Newly registered cases have no imported-register sourceRefs. Preserve links to
    # their actual approved attachments as well as the legacy register locators.
    for ref in [*data.get("files", []), *data.get("evidence", [])]:
        source = db.get(SourceFile, ref["id"])
        if source and source.plant == case.plant:
            source_refs.append(
                {
                    "id": source.id,
                    "name": source.name,
                    "sha256": source.sha256,
                    "locators": [
                        s.get("locator", {}) for s in source.parsed.get("sections", [])[:60]
                    ],
                }
            )
    parts = chunks(data)
    test_approval = data.get("reviewComment", "").startswith(TEST_APPROVAL_MARKER)
    if test_approval:
        parts = [
            {
                **part,
                "text": "[TEST-ONLY approval; technical findings not independently "
                "validated; original source status: "
                + data.get("legacyStatus", "Unknown")
                + "]\n"
                + part["text"],
            }
            for part in parts
        ]
    vectors = embed(
        [
            f"Plant: {case.plant}; Customer: {data['customer']}; "
            f"Product: {data['product']}\n{p['text']}"
            for p in parts
        ]
    )
    points = [
        {
            "id": str(uuid5(NAMESPACE_URL, f"{case.id}:{version}:{i}")),
            "vector": vector,
            "payload": {
                **part,
                "complaint_id": case.id,
                "version": version,
                "plant": case.plant,
                "customer": data["customer"],
                "product": data["product"],
                "batch": data.get("batch", ""),
                "status": data["status"],
                "historical_test_approval": test_approval,
                "legacy_status": data.get("legacyStatus", ""),
                "source_refs": source_refs,
            },
        }
        for i, (part, vector) in enumerate(zip(parts, vectors, strict=True))
    ]
    if settings.vector_store == "postgres":
        local_vectors.upsert(db, collection(), points)
    else:
        with connection() as api:
            name = collection()
            base = "/collections/" + name
            if api.get(base).status_code == 404:
                query(
                    api,
                    "PUT",
                    base,
                    {"vectors": {"size": settings.embedding_dimensions, "distance": "Cosine"}},
                )
                for field in ("plant", "customer", "product", "batch", "status"):
                    query(
                        api,
                        "PUT",
                        base + "/index",
                        {"field_name": field, "field_schema": "keyword"},
                    )
            if points:
                query(api, "PUT", base + "/points?wait=true", {"points": points})
    db.expire(case)
    db.refresh(case)
    if case.version == version and case.eligible:
        case.indexed_version = version
        db.commit()
    return {"chunks": len(points), "version": version, "collection": collection()}


def retrieve(db, text, plant_scope, filters=None, exclude_id=None):
    vector = embed([text], query=True)[0]
    plants = ("Valia", "Taloja") if plant_scope == "both" else (plant_scope,)
    exact_filters = {
        key: value
        for key, value in (filters or {}).items()
        if key in ("customer", "product", "batch", "status") and value
    }
    if settings.vector_store == "postgres":
        hits = local_vectors.search(db, collection(), vector, exact_filters, plants=plants)
    else:
        must = [{"key": "plant", "match": {"any": list(plants)}}]
        must.extend(condition(key, value) for key, value in exact_filters.items())
        with connection() as api:
            base = "/collections/" + collection()
            if api.get(base).status_code == 404:
                return []
            hits = query(
                api,
                "POST",
                base + "/points/query",
                {"query": vector, "filter": {"must": must}, "limit": 30, "with_payload": True},
            )["points"]
    results = []
    seen = set()
    for hit in hits:
        payload = hit.get("payload") or {}
        case = db.get(Complaint, payload.get("complaint_id"))
        if (
            not case
            or case.id == exclude_id
            or not case.eligible
            or case.plant not in plants
            or case.plant != payload.get("plant")
            or case.version != payload.get("version")
            or case.indexed_version != case.version
        ):
            continue
        key = (case.id, payload.get("section"))
        if key in seen:
            continue
        seen.add(key)
        results.append({"id": str(hit["id"]), "score": hit["score"], **payload})
        if len(results) == 6:
            break
    return results


def retrieve_by_field(db, current, plant_scope, field, filters):
    def match_key(value):
        key = normalized(value or "")
        return key.removeprefix("apcotex") if field == "product" else key

    target = match_key(current.data.get(field))
    if not target or (field == "category" and target == "unclassified"):
        return []
    plants = ("Valia", "Taloja") if plant_scope == "both" else (plant_scope,)
    exact = {
        key: value
        for key, value in filters.items()
        if key in {"customer", "product", "batch", "status"} and key != field and value
    }
    candidates = db.scalars(
        select(Complaint)
        .where(
            Complaint.eligible.is_(True), Complaint.plant.in_(plants), Complaint.id != current.id
        )
        .order_by(Complaint.data["date"].as_string().desc(), Complaint.id)
    )
    results = []
    for case in candidates:
        data = case.data
        value = data.get(field)
        product = data.get("product")
        if field == "product" and match_key(product) in {"", "unspecifiedreviewsource", "na"}:
            # Some legacy registers put the grade before the slash in the batch field.
            grade, separator, _ = data.get("batch", "").partition("/")
            if separator and grade.strip().casefold().startswith("apcotex "):
                value = product = grade.strip()
        if (
            data.get("importExcludedReason")
            or match_key(value) != target
            or any(data.get(key) != value for key, value in exact.items())
        ):
            continue
        results.append(
            {
                "id": case.id,
                "complaint_id": case.id,
                "version": case.version,
                "plant": case.plant,
                "customer": data.get("customer"),
                "product": product,
                "batch": data.get("batch"),
                "category": data.get("category"),
                "status": data.get("status"),
                "section": "complaint",
                "text": data.get("statement"),
                "match_basis": field,
                "historical_test_approval": data.get("reviewComment", "").startswith(
                    TEST_APPROVAL_MARKER
                ),
                "legacy_status": data.get("legacyStatus", ""),
                "source_refs": [
                    {key: value for key, value in ref.items() if key != "raw"}
                    for ref in data.get("sourceRefs", [])
                ],
            }
        )
        if len(results) == 6:
            break
    return results


def retract(case_id):
    if settings.vector_store == "postgres":
        from app.db.session import session_factory

        with session_factory()() as db:
            local_vectors.retract(db, collection(), case_id)
        return
    with connection() as api:
        base = "/collections/" + collection()
        if api.get(base).status_code != 404:
            query(
                api,
                "POST",
                base + "/points/delete?wait=true",
                {"filter": {"must": [condition("complaint_id", case_id)]}},
            )
