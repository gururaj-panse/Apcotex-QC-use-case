"""A4 gridded MKF3/R01 form matching the supplied Altek reference."""

import io
from html import escape
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle

from app.modules.cases.report_content import form_date, investigation_sections, signatures
from app.modules.cases.report_fishbone import fishbone_diagram

WIDTH = A4[0] - 50


class Form:
    def __init__(self):
        self.body = ParagraphStyle("FormBody", fontName="Helvetica", fontSize=9.5, leading=11.5)
        self.bold = ParagraphStyle("FormBold", parent=self.body, fontName="Helvetica-Bold")
        self.center = ParagraphStyle(
            "FormCenter", parent=self.bold, alignment=TA_CENTER, fontSize=10.5, leading=12.5
        )

    def p(self, value, style=None):
        text = "Not recorded" if value is None or value == "" else str(value)
        return Paragraph(escape(text).replace("\n", "<br/>"), style or self.body)

    def table(self, rows, widths=None, spans=(), header_rows=0, minimum=None):
        table = Table(
            rows,
            colWidths=widths or [WIDTH],
            repeatRows=header_rows,
            minRowHeights=minimum,
            hAlign="LEFT",
            splitInRow=1,
        )
        table.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#999999")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 3),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    *[("SPAN", start, end) for start, end in spans],
                ]
            )
        )
        return table

    def section(self, title, text):
        return self.table([[self.p(title, self.bold)], [self.p(text)]], header_rows=1)

    def heading(self, title):
        return self.table([[self.p(title, self.center)]])

    def header(self):
        metadata = [
            [
                self.p(
                    "QUALITY, ENVIRONMENT, OCCUPATIONAL HEALTH & SAFETY MANAGEMENT SYSTEM",
                    self.center,
                ),
                "",
                "",
                "",
            ],
            [
                self.p(
                    "(Based on ISO 9001:2015, ISO 14001:2015, ISO 45001:2018 and ISO 50001:2018)"
                ),
                "",
                "",
                "",
            ],
            [
                self.p("DOCUMENT NAME", self.bold),
                self.p("CORRECTIVE ACTION REPORT FOR NON-CONFORMITY"),
                "",
                "",
            ],
            [self.p("DOCUMENT\nNUMBER", self.bold), self.p("MKF3/R01"), "", ""],
            [
                self.p("ISSUE NO.", self.bold),
                self.p("01"),
                self.p("ISSUE DATE", self.bold),
                self.p("01/07/2021"),
            ],
            [
                self.p("REV.NO.", self.bold),
                self.p("02"),
                self.p("REV.DATE", self.bold),
                self.p("01/10/2025"),
            ],
            [self.p("REVIEW DATE", self.bold), self.p("01/10/2025"), "", ""],
        ]
        spans = [((0, i), (3, i)) for i in (0, 1)]
        spans += [((1, i), (3, i)) for i in (2, 3, 6)]
        details = self.table(metadata, [(WIDTH - 124) / 4] * 4, spans=spans)
        logo = Path(__file__).resolve().parents[4] / "frontend/public/apcotex-report-logo.jpg"
        image = Image(str(logo), width=100, height=84.45)
        result = self.table([[image, details]], [118, WIDTH - 118])
        result.setStyle(TableStyle([("VALIGN", (0, 0), (0, 0), "MIDDLE")]))
        return result


def pdf_report(data, include_annex=False):
    form = Form()
    analysis, preliminary = investigation_sections(data)
    story, rows = [], []
    for label, value in (
        ("Name of the Customer", data.get("customer")),
        ("Material Description", data.get("product")),
        ("Complaint Statement", data.get("statement")),
        ("Quantity (in Kgs)", data.get("quantity")),
        ("Lot No/Batch No.", data.get("batch")),
        ("Any Other Information", data.get("other")),
    ):
        rows.append([form.p(label, form.bold), form.p(value), "", ""])
    rows.append(
        [
            form.p("Complaint Received By", form.bold),
            form.p(data.get("receivedBy")),
            form.p("Date of Complaint", form.bold),
            form.p(form_date(data.get("date"))),
        ]
    )
    story.append(form.table(rows, [WIDTH / 4] * 4, spans=[((1, i), (3, i)) for i in range(6)]))
    story.append(form.section("Analysis of Complaint/Defective Samples", analysis))
    story.append(form.section("PRELIMINARY ACTIONS/CORRECTIONS", preliminary))
    why_title = (
        'IDENTIFICATION OF ROOT CAUSE ("5-why approach" may be used here to drill down '
        "each shortlisted cause till the root cause is found)"
    )
    why_rows = [
        [form.p(why_title, form.bold), "", ""],
        [
            form.p("WHY", form.center),
            form.p("CAUSE OF DEFECT\n(Why the problem occurred)", form.center),
            form.p(
                "OUTFLOW CAUSE\n(Why the problem could not be detected at the vendor end "
                "before the material was shipped out)",
                form.center,
            ),
        ],
    ]
    for i, why in enumerate(data.get("whys") or [""] * 5):
        why_rows.append(
            [form.p(f"Why {i + 1}"), form.p(why), form.p(data.get("escape") if i == 0 else "-")]
        )
    story.append(
        form.table(
            why_rows,
            [WIDTH / 3] * 3,
            spans=[((0, 0), (2, 0))],
            header_rows=2,
        )
    )
    causes = "\n".join(
        f"{i + 1}. {cause['description']} [{cause['status']}]\n"
        f"Outflow: {cause.get('outflow') or 'Not recorded'}"
        for i, cause in enumerate(data.get("causes", []))
    )
    cause_title = (
        "ROOT CAUSE ANALYSIS FOR THE PROBLEM (Fish-bone diagram or any other Quality Tool "
        "may be used here to identify potential causes)"
    )
    if data.get("causes"):
        cause_rows = [
            [form.p(cause_title, form.bold)],
            [fishbone_diagram(data["causes"], WIDTH - 6)],
        ]
        if len(data["causes"]) > 6:
            cause_rows.append(
                [
                    form.p(
                        "Fishbone overview shows the first six causes, as in the RCA workbench. "
                        "Full details of all recorded causes follow."
                    )
                ]
            )
        cause_rows.append([form.p(causes)])
        story.append(form.table(cause_rows, header_rows=1))
    else:
        story.append(form.section(cause_title, causes))
    # Preserve the reference's two-part form without clipping longer cases to two pages.
    story.append(PageBreak())
    story.append(form.section("Short listed causes (Potential reasons)", data.get("occurrence")))
    action_title = (
        "CORRECTIVE ACTION PLAN (TO ELIMINATE THE ROOT CAUSES FOR THE "
        "NON-CONFORMITY AND OUTFLOW CAUSE)"
    )
    action_rows = [
        [form.p(action_title, form.center), "", "", ""],
        [
            form.p("Sr.No.", form.center),
            form.p("CORRECTIVE ACTIONS", form.center),
            form.p("RESPONSIBILITY", form.center),
            form.p("TARGET DATE", form.center),
        ],
    ]
    actions = [a for a in data.get("actions", []) if a.get("included", True)]
    for i, action in enumerate(actions):
        description = action["description"]
        if action.get("proof"):
            description += "\nImplementation evidence:\n" + action["proof"]
        if action.get("implementationFiles"):
            description += "\nImplementation attachments:\n" + "\n".join(
                file["name"] + " (" + file["id"] + ")" for file in action["implementationFiles"]
            )
        action_rows.append(
            [
                form.p(f"{i + 1}."),
                form.p(description),
                form.p(action.get("owner")),
                form.p(form_date(action.get("due"))),
            ]
        )
    while len(action_rows) < 6:
        action_rows.append([form.p(f"{len(action_rows) - 1}."), "", "", ""])
    minimum = [0, 0, 24, 24, 24, 24] + [0] * max(0, len(action_rows) - 6)
    story.append(
        form.table(
            action_rows,
            [38, WIDTH * 0.39, WIDTH * 0.39, WIDTH * 0.22 - 38],
            spans=[((0, 0), (3, 0))],
            header_rows=2,
            minimum=minimum,
        )
    )
    story.append(
        form.section(
            "PREVENTIVE ACTIONS (HORIZONTAL DEPLOYMENT TO ELIMINATE THE ROOT CAUSE AT OTHER "
            "PLACES/PRODUCTS)",
            data.get("preventive"),
        )
    )
    story.append(
        form.section(
            "INCORPORATION IN THE PROCESS/SYSTEM "
            "(CHANGES IN PROCESS, WORK INSTRUCTIONS, SOPs etc.)",
            "Not recorded",
        )
    )
    effectiveness = data.get("effectiveness") or "Not recorded"
    for i, supply in enumerate(data.get("supplies", [])):
        if (
            supply.get("reference")
            or supply.get("evidence")
            or supply.get("evidenceFiles")
            or supply.get("result") != "Pending"
        ):
            effectiveness += (
                f"\nSupply {i + 1}: {supply.get('result', 'Pending')} | "
                f"{supply.get('reference', '')} | {supply.get('evidence', '')}"
            )
            for file in supply.get("evidenceFiles", []):
                effectiveness += f"\nVerification attachment: {file['name']} ({file['id']})"
    story.append(form.section("EFFECTIVENESS OF THE CORRECTIVE ACTION", effectiveness))
    story.append(
        form.table(
            [
                [form.p(v, form.bold if j in (0, 2) else None) for j, v in enumerate(row)]
                for row in signatures(data)
            ],
            [WIDTH * 0.30, WIDTH * 0.30, WIDTH * 0.10, WIDTH * 0.30],
        )
    )
    if include_annex:
        from app.modules.cases.report_annex import append_annex

        append_annex(story, form, data)
    output = io.BytesIO()
    header = form.header()
    _, header_height = header.wrap(WIDTH, A4[1])
    _, title_height = form.heading("CORRECTIVE ACTION REPORT").wrap(WIDTH, 30)
    doc = SimpleDocTemplate(
        output,
        pagesize=A4,
        leftMargin=19,
        rightMargin=19,
        topMargin=32 + header_height + title_height - 4,
        bottomMargin=24,
    )

    def decorate(canvas, document):
        canvas.saveState()
        header.drawOn(canvas, 25, A4[1] - 32 - header_height)
        title = form.heading("CORRECTIVE ACTION REPORT")
        _, height = title.wrap(WIDTH, 30)
        title.drawOn(canvas, 25, A4[1] - 34 - header_height - height)
        approved = data.get("approvedAt") and data.get("approvedRevision") == data.get("revision")
        status = (
            "Approved" if approved and data.get("status") in ("Approved", "Closed") else "Draft"
        )
        canvas.setFont("Helvetica", 7)
        canvas.drawString(
            25, 15, f"{status} | {data.get('site', '')} | Case revision {data['revision']}"
        )
        canvas.drawRightString(A4[0] - 25, 15, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=decorate, onLaterPages=decorate)
    return output.getvalue()
