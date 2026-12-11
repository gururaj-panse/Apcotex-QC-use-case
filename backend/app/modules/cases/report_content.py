"""Map saved case content to the MKF3/R01 form without inferring missing facts."""

from datetime import datetime, timedelta, timezone


def form_date(value):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo:
            parsed = parsed.astimezone(timezone(timedelta(hours=5, minutes=30)))
        return parsed.strftime("%d/%m/%Y")
    except (AttributeError, TypeError, ValueError):
        return value or "Not recorded"


def investigation_sections(data):
    notes = data.get("notes", "")
    before, marker, generated = notes.rpartition("\nGenerated analysis (draft): ")
    if not marker:
        return notes, "Not recorded"
    analysis, separator, remainder = generated.partition("\nProposed preliminary corrections: ")
    if not separator:
        return notes, "Not recorded"
    preliminary, _, recommendations = remainder.partition("\nInvestigation recommendations:\n")
    investigator_notes = before.partition("\nGenerated analysis (draft): ")[0]
    analysis = "\n".join(part.strip() for part in (investigator_notes, analysis) if part.strip())
    if recommendations:
        analysis += "\nInvestigation recommendations:\n" + recommendations
    return analysis, preliminary or "Not recorded"


def signatures(data):
    activity = data.get("activity", [])
    prepared = next(
        (a for a in activity if a.get("text") == "Investigation updated / package submitted"), {}
    )
    approved = (
        data.get("status") in ("Approved", "Closed")
        and data.get("approvedRevision") == data.get("revision")
        and bool(data.get("approvedAt"))
    )
    reviewer = next(
        (
            a.get("actor")
            for a in activity
            if a.get("text", "").startswith(
                ("Manager decision: approve", "Manager decision: validate_history")
            )
        ),
        "Not recorded",
    )
    return [
        [
            "CAPA Prepared By:",
            prepared.get("actor") or data.get("owner"),
            "Date :",
            form_date(prepared.get("at")),
        ],
        [
            "Reviewed and approved By:",
            reviewer if approved else "Pending",
            "Date :",
            form_date(data.get("approvedAt")) if approved else "Pending",
        ],
    ]
