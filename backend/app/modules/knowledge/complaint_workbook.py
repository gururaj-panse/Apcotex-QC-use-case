"""Compare the complaint and reference sections of a Taloja-style evidence workbook."""

import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select

from app.modules.cases.models import Job, RuntimeSettings, SourceFile
from app.modules.knowledge.automatic_comparison import compare_row
from app.modules.knowledge.parameters import (
    Parameter,
    decimal_text,
    decimal_value,
    normalized,
    split_parameter,
    unit_key,
)
from app.modules.knowledge.table_parameters import cell

ROLE = re.compile(r"^(complaint|ok|reference)(?:batch|bt)(form|processingdetails|flowrates)$")
NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
SPEC_UNIT = r"(?:\s*(?:pH|%|ppm|nm|cps?|kg|mt))?"
TAG = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+$")
PROCESS_METADATA = {
    "date",
    "batchno",
    "batchnumber",
    "batchcode",
    "reactor",
    "product",
    "time",
    "remark",
    "remarks",
    "remarkofficer",
    "chemistofficer",
    "analysedby",
    "analyzedby",
    "fromreactorvessel",
}


def content(value):
    return str(value if value is not None else "").strip()


def specification(value, locator, actual, *, appearance=False):
    text = content(value)
    if not text:
        return None
    lower = upper = target = None
    tolerance = re.search(rf"({NUMBER})\s*±\s*({NUMBER})", text)
    maximum = re.search(rf"\bmax(?:imum)?\s*({NUMBER})|({NUMBER})\s*max(?:imum)?\b", text, re.I)
    minimum = re.search(rf"\bmin(?:imum)?\s*({NUMBER})|({NUMBER})\s*min(?:imum)?\b", text, re.I)
    interval = re.fullmatch(
        rf"({NUMBER}){SPEC_UNIT}\s*(?:[-–—]|to)\s*({NUMBER}){SPEC_UNIT}", text, re.I
    )
    point = re.fullmatch(rf"({NUMBER}){SPEC_UNIT}", text, re.I)
    if tolerance:
        target, offset = map(decimal_value, tolerance.groups())
        if offset >= 0:
            lower, upper = target - offset, target + offset
    elif interval:
        low, high = map(decimal_value, interval.groups())
        if low <= high:
            lower, upper = low, high
    elif point:
        target = decimal_value(point[1])
    else:
        if minimum:
            lower = decimal_value(minimum[1] or minimum[2])
        if maximum:
            upper = decimal_value(maximum[1] or maximum[2])
    status = None
    number = decimal_value(actual)
    if number is not None and (lower is not None or upper is not None):
        status = (
            "Outside specification"
            if (lower is not None and number < lower) or (upper is not None and number > upper)
            else "Within specification"
        )
    elif number is not None and target is not None:
        status = "At reference value" if number == target else "Different from reference value"
    expected_text = appearance and re.fullmatch(r"[A-Za-z][A-Za-z ,/-]*", text) is not None
    observed = normalized(actual)
    if expected_text and observed not in {"", "na", "nottested"}:
        status = (
            "Matches stated appearance"
            if observed == normalized(text)
            else "Differs from stated appearance"
        )
    return {
        "text": text,
        "lower": decimal_text(lower),
        "upper": decimal_text(upper),
        "target": decimal_text(target),
        "expected_appearance": expected_text,
        "status": status,
        "locator": locator,
    }


@dataclass
class WorkbookParameter(Parameter):
    specification_text: str = ""
    specification_locator: dict | None = None
    sample_context: dict | None = None

    def summary(self, source):
        result = super().summary(source)
        actual = self.observations[0][0] if len(self.observations) == 1 else None
        if spec := specification(
            self.specification_text,
            self.specification_locator,
            actual,
            appearance=normalized(self.label).endswith("appearance"),
        ):
            result["specification"] = spec
        if self.sample_context:
            result["sample_context"] = self.sample_context
        return result


def measurement(label, spec=""):
    """Read units stated by this report, including units embedded next to a limit."""
    text = f"{label} {spec}".casefold()
    temperature_label = re.sub(r"(?<=\d)\s*oC\b", " °C", label, flags=re.I)
    key, _, unit = split_parameter(temperature_label)
    if key == "ph":
        return "pH"
    if unit:
        return unit
    if "%" in label and not normalized(label).startswith(("voc", "10naoh")) and "ppm" not in text:
        return "%"
    if re.search(r"\b(?:cps?|centipoise)\b", text):
        return "cP"
    if re.search(r"\b(?:dynes?|dy)/cm\b", text):
        return "dyn/cm"
    if "mgm of koh/gm" in text:
        return "mg KOH/g"
    for token, unit in (("ppm", "ppm"), ("nm", "nm"), ("mt", "MT"), ("kg", "kg")):
        if re.search(rf"\b{token}\b", text):
            return unit
    return ""


def form_parameters(table, batch):
    section = "Dispatch"
    columns = None
    for row_number, row in enumerate(table["rows"], 1):
        label = content(cell(row, 1))
        field = normalized(label)
        names = [normalized(v) for v in row]
        if "counter" in field and "sample" in field:
            section, columns = "Counter sample", None
        elif "return" in field and "sample" in field:
            section, columns = "Returned sample", None
        elif "dispatch" in field and "result" in field:
            section = "Dispatch"
        if "parameters" in names and "results" in names:
            columns = (
                names.index("parameters"),
                names.index("results"),
                next(
                    (j for j, n in enumerate(names) if n in {"spec", "specs", "specification"}),
                    None,
                ),
            )
            continue
        if not columns:
            continue
        if not any(content(v) for v in row) or "details" in names:
            columns = None
            continue
        parameter_col, result_col, spec_col = columns
        name = content(cell(row, parameter_col))
        if name:
            spec = content(cell(row, spec_col)) if spec_col is not None else ""
            yield WorkbookParameter(
                f"qc/{normalized(section)}/{normalized(name)}",
                f"QC · {section} / {name}",
                measurement(name, spec),
                table["sheet"],
                batch,
                [(cell(row, result_col), row_number, result_col + 1)],
                specification_text=spec,
                specification_locator={"row": row_number, "column": spec_col + 1} if spec else None,
            )


def processing_parameters(table, batch):
    rows = table["rows"]
    if len(rows) < 3:
        return
    sections, headers = rows[:2]
    starts = [(i, content(v)) for i, v in enumerate(sections) if content(v)]
    for group, (start, stage) in enumerate(starts):
        stop = starts[group + 1][0] if group + 1 < len(starts) else len(headers)
        metrics = []
        context_columns = []
        for j in range(start, stop):
            lines = content(cell(headers, j)).splitlines()
            if not lines:
                continue
            name = lines[0].strip()
            if normalized(name) in PROCESS_METADATA:
                if normalized(name) in {"reactor", "fromreactorvessel"}:
                    context_columns.append((name, j))
                continue
            metrics.append((j, name, " ".join(line.strip() for line in lines[1:]).strip()))
        if not metrics:
            continue
        samples = []
        for row_number, row in enumerate(rows[2:], 3):
            if not any(content(v) for v in row) or "processflow" in map(normalized, row):
                break
            if any(content(cell(row, j)) for j, _, _ in metrics):
                samples.append((row_number, row))
        for index, (row_number, row) in enumerate(samples, 1):
            for j, name, spec in metrics:
                value = cell(row, j)
                unit = measurement(name, spec)
                if isinstance(value, str):
                    quantity = re.fullmatch(rf"({NUMBER})\s*(kg|mt)", value.strip(), re.I)
                    if quantity and (not unit or unit.casefold() == quantity[2].casefold()):
                        value = quantity[1]
                        unit = "kg" if quantity[2].casefold() == "kg" else "MT"
                yield WorkbookParameter(
                    f"process/{normalized(stage)}/{index}/{normalized(name)}",
                    f"Process · {stage} ({index}) / {name}",
                    unit,
                    table["sheet"],
                    batch,
                    [(value, row_number, j + 1)],
                    sample_context={
                        label: content(cell(row, col))
                        for label, col in context_columns
                        if content(cell(row, col))
                    },
                    specification_text=spec if spec.casefold() != unit.casefold() else "",
                    specification_locator={"row": 2, "column": j + 1},
                )


def dcs_parameters(table, batch, warnings):
    rows = table["rows"]
    timestamp = next(
        (i for i, row in enumerate(rows[:20]) if {"date", "time"} <= set(map(normalized, row))),
        None,
    )
    if timestamp is None or timestamp == 0:
        return
    names = [normalized(v) for v in rows[timestamp]]
    date_col, time_col = names.index("date"), names.index("time")
    tags = next(
        (row for row in rows[:timestamp] if any(TAG.fullmatch(content(v)) for v in row)), []
    )
    points = [
        (i, row)
        for i, row in enumerate(rows[timestamp + 1 :], timestamp + 2)
        if content(cell(row, date_col)) and content(cell(row, time_col))
    ]
    dates = {content(cell(row, date_col)) for _, row in points}
    if any("/" in date for date in dates) and any(re.match(r"\d{4}-", date) for date in dates):
        warnings.append(
            f"{table['sheet']}: mixed DCS date formats. Verify the sampling window "
            "before drawing timing conclusions."
        )
    for j, value in enumerate(tags):
        tag = content(value)
        if j in (date_col, time_col) or not tag:
            continue
        unit = content(cell(rows[timestamp - 1], j))
        if unit.casefold() in {"kg", "kg/hr", "kg/cm2"}:
            unit = {"kg": "kg", "kg/hr": "kg/hr", "kg/cm2": "kg/cm²"}[unit.casefold()]
        yield WorkbookParameter(
            f"dcs/{tag.casefold()}",
            tag,
            unit,
            table["sheet"],
            batch,
            [(cell(row, j), i, j + 1) for i, row in points],
        )


def reference_specification(complaint, reference, actual):
    spec = complaint.get("specification")
    if is_reference_criterion(spec):
        return {**spec, "sheet": complaint["sheet"]}
    if not reference or unit_key(complaint["original_unit"]) != unit_key(
        reference["original_unit"]
    ):
        return None
    spec = reference.get("specification")
    if is_reference_criterion(spec):
        return {
            **specification(
                spec["text"], spec["locator"], actual, appearance=spec["expected_appearance"]
            ),
            "sheet": reference["sheet"],
        }
    return None


def is_reference_criterion(spec):
    return spec and (
        any(spec[field] is not None for field in ("lower", "upper", "target"))
        or spec["expected_appearance"]
    )


def workbook_comparison(source, stored_reference=None):
    sheets = {"complaint": defaultdict(list), "reference": defaultdict(list)}
    for table in source.parsed.get("tables", []):
        match = ROLE.fullmatch(normalized(table["sheet"]))
        if match:
            role, layout = match.groups()
            sheets["complaint" if role == "complaint" else "reference"][layout].append(table)
    if not sheets["complaint"]:
        return None
    stored_sheets = set()
    if stored_reference:
        for table in stored_reference.parsed.get("tables", []):
            match = ROLE.fullmatch(normalized(table["sheet"]))
            if match and match[1] in {"ok", "reference"}:
                layout = match[2]
                if not sheets["reference"][layout]:
                    stored_sheets.add(table["sheet"])
                    sheets["reference"][layout].append(table)
    batches, extracted, warnings = {}, [], []
    for role, layouts in sheets.items():
        batch = ""
        for table in layouts["form"]:
            for row in table["rows"]:
                if normalized(cell(row, 1)).startswith("batchnumber"):
                    batch = content(cell(row, 4)).split("/", 1)[0].strip()
                    break
        if not batch:
            for table in layouts["processingdetails"]:
                for row in table["rows"][2:]:
                    if batch := content(cell(row, 2)):
                        break
        batches[role] = batch
        grouped = defaultdict(list)
        for layout, label, reader in (
            ("form", "batch form", form_parameters),
            ("processingdetails", "processing details", processing_parameters),
            ("flowrates", "DCS flow rates", dcs_parameters),
        ):
            if not layouts[layout]:
                warnings.append(f"{role.title()} {label} sheet missing")
            for table in layouts[layout]:
                parameters = list(
                    dcs_parameters(table, batch, warnings)
                    if layout == "flowrates"
                    else reader(table, batch)
                )
                if not parameters:
                    warnings.append(f"{table['sheet']}: no measurements detected")
                for parameter in parameters:
                    grouped[parameter.key].append(parameter)
        extracted.append(grouped)
    left, right = extracted
    rows = []
    for key in dict.fromkeys([*left, *right]):
        reference_source = (
            stored_reference if right[key] and right[key][0].sheet in stored_sheets else source
        )
        row = compare_row(key, left[key], right[key], (source, reference_source), same_scale=True)
        row["section"] = "dcs" if key.startswith("dcs/") else "batch_processing"
        row["reference_basis"] = None
        complaint, reference = row["complaint"], row["reference"]
        if reference and reference["value"] is not None:
            row["reference_basis"] = (
                "stored_ok_batch" if reference_source is stored_reference else "ok_batch"
            )
        elif complaint and len(right[key]) <= 1 and row["section"] == "batch_processing":
            readings = left[key][0].observations
            actual = readings[0][0] if len(readings) == 1 else None
            if spec := reference_specification(complaint, reference, actual):
                row["reference_basis"] = "workbook_specification"
                row["reference_specification"] = spec
                row["status"] = "Compared" if spec["status"] else "Needs review"
                row["notes"] = [
                    "The workbook specification supplies the reference for this measurement."
                    if spec["status"]
                    else "A complaint reading is required to assess the workbook specification."
                ]
                if spec["target"] is not None and spec["status"]:
                    row["difference"] = decimal_text(
                        decimal_value(actual) - decimal_value(spec["target"])
                    )
                    unit = complaint["original_unit"]
                    row["difference_unit"] = "percentage points" if unit == "%" else unit
        rows.append(row)
    if not rows:
        return None
    result = {
        "kind": "automatic_batch_comparison",
        "comparison_key": f"complaint-workbook:{source.id}:{source.sha256}",
        "classification": "Calculated finding",
        "method": (
            "Lab and process readings paired by stage and sample order. "
            "DCS readings summarized by tag over each recorded window."
        ),
        "basis": (
            "OK batch readings supply the reference where available. The workbook specification "
            "supplies the reference when an OK reading is missing. "
            "Processing samples are paired in recorded order within each stage. DCS differences "
            "use arithmetic means across each recorded window without time alignment. "
            "Numeric limits are assessed against the recorded readings."
        ),
        "sources": [
            {
                "source_id": source.id,
                "name": source.name,
                "sha256": source.sha256,
                "plant": source.plant,
            }
        ],
        "batch_options": {"complaint": [], "reference": []},
        "selected_batches": batches,
        "selection_needed": False,
        "warnings": warnings,
        "rows": rows,
    }
    if stored_sheets:
        result["registered_reference"] = {
            "source_id": stored_reference.id,
            "name": stored_reference.name,
            "sha256": stored_reference.sha256,
            "plant": stored_reference.plant,
        }
        result["sources"].append(result["registered_reference"])
        result["comparison_key"] += f":reference:{stored_reference.id}:{stored_reference.sha256}"
    return result


def workbook_product(source):
    products = set()
    for table in source.parsed.get("tables", []):
        match = ROLE.fullmatch(normalized(table["sheet"]))
        if match and match[2] == "form":
            for row in table["rows"]:
                if normalized(cell(row, 1)) == "nameoftheproduct":
                    products.add(normalized(cell(row, 4)).removeprefix("apcotex"))
    return next(iter(products)) if len(products) == 1 else ""


def registered_reference(db, source, case):
    product = workbook_product(source)
    case_product = normalized(case.data.get("product", "")).removeprefix("apcotex")
    if not product or product != case_product:
        return None
    profile = db.get(RuntimeSettings, f"qc:{case.plant}:{product}")
    if not profile:
        return None
    reference = db.get(SourceFile, profile.data["source_id"])
    if (
        reference
        and reference.plant == case.plant
        and reference.sha256 == profile.data["sha256"]
        and reference.parse_status in {"parsed", "review_required"}
    ):
        return reference
    return None


def workbook_evidence(db, case):
    reports, pending, failed, unrecognized = [], [], [], []
    for file in case.data.get("evidence", []):
        if Path(file["name"]).suffix.lower() not in {".xls", ".xlsx"}:
            continue
        source = db.get(SourceFile, file["id"])
        if not source or source.plant != case.plant:
            continue
        if source.parse_status in {"parsed", "review_required"}:
            if report := workbook_comparison(source, registered_reference(db, source, case)):
                reports.append(report)
            else:
                unrecognized.append(source.name)
        else:
            job_status = db.scalar(
                select(Job.status)
                .where(Job.kind == "parse", Job.target_id == source.id)
                .order_by(Job.available_at.desc())
                .limit(1)
            )
            (failed if job_status == "failed" else pending).append(source.name)
    return {"reports": reports, "pending": pending, "failed": failed, "unrecognized": unrecognized}
