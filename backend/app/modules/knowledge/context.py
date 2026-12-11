import json
from collections import defaultdict, deque
from copy import deepcopy
from types import SimpleNamespace

from app.modules.cases.models import Message, SourceFile
from app.modules.knowledge.complaint_workbook import workbook_evidence
from app.modules.knowledge.parsers import message_time, unquoted


def numerical_context(findings):
    """Send calculated summaries rather than duplicating every cell locator in the LLM prompt."""
    output = []
    for finding in findings:
        if finding.get("kind") != "automatic_batch_comparison":
            output.append(finding)
            continue
        item = {
            k: finding.get(k) for k in ("classification", "method", "basis", "sources", "warnings")
        }
        if "selected_batches" in finding:
            item["selected_batches"] = finding["selected_batches"]
        workbook = finding.get("comparison_key", "").startswith("complaint-workbook:")
        same_workbook = len(finding.get("sources", [])) == 1
        item["rows"] = []
        for row in finding.get("rows", []):
            summary = {
                k: row.get(k)
                for k in (
                    "parameter",
                    "unit",
                    "difference",
                    "difference_unit",
                    "percent_difference",
                    "status",
                    "notes",
                )
            }
            if finding.get("comparison_key", "").startswith("complaint-workbook:"):
                for key in ("section", "reference_basis", "reference_specification"):
                    if key in row:
                        summary[key] = row[key]
            for side in ("complaint", "reference"):
                source = row.get(side)
                summary[side] = None
                if not source:
                    continue
                fields = ["sheet", "value", "count", "min", "max", "conditions"]
                if same_workbook or workbook:
                    # Both batches cite the single source listed above the rows.
                    fields = ["sheet", "value", "specification", "sample_context"]
                    if source.get("count", 0) > 1:
                        fields.extend(("count", "min", "max"))
                    if not same_workbook:
                        fields.append("source_id")
                else:
                    fields.extend(("source_id", "batch"))
                summary[side] = {k: source[k] for k in fields if k in source}
            item["rows"].append(summary)
        output.append(item)
    return output


def workbook_excerpts(source, report):
    if not report:
        return evidence_excerpts(source)
    summarized_sheets = {
        row["complaint"]["sheet"]
        for row in report["rows"]
        if row.get("section") == "dcs" and row.get("complaint")
    }
    sections = source.parsed.get("sections", [])
    retained = [
        section
        for section in sections
        if section.get("locator", {}).get("sheet") not in summarized_sheets
    ]
    excerpts, coverage = evidence_excerpts(SimpleNamespace(parsed={"sections": retained}))
    coverage["numerically_summarized_sections"] = len(sections) - len(retained)
    coverage["numerically_summarized_sheets"] = sorted(summarized_sheets)
    return excerpts, coverage


def evidence_excerpts(source, max_sections=None, max_characters=18000):
    """Pack exact repeats losslessly, then balance unique text within the character budget.

    Coverage counts original sections, including all locations of repeated text. The original
    parsed document is unchanged. Row counts alone must not discard otherwise affordable evidence.
    """
    sections = source.parsed.get("sections", [])
    unique = {}
    for section in sections:
        key = json.dumps(
            {k: v for k, v in section.items() if k != "locator"},
            sort_keys=True,
            ensure_ascii=False,
        )
        if key not in unique:
            unique[key] = {"section": deepcopy(section), "count": 1}
        else:
            entry = unique[key]
            entry["count"] += 1
            entry["section"].setdefault("additional_locators", []).append(
                deepcopy(section.get("locator", {}))
            )

    groups = defaultdict(deque)
    for entry in unique.values():
        locator = entry["section"].get("locator", {})
        groups[str(locator.get("sheet", locator.get("page", "document")))].append(entry)
    selected, consumed = [], 0
    covered, reasons = 0, set()
    while groups and (max_sections is None or len(selected) < max_sections):
        for name in list(groups):
            entry = groups[name].popleft()
            section = entry["section"]
            text = section.get("text", "")
            if consumed + len(text) <= max_characters:
                selected.append(section)
                consumed += len(text)
                covered += entry["count"]
            else:
                reasons.add("character_limit")
            if not groups[name]:
                del groups[name]
            if max_sections is not None and len(selected) == max_sections:
                break
    if groups:
        reasons.add("section_limit")
    return selected, {
        "total_sections": len(sections),
        "included_sections": covered,
        "omitted_sections": len(sections) - covered,
        "excerpt_count": len(selected),
        "compacted_sections": covered - len(selected),
        "included_characters": consumed,
        "character_limit": max_characters,
        "omission_reasons": sorted(reasons),
    }


def context_for(db, case, historical):
    data = case.data
    workbooks = workbook_evidence(db, case)
    reports_by_source = {
        report["sources"][0]["source_id"]: report for report in workbooks["reports"]
    }
    current = []
    allowed = []
    emails = []
    for file in data.get("files", []):
        source = db.get(SourceFile, file["id"])
        if source and source.plant == case.plant:
            excerpts, coverage = workbook_excerpts(source, reports_by_source.get(source.id))
            allowed.append(source.id)
            current.append(
                {
                    "id": source.id,
                    "name": source.name,
                    "sha256": source.sha256,
                    "classification": (
                        "Original complaint document; customer claim, not verified fact"
                    ),
                    "parse_status": source.parse_status,
                    "warnings": source.parsed.get("warnings", []),
                    "excerpts": excerpts,
                    "coverage": coverage,
                }
            )
    for e in data.get("evidence", []):
        source = db.get(SourceFile, e["id"])
        if source and source.plant == case.plant and e.get("reviewed"):
            excerpts, coverage = workbook_excerpts(source, reports_by_source.get(source.id))
            allowed.append(source.id)
            current.append(
                {
                    "id": source.id,
                    "name": source.name,
                    "sha256": source.sha256,
                    "classification": e["kind"],
                    "reviewed_findings": e["finding"],
                    "parse_status": source.parse_status,
                    "warnings": source.parsed.get("warnings", []),
                    "excerpts": excerpts,
                    "coverage": coverage,
                }
            )
    for message_id in data.get("emailIds", []):
        message = db.get(Message, message_id)
        if message and message.plant == case.plant and message.data.get("reviewed"):
            allowed.append(message.id)
            m = message.data
            emails.append(
                {
                    "id": message.id,
                    "sha256": message.sha256,
                    "date": m["date"],
                    "from": m["from"],
                    "subject": m["subject"],
                    "classification": (
                        "Customer claim or company response; not independently verified"
                    ),
                    "body": unquoted(m["body"])[:6000],
                }
            )
    emails.sort(key=lambda m: message_time(m["date"]))
    findings = workbooks["reports"] or data.get("numericFindings", [])
    # Calculations may cite attached structured sources even before a human labels raw evidence.
    attached = {f["id"] for f in [*data.get("files", []), *data.get("evidence", [])]}
    for finding in findings:
        for ref in finding.get("sources", []):
            source = db.get(SourceFile, ref.get("source_id"))
            registered = finding.get("registered_reference", {})
            if (
                source
                and source.plant == case.plant
                and (
                    source.id in attached
                    or (
                        source.id == registered.get("source_id")
                        and source.sha256 == registered.get("sha256")
                    )
                )
            ):
                allowed.append(source.id)
    allowed.extend(hit["id"] for hit in historical)
    return {
        "complaint": {
            k: data.get(k)
            for k in (
                "id",
                "site",
                "customer",
                "product",
                "date",
                "batch",
                "quantity",
                "statement",
                "notes",
                "causes",
                "whys",
                "occurrence",
                "escape",
                "other",
                "effectiveness",
                "rcaAssessment",
            )
        },
        "emails": emails,
        "unreviewed_email_ids": [i for i in data.get("emailIds", []) if i not in allowed],
        "unreviewed_evidence_ids": [
            e["id"] for e in data.get("evidence", []) if not e.get("reviewed")
        ],
        "quantity_unit": "kg",
        "evidence": current,
        "numerical_findings": numerical_context(findings),
        "workbook_parsing": {k: workbooks[k] for k in ("pending", "failed", "unrecognized")},
        "historical_analogies": historical,
        "allowed_reference_ids": allowed,
        "limits": (
            "Workbook DCS sheets represented by numerical_findings are summarized by tag "
            "with count, minimum, maximum and mean. Coverage reports their raw section counts "
            "separately as numerically_summarized_sections. "
            "Email bodies capped at 6000 characters; source excerpts balanced across sheets/pages "
            "within 18000 text characters per source, with no default section-count cap. "
            "Exact repeated section text is sent once with additional_locators preserving every "
            "source location; coverage counts all represented original sections. "
            "Repeated text at different locations does not establish independent verification. "
            "Original sources remain available; request narrower evidence if incomplete."
        ),
    }
