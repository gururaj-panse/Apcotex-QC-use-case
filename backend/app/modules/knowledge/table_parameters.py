"""Detect wide and parameter/value QC tables without row/column selections."""

from collections import defaultdict

from app.modules.knowledge.parameters import (
    UNITS,
    Parameter,
    decimal_value,
    label_conditions,
    normalized,
    split_parameter,
    unit_key,
)

PARAMETER_HEADERS = {"parameter", "parameters", "property", "test", "testname", "characteristic"}
VALUE_HEADERS = {"value", "result", "results", "actual", "observed", "measuredvalue", "testresult"}
UNIT_HEADERS = {"unit", "units", "uom"}
BATCH_HEADERS = {
    "batch",
    "batchno",
    "batchnumber",
    "lot",
    "lotno",
    "lotnumber",
    "batchid",
    "lotnobatchno",
}
CONDITION_HEADERS = {
    "method": "method",
    "testmethod": "method",
    "instrument": "instrument",
    "instrumentid": "instrument",
}
IGNORE_HEADERS = (
    {
        "id",
        "srno",
        "sno",
        "serialno",
        "sample",
        "sampleid",
        "sampleno",
        "dataset",
        "date",
        "time",
        "timestamp",
        "datetime",
        "customer",
        "product",
        "grade",
        "remarks",
        "remark",
        "notes",
        "min",
        "max",
        "minimum",
        "maximum",
        "lowerlimit",
        "upperlimit",
        "specification",
        "spec",
        "target",
        "acceptancecriteria",
    }
    | UNIT_HEADERS
    | BATCH_HEADERS
    | CONDITION_HEADERS.keys()
)


def cell(row, column):
    return row[column] if column < len(row) else None


def useful_rows(rows):
    for index, row in enumerate(rows, 1):
        if not any(v is not None and str(v).strip() for v in row):
            continue
        first = next((normalized(v) for v in row if str(v or "").strip()), "")
        if first in {"mean", "average", "total", "minimum", "maximum", "min", "max", "stddev"}:
            continue
        yield index, row


def header_row(rows):
    scored = []
    for i, row in enumerate(rows[:25]):
        strings = [str(v).strip() if isinstance(v, str) else "" for v in row]
        names = [normalized(v) for v in strings]
        has_parameters = any(n in PARAMETER_HEADERS for n in names)
        other_values = any(n in UNIT_HEADERS | VALUE_HEADERS for n in names)
        has_batch_values = any(
            any(decimal_value(cell(r, j)) is not None for r in rows[i + 1 : i + 8])
            for j, n in enumerate(names)
            if n and n not in PARAMETER_HEADERS | IGNORE_HEADERS
        )
        if has_parameters and (other_values or has_batch_values):
            return i, "long"
        # A data row must not become a header just because its sample ID is text.
        candidates = [j for j, name in enumerate(names) if name and name not in IGNORE_HEADERS]
        score = sum(
            any(decimal_value(cell(r, j)) is not None for r in rows[i + 1 : i + 11])
            for j in candidates
        )
        score += sum(
            split_parameter(strings[j])[0]
            in {
                "viscosity",
                "ph",
                "solids",
                "temperature",
                "density",
                "pressure",
                "appearance",
                "colour",
            }
            for j in candidates
        )
        if score:
            scored.append((score, -i, i))
    return (max(scored)[2], "wide") if scored else (None, None)


def metadata_before(rows):
    metadata = {}
    for row in rows:
        for i, value in enumerate(row[:-1]):
            name = normalized(value)
            if name in BATCH_HEADERS | CONDITION_HEADERS.keys():
                next_value = cell(row, i + 1)
                if next_value is not None:
                    metadata[name] = str(next_value).strip()
    return metadata


def wide_parameters(sheet, rows, header_index):
    headers = rows[header_index]
    names = [normalized(v) for v in headers]
    batch_col = next((i for i, n in enumerate(names) if n in BATCH_HEADERS), None)
    metadata = metadata_before(rows[:header_index])
    default_batch = next((v for k, v in metadata.items() if k in BATCH_HEADERS), "")
    units_row = rows[header_index + 1] if len(rows) > header_index + 1 else []
    possible_units = [
        v
        for j, v in enumerate(units_row)
        if j < len(names) and names[j] not in IGNORE_HEADERS and v not in (None, "")
    ]
    has_units_row = bool(possible_units) and all(
        unit_key(v) in UNITS or normalized(v) == "ph" for v in possible_units
    )
    grouped = defaultdict(list)
    for offset, row in useful_rows(rows[header_index + 1 :]):
        if has_units_row and offset == 1:
            continue
        if [normalized(v) for v in row] == names:
            continue
        batch = str(cell(row, batch_col) or "").strip() if batch_col is not None else default_batch
        grouped[batch].append((header_index + offset + 1, row))
    parameters = []
    for batch, observations in grouped.items():
        conditions = {
            CONDITION_HEADERS[k]: [v] for k, v in metadata.items() if k in CONDITION_HEADERS
        }
        for j, name in enumerate(names):
            if name in CONDITION_HEADERS:
                conditions[CONDITION_HEADERS[name]] = sorted(
                    {str(cell(r, j)) for _, r in observations if cell(r, j) is not None}
                )
            if split_parameter(str(headers[j]))[0] == "temperature":
                conditions["temperature"] = sorted(
                    {str(cell(r, j)) for _, r in observations if cell(r, j) is not None}
                )
        for j, header in enumerate(headers):
            if not str(header or "").strip() or names[j] in IGNORE_HEADERS:
                continue
            key, label, unit = split_parameter(
                str(header), cell(units_row, j) if has_units_row else ""
            )
            parameter = Parameter(key, label, unit, sheet, batch, conditions=conditions.copy())
            parameter.conditions.update(label_conditions(header))
            parameter.observations = [(cell(r, j), i, j + 1) for i, r in observations]
            parameters.append(parameter)
    return parameters


def long_parameters(sheet, rows, header_index):
    headers = rows[header_index]
    names = [normalized(v) for v in headers]
    parameter_col = next(i for i, n in enumerate(names) if n in PARAMETER_HEADERS)
    unit_col = next((i for i, n in enumerate(names) if n in UNIT_HEADERS), None)
    batch_col = next((i for i, n in enumerate(names) if n in BATCH_HEADERS), None)
    value_cols = [i for i, n in enumerate(names) if n in VALUE_HEADERS]
    if not value_cols:
        value_cols = [
            i for i, n in enumerate(names) if i != parameter_col and n and n not in IGNORE_HEADERS
        ]
    groups = {}
    for offset, row in useful_rows(rows[header_index + 1 :]):
        label = cell(row, parameter_col)
        if not label or normalized(label) in PARAMETER_HEADERS:
            continue
        explicit_unit = cell(row, unit_col) if unit_col is not None else ""
        key, display, unit = split_parameter(label, explicit_unit)
        for column in value_cols:
            batch = str(cell(row, batch_col) or "").strip() if batch_col is not None else ""
            if len(value_cols) > 1:
                batch = f"{batch} / {headers[column]}".strip(" /")
            identity = (key, unit, batch)
            if identity not in groups:
                groups[identity] = Parameter(key, display, unit, sheet, batch)
            parameter = groups[identity]
            parameter.conditions.update(label_conditions(label))
            parameter.observations.append(
                (cell(row, column), header_index + offset + 1, column + 1)
            )
            for j, n in enumerate(names):
                if n in CONDITION_HEADERS and cell(row, j) is not None:
                    condition = CONDITION_HEADERS[n]
                    parameter.conditions.setdefault(condition, [])
                    value = str(cell(row, j))
                    if value not in parameter.conditions[condition]:
                        parameter.conditions[condition].append(value)
    return list(groups.values())


def detect_parameters(source):
    result, warnings = [], list(source.parsed.get("warnings", []))
    for table in source.parsed.get("tables", []):
        rows = table.get("rows", [])
        index, layout = header_row(rows)
        if index is None:
            warnings.append(f"{table['sheet']}: no reliable parameter header detected")
            continue
        extracted = (long_parameters if layout == "long" else wide_parameters)(
            table["sheet"], rows, index
        )
        if not extracted:
            warnings.append(f"{table['sheet']}: no measurement columns detected")
        result.extend(extracted)
    if not source.parsed.get("tables"):
        warnings.append(
            "No structured tables available; use a table-based Excel, CSV or Word source"
        )
    return result, warnings
