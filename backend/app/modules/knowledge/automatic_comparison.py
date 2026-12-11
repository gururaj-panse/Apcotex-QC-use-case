"""Compare the union of automatically detected QC parameters with traceable Decimal results."""

import hashlib
import json
import re
from collections import defaultdict
from decimal import Decimal

from fastapi import HTTPException

from app.modules.knowledge.numerical import associated_source
from app.modules.knowledge.parameters import UNITS, decimal_text, unit_key
from app.modules.knowledge.table_parameters import detect_parameters


def compare_row(key, left, right, sources, *, same_scale=False):
    candidates = [
        [p.summary(source) for p in group]
        for group, source in zip((left, right), sources, strict=True)
    ]
    parameter = (left or right)[0]
    row = {
        "parameter": parameter.label,
        "key": key,
        "unit": candidates[0][0]["unit"]
        if len(left) == 1
        else candidates[1][0]["unit"]
        if len(right) == 1
        else "",
        "difference": None,
        "percent_difference": None,
        "difference_unit": "",
        "status": "Compared",
        "notes": [],
        "complaint": candidates[0][0] if len(left) == 1 else None,
        "reference": candidates[1][0] if len(right) == 1 else None,
        "source_candidates": candidates,
    }
    if not left or not right:
        row.update(
            status="Not comparable",
            notes=[
                "Parameter missing from " + ("complaint" if not left else "reference") + " source"
            ],
        )
        return row
    if len(left) != 1 or len(right) != 1:
        row.update(
            status="Needs review",
            notes=["Multiple matching parameters or sheets; no values were pooled"],
        )
        return row
    a, b = row["complaint"], row["reference"]
    row["unit"] = (
        a["unit"]
        if a["unit"] == b["unit"]
        else f"{a['unit'] or 'unspecified'} / {b['unit'] or 'unspecified'}"
    )
    if a["issues"] or b["issues"]:
        row.update(status="Needs review", notes=[*a["issues"], *b["issues"]])
        return row
    numeric = a["mean"] is not None and b["mean"] is not None
    if not numeric:
        if a["unit"] == "pH" or key in {
            "viscosity",
            "ph",
            "solids",
            "temperature",
            "density",
            "pressure",
        }:
            row.update(
                status="Needs review", notes=["Numeric parameter has empty or non-numeric results"]
            )
            return row
        if not a["count"] and not b["count"] and a["value"] and b["value"]:
            if any(
                re.search(r"[\d<>≤≥~]", v) for side in (a, b) for v in side["non_numeric_values"]
            ):
                row.update(
                    status="Needs review",
                    notes=["Qualified or embedded numeric values require review"],
                )
            else:
                row["difference"] = "No change" if a["value"] == b["value"] else "Changed"
                row["notes"] = ["Categorical comparison; percentages do not apply"]
        else:
            row.update(
                status="Needs review",
                notes=["Numeric and non-numeric or empty results cannot be compared"],
            )
        return row
    if (not a["unit"] or not b["unit"]) and not (same_scale and a["unit"] == b["unit"]):
        row.update(status="Needs review", notes=["Unit is missing; no unit was assumed"])
        return row
    if a["unit"] != b["unit"]:
        row.update(
            status="Not comparable",
            notes=["Units are incompatible or have no supported conversion"],
        )
        return row
    if (
        not same_scale
        and key != "ph"
        and any(unit_key(s["original_unit"]) not in UNITS for s in (a, b))
    ):
        row.update(status="Needs review", notes=["Unit is not in the supported unit dictionary"])
        return row
    if a["non_numeric_values"] or b["non_numeric_values"]:
        row.update(
            status="Needs review",
            notes=["Some observations contain non-numeric or qualified values"],
        )
        return row
    for condition in {*(a["conditions"]), *(b["conditions"])}:
        av, bv = a["conditions"].get(condition), b["conditions"].get(condition)
        if (len(av or []) > 1 or len(bv or []) > 1) and not (
            key == "temperature" and condition == "temperature"
        ):
            row.update(
                status="Needs review",
                notes=[f"Multiple {condition} conditions within the selected observations"],
            )
            return row
        if av and bv and av != bv and not (key == "temperature" and condition == "temperature"):
            row.update(
                status="Not comparable",
                notes=[f"Different reported {condition}; conditions need review"],
            )
            return row
    value, reference = Decimal(a["mean"]), Decimal(b["mean"])
    delta = value - reference
    row["difference"] = decimal_text(delta)
    row["difference_unit"] = "percentage points" if a["unit"] == "%" else a["unit"]
    if not a["unit"]:
        row["notes"].append("Both sheets omit the unit. The difference uses the recorded scale.")
    elif a["unit"] in {"pH", "°C"}:
        row["notes"].append("Relative percentage is not reported for pH or temperature")
    elif reference:
        row["percent_difference"] = decimal_text(delta / reference * 100)
    else:
        row["notes"].append("Percentage difference is undefined because the reference is zero")
    if any(s["excluded_rows"] for s in (a, b)):
        row["notes"].append(
            "Empty observations excluded from the arithmetic mean; see source details"
        )
    if a["original_unit"] != b["original_unit"]:
        row["notes"].append("Values converted to the displayed common unit")
    return row


def automatic_compare(db, case, request):
    if request.complaint_source == request.reference_source:
        raise HTTPException(422, "Choose two different attached sources")
    sources = [
        associated_source(db, case, i) for i in (request.complaint_source, request.reference_source)
    ]
    extracted, warnings, batch_options = [], [], []
    selected = [request.complaint_batch, request.reference_batch]
    for source in sources:
        if source.parse_status not in ("parsed", "review_required"):
            raise HTTPException(409, f"{source.name}: parsing is not complete; try again shortly")
        parameters, notices = detect_parameters(source)
        extracted.append(parameters)
        warnings.extend(f"{source.name}: {notice}" for notice in notices)
        batch_options.append(sorted({p.batch for p in parameters if p.batch}))
    for index, options in enumerate(batch_options):
        if selected[index] and selected[index] not in options:
            raise HTTPException(422, "Selected batch/data series was not found in the source")
        if not selected[index] and len(options) == 1:
            selected[index] = options[0]
    selection_needed = any(
        len(options) > 1 and not selected[i] for i, options in enumerate(batch_options)
    )
    base = {
        "kind": "automatic_batch_comparison",
        "classification": "Calculated finding",
        "method": (
            "Arithmetic means of detected numeric observations; "
            "categorical values compared directly"
        ),
        "basis": (
            "All detected parameters; no time alignment, causal inference "
            "or specification assessment. "
            "Review methods and sampling windows."
        ),
        "sources": [
            {"source_id": s.id, "name": s.name, "sha256": s.sha256, "plant": s.plant}
            for s in sources
        ],
        "batch_options": {"complaint": batch_options[0], "reference": batch_options[1]},
        "selected_batches": {"complaint": selected[0], "reference": selected[1]},
        "selection_needed": selection_needed,
        "warnings": warnings,
        "rows": [],
    }
    if selection_needed:
        return base
    grouped = [defaultdict(list), defaultdict(list)]
    for i, parameters in enumerate(extracted):
        for parameter in parameters:
            if selected[i] and parameter.batch and parameter.batch != selected[i]:
                continue
            if selected[i] and not parameter.batch and len(batch_options[i]) > 1:
                parameter.issues.append("Batch association of this parameter is unclear")
            grouped[i][parameter.key].append(parameter)
    base["rows"] = [
        compare_row(key, grouped[0][key], grouped[1][key], sources)
        for key in sorted(grouped[0].keys() | grouped[1].keys())
    ]
    identity = {
        "algorithm": 1,
        "sources": base["sources"],
        "batches": selected,
        "parsed": [s.parsed.get("tables", []) for s in sources],
    }
    base["comparison_key"] = hashlib.sha256(
        json.dumps(identity, sort_keys=True).encode()
    ).hexdigest()
    if not base["rows"]:
        base["warnings"].append("No comparable table parameters were detected in these sources")
    return base
