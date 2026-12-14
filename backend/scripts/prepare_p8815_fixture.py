"""Build synthetic source matrices/supporting records. Original workbooks are read-only.

The XLSX is authored separately with the bundled artifact-tool runtime, not openpyxl.
"""

import csv
import hashlib
import json
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "examples" / "synthetic-p8815"
REFERENCE_ROOT = Path("7. QC analytics and RCA Use case")
SOURCE = (
    ROOT
    / REFERENCE_ROOT
    / "Taloja plant Data/P-8815 data"
    / "P 8815 complaint data for AI Updated.xlsx"
)
if not SOURCE.is_file():
    SOURCE = ROOT / "unwanted" / SOURCE.relative_to(ROOT)
CUSTOMER = "SYNTHETIC Paperboard Trials Ltd"
BATCH = "SYN-P8815-261125-A"
REFERENCE = "SYN-P8815-261126-B"
LABEL = "SYNTHETIC — TEST ONLY. All names, results and events are invented."
STATEMENT = (
    "SYNTHETIC TEST ONLY: Customer paper-coating trial using APCOTEX P 8815, batch "
    f"{BATCH}, gave weak dry-pick/bond performance and coating dusting. "
    "Customer requests joint testing and RCA/CAPA before using the remaining material. "
    "23 MT supplied; 2 MT used in trial and 21 MT held. No personal injury reported."
)
CONSTRAINTS = (
    "SYNTHETIC proposed action owners/dates supplied for planning: Customer Process Engineer "
    "correct recipe by 2026-12-04; Apcotex Technical Service repeat application trial by "
    "2026-12-05; Quality Manager introduce recipe verification/change-control by 2026-12-07. "
    "Effectiveness: three subsequent supplies, recipe independently checked at 12 dry binder "
    "parts per 100 dry pigment, three replicate bond results each >=300 N/m; record customer "
    "feedback. These are fictional test criteria, not Apcotex specifications."
)
VERIFICATION = """SYNTHETIC — TEST ONLY. SYN-VER-01, jointly reviewed 2026-12-02.
All records/results below are invented for testing, not actual customer or Apcotex evidence.
Purpose: discriminate batch-related performance from the applied coating recipe.
Sample custody: sealed dispatch retain A, customer return A, and reference retain B have
documented synthetic labels/receipt signatures; no dilution or contamination observed.
Dispatch/return QC and transport: see paired QC files; seals intact; 22–29 deg C transport;
closed storage, same sampling method, same 25 deg C conditioning and calibrated instruments.
SYN-APP-12 is a FICTIONAL approved trial recipe: 12 dry binder parts per 100 dry pigment.
Recipe export SYN-RECIPE-01 shows actual trial used 6 dry binder parts per 100 dry pigment.
Change log: a copied legacy recipe stored 12 WET binder parts at about 50% solids, yielding
6 DRY parts. SYN-APP-12 requires 12 DRY parts (about 24 WET at 50% solids).
Customer recipe record has no independent dry/wet basis review field or reviewer signature.
Controlled crossover: same pigment lot, paper substrate, coat weight 12 g/m2, drying 110 deg C
for 90 seconds, conditioning 23 deg C/50% RH; order alternated; three fresh replicates/cell.
Batch A at 6 dry parts: bond 208, 211, 214 N/m; coating dusting observed in all 3.
Batch B at 6 dry parts: bond 216, 220, 224 N/m; coating dusting observed in all 3.
Batch A at 12 dry parts: bond 338, 342, 340 N/m; no dusting in all 3.
Batch B at 12 dry parts: bond 348, 352, 350 N/m; no dusting in all 3.
Fictional acceptance criterion SYN-APP-12: each replicate >=300 N/m and no visible dusting.
Calibrated synthetic bond tester SYN-BT-01: daily reference check passed at 301 N/m against
fictional 300 +/-5 N/m reference; operator SYN Technical Service witnessed all runs.
No other factor intentionally varied; inference limited to these bench trials, not every
customer production condition. A full production repeat and three supplies remain outstanding.
Batch release QC covers latex properties, not the customer's recipe setup or application trial.
No evidence of a manufacturing temperature excursion, off-spec release or faulty instrument.
This record contains observations, not a pre-approved root-cause conclusion.
"""


def write_csv(name, rows):
    with (OUT / name).open("w", newline="", encoding="utf-8") as stream:
        csv.writer(stream).writerows(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    book = openpyxl.load_workbook(SOURCE, read_only=True, data_only=True)
    sheets = []
    for index, sheet in enumerate(book):
        original = [list(row) for row in sheet.values]
        if index == 0:
            rows = [
                original[0][:17],
                [
                    "SYNTHETIC Complaint batch",
                    "SYN-01",
                    "02.12.2026",
                    CUSTOMER,
                    STATEMENT,
                    f"APCOTEX P 8815 / {BATCH}, 23.0 MT",
                    "Investigation pending. Review controlled trial observations; no approved RCA.",
                    "Hold unused 21 MT; preserve samples; review recipe and joint testing.",
                    "Paper",
                    "Trial stopped; commercial impact not assessed",
                    "Open",
                    LABEL,
                    0,
                    "Draft pending investigation",
                    "Not yet verified",
                    "Pending",
                    "Undecided pending review",
                ],
                [
                    "SYNTHETIC OK batch",
                    "SYN-02",
                    "02.12.2026",
                    "SYNTHETIC Reference",
                    "Reference for controlled crossover; not historical proof",
                    REFERENCE,
                ],
            ]
        elif index in (1, 2):
            # Retain original field locations, headings and specification text only.
            rows = [[None] * 10 for _ in original]
            for r, row in enumerate(original):
                for col in (1, 3, 7):
                    if col < len(row):
                        rows[r][col] = row[col]
                if 33 <= r <= 48 and len(row) > 4:
                    rows[r][4] = row[4]
            values = {
                3: (3, LABEL),
                4: (5, "SYNTHETIC Information regarding customer complaint"),
                5: (5, "SYN-MKT-F-09 (layout reference only)"),
                6: (5, "TEST"),
                7: (5, "02.12.2026"),
                9: (4, "SYNTHETIC Details"),
                10: (4, CUSTOMER),
                11: (4, "APCOTEX P 8815 — SYNTHETIC"),
                12: (4, f"{BATCH}/25.11.2026" if index == 1 else f"{REFERENCE}/26.11.2026"),
                13: (4, "23.0 MT"),
                14: (4, STATEMENT if index == 1 else "SYNTHETIC OK reference"),
                17: (4, "One tanker, 23 MT; 21 MT held; 2 MT used"),
                18: (4, "02.12.2026"),
                19: (4, "No photographs supplied"),
                20: (4, "SYNTHETIC Details"),
                21: (4, "25.11.2026" if index == 1 else "26.11.2026"),
                22: (4, "SYN-R111 & SYN-R211"),
                23: (4, "SYN PT 800"),
                24: (4, "No recorded change in synthetic DTP"),
                25: (4, "No recorded change"),
                26: (4, "No abnormality identified in supplied synthetic records"),
                27: (4, "24.11.2026 / 1 batch"),
                28: (4, "SYN PT 800"),
                29: (4, "SYN Packing Operator"),
                30: (4, "2nd shift"),
                31: (4, "Closed tanker; 22–29 deg C; seals intact (synthetic log)"),
                33: (4, "SYNTHETIC Quality control results"),
            }
            for r, (col, value) in values.items():
                if r <= len(rows):
                    rows[r - 1][col] = value
            rows[5][9] = "02.12.2026"
            rows[6][9] = "02.12.2026"
            qc = [6.20, 49.8, 440, 51.5] if index == 1 else [6.25, 49.9, 480, 52.0]
            for start in (35, 41):
                for j, value in enumerate(qc):
                    rows[start + j - 1][8] = value
            if index == 1:
                for j, value in enumerate([6.19, 49.7, 445, 51.6]):
                    rows[45 + j][8] = value
                for r, value in {
                    52: "Tanker, 23 MT",
                    53: "SYNTHETIC reference retained; no actual customer reused",
                    54: "27.11.2026",
                    57: "Pending RCA. See SYN-VER-01 controlled crossover observations.",
                }.items():
                    rows[r - 1][4] = value
            else:
                rows[44][4] = "No returned sample; reference batch for synthetic controlled trials"
                for r, value in {
                    49: "Tanker, 23 MT",
                    50: "SYNTHETIC Reference only",
                    51: "28.11.2026",
                    54: "No actual customer data or approved conclusion",
                }.items():
                    if r <= len(rows):
                        rows[r - 1][4] = value
        elif index in (3, 4):
            rows = [original[0][:48], original[1][:48]]
            row = [None] * 48
            values = {
                0: "25.11.2026" if index == 3 else "26.11.2026",
                1: "SYNTHETIC A" if index == 3 else "SYNTHETIC B",
                2: BATCH if index == 3 else REFERENCE,
                3: "SYN-R111",
                4: 34,
                6: "Clear — SYNTHETIC",
                7: 9.1,
                8: 1.1,
                9: "06:30",
                10: "SYN Officer",
                12: 2.8,
                13: 102,
                14: "06:45",
                15: "SYN Officer",
                17: 4.5,
                18: "07:00",
                19: "SYN Officer",
                21: "SYN-R111",
                22: 52.8,
                23: 5.2,
                24: 950,
                25: 154,
                26: "SYN Chemist",
                28: "SYN-ISV04",
                29: 6.2,
                30: 49.8,
                31: 440 if index == 3 else 480,
                32: 160 if index == 3 else 155,
                33: 154 if index == 3 else 156,
                34: "As synthetic DTP",
                35: "SYN Chemist",
                37: "27.11.2026" if index == 3 else "28.11.2026",
                38: "SYNTHETIC P 8815",
                39: "SYN-ISV04",
                40: BATCH if index == 3 else REFERENCE,
                41: "Milky white pourable liquid",
                42: 6.2 if index == 3 else 6.25,
                43: 49.8 if index == 3 else 49.9,
                44: 440 if index == 3 else 480,
                45: 51.5 if index == 3 else 52,
                46: 160 if index == 3 else 155,
                47: 154 if index == 3 else 156,
            }
            for col, value in values.items():
                row[col] = value
            rows.append(row)
            rows.append([LABEL])
            for step in (
                "Aqueous charge",
                "Emulsifier charge",
                "Initiator preparation",
                "Polymerisation",
                "Degassing",
                "ISV adjustment",
                "QC release",
                "Sealed tanker dispatch",
            ):
                rows.append(
                    [
                        f"SYNTHETIC Process step: {step}",
                        "Reviewed; no deviation in supplied fictional record",
                    ]
                )
        else:
            rows = [r[:22] for r in original[:5]]
            # Keep original sensor tags/units/header rows; all new readings invented.
            for minute in range(12):
                rows.append(
                    [
                        "25/11/2026" if index == 5 else "26/11/2026",
                        f"08:{minute:02}:00",
                        82 + minute % 2,
                        120,
                        110,
                        8,
                        12,
                        15,
                        800 + minute * 5,
                        20,
                        18,
                        0.8,
                        83,
                        122,
                        112,
                        8,
                        12,
                        15,
                        810 + minute * 5,
                        21,
                        19,
                        0.8,
                    ]
                )
            rows.append(
                [
                    LABEL,
                    "SYNTHETIC 12-minute matched polymerisation window only; "
                    "not a complete plant DCS export",
                ]
            )
        sheets.append(
            {"name": sheet.title, "rows": rows, "kind": "form" if index in (1, 2) else "table"}
        )
    book.close()
    verification_rows = [[LABEL], ["Record", "Observation / evidence; not an approved RCA"]]
    verification_rows += [
        [f"SYN-VER-{i:02}", line] for i, line in enumerate(VERIFICATION.splitlines(), 1)
    ]
    verification_rows.append(["Planning constraints", CONSTRAINTS])
    sheets.append(
        {"name": "Verification evidence", "rows": verification_rows, "kind": "verification"}
    )
    (OUT / "workbook-source.json").write_text(
        json.dumps(sheets, ensure_ascii=False), encoding="utf-8"
    )
    (OUT / "SYN-VER-01-controlled-trials.txt").write_text(
        VERIFICATION + "\n" + CONSTRAINTS, encoding="utf-8"
    )
    (OUT / "SYN-HISTORY-VER-01.txt").write_text(
        "SYNTHETIC TEST ONLY. Separate historical control record SYN-HIST-VER-01, 2026-11-20.\n"
        "Fictional customer SYN Historical Paper Trial, batch SYN-HIST-261118, "
        "application failure.\n"
        "Witnessed matched bench trials at 6 dry binder parts gave bond 212/218/215 N/m; "
        "at specified 12 dry parts gave 336/341/339 N/m, fictional criterion >=300 N/m.\n"
        "Recipe audit documented copied wet/dry basis mismatch and absent independent review.\n"
        "A separate synthetic officer reviewed these observations. This is not the new complaint "
        "and cannot prove a new case. Manager approval is performed through the application "
        "only inside the isolated live test database. No actual Apcotex history is validated.\n",
        encoding="utf-8",
    )
    for name, batch, qc in [
        ("SYN-QC-complaint.csv", BATCH, [6.2, 49.8, 440, 51.5, 160, 154]),
        ("SYN-QC-reference.csv", REFERENCE, [6.25, 49.9, 480, 52.0, 155, 156]),
    ]:
        write_csv(
            name,
            [
                [
                    "Record classification",
                    "Batch",
                    "pH at 25 C",
                    "NVM (%)",
                    "Viscosity (mPa.s)",
                    "Surface tension (mN/m)",
                    "VOC (ppm)",
                    "Particle size (nm)",
                ],
                [LABEL, batch, *qc],
            ],
        )
    write_csv(
        "SYN-RECIPE-01.csv",
        [
            [
                "Classification",
                "Record",
                "Recipe basis",
                "Dry binder parts/100 dry pigment",
                "Independent reviewer",
            ],
            [LABEL, "Approved SYN-APP-12", "Dry basis", 12, "SYN Technical Service"],
            [
                LABEL,
                "Customer trial recipe export",
                "12 wet parts at 50% solids",
                6,
                "Missing review field",
            ],
        ],
    )
    for i, (date, subject, body) in enumerate(
        [
            (
                "Mon, 30 Nov 2026 10:00:00 +0530",
                "SYNTHETIC P 8815 application trial planning",
                f"SYNTHETIC TEST ONLY. We plan a paper-coating trial with {BATCH}. "
                "Please confirm the dry/wet binder recipe basis.",
            ),
            (
                "Wed, 02 Dec 2026 08:30:00 +0530",
                "Re: SYNTHETIC P 8815 application trial planning",
                STATEMENT,
            ),
        ],
        1,
    ):
        msg = EmailMessage(policy=SMTP)
        msg["From"] = "trial.engineer@example.invalid"
        msg["To"] = "technical.service@apcotex-demo.invalid"
        msg["Cc"] = "quality@apcotex-demo.invalid"
        msg["Date"] = date
        msg["Subject"] = subject
        msg["Message-ID"] = f"<syn-p8815-{i}@example.invalid>"
        if i == 2:
            msg["In-Reply-To"] = "<syn-p8815-1@example.invalid>"
            msg["References"] = "<syn-p8815-1@example.invalid>"
        msg.set_content(body)
        (OUT / f"SYN-email-{i:02}.eml").write_bytes(msg.as_bytes())
    metadata = {
        "id": "SYN-P8815-2026-001",
        "site": "Taloja",
        "customer": CUSTOMER,
        "product": "APCOTEX P 8815",
        "date": "2026-12-02",
        "batch": BATCH,
        "quantity": "23000",
        "receivedBy": "SYN Quality Officer",
        "category": "Application performance",
        "severity": "Medium",
        "statement": STATEMENT,
        "other": CONSTRAINTS,
        "notes": LABEL + " Current findings must be reviewed; no cause is prevalidated.",
    }
    (OUT / "registration.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (OUT / "provenance.json").write_text(
        json.dumps(
            {
                "classification": LABEL,
                "primary_reference": str(SOURCE.relative_to(ROOT)),
                "primary_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                "copied_content": "Sheet names, field labels, sensor tags and reference "
                "specification text only; no original customer results reused.",
                "limitations": "Synthetic bench criteria, recipe, results and action targets "
                "are invented; not Apcotex-approved technical specifications. "
                "Original P-8815 case remains unresolved.",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(
        "Prepared synthetic source matrices, paired QC, controlled trial observations and two EMLs."
    )


if __name__ == "__main__":
    main()
