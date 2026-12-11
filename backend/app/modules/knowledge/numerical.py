from decimal import Decimal, InvalidOperation

from fastapi import HTTPException

from app.modules.cases.models import SourceFile


def associated_source(db, case, source_id):
    source = db.get(SourceFile, source_id)
    if not source or source.plant != case.plant:
        raise HTTPException(404, "Source unavailable in this plant")
    ids = {e["id"] for e in case.data.get("evidence", [])} | {
        e["id"] for e in case.data.get("files", [])
    }
    if source_id not in ids:
        raise HTTPException(422, "Attach both sources to this complaint before comparison")
    return source


def compare(db, case, request):
    if request.end_row < request.start_row:
        raise HTTPException(422, "Invalid row range")
    sources = []
    values = []
    for source_id, sheet in (
        (request.complaint_source, request.sheet),
        (request.reference_source, request.reference_sheet),
    ):
        source = associated_source(db, case, source_id)
        table = next((t for t in source.parsed.get("tables", []) if t["sheet"] == sheet), None)
        if not table:
            raise HTTPException(422, "Sheet not found")
        numbers = []
        missing = []
        for row_index in range(request.start_row, request.end_row + 1):
            row = table["rows"][row_index - 1] if row_index <= len(table["rows"]) else []
            value = row[request.column] if request.column < len(row) else None
            try:
                if isinstance(value, bool) or value is None or value == "":
                    raise InvalidOperation
                number = Decimal(str(value))
                if not number.is_finite():
                    raise InvalidOperation
                numbers.append(number)
            except (InvalidOperation, ValueError):
                missing.append(row_index)
        if not numbers:
            raise HTTPException(422, "No numeric values in selected range")
        mean = sum(numbers) / Decimal(len(numbers))
        values.append(mean)
        sources.append(
            {
                "source_id": source_id,
                "sha256": source.sha256,
                "sheet": sheet,
                "column_1based": request.column + 1,
                "rows": [request.start_row, request.end_row],
                "count": len(numbers),
                "missing_rows": missing,
                "mean": str(mean),
                "min": str(min(numbers)),
                "max": str(max(numbers)),
            }
        )
    delta = values[0] - values[1]
    return {
        "classification": "Calculated finding",
        "method": "Arithmetic mean comparison; no time-series alignment or causal inference",
        "unit": request.unit,
        "sources": sources,
        "delta": str(delta),
        "percent_delta": str(delta / values[1] * 100) if values[1] else None,
        "assumptions": ["User confirmed comparable columns, units and sampling windows."],
    }
