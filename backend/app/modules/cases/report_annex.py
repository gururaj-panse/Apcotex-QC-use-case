"""Optional internal records, separate from the standard customer report form."""

from reportlab.platypus import PageBreak


def append_annex(story, form, data):
    story.append(PageBreak())
    story.append(form.heading("INTERNAL TRACEABILITY ANNEX"))
    if data.get("notes"):
        story.append(form.section("Saved investigation notes / draft history", data["notes"]))
    assessment = data.get("rcaAssessment")
    if assessment:
        story.append(
            form.section(
                "GENERATED RCA ASSESSMENT (review required)",
                f"{assessment['status']}\n{assessment['probable_cause']}\n"
                f"Confidence: {assessment['confidence']} - {assessment['confidence_basis']}",
            )
        )
        story.append(
            form.section("Supporting findings", "\n".join(assessment["supporting_findings"]))
        )
        story.append(
            form.section(
                "Missing evidence / verification",
                "\n".join(assessment["missing_evidence"]) or "None listed",
            )
        )
    for cause in data.get("causes", []):
        story.append(
            form.section(cause["description"] + " - " + cause["status"], cause.get("evidence"))
        )
    for evidence in data.get("evidence", []):
        story.append(
            form.section(
                evidence["name"] + " - " + evidence["kind"],
                evidence["id"] + "\n" + evidence.get("finding", ""),
            )
        )
    for action in data.get("actions", []):
        if not action.get("included", True):
            continue
        story.append(
            form.section(
                "Implementation evidence - " + action["description"],
                (action.get("proof") or "")
                + "\n".join(
                    "\nAttachment: " + file["name"] + " / " + file["id"]
                    for file in action.get("implementationFiles", [])
                )
                or "Pending implementation evidence",
            )
        )
    if data.get("feedback"):
        story.append(form.section("Customer feedback (recorded statement)", data["feedback"]))
    for ref in data.get("sourceRefs", []):
        story.append(
            form.section(
                "Historical source",
                f"{ref['name']} / {ref.get('sheet', '')} / "
                f"row {ref.get('row', '')} / SHA-256 {ref['sha256']}",
            )
        )
    story.append(form.section("Generation run IDs", "\n".join(data.get("generationRefs", []))))
