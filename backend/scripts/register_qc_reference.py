"""Register an explicitly selected workbook as a plant/product QC reference."""

import argparse
import hashlib
from pathlib import Path

from sqlalchemy import select

from app.db.session import session_factory
from app.modules.cases.models import RuntimeSettings, SourceFile
from app.modules.knowledge.complaint_workbook import workbook_comparison, workbook_product
from app.modules.knowledge.parameters import normalized
from app.modules.knowledge.parsers import parse_document
from app.modules.knowledge.storage import save_source


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--name")
    parser.add_argument("--plant", required=True, choices=("Taloja", "Valia"))
    parser.add_argument("--product", required=True)
    args = parser.parse_args()
    data = args.workbook.read_bytes()
    name = args.name or args.workbook.name
    parsed = parse_document(name, data)
    product = normalized(args.product).removeprefix("apcotex")
    with session_factory()() as db:
        source = db.scalar(
            select(SourceFile)
            .where(
                SourceFile.plant == args.plant,
                SourceFile.sha256 == hashlib.sha256(data).hexdigest(),
            )
            .order_by(SourceFile.id)
            .limit(1)
        )
        if not source:
            source = save_source(
                db, name, data, args.plant, "QC reference registration", queue=False
            )
        source.parsed = parsed
        source.parse_status = "review_required" if parsed["warnings"] else "parsed"
        if workbook_product(source) != product:
            raise ValueError("Workbook product does not match the requested reference product")
        report = workbook_comparison(source)
        if not report or not report["selected_batches"]["reference"]:
            raise ValueError("Workbook must contain identified OK/reference batch sheets")
        key = f"qc:{args.plant}:{product}"
        profile = db.get(RuntimeSettings, key)
        payload = {
            "source_id": source.id,
            "sha256": source.sha256,
            "product": product,
            "plant": args.plant,
            "reference_batch": report["selected_batches"]["reference"],
        }
        if profile:
            profile.data = payload
        else:
            db.add(RuntimeSettings(id=key, data=payload))
        db.commit()
        print(
            f"Registered {args.plant} {args.product} reference batch {payload['reference_batch']}"
        )


if __name__ == "__main__":
    main()
