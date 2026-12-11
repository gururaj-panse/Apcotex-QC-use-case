import hashlib
import json
import re
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import select

from app.modules.cases.models import CaseVersion, Complaint, Job, SourceFile
from app.modules.cases.schemas import CaseData
from app.modules.knowledge.parsers import parse_document
from app.modules.knowledge.storage import file_path, save_email, save_source


def norm(text):
    return re.sub(r"[^a-z0-9]", "", str(text or "").lower())


def normalized_date(value):
    raw = str(value).strip()
    try:
        return datetime.fromisoformat(raw).date().isoformat()
    except ValueError:
        pass
    for pattern in ("%d.%m.%Y", "%d.%m.%y", "%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y"):
        try:
            return datetime.strptime(raw, pattern).date().isoformat()
        except ValueError:
            pass
    try:
        serial = float(raw)
        if 20000 < serial < 80000:
            return (datetime(1899, 12, 30) + timedelta(days=serial)).date().isoformat()
    except ValueError:
        pass
    return ""


def quantity_kg(value):
    """The register Qty MT column is explicitly metric tonnes; the case uses kilograms."""
    try:
        number = Decimal(str(value).strip())
        return format(number * 1000, "f") if number.is_finite() else ""
    except InvalidOperation:
        return ""


def register_rows(source):
    """Prefer consolidated registers, preserving segment/legacy tabs as source evidence."""
    tables = source.parsed.get("tables", [])
    consolidated = [t for t in tables if norm(t["sheet"]) == "allcomplaints"]
    if consolidated:
        tables = consolidated
    elif "customer complaints register" in source.name.lower():
        tables = [t for t in tables if norm(t["sheet"]).startswith("cc2026")]
    output = []
    for table in tables:
        header_index = next(
            (
                i
                for i, row in enumerate(table["rows"][:15])
                if any("nameof" in norm(v) and "customer" in norm(v) for v in row)
                and any("dateof" in norm(v) for v in row)
                and any("customerfeedback" == norm(v) for v in row)
                and any("status" == norm(v) for v in row)
            ),
            None,
        )
        if header_index is None:
            continue
        headers = [norm(v) for v in table["rows"][header_index]]
        for i, row in enumerate(table["rows"][header_index + 1 :], start=header_index + 2):
            raw = {
                headers[j]: v
                for j, v in enumerate(row)
                if j < len(headers) and headers[j] and v is not None
            }
            customer = next(
                (str(v).strip() for k, v in raw.items() if "nameof" in k and "customer" in k), ""
            )
            feedback = next((str(v).strip() for k, v in raw.items() if k == "customerfeedback"), "")
            if not customer or norm(customer) in (
                "total",
                "nameofthecustomer",
                "nameofthecustomers",
            ):
                continue

            def field(fragment, values=raw):
                return next((str(v).strip() for k, v in values.items() if fragment in k), "")

            statement = (
                field("descriptionofproblem")
                or feedback
                or "Complaint statement missing in source — review required."
            )
            batch = field("lotno") or field("batchnoquantity") or field("materialbatchno")
            ccr = field("ccrno") or (
                re.search(r"CCR\s*No[.:\s]*([\w-]+)", batch, re.I).group(1)
                if re.search(r"CCR\s*No[.:\s]*([\w-]+)", batch, re.I)
                else ""
            )
            date = normalized_date(field("dateof"))
            key = ccr or "|".join([customer.lower(), date, batch.lower()])
            product = field("type")
            if not product:
                match = re.search(
                    r"(APCOTEX\s+[A-Z]+\s*\d+[A-Z]*|(?:NVC|N|P|XNB)\s*\d+[A-Z\d-]*)", batch, re.I
                )
                product = match.group(0) if match else "Unspecified — review source"
            output.append(
                {
                    "key": key,
                    "raw": raw,
                    "row": i,
                    "sheet": table["sheet"],
                    "customer": customer,
                    "product": product,
                    "date": date,
                    "batch": batch,
                    "statement": statement,
                    "rca": field("analysisinvestigation"),
                    "actions": field("actionplan"),
                    "legacy_status": str(raw.get("status", "")),
                    "quantity": quantity_kg(field("qtymt")),
                }
            )
    return output


def ingest_file(db, source):
    data = file_path(source.sha256).read_bytes()
    if Path(source.name).suffix.lower() == ".eml":
        message, outcome = save_email(
            db, source.name, data, source.plant, "Historical import", original_source=source
        )
        source.parse_status = "parsed"
        source.parsed = {
            "warnings": ["EMAIL_ASSOCIATIONS_REQUIRE_REVIEW"],
            "message_id": message.id,
        }
        db.commit()
        return {"messages": 1, "outcome": outcome}
    source.parsed = parse_document(source.name, data)
    source.parse_status = "review_required" if source.parsed["warnings"] else "parsed"
    rows = register_rows(source)
    new = 0
    duplicates = 0
    conflicts = 0
    known = {}
    for candidate in db.scalars(
        select(Complaint)
        .where(Complaint.plant == source.plant, Complaint.historical.is_(True))
        .order_by(Complaint.updated_at)
    ):
        if candidate.data.get("importExcludedReason"):
            continue
        for link in candidate.data.get("sourceRefs", []):
            known.setdefault((link["id"], link.get("sheet"), link.get("row")), candidate)
    for row in rows:
        identity = f"{source.plant}|{row['key']}"
        case_id = "HIST-" + hashlib.sha256(identity.encode()).hexdigest()[:20]
        ref = {
            "id": source.id,
            "name": source.name,
            "sha256": source.sha256,
            "sheet": row["sheet"],
            "row": row["row"],
            "raw": row["raw"],
        }
        existing = known.get((source.id, row["sheet"], row["row"])) or db.get(Complaint, case_id)
        if existing:
            current = dict(existing.data)
            refs = current.get("sourceRefs", [])
            if not any(r["id"] == source.id and r.get("row") == row["row"] for r in refs):
                # Preserve conflicting snapshots; never silently prefer xls or xlsx.
                if norm(current["statement"]) != norm(row["statement"]) or norm(
                    current.get("occurrence")
                ) != norm(row["rca"]):
                    current["conflicts"] = [
                        *current.get("conflicts", []),
                        {"source": ref, "reason": "CONTENT_DIFFERS_FROM_EXISTING_RECORD"},
                    ]
                    conflicts += 1
                    existing.eligible = False
                current["sourceRefs"] = [*refs, ref]
                existing.data = current
            duplicates += 1
            continue
        payload = CaseData(
            id=case_id,
            site=source.plant,
            customer=row["customer"],
            product=row["product"],
            date=row["date"],
            batch=row["batch"],
            quantity=row["quantity"],
            statement=row["statement"],
            occurrence=row["rca"],
            notes=("Historical import. Reported RCA remains unverified until explicit review."),
            sourceRefs=[ref],
            legacyStatus=row["legacy_status"],
            other="Historical action plan: " + row["actions"],
            status="Investigation",
        ).model_dump()
        if row["rca"]:
            payload["causes"] = [
                {
                    "id": "legacy-cause",
                    "description": row["rca"],
                    "outflow": "Not independently established",
                    "evidence": f"{source.id} {row['sheet']} row {row['row']}",
                    "status": "Hypothesis",
                }
            ]
        db.add(Complaint(id=case_id, plant=source.plant, data=payload, historical=True))
        db.flush()
        db.add(
            CaseVersion(
                complaint_id=case_id,
                version=1,
                data=payload,
                actor="Historical import",
                event="Imported as unverified historical record",
            )
        )
        new += 1
    db.commit()
    return {
        "created": new,
        "duplicate_rows": duplicates,
        "conflicts": conflicts,
        "register_rows": len(rows),
        "warnings": source.parsed["warnings"],
        "classification": (
            "Historical records require validation; no source status implies approval"
        ),
        "source_id": source.id,
    }


def queue_sources(db, root):
    root = Path(root).resolve()
    manifest = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        plant = (
            "Valia"
            if relative.parts[0] == "Valia Plant data"
            else "Taloja"
            if relative.parts[0] == "Taloja plant Data"
            else None
        )
        if not plant:
            manifest.append(
                {"path": str(relative), "status": "skipped", "reason": "PLANT_NOT_IDENTIFIED"}
            )
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        previous = db.scalar(
            select(SourceFile).where(
                SourceFile.plant == plant,
                SourceFile.sha256 == digest,
                SourceFile.original_path == str(path),
            )
        )
        if previous:
            manifest.append(
                {"path": str(relative), "status": "already_registered", "source_id": previous.id}
            )
            continue
        try:
            source = save_source(
                db,
                path.name,
                path.read_bytes(),
                plant,
                "Historical import",
                original_path=str(path),
                queue=False,
            )
            db.add(Job(kind="ingest", target_id=source.id))
            db.commit()
            manifest.append(
                {"path": str(relative), "status": "queued", "source_id": source.id, "plant": plant}
            )
        except Exception as e:
            db.rollback()
            manifest.append(
                {"path": str(relative), "status": "skipped", "reason": type(e).__name__}
            )
    return manifest


if __name__ == "__main__":
    import argparse

    from app.db.session import session_factory

    parser = argparse.ArgumentParser()
    parser.add_argument("root")
    args = parser.parse_args()
    with session_factory()() as session:
        result = queue_sources(session, args.root)
    print(json.dumps(result, indent=2))
