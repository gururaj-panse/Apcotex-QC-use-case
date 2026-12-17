"""Persistent demo vectors in PostgreSQL, without a separate vector server."""

import json
import math

from sqlalchemy import delete, select, text

from app.modules.cases.models import VectorPoint


def upsert(db, collection, points):
    for point in points:
        db.merge(
            VectorPoint(
                collection=collection,
                id=str(point["id"]),
                complaint_id=point["payload"]["complaint_id"],
                vector=point["vector"],
                payload=point["payload"],
            )
        )
    db.commit()


def search(db, collection, vector, filters, limit=30, *, plants=None):
    if db.get_bind().dialect.name == "postgresql" and db.scalar(
        text("SELECT to_regtype('vector') IS NOT NULL")
    ):
        rows = db.execute(
            text("""
                SELECT id, payload, COALESCE(NULLIF(
                    1 - (CAST(CAST(vector AS text) AS vector) <=> CAST(:embedding AS vector)),
                    CAST('NaN' AS double precision)), 0) AS score
                FROM local_vector_points
                WHERE collection = :collection
                  AND (CAST(:plants AS text[]) IS NULL
                       OR payload->>'plant' = ANY(CAST(:plants AS text[])))
                  AND CAST(payload AS jsonb) @> CAST(:filters AS jsonb)
                  AND json_array_length(vector) = :dimensions
                ORDER BY score DESC NULLS LAST, id
                LIMIT :limit
            """),
            {
                "collection": collection,
                "embedding": json.dumps(vector),
                "plants": list(plants) if plants is not None else None,
                "filters": json.dumps(filters),
                "dimensions": len(vector),
                "limit": limit,
            },
        ).mappings()
        return [dict(row) for row in rows]
    norm = math.sqrt(sum(v * v for v in vector))
    hits = []
    for point in db.scalars(select(VectorPoint).where(VectorPoint.collection == collection)):
        if plants is not None and point.payload.get("plant") not in plants:
            continue
        if any(point.payload.get(key) != value for key, value in filters.items()):
            continue
        if len(point.vector) != len(vector):
            continue
        other_norm = math.sqrt(sum(v * v for v in point.vector))
        score = (
            sum(a * b for a, b in zip(vector, point.vector, strict=True)) / (norm * other_norm)
            if norm and other_norm
            else 0.0
        )
        hits.append({"id": point.id, "score": score, "payload": point.payload})
    return sorted(hits, key=lambda hit: hit["score"], reverse=True)[:limit]


def retract(db, collection, case_id):
    db.execute(
        delete(VectorPoint).where(
            VectorPoint.collection == collection, VectorPoint.complaint_id == case_id
        )
    )
    db.commit()
