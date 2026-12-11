from email.errors import HeaderParseError
from email.headerregistry import Address
from email.message import EmailMessage
from email.policy import SMTP

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.modules.auth.dependencies import csrf_guard, require
from app.modules.auth.models import User
from app.modules.cases.report_pdf import pdf_report as pdf_report
from app.modules.cases.router import get_case
from app.modules.cases.workflow import check_version

router = APIRouter(tags=["reports"])


class OutlookDraft(BaseModel):
    expected_version: int
    recipient: str = Field(min_length=1, max_length=254)
    subject: str = Field(min_length=1, max_length=255)
    message: str = Field(max_length=10000)


def report_filename(case):
    label = "rca-capa" if case.id.startswith("HIST-") else case.id
    return f"{label}-R{case.data['revision']}"


@router.get("/complaints/{case_id}/report.pdf")
def report(
    case_id: str,
    include_annex: bool = False,
    db: Session = Depends(get_session),
    user: User = Depends(require("reports")),
):
    case = get_case(db, case_id)
    return Response(
        pdf_report(case.data, include_annex=include_annex),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{report_filename(case)}.pdf"',
            "Cache-Control": "no-store",
        },
    )


@router.post("/complaints/{case_id}/report/outlook-draft", dependencies=[Depends(csrf_guard)])
def outlook_draft(
    case_id: str,
    body: OutlookDraft,
    db: Session = Depends(get_session),
    user: User = Depends(require("approve")),
):
    case = get_case(db, case_id)
    check_version(case, body.expected_version)
    data = case.data
    if (
        data.get("status") not in ("Approved", "Closed")
        or not data.get("approvedAt")
        or data.get("approvedRevision") != data.get("revision")
    ):
        raise HTTPException(409, "Approve the current revision before preparing an Outlook draft")
    try:
        recipient = Address(addr_spec=body.recipient.strip())
        if not recipient.username or not recipient.domain:
            raise ValueError("Missing mailbox or domain")
    except (ValueError, HeaderParseError):
        raise HTTPException(422, "Enter one valid recipient email address") from None
    subject = body.subject.strip()
    if not subject or len(subject.splitlines()) != 1:
        raise HTTPException(422, "Enter a single-line email subject")

    name = report_filename(case)
    draft = EmailMessage(policy=SMTP)
    draft["X-Unsent"] = "1"
    draft["To"] = recipient
    draft["Subject"] = subject
    draft.set_content(body.message, charset="utf-8", cte="quoted-printable")
    draft.add_attachment(
        pdf_report(data), maintype="application", subtype="pdf", filename=f"{name}.pdf"
    )
    return Response(
        draft.as_bytes(),
        media_type="message/rfc822",
        headers={
            "Content-Disposition": f'attachment; filename="{name}-Outlook.eml"',
            "Cache-Control": "no-store",
        },
    )
