"""Export and import existing PostgreSQL embeddings without calling the provider."""

import argparse
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from sqlalchemy import select

from app.core.config import settings
from app.db.session import session_factory
from app.modules.cases.models import Complaint, SourceFile, VectorPoint
from app.modules.knowledge.vectors import TEST_APPROVAL_MARKER, chunks, collection


def fingerprint(case):
    data = case.data
    inputs = [
        case.plant,
        *(data.get(key) for key in ("customer", "product", "batch", "status", "legacyStatus")),
        data.get("reviewComment", "").startswith(TEST_APPROVAL_MARKER),
        chunks(data),
    ]
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()


def export(db, path):
    cases = {}
    for point, case in db.execute(
        select(VectorPoint, Complaint)
        .join(Complaint, Complaint.id == VectorPoint.complaint_id)
        .where(
            VectorPoint.collection == collection(),
            Complaint.eligible.is_(True),
            Complaint.indexed_version == Complaint.version,
        )
    ):
        if point.payload.get("version") != case.version:
            continue
        entry = cases.setdefault(
            case.id, {"version": case.version, "fingerprint": fingerprint(case), "points": []}
        )
        entry["points"].append({"id": point.id, "vector": point.vector, "payload": point.payload})
    with gzip.open(path, "xt", encoding="utf-8") as stream:
        json.dump(
            {
                "model": settings.embedding_model,
                "dimensions": settings.embedding_dimensions,
                "cases": cases,
            },
            stream,
        )
    print(
        f"Exported {sum(len(c['points']) for c in cases.values())} vectors for {len(cases)} cases"
    )


def import_vectors(db, path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        document = json.load(stream)
    if (document["model"], document["dimensions"]) != (
        settings.embedding_model,
        settings.embedding_dimensions,
    ):
        raise ValueError("Embedding model or dimensions differ from this deployment")
    sources = defaultdict(list)
    for source in db.scalars(select(SourceFile)):
        sources[source.plant, source.sha256].append(source.id)
    imported = skipped = 0
    for case_id, entry in document["cases"].items():
        case = db.get(Complaint, case_id, with_for_update=True)
        if (
            not case
            or not case.eligible
            or case.version != entry["version"]
            or fingerprint(case) != entry["fingerprint"]
        ):
            skipped += 1
            continue
        points = []
        for point in entry["points"]:
            payload = point["payload"]
            if (
                payload["complaint_id"] != case_id
                or payload["version"] != case.version
                or payload["plant"] != case.plant
                or len(point["vector"]) != settings.embedding_dimensions
            ):
                raise ValueError(f"Invalid vector metadata for {case_id}")
            for ref in payload.get("source_refs", []):
                candidates = sources[case.plant, ref.get("sha256")]
                if ref["id"] not in candidates:
                    if len(candidates) != 1:
                        break
                    ref["id"] = candidates[0]
            else:
                points.append(point)
                continue
            break
        if len(points) != len(entry["points"]) or not points:
            skipped += 1
            continue
        for point in points:
            db.merge(
                VectorPoint(
                    collection=collection(),
                    id=point["id"],
                    complaint_id=case_id,
                    vector=point["vector"],
                    payload=point["payload"],
                )
            )
        case.indexed_version = case.version
        imported += 1
    db.commit()
    print(f"Imported {imported} cases. Skipped {skipped} with missing or different records.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "import"))
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    with session_factory()() as db:
        (export if args.action == "export" else import_vectors)(db, args.file)


if __name__ == "__main__":
    main()
