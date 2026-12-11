"""Generate clearly synthetic manual test inputs; never write records to the database."""

import csv
import io
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "examples/synthetic-complaint"

STATEMENT = (
    "SYNTHETIC TEST ONLY. Three drums from batch DEMO-T-001 appeared thicker than normal "
    "when opened. The customer reports poor flow during application and has stopped using "
    "the remaining material. Affected shipment quantity: 1000 kg. Root cause is unknown."
)

EVIDENCE = """SYNTHETIC TEST ONLY - fictional records, not Apcotex technical specifications.
Customer: Demo Coatings - TEST ONLY
Product: DEMO LATEX A (fictional). Plant: Taloja. Batch: DEMO-T-001.

QC: All six viscosity readings in the supplied CSVs use the same fictional test method,
instrument and temperature (25 deg C). Readings are in mPa.s. The three complaint-batch
readings are 700, 720, 740; the three reference-batch readings are 480, 500, 520.
The demo acceptance range is 450-550 mPa.s. This is not an official product limit.

Production: The fictional DCS record reports a 44 deg C hold from 09:10 to 09:40 on
2026-11-27. The fictional demonstration SOP gives a maximum hold temperature of 35 deg C.
Instrument calibration and alarm-function records have not been supplied.

Release controls: A release measurement of 510 mPa.s was recorded at 08:30, before
the reported hold. No post-hold release-test record was supplied. Absence of the record
does not establish whether a later test was performed.

Gaps: No controlled experiment links the temperature excursion to thickening.
Customer storage and transport records are missing. A mechanism has not been established.
No actual corrective action, satisfactory supply or customer acceptance is documented.
Reported source observations are synthetic test facts only. Root causes remain hypotheses.
"""


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    (TARGET / "investigation-evidence.txt").write_text(EVIDENCE, encoding="utf-8")
    for name, values in (
        ("complaint-qc.csv", [700, 720, 740]),
        ("reference-qc.csv", [480, 500, 520]),
    ):
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(["viscosity_mPa_s", "sample_id", "temperature_deg_C", "dataset"])
        for i, value in enumerate(values, 1):
            writer.writerow([value, f"SYNTHETIC-{i}", 25, "SYNTHETIC TEST ONLY"])
        (TARGET / name).write_text(stream.getvalue(), encoding="utf-8")
    message = EmailMessage()
    message["From"] = "Demo Customer <customer@example.invalid>"
    message["To"] = "Demo Quality Team <quality@example.invalid>"
    message["Subject"] = "SYNTHETIC TEST ONLY - thickening in DEMO-T-001"
    message["Date"] = "Tue, 01 Dec 2026 10:00:00 +0530"
    message["Message-ID"] = "<apcotex-synthetic-demo-t001@example.invalid>"
    message.set_content(STATEMENT + "\n\nPlease investigate. No cause has been confirmed.")
    (TARGET / "customer-complaint.eml").write_bytes(message.as_bytes(policy=SMTP))
    styles = getSampleStyleSheet()
    story = [Paragraph("SYNTHETIC COMPLAINT - TEST ONLY", styles["Title"]), Spacer(1, 5 * mm)]
    rows = [
        ["Field", "Test value"],
        ["Customer", "Demo Coatings - TEST ONLY"],
        ["Plant", "Taloja"],
        ["Product", "DEMO LATEX A (fictional)"],
        ["Batch", "DEMO-T-001"],
        ["Received date", "2026-12-01"],
        ["Affected shipment", "1000 kg"],
        ["Category", "Viscosity"],
        ["Severity", "Medium"],
    ]
    table = Table(rows, colWidths=[48 * mm, 112 * mm])
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#b8c7d5")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eaf3fc")),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.extend(
        [
            table,
            Spacer(1, 6 * mm),
            Paragraph("Customer-reported complaint", styles["Heading2"]),
            Paragraph(STATEMENT, styles["BodyText"]),
            Spacer(1, 5 * mm),
            Paragraph("Testing boundary", styles["Heading2"]),
            Paragraph(
                "All names, measurements and limits in this pack are fictional. "
                "Use manual registration; document-to-field inference is not implemented. "
                "Keep this case unapproved in the current business database.",
                styles["BodyText"],
            ),
        ]
    )
    SimpleDocTemplate(
        str(TARGET / "complaint.pdf"),
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    ).build(story)
    print("Generated five synthetic test inputs; no database records were created.")


if __name__ == "__main__":
    main()
